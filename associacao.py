"""Associacao documento -> titulo do _ESPELHO, etapa 1 (somente leitura).

Para cada PDF inventariado, procura no _ESPELHO do mesmo lote (pasta do dia)
o titulo a que ele pertence, usando apenas o CONTEUDO do documento:

1. valor: o valor do titulo (ou o valor pago = valor + acrescimos - desconto)
   aparece no texto, ou e o valor embutido num codigo de barras valido
   (boleto ou arrecadacao com valor real). E a evidencia que abre candidatos;
2. desempate entre titulos com o mesmo valor: codigo de barras > nº da NF e
   fornecedor no texto.

Resultado por documento: ASSOCIADO (um titulo), REVISAO_EMPATE (varios titulos
empatados) ou REVISAO_SEM_VALOR (nenhum valor do lote no documento).
Nao renomeia nada e nao usa o nome atual do arquivo para decidir. O nome
manual (gabarito) so e usado, em colunas separadas, para medir o acerto.

Entradas: inventario (CSV), classificacao (CSV), _ESPELHO lido por
espelho.py (CSV) e o cache de textos. Saida interna, ignorada pelo Git:
diagnostico_associacao.csv.
"""
from __future__ import annotations

import argparse
import csv
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path, PurePosixPath

from cache_textos import PASTA_CACHE, ler_cache
from espelho import ARQUIVO_CSV as ESPELHO_CSV
from espelho import interpretar_nome_manual, valor_decimal
from leitura_codigo import _candidatos_em_texto, _validar_candidato

BASE_DIR = Path(__file__).resolve().parent
INVENTARIO_PADRAO = BASE_DIR / "diagnostico_inventario_documental_ampliado.csv"
CLASSIFICACAO_PADRAO = BASE_DIR / "diagnostico_classificacao_documental.csv"
ARQUIVO_CSV = BASE_DIR / "diagnostico_associacao.csv"
VERSAO_REGRAS = "2026-12-10.1"

ASSOCIADO = "ASSOCIADO"
REVISAO_EMPATE = "REVISAO_EMPATE"
REVISAO_SEM_VALOR = "REVISAO_SEM_VALOR"
SEM_ESPELHO = "SEM_ESPELHO"
SEM_TEXTO = "SEM_TEXTO"

RE_VALOR_TEXTO = re.compile(r"(?<![\d.,])\d{1,3}(?:\.\d{3})*,\d{2}(?![\d,])")
RE_DIGITOS = re.compile(r"\d{3,}")
# Palavras comuns em razao social: nao distinguem um fornecedor de outro.
PALAVRAS_GENERICAS = frozenset(
    "ltda comercio industria industrial ind servicos servico brasil grafica graficos "
    "distribuidora transportes transportadora transporte comercial eireli papel papeis "
    "pecas produtos prod materiais sistemas recife nordeste pernambuco empresa associacao cia".split()
)


def sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().casefold()


def valor_de_codigo(formato: str, barras44: str) -> Decimal | None:
    """Valor embutido no codigo de barras (44 posicoes), quando houver."""
    if len(barras44) != 44 or not barras44.isdigit():
        return None
    if formato.startswith("BOLETO"):
        return Decimal(int(barras44[9:19])) / 100
    # Arrecadacao: 3ª posicao 6 ou 8 = valor real (7 ou 9 = referencia).
    if formato.startswith("ARRECADACAO") and barras44[2] in "68":
        return Decimal(int(barras44[4:15])) / 100
    return None


@dataclass(frozen=True)
class EvidenciasDocumento:
    valores_texto: frozenset[Decimal]
    valores_codigo: frozenset[Decimal]
    numeros: frozenset[str]          # sequencias de 3+ digitos, sem zeros a esquerda
    texto_normalizado: str


def extrair_evidencias(texto: str) -> EvidenciasDocumento:
    valores = {valor_decimal(v) for v in RE_VALOR_TEXTO.findall(texto)}
    codigos = set()
    for candidato in _candidatos_em_texto(texto, 1):
        validado = _validar_candidato(candidato)
        if validado.validacao != "VALIDO":
            continue
        barras = validado.conteudo_reconstruido or validado.conteudo_normalizado_validacao
        valor = valor_de_codigo(validado.formato, barras)
        if valor is not None:
            codigos.add(valor)
    numeros = {n.lstrip("0") for n in RE_DIGITOS.findall(re.sub(r"[./-]", "", texto))}
    return EvidenciasDocumento(frozenset(valores - {None}), frozenset(codigos),
                               frozenset(numeros), sem_acento(texto))


def _numeros_nf(registro: dict[str, str]) -> set[str]:
    """NF normalizada (com parcela) e so o numero antes da barra."""
    base = re.sub(r"\D", "", registro.get("nro_nf", "").split("/")[0]).lstrip("0")
    return {n for n in (registro.get("nro_nf_normalizado", "").lstrip("0"), base) if len(n) >= 3}


def _palavra_fornecedor(registro: dict[str, str]) -> str:
    palavras = [p for p in re.findall(r"[a-z0-9]{4,}", sem_acento(registro.get("fornecedor", "")))
                if p not in PALAVRAS_GENERICAS]
    return palavras[0] if palavras else ""


