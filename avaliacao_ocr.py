"""Avaliacao local do OCR (Tesseract) nas paginas da amostra.

Somente leitura: os PDFs originais nao sao alterados. As paginas sao
renderizadas em memoria com pypdfium2 e enviadas ao tesseract.exe por stdin,
sem gravar imagens em disco. Nenhum servico externo e utilizado.

Saidas (internas, ignoradas pelo Git):
- diagnostico_ocr_avaliacao.csv: metricas por pagina.
- textos_ocr/<arquivo>_p<N>.txt: texto reconhecido, para conferencia humana.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import io
import os
import re
import statistics
import subprocess
import time
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
from PIL import Image

from leitura_codigo import PASTA_AMOSTRA, _ignorar_espelho

BASE_DIR = Path(__file__).resolve().parent
ARQUIVO_CSV = BASE_DIR / "diagnostico_ocr_avaliacao.csv"
PASTA_TEXTOS_OCR = BASE_DIR / "textos_ocr"
TESSERACT_PADRAO = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe"

DPI = 300
MIN_CARACTERES_TEXTO_DIGITAL = 20
CONFIANCA_BAIXA = 60.0
CONFIANCA_MINIMA_OSD = 2.0

# Expressoes procuradas apenas para contagem; comparadas sem acento e sem caixa.
EXPRESSOES = {
    "recibo": r"\brecibo\b",
    "ferias": r"\bferias\b",
    "13_salario": r"\b13\s*[ºo°]?\s*salario\b|decimo\s+terceiro",
    "salario": r"\bsalario\b",
    "comprovante": r"\bcomprovante\b",
    "transferencia": r"\btransferencia\b",
    "pix": r"\bpix\b",
    "ted": r"\bted\b",
    "pagamento": r"\bpagamento\b",
    "boleto": r"\bboleto\b",
    "beneficiario": r"\bbeneficiario\b",
    "pagador": r"\bpagador\b",
    "vencimento": r"\bvencimento\b",
    "nota_fiscal": r"nota\s+fiscal|\bdanfe\b|\bnf-?e\b",
    "cnpj": r"\bcnpj\b",
    "cpf": r"\bcpf\b",
}

COLUNAS = (
    "id_documento", "arquivo", "pagina", "chars_texto_digital", "pagina_sem_texto_digital",
    "osd_rotacao", "osd_confianca", "rotacao_aplicada", "ocr_palavras", "ocr_conf_media",
    "ocr_conf_mediana", "ocr_pct_palavras_conf_baixa", "similaridade_com_texto_digital",
    "expressoes_encontradas", "tempo_s", "erro",
)


@dataclass
class ResultadoPagina:
    id_documento: str
    arquivo: str
    pagina: int
    chars_texto_digital: int
    pagina_sem_texto_digital: bool
    osd_rotacao: int | None = None
    osd_confianca: float | None = None
    rotacao_aplicada: int = 0
    ocr_palavras: int = 0
    ocr_conf_media: float | None = None
    ocr_conf_mediana: float | None = None
    ocr_pct_palavras_conf_baixa: float | None = None
    similaridade_com_texto_digital: float | None = None
    expressoes_encontradas: str = ""
    tempo_s: float = 0.0
    erro: str = ""
    texto_ocr: str = field(default="", repr=False)


def normalizar(texto: str) -> str:
    """Forma usada so para comparacao: sem acento, minuscula, espacos unicos."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sem_acento.casefold()).strip()


def expressoes_em(texto: str) -> list[str]:
    alvo = normalizar(texto)
    return [nome for nome, padrao in EXPRESSOES.items() if re.search(padrao, alvo)]


def interpretar_tsv(tsv: str) -> tuple[str, list[float]]:
    """Reconstroi o texto por linha e devolve as confiancas das palavras."""
    linhas: dict[tuple[str, str, str], list[str]] = {}
    confiancas: list[float] = []
    leitor = csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE)
    for registro in leitor:
        palavra = (registro.get("text") or "").strip()
        if registro.get("level") != "5" or not palavra:
            continue
        try:
            confianca = float(registro.get("conf") or -1)
        except ValueError:
            confianca = -1
        if confianca >= 0:
            confiancas.append(confianca)
        chave = (registro.get("block_num", ""), registro.get("par_num", ""), registro.get("line_num", ""))
        linhas.setdefault(chave, []).append(palavra)
    texto = "\n".join(" ".join(palavras) for palavras in linhas.values())
    return texto, confiancas


def interpretar_osd(saida: str) -> tuple[int | None, float | None]:
    rotacao = re.search(r"Rotate:\s*(\d+)", saida)
    confianca = re.search(r"Orientation confidence:\s*([\d.]+)", saida)
    return (int(rotacao.group(1)) if rotacao else None, float(confianca.group(1)) if confianca else None)


def similaridade(a: str, b: str) -> float:
    return round(difflib.SequenceMatcher(None, normalizar(a), normalizar(b), autojunk=False).ratio(), 3)


def _tesseract(executavel: Path, imagem_png: bytes, argumentos: list[str]) -> str:
    processo = subprocess.run(
        [str(executavel), "stdin", "stdout", *argumentos],
        input=imagem_png, capture_output=True, timeout=180, check=False,
    )
    if processo.returncode != 0:
        raise RuntimeError(processo.stderr.decode("utf-8", "replace").strip()[:200])
    return processo.stdout.decode("utf-8", "replace")


