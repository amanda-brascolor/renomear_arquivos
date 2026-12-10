"""Cache dos codigos de pagamento lidos da IMAGEM de cada documento, por SHA-256.

O inventario ja decodifica codigos de barras visualmente, mas so grava o
resumo ("CODIGO_PAGAMENTO:1"). A associacao precisa do valor embutido no
codigo, entao este script refaz a leitura visual apenas dos documentos em que
o inventario achou um codigo de pagamento valido e grava os codigos validos.

Somente leitura dos PDFs. O cache contem dados sensiveis e e ignorado pelo Git.
Arquivo por conteudo: codigos_cache/<sha256>.json -> {"codigos": [{"formato", "barras"}]}
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from inventario_documental import ARQUIVO_CSV, PASTA_PADRAO
from leitura_codigo import _validar_candidato, decodificar_imagem

BASE_DIR = Path(__file__).resolve().parent
PASTA_CACHE = BASE_DIR / "codigos_cache"


def ler_codigos(sha256: str, pasta_cache: Path = PASTA_CACHE) -> list[dict[str, str]] | None:
    arquivo = pasta_cache / f"{sha256}.json"
    if not arquivo.is_file():
        return None
    return json.loads(arquivo.read_text(encoding="utf-8"))["codigos"]


def codigos_validos_da_imagem(caminho_pdf: Path) -> list[dict[str, str]]:
    codigos = []
    for candidato in decodificar_imagem(caminho_pdf):
        validado = _validar_candidato(candidato)
        if validado.validacao == "VALIDO" and validado.tipo_identificador == "CODIGO_PAGAMENTO":
            barras = validado.conteudo_reconstruido or validado.conteudo_normalizado_validacao
            item = {"formato": validado.formato, "barras": barras}
            if item not in codigos:
                codigos.append(item)
    return codigos


def gravar_codigos(sha256: str, codigos: list[dict[str, str]], pasta_cache: Path = PASTA_CACHE) -> None:
    pasta_cache.mkdir(exist_ok=True)
    temporario = pasta_cache / f"{sha256}.tmp"
    temporario.write_text(json.dumps({"codigos": codigos}), encoding="utf-8")
    temporario.replace(pasta_cache / f"{sha256}.json")


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera o cache de codigos lidos da imagem")
    parser.add_argument("--inventario", type=Path, default=ARQUIVO_CSV)
    parser.add_argument("--pasta", type=Path, default=PASTA_PADRAO)
    args = parser.parse_args()
    with args.inventario.open(encoding="utf-8-sig") as arquivo:
        alvos = [r for r in csv.DictReader(arquivo)
                 if r["sha256"] and not r["duplicata_de"] and "CODIGO_PAGAMENTO" in r["codigos_validos"]]
    for indice, registro in enumerate(alvos, start=1):
        if ler_codigos(registro["sha256"]) is not None:
            continue
        try:
            codigos = codigos_validos_da_imagem(args.pasta / registro["caminho_relativo"])
        except Exception as erro:  # registra e segue
            print(f"{registro['id_documento']}: erro {type(erro).__name__}", flush=True)
            continue
        gravar_codigos(registro["sha256"], codigos)
        print(f"{indice}/{len(alvos)} {registro['id_documento']} codigos={len(codigos)}", flush=True)


if __name__ == "__main__":
    main()
