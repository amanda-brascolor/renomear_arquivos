"""Associacao documento -> titulo do _ESPELHO, etapa 1 (somente leitura).

Para cada PDF inventariado, procura no _ESPELHO do mesmo lote (pasta do dia)
o titulo a que ele pertence, usando apenas o CONTEUDO do documento:

1. valor: o valor do titulo (ou o valor pago = valor + acrescimos - desconto)
   aparece no texto, ou e o valor embutido num codigo de barras valido
   (boleto ou arrecadacao com valor real). E a evidencia que abre candidatos;
2. desempate entre titulos com o mesmo valor: codigo de barras > nº da NF e
   fornecedor no texto.

3. varios comprovantes num PDF, um por pagina (ex.: folha): so a soma das
   paginas identifica o lancamento unico; sem soma batendo -> revisao;
4. documento composto (ex.: fretes): se nenhum titulo isolado bate, procura uma
   UNICA sequencia de titulos consecutivos do mesmo fornecedor cuja soma de
   valores aparece no documento;
5. NF parcelada: a nota traz o valor total, e o titulo e uma parcela
   ("NF/parcela" no _ESPELHO). Se nenhum valor do lote aparece no documento
   e o numero de uma UNICA parcela do lote aparece, associa a essa parcela
   (ASSOCIADO_PARCELA).
6. Chave de acesso (15/12/2026): sem valor e sem parcela, o numero da NF tirado
   de uma chave de acesso VALIDA (44 posicoes, DV modulo 11) impressa no
   documento identifica um UNICO titulo do lote -> ASSOCIADO_CHAVE. O numero
   solto no texto nao basta (coincide com outros numeros). A chave tambem
   vence um titulo ligado so pelo valor (sem NF nem codigo) - 15/12/2026.
7. Valor com leitura tolerante (15/12/2026): ainda sem nada, aceita valores mal
   formatados pelo OCR ("1234,56", "1 234,56", "1.234.56", letras no lugar de
   digitos: O->0, l->1, S->5...). Um UNICO titulo com esse valor -> ASSOCIADO_TOLERANTE,
   exceto valor redondo abaixo de R$ 1.000 sem o fornecedor no texto (coincide
   por acaso).

Etapa 3 (listagem de faturas de transportadora, decidida com a area em
15/12/2026): pagina do portal da transportadora com a lista "Fatura / Emissao".
O numero da fatura nao esta no ERP; valem o NOME da transportadora e o VALOR.
O grupo e a sequencia de 2+ titulos consecutivos dela (mesmo codigo e mesmo
nome no _ESPELHO).
- Valor: a listagem traz valores exclusivos de um unico grupo dela
  -> ASSOCIADO_LISTAGEM (esse grupo).
- Valor repetido (a listagem traz valores de mais de um grupo, ou duas
  listagens apontam o mesmo grupo): as listagens restantes vao para os grupos
  restantes pela ordem de entrada dos documentos (data de modificacao do
  arquivo) -> ASSOCIADO_ORDEM, se o numero de listagens e de grupos bater.
Listagem ja associada por outra regra -> nada muda.

Etapa 4 (empate de mesmo valor, decidida com a area em 15/12/2026): documentos
do lote em REVISAO_EMPATE com os mesmos titulos candidatos e o mesmo papel
(comprovante ou cobranca), em numero igual ao de titulos. Ordena pela DATA
(vencimento do titulo; no documento, o vencimento de um unico candidato que
aparece no texto) e, se a data for a mesma, pela ORDEM DE ENTRADA; liga o
n-esimo documento ao n-esimo titulo -> ASSOCIADO_ORDEM. Documento sem data
reconhecida quando os titulos tem datas diferentes -> nada muda.
Titulos "irmaos" (mesmo fornecedor e mesmo valor) separados so pela NF tambem
entram aqui: a NF impressa pode ser a do titulo vizinho (15/12/2026).

Resultado por documento: ASSOCIADO (um titulo), ASSOCIADO_FAIXA (titulos
consecutivos), REVISAO_LOTE_COMPROVANTES, REVISAO_EMPATE (varios titulos empatados) ou REVISAO_SEM_VALOR
(nenhum valor do lote no documento).

Etapa 2 (verificacao cruzada, dentro do lote): documentos diferentes com o
mesmo codigo de barras completo (ex.: boleto e seu comprovante) pertencem ao
mesmo titulo. Associados que concordam ficam CONFIRMADO_PAR; associados que
discordam vao para REVISAO_DIVERGENCIA; um documento em empate ou sem valor
cujo par esta associado a um unico titulo herda esse titulo (ASSOCIADO_PAR).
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

from cache_codigos import PASTA_CACHE as PASTA_CODIGOS
from cache_codigos import ler_codigos
from cache_textos import PASTA_CACHE, ler_cache
from espelho import ARQUIVO_CSV as ESPELHO_CSV
from espelho import interpretar_nome_manual, valor_decimal
from leitura_codigo import _candidatos_em_texto, _validar_candidato
from validacao_codigos import validar_chave_dfe

BASE_DIR = Path(__file__).resolve().parent
INVENTARIO_PADRAO = BASE_DIR / "diagnostico_inventario_documental_ampliado.csv"
CLASSIFICACAO_PADRAO = BASE_DIR / "diagnostico_classificacao_documental.csv"
ARQUIVO_CSV = BASE_DIR / "diagnostico_associacao.csv"
VERSAO_REGRAS = "2026-12-16.1"

ASSOCIADO = "ASSOCIADO"
ASSOCIADO_FAIXA = "ASSOCIADO_FAIXA"
ASSOCIADO_PAR = "ASSOCIADO_PAR"
ASSOCIADO_PARCELA = "ASSOCIADO_PARCELA"
ASSOCIADO_ORDEM = "ASSOCIADO_ORDEM"
ASSOCIADO_LISTAGEM = "ASSOCIADO_LISTAGEM"
ASSOCIADO_CHAVE = "ASSOCIADO_CHAVE"
ASSOCIADO_TOLERANTE = "ASSOCIADO_TOLERANTE"
ASSOCIADOS = frozenset({"ASSOCIADO", "ASSOCIADO_FAIXA", "ASSOCIADO_PAR", "ASSOCIADO_PARCELA",
                        "ASSOCIADO_ORDEM", "ASSOCIADO_LISTAGEM", "ASSOCIADO_CHAVE", "ASSOCIADO_TOLERANTE"})
REVISAO_DIVERGENCIA = "REVISAO_DIVERGENCIA"
FAIXA_MAXIMA = 60
REVISAO_EMPATE = "REVISAO_EMPATE"
REVISAO_SEM_VALOR = "REVISAO_SEM_VALOR"
REVISAO_LOTE_COMPROVANTES = "REVISAO_LOTE_COMPROVANTES"
SEM_ESPELHO = "SEM_ESPELHO"
SEM_TEXTO = "SEM_TEXTO"

RE_VALOR_TEXTO = re.compile(r"(?<![\d.,])\d{1,3}(?:\.\d{3})*,\d{2}(?![\d,])")
RE_DIGITOS = re.compile(r"\d{3,}")
RE_44_DIGITOS = re.compile(r"(?:\d[ .]?){44,}")  # chave de acesso, em grupos ou corrida
RE_LISTAGEM_FATURAS = re.compile(r"\bfatura\s+emissao\b")  # texto sem acento
RE_NF_PARCELA = re.compile(r"\s*(\d{3,})\s*/\s*(\d{1,2})\s*")  # ex.: 000024248/2 (nao 01/2026)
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
    soma_paginas: Decimal | None = None  # lote de comprovantes: um valor por pagina (ex.: folha)
    codigos: frozenset[str] = frozenset()  # codigos de barras completos (44 posicoes), para a etapa 2
    nf_chave: frozenset[str] = frozenset()  # numeros de NF de chaves de acesso validas (sem zeros a esquerda)
    valores_tolerantes: frozenset[Decimal] = frozenset()  # leitura tolerante (OCR), so para ultimo recurso
    nf_rotulada: frozenset[str] = frozenset()  # numeros escritos como "NF 07", "Nota fiscal 7" (sem zeros a esquerda)


_TROCA_OCR = str.maketrans({"O": "0", "o": "0", "D": "0", "l": "1", "I": "1", "i": "1", "S": "5", "s": "5", "B": "8"})
RE_VALOR_TOLERANTE = re.compile(r"(?<![\d.,])(\d{1,3}(?:[ .]\d{3})+|\d{1,7}),\s?(\d{2})(?!\d)")
RE_VALOR_PONTO = re.compile(r"(?<![\d,])(\d{1,3}(?:[.,]\d{3})*)[.](\d{2})(?![\d.,])")
RE_TOKEN_NUMERICO = re.compile(r"\b[\dOoDlIiSsB.,]{4,}\b")


def valores_tolerantes(texto: str) -> frozenset[Decimal]:
    """Valores com formato tolerante a erros de OCR (milhar sem ponto, ponto decimal, letras por digitos)."""
    def ler(t: str) -> set[Decimal]:
        achados = {Decimal(re.sub(r"[ .]", "", m.group(1)) + "." + m.group(2)) for m in RE_VALOR_TOLERANTE.finditer(t)}
        achados |= {Decimal(re.sub(r"[.,]", "", m.group(1)) + "." + m.group(2)) for m in RE_VALOR_PONTO.finditer(t)}
        return achados
    trocado = RE_TOKEN_NUMERICO.sub(
        lambda m: m.group(0).translate(_TROCA_OCR) if sum(c.isdigit() for c in m.group(0)) >= 3 else m.group(0), texto)
    return frozenset(ler(texto) | ler(trocado))


# NF escrita com rotulo no documento ("Descricao: NF 07", "Nota fiscal no 1234", "NF-e 55").
# Vale mesmo com poucos digitos, porque o rotulo diz o que o numero e; como "nf" so desempata
# titulos que ja batem no valor, um numero curto nao associa nada sozinho.
RE_NF_ROTULADA = re.compile(
    r"\b(?:NF-?E?|NFS-?E|N\.\s?F\.|NOTA\s+FISCAL(?:\s+ELETRONICA)?)\s*(?:N[O0º°]?\.?\s*|NUMERO\s*)?[:#-]?\s*(\d{1,9})\b")


def numeros_nf_rotulados(texto_sem_acento: str) -> frozenset[str]:
    return frozenset(n.lstrip("0") or "0" for n in RE_NF_ROTULADA.findall(texto_sem_acento.upper()))


def numeros_nf_de_chaves(texto: str) -> frozenset[str]:
    """Numero da NF (posicoes 26-34) de cada chave de acesso valida no texto."""
    numeros = set()
    for trecho in RE_44_DIGITOS.findall(texto):
        digitos = re.sub(r"\D", "", trecho)
        for i in range(len(digitos) - 43):
            if validar_chave_dfe(digitos[i:i + 44]).status_validacao == "VALIDO":
                numeros.add(digitos[i + 25:i + 34].lstrip("0"))
    return frozenset(n for n in numeros if len(n) >= 3)


def soma_por_pagina(paginas: list[str]) -> Decimal | None:
    """Soma de um PDF com varios comprovantes, um por pagina (ex.: folha de pagamento).

    So vale com 2+ paginas, exatamente um valor distinto em cada uma e valores
    nao todos iguais (paginas iguais costumam ser copia, nao lote).
    """
    por_pagina = [{valor_decimal(v) for v in RE_VALOR_TEXTO.findall(t)} - {None} for t in paginas]
    if len(por_pagina) < 2 or any(len(p) != 1 for p in por_pagina):
        return None
    valores = [next(iter(p)) for p in por_pagina]
    return sum(valores) if len(set(valores)) > 1 else None


def extrair_evidencias(texto: str, codigos_imagem: list[dict[str, str]] = (),
                       paginas: list[str] | None = None) -> EvidenciasDocumento:
    """codigos_imagem: codigos validos lidos da imagem (cache_codigos.py); paginas: texto por pagina."""
    valores = {valor_decimal(v) for v in RE_VALOR_TEXTO.findall(texto)}
    codigos = {v for c in codigos_imagem if (v := valor_de_codigo(c["formato"], c["barras"])) is not None}
    completos = {c["barras"] for c in codigos_imagem if len(c["barras"]) == 44}
    for candidato in _candidatos_em_texto(texto, 1):
        validado = _validar_candidato(candidato)
        if validado.validacao != "VALIDO":
            continue
        barras = validado.conteudo_reconstruido or validado.conteudo_normalizado_validacao
        if len(barras) == 44:
            completos.add(barras)
        valor = valor_de_codigo(validado.formato, barras)
        if valor is not None:
            codigos.add(valor)
    numeros = {n.lstrip("0") for n in RE_DIGITOS.findall(re.sub(r"[./-]", "", texto))}
    return EvidenciasDocumento(frozenset(valores - {None}), frozenset(codigos),
                               frozenset(numeros), sem_acento(texto),
                               soma_por_pagina(paginas) if paginas else None, frozenset(completos),
                               numeros_nf_de_chaves(texto), valores_tolerantes(texto),
                               numeros_nf_rotulados(sem_acento(texto)))


def _numeros_nf(registro: dict[str, str]) -> set[str]:
    """NF normalizada (com parcela) e so o numero antes da barra."""
    base = re.sub(r"\D", "", registro.get("nro_nf", "").split("/")[0]).lstrip("0")
    return {n for n in (registro.get("nro_nf_normalizado", "").lstrip("0"), base) if len(n) >= 3}


def _nf_curta(registro: dict[str, str]) -> set[str]:
    """Numero da NF sem zeros a esquerda, de qualquer tamanho (so comparado com NF rotulada)."""
    base = re.sub(r"\D", "", registro.get("nro_nf", "").split("/")[0]).lstrip("0")
    return {base} if base else set()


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
    if _numeros_nf(registro) & ev.numeros or _nf_curta(registro) & ev.nf_rotulada:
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
    faixa: tuple[int, ...] = ()   # contadores de um documento composto

    @property
    def contadores(self) -> tuple[int, ...]:
        return self.faixa or (() if self.contador is None else (self.contador,))


def _desempate(evidencias: frozenset[str]) -> int:
    return 2 * ("codigo" in evidencias) + len(evidencias & {"nf", "fornecedor"})


def associar_faixa(ev: EvidenciasDocumento, registros: list[dict[str, str]]) -> tuple[int, ...]:
    """Sequencia unica de 2+ titulos consecutivos, mesmo fornecedor, cuja soma esta no documento."""
    valores_doc = ev.valores_texto | ev.valores_codigo
    ordenados = sorted(registros, key=lambda r: int(r["contador"]))
    achadas = []
    for i, inicio in enumerate(ordenados):
        fornecedor = _palavra_fornecedor(inicio) or sem_acento(inicio.get("fornecedor", ""))
        soma = valor_decimal(inicio.get("valor", ""))
        if soma is None or not fornecedor:
            continue
        for j in range(i + 1, min(i + FAIXA_MAXIMA, len(ordenados))):
            r = ordenados[j]
            valor = valor_decimal(r.get("valor", ""))
            if valor is None or (_palavra_fornecedor(r) or sem_acento(r.get("fornecedor", ""))) != fornecedor:
                break
            soma += valor
            if soma in valores_doc:
                achadas.append(tuple(int(x["contador"]) for x in ordenados[i:j + 1]))
    return achadas[0] if len(achadas) == 1 else ()


def numero_parcela(registro: dict[str, str]) -> str:
    """Numero da NF (sem zeros a esquerda) se o titulo for uma parcela "NF/parcela"; senao vazio."""
    m = RE_NF_PARCELA.fullmatch(registro.get("nro_nf", ""))
    numero = m.group(1).lstrip("0") if m else ""
    return numero if len(numero) >= 3 else ""


def associar_parcela(ev: EvidenciasDocumento, registros: list[dict[str, str]]) -> int | None:
    """Unica parcela do lote cujo numero de NF aparece no documento."""
    achadas = [int(r["contador"]) for r in registros if (n := numero_parcela(r)) and n in ev.numeros]
    return achadas[0] if len(achadas) == 1 else None


def associar_tolerante(ev: EvidenciasDocumento, registros: list[dict[str, str]]) -> int | None:
    """Unico titulo cujo valor aparece na leitura tolerante (com a trava do valor redondo e baixo)."""
    achados = [r for r in registros if valor_decimal(r.get("valor", "")) in ev.valores_tolerantes]
    if len(achados) != 1:
        return None
    valor = valor_decimal(achados[0]["valor"])
    palavra = _palavra_fornecedor(achados[0])
    tem_fornecedor = bool(palavra and re.search(rf"\b{re.escape(palavra)}\b", ev.texto_normalizado))
    if valor == valor.to_integral_value() and valor < 1000 and not tem_fornecedor:
        return None
    return int(achados[0]["contador"])


def _irmaos_so_pela_nf(candidatos: list[tuple[int, frozenset[str]]], registros: list[dict[str, str]]) -> tuple[int, ...]:
    """Titulos do mesmo fornecedor e mesmo valor que o vencedor, separados dele so pela NF.

    A NF impressa pode ser a do titulo vizinho (fretes de fev/2026); nesses casos vale
    a regra do empate: data e ordem de entrada (etapa 4)."""
    por_contador = {int(r["contador"]): r for r in registros}
    vencedor, ev_vencedor = candidatos[0]
    base = por_contador[vencedor]
    irmaos = [c for c, ev in candidatos[1:]
              if _codigo_fornecedor(por_contador[c]) == _codigo_fornecedor(base)
              and por_contador[c].get("valor") == base.get("valor")
              and ev_vencedor - ev == {"nf"}]
    return tuple(sorted([vencedor, *irmaos])) if irmaos else ()


def associar(ev: EvidenciasDocumento, registros: list[dict[str, str]]) -> Associacao:
    if ev.soma_paginas is not None:
        # Varios comprovantes num PDF e um unico lancamento no _ESPELHO (ex.: folha).
        iguais = [int(r["contador"]) for r in registros if valor_decimal(r.get("valor", "")) == ev.soma_paginas]
        if len(iguais) == 1:
            return Associacao(ASSOCIADO, iguais[0], frozenset({"soma_paginas"}), tuple(iguais))
        # Valor de um comprovante isolado nao identifica o lancamento: nao decidir por ele.
        return Associacao(REVISAO_LOTE_COMPROVANTES, candidatos=tuple(iguais))
    candidatos = []
    for registro in registros:
        achadas = comparar(ev, registro)
        if achadas & {"codigo", "valor"}:
            candidatos.append((int(registro["contador"]), achadas))
    if not candidatos:
        faixa = associar_faixa(ev, registros)
        if faixa:
            return Associacao(ASSOCIADO_FAIXA, evidencias=frozenset({"soma"}), faixa=faixa)
        parcela = associar_parcela(ev, registros)
        if parcela is not None:
            return Associacao(ASSOCIADO_PARCELA, parcela, frozenset({"nf_parcela"}))
        pela_chave = [int(r["contador"]) for r in registros if _numeros_nf(r) & ev.nf_chave]
        if len(pela_chave) == 1:
            return Associacao(ASSOCIADO_CHAVE, pela_chave[0], frozenset({"chave_acesso"}))
        tolerante = associar_tolerante(ev, registros)
        if tolerante is not None:
            return Associacao(ASSOCIADO_TOLERANTE, tolerante, frozenset({"valor_tolerante"}))
        return Associacao(REVISAO_SEM_VALOR)
    candidatos.sort(key=lambda c: (-_desempate(c[1]), c[0]))
    contadores = tuple(c[0] for c in candidatos)
    # NF da chave de acesso vale mais que valor sem NF nem codigo (confirmado pela area em 15/12/2026:
    # o valor coincidia com frete, imposto retido ou outro titulo do dia).
    if not candidatos[0][1] & {"nf", "codigo"}:
        pela_chave = [int(r["contador"]) for r in registros if _numeros_nf(r) & ev.nf_chave]
        if len(pela_chave) == 1 and pela_chave[0] != candidatos[0][0]:
            return Associacao(ASSOCIADO_CHAVE, pela_chave[0], frozenset({"chave_acesso"}), contadores)
    if len(candidatos) == 1 or _desempate(candidatos[0][1]) > _desempate(candidatos[1][1]):
        irmaos = _irmaos_so_pela_nf(candidatos, registros)
        if irmaos:
            return Associacao(REVISAO_EMPATE, candidatos=irmaos)
        return Associacao(ASSOCIADO, candidatos[0][0], candidatos[0][1], contadores)
    return Associacao(REVISAO_EMPATE, candidatos=contadores)


# --- etapa 2: verificacao cruzada pelo codigo de barras ----------------------

CONFIRMADO_PAR = "CONFIRMADO_PAR"
DIVERGENCIA_PAR = "DIVERGENCIA_PAR"
HERDADO_PAR = "HERDADO_PAR"
SEM_PAR = "SEM_PAR"


@dataclass(frozen=True)
class DocumentoLote:
    chave: str                 # sha256: copias identicas nao contam como par
    associacao: Associacao     # resultado da etapa 1
    codigos: frozenset[str]    # codigos de barras completos


def verificar_pares(docs: list[DocumentoLote]) -> list[tuple[Associacao, str]]:
    """Etapa 2 dentro de um lote. Devolve (associacao final, verificacao) na ordem de docs.

    Usa sempre o resultado da etapa 1 dos pares (sem efeito cascata).
    """
    resultado = []
    for i, doc in enumerate(docs):
        pares = [o for j, o in enumerate(docs) if j != i and o.chave != doc.chave and o.codigos & doc.codigos]
        titulos = {o.associacao.contadores for o in pares if o.associacao.status in ASSOCIADOS}
        etapa1 = doc.associacao
        if not titulos:
            resultado.append((etapa1, SEM_PAR))
        elif etapa1.status in ASSOCIADOS:
            if titulos == {etapa1.contadores}:
                resultado.append((etapa1, CONFIRMADO_PAR))
            else:
                envolvidos = tuple(sorted({c for t in titulos | {etapa1.contadores} for c in t}))
                resultado.append((Associacao(REVISAO_DIVERGENCIA, candidatos=envolvidos), DIVERGENCIA_PAR))
        elif etapa1.status in (REVISAO_EMPATE, REVISAO_SEM_VALOR) and len(titulos) == 1:
            (titulo,) = titulos
            compativel = len(titulo) == 1 and (etapa1.status == REVISAO_SEM_VALOR or titulo[0] in etapa1.candidatos)
            if compativel:
                resultado.append((Associacao(ASSOCIADO_PAR, titulo[0], frozenset({"par_codigo"}), etapa1.candidatos),
                                  HERDADO_PAR))
            else:
                resultado.append((etapa1, SEM_PAR))
        else:
            resultado.append((etapa1, SEM_PAR))
    return resultado


# --- etapa 3: listagem de faturas de transportadora --------------------------

@dataclass(frozen=True)
class Listagem:
    texto: str              # texto sem acento
    associacao: Associacao  # resultado das etapas 1 e 2
    ordem: float            # ordem de entrada do documento (data de modificacao)
    valores: frozenset[Decimal] = frozenset()  # valores lidos no documento


def _codigo_fornecedor(registro: dict[str, str]) -> str:
    return registro.get("codigo_fornecedor", "").strip() or sem_acento(registro.get("fornecedor", "")).strip()


def grupos_do_fornecedor(codigo: str, registros: list[dict[str, str]]) -> list[tuple[int, ...]]:
    """Sequencias de 2+ titulos consecutivos do fornecedor (mesmo codigo e mesmo nome), em ordem."""
    grupos: list[list[dict[str, str]]] = []
    for r in sorted(registros, key=lambda x: int(x["contador"])):
        if _codigo_fornecedor(r) != codigo:
            continue
        anterior = grupos[-1][-1] if grupos else None
        if (anterior and int(r["contador"]) == int(anterior["contador"]) + 1
                and r.get("fornecedor", "") == anterior.get("fornecedor", "")):
            grupos[-1].append(r)
        else:
            grupos.append([r])
    return [tuple(int(r["contador"]) for r in g) for g in grupos if len(g) >= 2]


def associar_listagens(docs: list[Listagem], registros: list[dict[str, str]]) -> dict[int, Associacao]:
    """Etapa 3 num lote. Devolve {indice em docs: nova associacao} so das listagens ligadas."""
    por_codigo: dict[str, list[int]] = defaultdict(list)
    for i, doc in enumerate(docs):
        if not RE_LISTAGEM_FATURAS.search(doc.texto):
            continue
        codigos = {_codigo_fornecedor(r) for r in registros
                   if (p := _palavra_fornecedor(r)) and re.search(rf"\b{re.escape(p)}\b", doc.texto)}
        if len(codigos) == 1:
            por_codigo[codigos.pop()].append(i)
    valor = {int(r["contador"]): valor_decimal(r.get("valor", "")) for r in registros}
    novas = {}
    for codigo, indices in por_codigo.items():
        grupos = grupos_do_fornecedor(codigo, registros)
        if not grupos or any(docs[i].associacao.status in ASSOCIADOS for i in indices):
            continue
        # 1) Valor: cada grupo tem valores que so ele tem (entre os grupos da transportadora).
        valores_grupo = [{valor[c] for c in g} - {None} for g in grupos]
        exclusivos = [v - set().union(*(o for j, o in enumerate(valores_grupo) if j != k))
                      for k, v in enumerate(valores_grupo)]
        aponta = {i: [k for k, ex in enumerate(exclusivos) if ex & docs[i].valores] for i in indices}
        por_valor = {i: ks[0] for i, ks in aponta.items() if len(ks) == 1}
        alvo = Counter(por_valor.values())
        por_valor = {i: k for i, k in por_valor.items() if alvo[k] == 1}  # dois apontam o mesmo: valor repetido
        for i, k in por_valor.items():
            novas[i] = Associacao(ASSOCIADO_LISTAGEM, evidencias=frozenset({"listagem_valor"}),
                                  candidatos=docs[i].associacao.candidatos, faixa=grupos[k])
        # 2) Valor repetido: as listagens restantes vao para os grupos restantes pela ordem de entrada.
        restantes = sorted((i for i in indices if i not in por_valor), key=lambda i: (docs[i].ordem, i))
        livres = [g for k, g in enumerate(grupos) if k not in por_valor.values()]
        if restantes and len(restantes) == len(livres):
            for i, grupo in zip(restantes, livres):
                novas[i] = Associacao(ASSOCIADO_ORDEM, evidencias=frozenset({"listagem_ordem"}),
                                      candidatos=docs[i].associacao.candidatos, faixa=grupo)
    return novas


# --- etapa 4: empate de mesmo valor, por data e ordem de entrada -------------

RE_DATA = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")


@dataclass(frozen=True)
class DocumentoEmpate:
    texto: str              # texto do documento
    associacao: Associacao  # resultado das etapas anteriores
    ordem: float            # ordem de entrada (data de modificacao)
    papel: str              # "comprovante" ou "cobranca"


def _data(texto: str) -> tuple[int, int, int] | None:
    m = RE_DATA.search(texto or "")
    return (int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None


def associar_empates(docs: list[DocumentoEmpate], registros: list[dict[str, str]]) -> dict[int, Associacao]:
    """Etapa 4 num lote. Devolve {indice em docs: nova associacao}."""
    por_registro = {int(r["contador"]): r for r in registros}
    grupos: dict[tuple, list[int]] = defaultdict(list)
    for i, doc in enumerate(docs):
        if doc.associacao.status == REVISAO_EMPATE and doc.associacao.candidatos:
            grupos[(tuple(sorted(doc.associacao.candidatos)), doc.papel)].append(i)
    novas = {}
    for (titulos, _), indices in grupos.items():
        if len(indices) < 2 or len(indices) != len(titulos) or any(t not in por_registro for t in titulos):
            continue
        data_titulo = {t: _data(por_registro[t].get("vencimento", "")) for t in titulos}
        titulos_ord = sorted(titulos, key=lambda t: (data_titulo[t] or (0, 0, 0), t))
        if len(set(data_titulo.values())) == 1:
            chave = {i: (0, docs[i].ordem, i) for i in indices}  # mesma data: so a ordem de entrada
        else:
            chave = {}
            for i in indices:
                no_doc = {data_titulo[t] for t in titulos if data_titulo[t]
                          and "%02d/%02d/%04d" % data_titulo[t][::-1] in docs[i].texto}
                if len(no_doc) != 1:
                    break
                chave[i] = (no_doc.pop(), docs[i].ordem, i)
            if len(chave) != len(indices):
                continue  # documento sem data reconhecida: nao decide
        for i, titulo in zip(sorted(indices, key=chave.__getitem__), titulos_ord):
            novas[i] = Associacao(ASSOCIADO_ORDEM, titulo, frozenset({"empate_data_ordem"}), docs[i].associacao.candidatos)
    return novas


# --- execucao sobre a amostra ---------------------------------------------

def _ler_csv(caminho: Path) -> list[dict[str, str]]:
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def registros_por_lote(linhas_espelho: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    lotes: dict[str, list[dict[str, str]]] = defaultdict(list)
    for linha in linhas_espelho:
        if not linha.get("contador", "").isdigit():
            continue  # contador ilegivel: o titulo nao pode ser nomeado (fica com alerta no espelho.csv)
        lotes[str(PurePosixPath(linha["arquivo"].replace("\\", "/")).parent)].append(linha)
    return lotes


def resultado_gabarito(associacao: Associacao, nome_arquivo: str,
                       corrigido: tuple[int, ...] | None = None) -> tuple[str, str]:
    """Compara com o prefixo do nome manual (ou com a correcao confirmada pela area). So para medicao."""
    if corrigido:
        contadores = corrigido
    else:
        manual = interpretar_nome_manual(nome_arquivo)
        if manual is None:
            return "", "SEM_GABARITO"
        contadores = manual.contadores
    gabarito = " ".join(map(str, contadores))
    if associacao.status not in ASSOCIADOS:
        return gabarito, "REVISAO"
    if associacao.faixa:
        return gabarito, "CERTO" if set(associacao.faixa) == set(contadores) else "ERRADO"
    return gabarito, "CERTO" if associacao.contador in contadores else "ERRADO"


def ler_correcoes(caminho: Path | None) -> dict[str, tuple[int, ...]]:
    """Correcoes do gabarito confirmadas pela area: caminho_relativo -> contadores corretos.

    CSV com ';' e as colunas caminho_relativo, contadores_corretos (separados por espaco), fonte.
    O nome manual pode estar errado ou o arquivo pode ter sido anexado na pasta errada (15/12/2026)."""
    if caminho is None or not caminho.is_file():
        return {}
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        return {l["caminho_relativo"]: tuple(int(c) for c in l["contadores_corretos"].split())
                for l in csv.DictReader(arquivo, delimiter=";") if l.get("contadores_corretos", "").strip()}


def _ordem_de_entrada(pasta: Path | None, caminho_relativo: str, indice: int) -> float:
    """Data de modificacao do arquivo; sem a pasta, a ordem do inventario."""
    if pasta is not None and (pasta / caminho_relativo).is_file():
        return (pasta / caminho_relativo).stat().st_mtime
    return float(indice)


def executar(inventario: Path, classificacao: Path, espelho_csv: Path, destino: Path,
             pasta_cache: Path = PASTA_CACHE, pasta_codigos: Path = PASTA_CODIGOS,
             pasta: Path | None = None, correcoes: Path | None = None) -> list[dict[str, str]]:
    correcoes_gabarito = ler_correcoes(correcoes)
    tipos = {l["id_documento"]: l.get("tipo", "") for l in _ler_csv(classificacao)}
    lotes = registros_por_lote(_ler_csv(espelho_csv))
    docs = _ler_csv(inventario)
    etapa1 = []
    textos = []
    textos_brutos: list[str] = []
    valores_doc: list[frozenset[Decimal]] = []
    for doc in docs:
        registros = lotes.get(doc["lote"], [])
        cache = ler_cache(doc["sha256"], pasta_cache) if doc.get("sha256") else None
        codigos: frozenset[str] = frozenset()
        textos.append(sem_acento("\n".join(cache["textos"])) if cache else "")
        textos_brutos.append("\n".join(cache["textos"]) if cache else "")
        valores_doc.append(frozenset())
        if not registros:
            assoc = Associacao(SEM_ESPELHO)
        elif not cache or not "".join(cache["textos"]).strip():
            assoc = Associacao(SEM_TEXTO)
        else:
            ev = extrair_evidencias("\n".join(cache["textos"]), ler_codigos(doc["sha256"], pasta_codigos) or [],
                                    cache["textos"])
            assoc, codigos = associar(ev, registros), ev.codigos
            valores_doc[-1] = ev.valores_texto | ev.valores_codigo
        etapa1.append(DocumentoLote(doc.get("sha256") or doc["id_documento"], assoc, codigos))
    # Etapa 2, lote a lote.
    final: list[tuple[Associacao, str]] = [None] * len(docs)  # type: ignore[list-item]
    por_lote: dict[str, list[int]] = defaultdict(list)
    for i, doc in enumerate(docs):
        por_lote[doc["lote"]].append(i)
    for indices in por_lote.values():
        for i, r in zip(indices, verificar_pares([etapa1[i] for i in indices])):
            final[i] = r
        # Etapa 3: listagens de faturas de transportadora, pela ordem de entrada.
        registros = lotes.get(docs[indices[0]]["lote"], [])
        listagens = [Listagem(textos[i], final[i][0], _ordem_de_entrada(pasta, docs[i]["caminho_relativo"], i),
                              valores_doc[i]) for i in indices]
        for j, assoc in associar_listagens(listagens, registros).items():
            final[indices[j]] = (assoc, final[indices[j]][1])
        # Etapa 4: empates de mesmo valor, pela data e pela ordem de entrada.
        empates = [DocumentoEmpate(textos_brutos[i], final[i][0], listagens[k].ordem,
                                   "comprovante" if tipos.get(docs[i]["id_documento"], "").startswith("COMPROVANTE")
                                   else "cobranca") for k, i in enumerate(indices)]
        decididos = associar_empates(empates, registros)
        for j, assoc in decididos.items():
            final[indices[j]] = (assoc, final[indices[j]][1])
        # O codigo de barras vale mais que a ordem: comprovante decidido aqui segue a cobranca do mesmo codigo.
        for j in decididos:
            if empates[j].papel != "comprovante":
                continue
            doc = etapa1[indices[j]]
            titulos = {final[i][0].contadores for i in indices
                       if i != indices[j] and empates[indices.index(i)].papel == "cobranca"
                       and etapa1[i].chave != doc.chave and etapa1[i].codigos & doc.codigos
                       and final[i][0].status in ASSOCIADOS}
            if len(titulos) == 1 and len(next(iter(titulos))) == 1:
                titulo = next(iter(titulos))[0]
                if titulo in decididos[j].candidatos:
                    final[indices[j]] = (Associacao(ASSOCIADO_PAR, titulo, frozenset({"par_codigo"}), decididos[j].candidatos),
                                         HERDADO_PAR)
    saida = []
    for doc, d1, (assoc, verificacao) in zip(docs, etapa1, final):
        corrigido = correcoes_gabarito.get(doc["caminho_relativo"])
        gabarito, conferencia = resultado_gabarito(assoc, PurePosixPath(doc["caminho_relativo"]).name, corrigido)
        saida.append({
            "id_documento": doc["id_documento"], "caminho_relativo": doc["caminho_relativo"],
            "lote": doc["lote"], "tipo": tipos.get(doc["id_documento"], ""),
            "status": assoc.status, "contador": " ".join(map(str, assoc.contadores)),
            "evidencias": "+".join(sorted(assoc.evidencias)),
            "candidatos": " ".join(map(str, assoc.candidatos)),
            "status_etapa1": d1.associacao.status, "verificacao_par": verificacao,
            "gabarito": gabarito, "gabarito_corrigido": "sim" if corrigido else "",
            "conferencia_gabarito": conferencia, "versao_regras": VERSAO_REGRAS,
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
    par = Counter(l["verificacao_par"] for l in saida)
    return (f"{len(saida)} documentos | " + ", ".join(f"{k}={v}" for k, v in sorted(total.items()))
            + " | etapa 2: " + ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            + " | gabarito: " + ", ".join(f"{k}={v}" for k, v in sorted(conf.items())))


def main() -> None:
    parser = argparse.ArgumentParser(description="Associacao documento -> _ESPELHO, etapas 1 e 2")
    parser.add_argument("--inventario", type=Path, default=INVENTARIO_PADRAO)
    parser.add_argument("--classificacao", type=Path, default=CLASSIFICACAO_PADRAO)
    parser.add_argument("--espelho", type=Path, default=ESPELHO_CSV, help="CSV gerado por espelho.py")
    parser.add_argument("--saida", type=Path, default=ARQUIVO_CSV)
    parser.add_argument("--correcoes", type=Path, default=None,
                        help="CSV local com correcoes do gabarito confirmadas pela area (so para medicao)")
    parser.add_argument("--pasta", type=Path, default=None,
                        help="Pasta dos PDFs: a data de modificacao da a ordem de entrada (etapa 3)")
    args = parser.parse_args()
    print(resumo(executar(args.inventario, args.classificacao, args.espelho, args.saida, pasta=args.pasta,
                          correcoes=args.correcoes)))


if __name__ == "__main__":
    main()