def _png(imagem: Image.Image) -> bytes:
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG")
    return buffer.getvalue()


def _ocr(executavel: Path, imagem: Image.Image) -> tuple[str, list[float]]:
    return interpretar_tsv(_tesseract(executavel, _png(imagem), ["-l", "por", "--psm", "3", "tsv"]))


def avaliar_pagina(executavel: Path, imagem: Image.Image, resultado: ResultadoPagina, texto_digital: str) -> None:
    inicio = time.perf_counter()
    try:
        try:
            rotacao, conf_osd = interpretar_osd(_tesseract(executavel, _png(imagem), ["--psm", "0"]))
        except RuntimeError:
            rotacao, conf_osd = None, None  # OSD falha em paginas com pouco texto
        resultado.osd_rotacao, resultado.osd_confianca = rotacao, conf_osd

        texto, confiancas = _ocr(executavel, imagem)
        if rotacao and conf_osd is not None and conf_osd >= CONFIANCA_MINIMA_OSD:
            # Tesseract informa quantos graus girar no sentido horario.
            texto_girado, conf_girado = _ocr(executavel, imagem.rotate(-rotacao, expand=True))
            if statistics.fmean(conf_girado or [0]) > statistics.fmean(confiancas or [0]):
                texto, confiancas, resultado.rotacao_aplicada = texto_girado, conf_girado, rotacao

        resultado.texto_ocr = texto
        resultado.ocr_palavras = len(confiancas)
        if confiancas:
            resultado.ocr_conf_media = round(statistics.fmean(confiancas), 1)
            resultado.ocr_conf_mediana = round(statistics.median(confiancas), 1)
            baixas = sum(1 for c in confiancas if c < CONFIANCA_BAIXA)
            resultado.ocr_pct_palavras_conf_baixa = round(100 * baixas / len(confiancas), 1)
        if not resultado.pagina_sem_texto_digital:
            resultado.similaridade_com_texto_digital = similaridade(texto, texto_digital)
        resultado.expressoes_encontradas = ";".join(expressoes_em(texto))
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as erro:
        resultado.erro = str(erro)[:200]
    resultado.tempo_s = round(time.perf_counter() - inicio, 2)


def avaliar(pasta: Path, executavel: Path, incluir_paginas_com_texto: bool) -> list[ResultadoPagina]:
    arquivos = sorted((p for p in pasta.rglob("*.pdf") if not _ignorar_espelho(p)), key=lambda p: p.name.casefold())
    resultados: list[ResultadoPagina] = []
    for indice, caminho in enumerate(arquivos, start=1):
        id_documento = f"D{indice:02d}"
        try:
            with pdfplumber.open(caminho) as pdf:
                textos = [pagina.extract_text() or "" for pagina in pdf.pages]
            documento = pdfium.PdfDocument(str(caminho))
        except Exception as erro:  # registra e segue: um PDF ruim nao deve parar a avaliacao
            resultados.append(ResultadoPagina(id_documento, caminho.name, 0, 0, True, erro=f"abertura: {erro}"[:200]))
            continue
        try:
            for numero, texto_digital in enumerate(textos, start=1):
                chars = len(re.sub(r"\s", "", texto_digital))
                sem_texto = chars < MIN_CARACTERES_TEXTO_DIGITAL
                resultado = ResultadoPagina(id_documento, caminho.name, numero, chars, sem_texto)
                if sem_texto or incluir_paginas_com_texto:
                    imagem = documento[numero - 1].render(scale=DPI / 72).to_pil().convert("L")
                    avaliar_pagina(executavel, imagem, resultado, texto_digital)
                resultados.append(resultado)
                print(f"{id_documento} p{numero}: {'OCR' if resultado.tempo_s else '-'} {resultado.erro}", flush=True)
        finally:
            documento.close()
    return resultados


def gravar(resultados: list[ResultadoPagina], destino_csv: Path, pasta_textos: Path) -> None:
    with destino_csv.open("w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS, extrasaction="ignore")
        escritor.writeheader()
        for resultado in resultados:
            escritor.writerow(asdict(resultado))
    pasta_textos.mkdir(exist_ok=True)
    for resultado in resultados:
        if resultado.texto_ocr:
            nome = f"{Path(resultado.arquivo).stem}_p{resultado.pagina}.txt"
            (pasta_textos / nome).write_text(resultado.texto_ocr, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Avaliacao local do OCR Tesseract na amostra")
    parser.add_argument("--pasta", type=Path, default=PASTA_AMOSTRA)
    parser.add_argument("--saida", type=Path, default=ARQUIVO_CSV)
    parser.add_argument("--textos", type=Path, default=PASTA_TEXTOS_OCR)
    parser.add_argument("--tesseract", type=Path, default=Path(os.environ.get("TESSERACT_CMD", TESSERACT_PADRAO)))
    parser.add_argument("--incluir-paginas-com-texto", action="store_true",
                        help="Tambem roda OCR em paginas com texto digital, para medir acerto por comparacao")
    args = parser.parse_args()
    if not args.tesseract.is_file():
        raise SystemExit(f"tesseract.exe nao encontrado em {args.tesseract}; use --tesseract ou TESSERACT_CMD")
    resultados = avaliar(args.pasta, args.tesseract, args.incluir_paginas_com_texto)
    gravar(resultados, args.saida, args.textos)
    print(f"{len(resultados)} paginas registradas em {args.saida}")


if __name__ == "__main__":
    main()
