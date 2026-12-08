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
from inventario_documental import ARQUIVO_CSV, PASTA_PADRAO, textos_por_pagina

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


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera o cache de textos a partir do inventario")
    parser.add_argument("--inventario", type=Path, default=ARQUIVO_CSV)
    parser.add_argument("--pasta", type=Path, default=PASTA_PADRAO)
    parser.add_argument("--tesseract", type=Path, default=Path(os.environ.get("TESSERACT_CMD", TESSERACT_PADRAO)))
    args = parser.parse_args()
    with args.inventario.open(encoding="utf-8-sig") as arquivo:
        unicos = [r for r in csv.DictReader(arquivo) if r["sha256"] and not r["duplicata_de"]]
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