def comparar(ev: EvidenciasDocumento, registro: dict[str, str]) -> frozenset[str]:
    """Evidencias que ligam o documento a um titulo: codigo, valor, nf, fornecedor."""
    achadas = set()
    valor = valor_decimal(registro.get("valor", ""))
    if valor is not None:
        pago = valor + (valor_decimal(registro.get("acrescimos", "")) or 0) - (valor_decimal(registro.get("desconto", "")) or 0)
        alvos = {valor, pago}
        if alvos & ev.valores_codigo:
            achadas.add("codigo")
        if alvos & ev.valores_texto:
            achadas.add("valor")
    if _numeros_nf(registro) & ev.numeros:
        achadas.add("nf")
    palavra = _palavra_fornecedor(registro)
    if palavra and re.search(rf"\b{re.escape(palavra)}\b", ev.texto_normalizado):
        achadas.add("fornecedor")
    return frozenset(achadas)


@dataclass(frozen=True)
class Associacao:
    status: str
    contador: int | None = None
    evidencias: frozenset[str] = frozenset()
    candidatos: tuple[int, ...] = ()


def _desempate(evidencias: frozenset[str]) -> int:
    return 2 * ("codigo" in evidencias) + len(evidencias & {"nf", "fornecedor"})


def associar(ev: EvidenciasDocumento, registros: list[dict[str, str]]) -> Associacao:
    candidatos = []
    for registro in registros:
        achadas = comparar(ev, registro)
        if achadas & {"codigo", "valor"}:
            candidatos.append((int(registro["contador"]), achadas))
    if not candidatos:
        return Associacao(REVISAO_SEM_VALOR)
    candidatos.sort(key=lambda c: (-_desempate(c[1]), c[0]))
    contadores = tuple(c[0] for c in candidatos)
    if len(candidatos) == 1 or _desempate(candidatos[0][1]) > _desempate(candidatos[1][1]):
        return Associacao(ASSOCIADO, candidatos[0][0], candidatos[0][1], contadores)
    return Associacao(REVISAO_EMPATE, candidatos=contadores)


# --- execucao sobre a amostra ---------------------------------------------

def _ler_csv(caminho: Path) -> list[dict[str, str]]:
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def registros_por_lote(linhas_espelho: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    lotes: dict[str, list[dict[str, str]]] = defaultdict(list)
    for linha in linhas_espelho:
        lotes[str(PurePosixPath(linha["arquivo"].replace("\\", "/")).parent)].append(linha)
    return lotes


def resultado_gabarito(associacao: Associacao, nome_arquivo: str) -> tuple[str, str]:
    """Compara com o prefixo do nome manual. So para medicao."""
    manual = interpretar_nome_manual(nome_arquivo)
    if manual is None:
        return "", "SEM_GABARITO"
    gabarito = " ".join(map(str, manual.contadores))
    if associacao.status != ASSOCIADO:
        return gabarito, "REVISAO"
    return gabarito, "CERTO" if associacao.contador in manual.contadores else "ERRADO"


def executar(inventario: Path, classificacao: Path, espelho_csv: Path, destino: Path,
             pasta_cache: Path = PASTA_CACHE) -> list[dict[str, str]]:
    tipos = {l["id_documento"]: l.get("tipo", "") for l in _ler_csv(classificacao)}
    lotes = registros_por_lote(_ler_csv(espelho_csv))
    saida = []
    for doc in _ler_csv(inventario):
        registros = lotes.get(doc["lote"], [])
        cache = ler_cache(doc["sha256"], pasta_cache) if doc.get("sha256") else None
        if not registros:
            assoc = Associacao(SEM_ESPELHO)
        elif not cache or not "".join(cache["textos"]).strip():
            assoc = Associacao(SEM_TEXTO)
        else:
            assoc = associar(extrair_evidencias("\n".join(cache["textos"])), registros)
        gabarito, conferencia = resultado_gabarito(assoc, PurePosixPath(doc["caminho_relativo"]).name)
        saida.append({
            "id_documento": doc["id_documento"], "caminho_relativo": doc["caminho_relativo"],
            "lote": doc["lote"], "tipo": tipos.get(doc["id_documento"], ""),
            "status": assoc.status, "contador": "" if assoc.contador is None else str(assoc.contador),
            "evidencias": "+".join(sorted(assoc.evidencias)),
            "candidatos": " ".join(map(str, assoc.candidatos)),
            "gabarito": gabarito, "conferencia_gabarito": conferencia, "versao_regras": VERSAO_REGRAS,
        })
    if saida:
        with open(destino, "w", newline="", encoding="utf-8-sig") as f:
            escritor = csv.DictWriter(f, fieldnames=list(saida[0]))
            escritor.writeheader()
            escritor.writerows(saida)
    return saida


def resumo(saida: list[dict[str, str]]) -> str:
    total = Counter(l["status"] for l in saida)
    conf = Counter(l["conferencia_gabarito"] for l in saida)
    return (f"{len(saida)} documentos | " + ", ".join(f"{k}={v}" for k, v in sorted(total.items()))
            + " | gabarito: " + ", ".join(f"{k}={v}" for k, v in sorted(conf.items())))


def main() -> None:
    parser = argparse.ArgumentParser(description="Associacao documento -> _ESPELHO, etapa 1")
    parser.add_argument("--inventario", type=Path, default=INVENTARIO_PADRAO)
    parser.add_argument("--classificacao", type=Path, default=CLASSIFICACAO_PADRAO)
    parser.add_argument("--espelho", type=Path, default=ESPELHO_CSV, help="CSV gerado por espelho.py")
    parser.add_argument("--saida", type=Path, default=ARQUIVO_CSV)
    args = parser.parse_args()
    print(resumo(executar(args.inventario, args.classificacao, args.espelho, args.saida)))


if __name__ == "__main__":
    main()
