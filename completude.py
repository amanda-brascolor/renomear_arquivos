"""Conferencia por titulo do _ESPELHO: o titulo tem o comprovante que precisa ter? (somente leitura)

Depois da associacao (associacao.py), olha cada titulo do _ESPELHO e os documentos
ligados a ele. Regras por GRUPO do _ESPELHO (decididas com a area em 10/12/2026,
"por grupo, nao por posicao"):

- Encontro de Contas: chega sem comprovante (ja foi pago antes). Comprovante nao
  exigido; renomeia com os dados do _ESPELHO -> DISPENSADO_ENCONTRO.
- Caixa Financeiro e Fundo Fixo - Brascolor: pagamento em dinheiro ou cheque. O
  cheque conta como comprovante; sem cheque, comprovante nao exigido
  -> COMPROVANTE_OK (cheque) ou DISPENSADO_CAIXA.
- Debito em conta (forma C.Debito), em qualquer grupo: comprovante nao exigido
  (decidido em 14/12/2026) -> DEBITO_EM_CONTA. Se houver comprovante, fica OK.
- PDF com cobranca e comprovante juntos (alerta CONTEM_COMPROVANTE da
  classificacao) vale como os dois (decidido em 14/12/2026) -> COMPROVANTE_OK.
- Tela "Boleto DDA": vale como comprovante quando nao ha outro (decidido em
  14/12/2026), com status proprio e visivel -> COMPROVADO_DDA.
- Demais casos: precisa de comprovante.

Status por titulo: COMPROVANTE_OK, COMPROVADO_DDA, DISPENSADO_ENCONTRO, DISPENSADO_CAIXA,
DEBITO_EM_CONTA e SEM_COMPROVANTE (falta comprovante: erro,
ou o documento ainda esta em revisao).
A coluna em_revisao conta documentos em revisao que tem o titulo como candidato.

Saida interna, ignorada pelo Git: diagnostico_titulos.csv.
"""
from __future__ import annotations

import argparse
import csv
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from associacao import ARQUIVO_CSV as ASSOCIACAO_CSV
from associacao import ASSOCIADOS, CLASSIFICACAO_PADRAO, registros_por_lote
from espelho import ARQUIVO_CSV as ESPELHO_CSV

BASE_DIR = Path(__file__).resolve().parent
ARQUIVO_CSV = BASE_DIR / "diagnostico_titulos.csv"
VERSAO_REGRAS = "2026-12-14.3"

COMPROVANTE_OK = "COMPROVANTE_OK"
COMPROVADO_DDA = "COMPROVADO_DDA"
DISPENSADO_ENCONTRO = "DISPENSADO_ENCONTRO"
DISPENSADO_CAIXA = "DISPENSADO_CAIXA"
DEBITO_EM_CONTA = "DEBITO_EM_CONTA"
SEM_COMPROVANTE = "SEM_COMPROVANTE"

GRUPOS_ENCONTRO = {"encontro de contas"}
GRUPOS_CAIXA = {"caixa financeiro", "fundo fixo - brascolor"}


def normalizar(texto: str) -> str:
    sem = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sem.casefold().split())


def e_comprovante(tipo: str, subtipo: str, grupo: str, alertas: str = "") -> bool:
    if tipo.startswith("COMPROVANTE_") or "CONTEM_COMPROVANTE" in alertas:
        return True
    return subtipo == "CHEQUE" and grupo in GRUPOS_CAIXA  # no caixa, o cheque vale como comprovante


def status_titulo(registro: dict[str, str], documentos: list[tuple[str, ...]]) -> str:
    """documentos: (tipo, subtipo[, alertas]) dos documentos associados ao titulo."""
    grupo = normalizar(registro.get("grupo", ""))
    if any(e_comprovante(*d[:2], grupo, *d[2:3]) for d in documentos):
        return COMPROVANTE_OK
    if any("DDA" in d[1].split("+") for d in documentos):
        return COMPROVADO_DDA
    if grupo in GRUPOS_ENCONTRO:
        return DISPENSADO_ENCONTRO
    if grupo in GRUPOS_CAIXA:
        return DISPENSADO_CAIXA
    if normalizar(registro.get("forma_pgto", "")) == "c.debito":
        return DEBITO_EM_CONTA
    return SEM_COMPROVANTE


def _ler_csv(caminho: Path) -> list[dict[str, str]]:
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def executar(associacao_csv: Path, classificacao: Path, espelho_csv: Path, destino: Path) -> list[dict[str, str]]:
    subtipos = {l["id_documento"]: (l.get("tipo", ""), l.get("subtipo", ""), l.get("alertas", ""))
                for l in _ler_csv(classificacao)}
    ligados: dict[tuple[str, str], list[str]] = defaultdict(list)
    em_revisao: Counter[tuple[str, str]] = Counter()
    for doc in _ler_csv(associacao_csv):
        if doc["status"] in ASSOCIADOS:
            for c in doc["contador"].split():
                ligados[(doc["lote"], c)].append(doc["id_documento"])
        elif doc["status"].startswith("REVISAO"):
            for c in doc["candidatos"].split():
                em_revisao[(doc["lote"], c)] += 1
    saida = []
    for lote, registros in registros_por_lote(_ler_csv(espelho_csv)).items():
        for r in registros:
            ids = ligados.get((lote, r["contador"]), [])
            docs = [subtipos.get(i, ("", "", "")) for i in ids]
            saida.append({
                "lote": lote, "contador": r["contador"], "grupo": r.get("grupo", ""),
                "forma_pgto": r.get("forma_pgto", ""),
                "status": status_titulo(r, docs),
                "documentos": " ".join(ids), "tipos": " ".join(sorted({d[0] for d in docs})),
                "em_revisao": str(em_revisao[(lote, r["contador"])]), "versao_regras": VERSAO_REGRAS,
            })
    if saida:
        with open(destino, "w", newline="", encoding="utf-8-sig") as f:
            escritor = csv.DictWriter(f, fieldnames=list(saida[0]))
            escritor.writeheader()
            escritor.writerows(saida)
    return saida


def resumo(saida: list[dict[str, str]]) -> str:
    total = Counter(l["status"] for l in saida)
    return f"{len(saida)} titulos | " + ", ".join(f"{k}={v}" for k, v in sorted(total.items()))


def main() -> None:
    parser = argparse.ArgumentParser(description="Conferencia por titulo do _ESPELHO (comprovante por grupo)")
    parser.add_argument("--associacao", type=Path, default=ASSOCIACAO_CSV)
    parser.add_argument("--classificacao", type=Path, default=CLASSIFICACAO_PADRAO)
    parser.add_argument("--espelho", type=Path, default=ESPELHO_CSV)
    parser.add_argument("--saida", type=Path, default=ARQUIVO_CSV)
    args = parser.parse_args()
    print(resumo(executar(args.associacao, args.classificacao, args.espelho, args.saida)))


if __name__ == "__main__":
    main()
