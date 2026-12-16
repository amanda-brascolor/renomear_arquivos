"""Etapa final: nome definitivo de cada documento e copia renomeada.

Padrao confirmado com a area (15/12/2026): contador do _ESPELHO + NRO NF + nome do
fornecedor. O valor e o codigo de barras nao entram no nome.

    cobranca      "07 0001376953 Fornecedor Exemplo.pdf"
    comprovante   "07 COMP. 0001376953 Fornecedor Exemplo.pdf"
    varios titulos "03-05 0000001234 Transportadora Exemplo.pdf" (dados do primeiro titulo)
    comprovante de varios titulos
                  "01, 02, 03 COMP. 0000001234 Transportadora Exemplo.pdf" (cada contador; area, 16/12/2026)

Documento que a associacao nao decidiu (revisao, sem _ESPELHO, sem texto) vai para a
subpasta _REVISAO do lote com o nome original. Os originais nunca sao alterados: o
resultado e uma COPIA na pasta de saida. Sem --executar, so gera o plano (CSV).
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from associacao import ASSOCIADOS, _ler_csv, registros_por_lote
from classificacao_documental import TIPOS_COMPROVANTE

BASE_DIR = Path(__file__).resolve().parent
PLANO_CSV = BASE_DIR / "diagnostico_renomeacao.csv"
PASTA_REVISAO = "_REVISAO"
MAX_FORNECEDOR = 30          # caracteres do nome do fornecedor no nome do arquivo
RE_PROIBIDOS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def limpar(texto: str) -> str:
    """Tira caracteres proibidos em nomes de arquivo do Windows e espacos repetidos."""
    return re.sub(r"\s+", " ", RE_PROIBIDOS.sub(" ", texto or "")).strip(" .")


def cortar_fornecedor(nome: str, limite: int = MAX_FORNECEDOR) -> str:
    nome = limpar(nome)
    if len(nome) <= limite:
        return nome
    corte = nome[:limite].rsplit(" ", 1)[0]
    return (corte if len(corte) >= limite // 2 else nome[:limite]).strip(" .-")


def nome_final(titulos: list[dict[str, str]], comprovante: bool) -> str:
    """Nome do arquivo (com .pdf) para os titulos associados, em ordem de contador."""
    titulos = sorted(titulos, key=lambda t: int(t["contador"]))
    primeiro, ultimo = int(titulos[0]["contador"]), int(titulos[-1]["contador"])
    if primeiro == ultimo:
        prefixo = f"{primeiro:02d}"
    elif comprovante:   # um pagamento para varios registros: lista cada contador
        prefixo = ", ".join(f"{int(t['contador']):02d}" for t in titulos)
    else:
        prefixo = f"{primeiro:02d}-{ultimo:02d}"
    partes = [prefixo, "COMP." if comprovante else "",
              limpar(titulos[0].get("nro_nf", "").replace("/", "")), cortar_fornecedor(titulos[0].get("fornecedor", ""))]
    return " ".join(p for p in partes if p) + ".pdf"


def sem_colisao(nome: str, usados: set[str]) -> str:
    """Mesmo nome ja usado no lote -> 'nome (2).pdf', como na renomeacao manual."""
    candidato, n = nome, 2
    while candidato.lower() in usados:
        candidato = f"{nome[:-4]} ({n}).pdf"
        n += 1
    usados.add(candidato.lower())
    return candidato


@dataclass(frozen=True)
class Plano:
    id_documento: str
    caminho_relativo: str
    lote: str
    tipo: str
    status: str
    destino: str     # caminho relativo na pasta de saida
    acao: str        # RENOMEAR ou REVISAO
    motivo: str


def planejar(associacao_csv: Path, classificacao: Path, espelho_csv: Path) -> list[Plano]:
    tipos = {l["id_documento"]: l.get("tipo", "") for l in _ler_csv(classificacao)}
    lotes = registros_por_lote(_ler_csv(espelho_csv))
    usados: dict[str, set[str]] = {}
    planos = []
    for linha in _ler_csv(associacao_csv):
        lote, origem = linha["lote"], PurePosixPath(linha["caminho_relativo"])
        pasta_lote = str(origem.parent)
        nomes = usados.setdefault(pasta_lote, set())
        por_contador = {int(r["contador"]): r for r in lotes.get(lote, [])}
        contadores = [int(c) for c in linha.get("contador", "").split()] if linha["status"] in ASSOCIADOS else []
        titulos = [por_contador[c] for c in contadores if c in por_contador]
        tipo = tipos.get(linha["id_documento"], linha.get("tipo", ""))
        if titulos and len(titulos) == len(contadores):
            nome = sem_colisao(nome_final(titulos, tipo in TIPOS_COMPROVANTE), nomes)
            planos.append(Plano(linha["id_documento"], linha["caminho_relativo"], lote, tipo, linha["status"],
                                f"{pasta_lote}/{nome}", "RENOMEAR", ""))
        else:
            motivo = linha["status"] if linha["status"] not in ASSOCIADOS else "TITULO_FORA_DO_ESPELHO"
            planos.append(Plano(linha["id_documento"], linha["caminho_relativo"], lote, tipo, linha["status"],
                                f"{pasta_lote}/{PASTA_REVISAO}/{origem.name}", "REVISAO", motivo))
    return planos


def caminho_longo(pasta: Path) -> Path:
    """Caminho absoluto; no Windows, com prefixo \\\\?\\ para aceitar mais de 260 caracteres."""
    pasta = pasta.resolve()
    if os.name == "nt" and not str(pasta).startswith("\\\\?\\"):
        pasta = Path("\\\\?\\" + str(pasta))
    return pasta


def copiar(planos: list[Plano], origem: Path, saida: Path) -> int:
    """Copia cada original para o destino planejado. Nunca sobrescreve nem altera o original."""
    copiados = 0
    origem, saida = caminho_longo(origem), caminho_longo(saida)
    for p in planos:
        de, para = origem / p.caminho_relativo, saida / p.destino
        if not de.is_file() or para.exists():
            continue
        para.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(de, para)
        copiados += 1
    return copiados


RE_PREFIXO = re.compile(r"^\s*\d{1,3}(?:\s*(?:-|,|e|E)\s*\d{1,3})*\b")
RE_COMP = re.compile(r"\bCOMP\b", re.IGNORECASE)


def titulos_do_nome(nome: str) -> frozenset[int] | None:
    """Contadores do prefixo de um nome ("07", "03-05", "01, 02, 03", "08 e 09"); None se nao houver."""
    m = RE_PREFIXO.match(nome)
    if not m:
        return None
    contadores: set[int] = set()
    for parte in re.split(r"\s*(?:,|e|E)\s*", m.group(0).strip()):
        inicio, _, fim = parte.partition("-")
        inicio = int(inicio)
        contadores.update(range(inicio, int(fim) + 1) if fim.strip() else [inicio])
    return frozenset(contadores)


def comparar_com_manual(planos: list[Plano]) -> dict[str, int]:
    """Compara o nome planejado com o nome atual do arquivo, quando ele ja foi renomeado a mao.

    MESMO_TITULO: mesmo prefixo de contador e mesma marca COMP.
    SO_MARCA_COMP: mesmo prefixo, mas so um dos dois marca comprovante.
    TITULO_DIFERENTE: prefixo diferente (erro do sistema ou do nome manual).
    SEM_NOME_MANUAL: o arquivo original nao tem prefixo de contador.
    O nome manual pode ter erros: e uma referencia, nao a verdade.
    """
    contagem = {"MESMO_TITULO": 0, "SO_MARCA_COMP": 0, "TITULO_DIFERENTE": 0, "SEM_NOME_MANUAL": 0}
    for p in planos:
        if p.acao != "RENOMEAR":
            continue
        original, planejado = PurePosixPath(p.caminho_relativo).name, PurePosixPath(p.destino).name
        manual = titulos_do_nome(original)
        if manual is None:
            contagem["SEM_NOME_MANUAL"] += 1
        elif manual != titulos_do_nome(planejado):
            contagem["TITULO_DIFERENTE"] += 1
        elif bool(RE_COMP.search(original)) != bool(RE_COMP.search(planejado)):
            contagem["SO_MARCA_COMP"] += 1
        else:
            contagem["MESMO_TITULO"] += 1
    return contagem


def resumo_comparacao(contagem: dict[str, int]) -> str:
    comparados = contagem["MESMO_TITULO"] + contagem["SO_MARCA_COMP"] + contagem["TITULO_DIFERENTE"]
    if not comparados:
        return "comparacao com nome manual: nenhum arquivo com nome manual"
    mesmo = contagem["MESMO_TITULO"] + contagem["SO_MARCA_COMP"]
    partes = ", ".join(f"{k}={v}" for k, v in contagem.items())
    return f"comparacao com nome manual: {partes} | mesmo titulo em {100 * mesmo / comparados:.1f}%"


def gravar(planos: list[Plano], destino: Path) -> None:
    with destino.open("w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(Plano.__dataclass_fields__), delimiter=";")
        escritor.writeheader()
        escritor.writerows(p.__dict__ for p in planos)


RELATORIO = "_RELATORIO_REVISAO.xlsx"


def gerar_relatorio(planos: list[Plano], associacao_csv: Path, espelho_csv: Path, titulos_csv: Path | None,
                    destino: Path, pasta: Path | None, copias: bool) -> Path:
    """Planilha da equipe: documentos em revisao (motivo claro, link) e titulos sem comprovante.

    Com copias=True o link aponta para a copia em _REVISAO (relativo a planilha, que fica na
    pasta de saida); senao, para o original na pasta do mes, quando ela e conhecida.
    """
    from relatorio_revisao import gravar_xlsx, link_para, montar

    candidatos = {l["id_documento"]: l.get("candidatos", "") for l in _ler_csv(associacao_csv)}
    espelho = {lote: {r["contador"]: r for r in regs} for lote, regs in registros_por_lote(_ler_csv(espelho_csv)).items()}
    titulos = _ler_csv(titulos_csv) if titulos_csv and titulos_csv.is_file() else []
    links = {}
    for p in planos:
        if p.acao != "REVISAO":
            continue
        if copias:
            links[p.id_documento] = link_para(p.destino)
        elif pasta:
            alvo = os.path.relpath((pasta / p.caminho_relativo).resolve(), destino.parent.resolve())
            links[p.id_documento] = link_para(alvo)
    gravar_xlsx(destino, montar(planos, candidatos, titulos, espelho, links))
    return destino


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--associacao", type=Path, required=True)
    parser.add_argument("--classificacao", type=Path, required=True)
    parser.add_argument("--espelho", type=Path, required=True)
    parser.add_argument("--plano", type=Path, default=PLANO_CSV, help="CSV com o nome planejado de cada documento")
    parser.add_argument("--pasta", type=Path, help="Pasta de origem dos PDFs (necessaria com --executar)")
    parser.add_argument("--saida", type=Path, help="Pasta onde as copias renomeadas serao criadas")
    parser.add_argument("--executar", action="store_true", help="Copiar de fato; sem isso, so gera o plano")
    parser.add_argument("--titulos", type=Path, help="CSV da conferencia por titulo (completude.py), para a planilha")
    args = parser.parse_args()
    planos = planejar(args.associacao, args.classificacao, args.espelho)
    gravar(planos, args.plano)
    renomear = sum(p.acao == "RENOMEAR" for p in planos)
    print(f"{len(planos)} documentos | RENOMEAR={renomear}, REVISAO={len(planos) - renomear} | plano: {args.plano}")
    print(resumo_comparacao(comparar_com_manual(planos)))
    if args.executar:
        if not args.pasta or not args.saida:
            parser.error("--executar precisa de --pasta e --saida")
        if args.saida.resolve() == args.pasta.resolve():
            parser.error("--saida deve ser diferente de --pasta: os originais nao sao alterados")
        print(f"{copiar(planos, args.pasta, args.saida)} arquivos copiados para {args.saida}")
    relatorio = args.saida / RELATORIO if args.executar else args.plano.parent / "relatorio_revisao.xlsx"
    gerar_relatorio(planos, args.associacao, args.espelho, args.titulos, relatorio, args.pasta, args.executar)
    print(f"planilha de revisao: {relatorio}")


if __name__ == "__main__":
    main()
