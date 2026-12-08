"""Aplica a classificacao documental a amostra inventariada (somente leitura).

Entradas: CSV do inventario (codigos validados, qualidade do OCR, copias) e
o cache de textos (cache_textos.py). Saida interna, ignorada pelo Git:
diagnostico_classificacao_documental.csv, uma linha por arquivo.
Nao associa documentos, nao usa o _ESPELHO e nao renomeia nada.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
from pathlib import Path

from cache_textos import PASTA_CACHE, ler_cache
from classificacao_documental import INCONCLUSIVO, NAO_IDENTIFICADO, Classificacao, classificar
from inventario_documental import ARQUIVO_CSV

BASE_DIR = Path(__file__).resolve().parent
ARQUIVO_SAIDA = BASE_DIR / "diagnostico_classificacao_documental.csv"
COLUNAS_INVENTARIO = ("id_documento", "caminho_relativo", "lote", "sha256", "duplicata_de",
                      "origem_texto", "qualidade_ocr", "codigos_validos")


def classificar_registro(registro: dict[str, str], pasta_cache: Path = PASTA_CACHE) -> Classificacao:
    cache = ler_cache(registro["sha256"], pasta_cache) if registro.get("sha256") else None
    if cache is None:
        return Classificacao(NAO_IDENTIFICADO, "", "", INCONCLUSIVO, (), (), ("TEXTO_NAO_DISPONIVEL",))
    return classificar("\n".join(cache["textos"]), registro.get("codigos_validos", ""), registro.get("qualidade_ocr", ""))


def linha_saida(registro: dict[str, str], resultado: Classificacao) -> dict[str, str]:
    saida = {coluna: registro.get(coluna, "") for coluna in COLUNAS_INVENTARIO}
    for chave, valor in asdict(resultado).items():
        saida[chave] = " | ".join(valor) if isinstance(valor, tuple) else valor
    return saida


def executar(inventario: Path, destino: Path, pasta_cache: Path = PASTA_CACHE) -> list[dict[str, str]]:
    with inventario.open(encoding="utf-8-sig") as arquivo:
        registros = list(csv.DictReader(arquivo))
    resultados: dict[str, Classificacao] = {}
    linhas = []
    for registro in registros:
        chave = registro.get("sha256") or registro["id_documento"]
        if chave not in resultados:  # copias identicas recebem a mesma classificacao
            resultados[chave] = classificar_registro(registro, pasta_cache)
        linhas.append(linha_saida(registro, resultados[chave]))
    colunas = list(COLUNAS_INVENTARIO) + list(Classificacao.__dataclass_fields__)
    with destino.open("w", newline="", encoding="utf-8-sig") as saida:
        escritor = csv.DictWriter(saida, fieldnames=colunas)
        escritor.writeheader()
        escritor.writerows(linhas)
    return linhas


def main() -> None:
    parser = argparse.ArgumentParser(description="Classificacao documental da amostra inventariada")
    parser.add_argument("--inventario", type=Path, default=ARQUIVO_CSV)
    parser.add_argument("--saida", type=Path, default=ARQUIVO_SAIDA)
    args = parser.parse_args()
    linhas = executar(args.inventario, args.saida)
    print(f"{len(linhas)} arquivos classificados em {args.saida}")


if __name__ == "__main__":
    main()
