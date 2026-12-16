"""Processa uma pasta de contas a pagar de ponta a ponta, num unico comando.

Etapas, na ordem:
  1. inventario dos PDFs (texto digital e OCR)      inventario_documental.py
  2. cache do texto de cada documento                cache_textos.py
  3. cache dos codigos de barras lidos da imagem     cache_codigos.py
  4. classificacao do tipo documental                classificar_amostra.py
  5. leitura dos _ESPELHO                            espelho.py
  6. associacao documento -> titulo do _ESPELHO      associacao.py
  7. conferencia por titulo (comprovante ou nao)     completude.py
  8. nome final e copia renomeada                    renomear.py

Os CSVs de trabalho ficam em trabalho/<nome da pasta>/ (dados reais, fora do Git).
Os PDFs originais nunca sao alterados. Sem --executar, a etapa 8 so gera o plano;
com --executar e --saida, as copias renomeadas sao criadas na pasta de saida e os
casos duvidosos vao para a subpasta _REVISAO de cada lote.

Exemplo:
    python processar_pasta.py --pasta "D:/PAGAR/2026/03) MAR" --executar

Sem --saida, as copias ficam em <pasta>/_RENOMEADOS. Subpastas que comecam com "_"
nao sao lidas como entrada, entao a saida pode ficar dentro da pasta do mes.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PASTA_TRABALHO = BASE_DIR / "trabalho"


def etapas(pasta: Path, trabalho: Path, saida: Path | None, executar: bool) -> list[tuple[str, list[str]]]:
    inv, cla, esp = trabalho / "inventario.csv", trabalho / "classificacao.csv", trabalho / "espelho.csv"
    ass, tit, ren = trabalho / "associacao.csv", trabalho / "titulos.csv", trabalho / "renomeacao.csv"
    final = ["renomear.py", "--associacao", ass, "--classificacao", cla, "--espelho", esp, "--plano", ren,
             "--pasta", pasta, "--titulos", tit]
    if executar:
        final += ["--saida", saida, "--executar"]
    lista = [
        ("Inventario dos PDFs", ["inventario_documental.py", "--pasta", pasta, "--saida", inv]),
        ("Texto dos documentos", ["cache_textos.py", "--inventario", inv, "--pasta", pasta]),
        ("Codigos de barras", ["cache_codigos.py", "--inventario", inv, "--pasta", pasta]),
        ("Tipo documental", ["classificar_amostra.py", "--inventario", inv, "--saida", cla]),
        ("Leitura do _ESPELHO", ["espelho.py", "--pasta", pasta, "--saida", esp]),
        ("Associacao", ["associacao.py", "--inventario", inv, "--classificacao", cla, "--espelho", esp,
                        "--saida", ass, "--pasta", pasta]),
        ("Conferencia por titulo", ["completude.py", "--associacao", ass, "--classificacao", cla,
                                    "--espelho", esp, "--saida", tit]),
        ("Nome final", final),
    ]
    return [(nome, [str(a) for a in args]) for nome, args in lista]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pasta", type=Path, required=True, help="Pasta do mes (com as subpastas de cada dia e o _ESPELHO)")
    parser.add_argument("--saida", type=Path,
                        help="Pasta onde as copias renomeadas serao criadas (padrao: <pasta>/_RENOMEADOS)")
    parser.add_argument("--executar", action="store_true", help="Criar as copias renomeadas (sem isso, so o plano)")
    parser.add_argument("--trabalho", type=Path, help="Pasta dos CSVs de trabalho (padrao: trabalho/<nome da pasta>)")
    args = parser.parse_args()
    if not args.pasta.is_dir():
        parser.error(f"pasta nao encontrada: {args.pasta}")
    args.saida = args.saida or args.pasta / "_RENOMEADOS"
    if args.saida and args.saida.resolve() == args.pasta.resolve():
        parser.error("--saida deve ser diferente de --pasta: os originais nao sao alterados")
    trabalho = args.trabalho or PASTA_TRABALHO / args.pasta.name
    trabalho.mkdir(parents=True, exist_ok=True)
    lista = etapas(args.pasta, trabalho, args.saida, args.executar)
    for n, (nome, comando) in enumerate(lista, 1):
        print(f"\n[{n}/{len(lista)}] {nome}", flush=True)
        if subprocess.run([sys.executable, str(BASE_DIR / comando[0]), *comando[1:]], cwd=BASE_DIR).returncode:
            sys.exit(f"Etapa '{nome}' falhou; as etapas seguintes nao foram executadas.")
    print(f"\nConcluido. Plano e relatorios em {trabalho}")


if __name__ == "__main__":
    main()
