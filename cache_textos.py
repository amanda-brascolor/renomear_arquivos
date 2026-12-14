"""Cache local do texto de cada documento (digital ou OCR), por SHA-256.

Somente leitura dos PDFs. Evita repetir o OCR a cada execucao do
classificador. O cache contem dados sensiveis e e ignorado pelo Git.
Arquivo por conteudo: textos_cache/<sha256>.json
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path

from avaliacao_ocr import TESSERACT_PADRAO
import pypdfium2 as pdfium

from avaliacao_ocr import _ocr
from inventario_documental import (
    ARQUIVO_CSV, DPI_OCR, ORIGEM_DIGITAL_COM_OCR, PASTA_PADRAO, camada_ilegivel, textos_por_pagina,
)

BASE_DIR = Path(__file__).resolve().parent
PASTA_CACHE = BASE_DIR / "textos_cache"


def caminho_cache(sha256: str, pasta_cache: Path = PASTA_CACHE) -> Path:
    return pasta_cache / f"{sha256}.json"


def ler_cache(sha256: str, pasta_cache: Path = PASTA_CACHE) -> dict | None:
    arquivo = caminho_cache(sha256, pasta_cache)
    if not arquivo.is_file():
        return None
    return json.loads(arquivo.read_text(encoding="utf-8"))


def gravar_cache(sha256: str, textos: list[str], origens: list[str], confiancas: list[float],
                 pasta_cache: Path = PASTA_CACHE) -> None:
    pasta_cache.mkdir(exist_ok=True)
    conteudo = {"textos": textos, "origens": origens, "confiancas_ocr": [round(c, 1) for c in confiancas]}
    temporario = caminho_cache(sha256, pasta_cache).with_suffix(".tmp")
    temporario.write_text(json.dumps(conteudo, ensure_ascii=False), encoding="utf-8")
    temporario.replace(caminho_cache(sha256, pasta_cache))


def somar_ocr_na_camada_ilegivel(caminho: Path, cache: dict, tesseract: Path) -> int:
    """Atualiza um cache antigo: soma o OCR as paginas digitais de camada ilegivel.

    Devolve quantas paginas mudaram. Paginas ja tratadas (digital_ocr) nao repetem.
    """
    alvo = [i for i, (t, o) in enumerate(zip(cache["textos"], cache["origens"])) if o == "digital" and camada_ilegivel(t)]
    if not alvo:
        return 0
    documento = pdfium.PdfDocument(str(caminho))
    try:
        for i in alvo:
            imagem = documento[i].render(scale=DPI_OCR / 72).to_pil().convert("L")
            cache["textos"][i] = cache["textos"][i] + "\n" + _ocr(tesseract, imagem)[0]
            cache["origens"][i] = ORIGEM_DIGITAL_COM_OCR
    finally:
        documento.close()
    return len(alvo)


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera o cache de textos a partir do inventario")
    parser.add_argument("--inventario", type=Path, default=ARQUIVO_CSV)
    parser.add_argument("--pasta", type=Path, default=PASTA_PADRAO)
    parser.add_argument("--tesseract", type=Path, default=Path(os.environ.get("TESSERACT_CMD", TESSERACT_PADRAO)))
    parser.add_argument("--atualizar-camada-ilegivel", action="store_true",
                        help="Em vez de gerar, soma o OCR as paginas de camada ilegivel de caches ja existentes")
    args = parser.parse_args()
    with args.inventario.open(encoding="utf-8-sig") as arquivo:
        unicos = [r for r in csv.DictReader(arquivo) if r["sha256"] and not r["duplicata_de"]]
    if args.atualizar_camada_ilegivel:
        for registro in unicos:
            cache = ler_cache(registro["sha256"])
            if cache is None:
                continue
            mudou = somar_ocr_na_camada_ilegivel(args.pasta / registro["caminho_relativo"], cache, args.tesseract)
            if mudou:
                gravar_cache(registro["sha256"], cache["textos"], cache["origens"], cache["confiancas_ocr"])
                print(f"{registro['id_documento']}: {mudou} pagina(s)", flush=True)
        return
    for indice, registro in enumerate(unicos, start=1):
        if ler_cache(registro["sha256"]) is not None:
            continue
        caminho = args.pasta / registro["caminho_relativo"]
        try:
            textos, origens, confiancas = textos_por_pagina(caminho, args.tesseract)
        except Exception as erro:  # registra e segue
            print(f"{registro['id_documento']}: erro {str(erro)[:120]}", flush=True)
            continue
        gravar_cache(registro["sha256"], textos, origens, confiancas)
        print(f"{indice}/{len(unicos)} {registro['id_documento']}", flush=True)


if __name__ == "__main__":
    main()
