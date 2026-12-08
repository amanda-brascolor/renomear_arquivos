"""Experimento local: compara configuracoes do Tesseract na amostra.

Somente leitura. Para paginas com texto digital, mede o acerto por palavra
contra o texto do pdfplumber; para paginas digitalizadas, registra a
confianca do OCR (sem gabarito). Nao grava imagens nem texto reconhecido:
a saida e apenas o CSV de metricas `diagnostico_ocr_experimento.csv`.
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import statistics
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
from PIL import Image

from avaliacao_ocr import (
    MIN_CARACTERES_TEXTO_DIGITAL, TESSERACT_PADRAO, _png, _tesseract, interpretar_tsv, normalizar,
)
from leitura_codigo import PASTA_AMOSTRA, _ignorar_espelho

BASE_DIR = Path(__file__).resolve().parent
ARQUIVO_CSV = BASE_DIR / "diagnostico_ocr_experimento.csv"


@dataclass(frozen=True)
class Configuracao:
    nome: str
    dpi: int
    psm: int
    binarizar: bool = False


CONFIGURACOES = (
    Configuracao("base_300_psm3", 300, 3),
    Configuracao("400_psm3", 400, 3),
    Configuracao("300_psm4", 300, 4),
    Configuracao("300_psm6", 300, 6),
    Configuracao("300_psm3_bin", 300, 3, True),
)

COLUNAS = (
    "id_documento", "pagina", "pagina_sem_texto_digital", "configuracao", "ocr_palavras",
    "ocr_conf_media", "acerto_palavras", "precisao_palavras", "acerto_numeros", "tempo_s", "erro",
)


def limiar_otsu(histograma: list[int]) -> int:
    """Limiar de Otsu a partir de um histograma de 256 niveis de cinza."""
    total = sum(histograma)
    if total == 0:
        return 128
    soma_total = sum(i * n for i, n in enumerate(histograma))
    soma_fundo = peso_fundo = 0
    melhor_limiar, melhor_variancia = 0, -1.0
    for nivel, quantidade in enumerate(histograma):
        peso_fundo += quantidade
        if peso_fundo == 0:
            continue
        peso_frente = total - peso_fundo
        if peso_frente == 0:
            break
        soma_fundo += nivel * quantidade
        media_fundo = soma_fundo / peso_fundo
        media_frente = (soma_total - soma_fundo) / peso_frente
        variancia = peso_fundo * peso_frente * (media_fundo - media_frente) ** 2
        if variancia > melhor_variancia:
            melhor_limiar, melhor_variancia = nivel, variancia
    return melhor_limiar


def binarizar(imagem: Image.Image) -> Image.Image:
    cinza = imagem.convert("L")
    limiar = limiar_otsu(cinza.histogram())
    return cinza.point(lambda v: 255 if v > limiar else 0, mode="L")


def contar_palavras(texto: str) -> Counter[str]:
    return Counter(re.findall(r"[a-z0-9]+", normalizar(texto)))


def comparar(digital: str, ocr: str) -> tuple[float, float, float | None]:
    """Acerto e precisao por palavra (sem ordem) e acerto de numeros com 2+ digitos."""
    esperado, obtido = contar_palavras(digital), contar_palavras(ocr)
    comum = sum((esperado & obtido).values())
    acerto = comum / max(1, sum(esperado.values()))
    precisao = comum / max(1, sum(obtido.values()))
    numeros = Counter({k: v for k, v in esperado.items() if k.isdigit() and len(k) >= 2})
    acerto_numeros = sum((numeros & obtido).values()) / sum(numeros.values()) if numeros else None
    return round(acerto, 3), round(precisao, 3), (round(acerto_numeros, 3) if acerto_numeros is not None else None)


def executar(pasta: Path, executavel: Path, destino: Path) -> None:
    arquivos = sorted((p for p in pasta.rglob("*.pdf") if not _ignorar_espelho(p)), key=lambda p: p.name.casefold())
    with destino.open("w", newline="", encoding="utf-8-sig") as saida:
        escritor = csv.DictWriter(saida, fieldnames=COLUNAS)
        escritor.writeheader()
        for indice, caminho in enumerate(arquivos, start=1):
            id_documento = f"D{indice:02d}"  # mesma numeracao de avaliacao_ocr.py
            with pdfplumber.open(caminho) as pdf:
                textos = [pagina.extract_text() or "" for pagina in pdf.pages]
            documento = pdfium.PdfDocument(str(caminho))
            try:
                for numero, digital in enumerate(textos, start=1):
                    sem_texto = len(re.sub(r"\s", "", digital)) < MIN_CARACTERES_TEXTO_DIGITAL
                    imagens: dict[int, Image.Image] = {}
                    for config in CONFIGURACOES:
                        if config.dpi not in imagens:
                            imagens[config.dpi] = documento[numero - 1].render(scale=config.dpi / 72).to_pil().convert("L")
                        imagem = binarizar(imagens[config.dpi]) if config.binarizar else imagens[config.dpi]
                        linha = {"id_documento": id_documento, "pagina": numero, "pagina_sem_texto_digital": sem_texto,
                                 "configuracao": config.nome, "erro": ""}
                        inicio = time.perf_counter()
                        try:
                            texto, confiancas = interpretar_tsv(
                                _tesseract(executavel, _png(imagem), ["-l", "por", "--psm", str(config.psm), "tsv"]))
                            linha["ocr_palavras"] = len(confiancas)
                            linha["ocr_conf_media"] = round(statistics.fmean(confiancas), 1) if confiancas else ""
                            if not sem_texto:
                                linha["acerto_palavras"], linha["precisao_palavras"], linha["acerto_numeros"] = comparar(digital, texto)
                        except (RuntimeError, OSError) as erro:
                            linha["erro"] = str(erro)[:200]
                        linha["tempo_s"] = round(time.perf_counter() - inicio, 2)
                        escritor.writerow(linha)
                    saida.flush()
                    print(f"{id_documento} p{numero}", flush=True)
            finally:
                documento.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara configuracoes do Tesseract na amostra")
    parser.add_argument("--pasta", type=Path, default=PASTA_AMOSTRA)
    parser.add_argument("--saida", type=Path, default=ARQUIVO_CSV)
    parser.add_argument("--tesseract", type=Path, default=Path(os.environ.get("TESSERACT_CMD", TESSERACT_PADRAO)))
    args = parser.parse_args()
    if not args.tesseract.is_file():
        raise SystemExit(f"tesseract.exe nao encontrado em {args.tesseract}")
    executar(args.pasta, args.tesseract, args.saida)


if __name__ == "__main__":
    main()
