"""Classificacao documental por evidencias (etapa 3 do processo).

Recebe o texto ja extraido de um documento (digital ou OCR), a qualidade
do OCR e o resumo dos codigos validados pelo modulo existente, e devolve o
tipo documental com estado explicito e evidencias rastreaveis.

Principios (ver contexto do projeto):
- O tipo vem da descricao explicita do documento (titulo, frase
  descritiva ou finalidade declarada), nunca de palavra solta no corpo.
- Mais de um tipo possivel -> REVISAO_MANUAL; nenhum -> INCONCLUSIVO.
- Nao associa documentos, nao usa o _ESPELHO e nao extrai nomes.
- Validade estrutural de codigo nao e prova de tipo nem de pagamento;
  codigos entram so como evidencia auxiliar e alertas de coerencia.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

VERSAO_REGRAS = "2026-12-14.2"

IDENTIFICADO = "IDENTIFICADO"
INCONCLUSIVO = "INCONCLUSIVO"
REVISAO_MANUAL = "REVISAO_MANUAL"

# Tipos aprovados (relatorio_inventario_documental.md, secao 10.7).
AVISO_RECIBO_FERIAS = "AVISO_RECIBO_FERIAS"
RECIBO_13_SALARIO = "RECIBO_13_SALARIO"
COMPROVANTE_PAGAMENTO_BOLETO = "COMPROVANTE_PAGAMENTO_BOLETO"
COMPROVANTE_TRANSFERENCIA = "COMPROVANTE_TRANSFERENCIA"
COMPROVANTE_PAGAMENTO_TRIBUTO = "COMPROVANTE_PAGAMENTO_TRIBUTO"
BOLETO_COBRANCA = "BOLETO_COBRANCA"
NOTA_FISCAL = "NOTA_FISCAL"
DOCUMENTO_ARRECADACAO = "DOCUMENTO_ARRECADACAO"
RECIBO_AUTONOMO = "RECIBO_AUTONOMO"
FATURA = "FATURA"
ADMINISTRATIVO_INTERNO = "ADMINISTRATIVO_INTERNO"
NAO_IDENTIFICADO = "NAO_IDENTIFICADO"

# Finalidades de comprovantes de transferencia.
FINALIDADE_FERIAS = "FERIAS"
FINALIDADE_13 = "DECIMO_TERCEIRO"  # inclui adiantamento de 13o (decisao de 08/12/2026)
FINALIDADE_ADIANTAMENTO_SALARIO = "ADIANTAMENTO_SALARIO"
FINALIDADE_FOLHA = "FOLHA"
FINALIDADE_PENSAO = "PENSAO_ALIMENTICIA"
FINALIDADE_FORNECEDOR = "PAGAMENTO_FORNECEDOR"
FINALIDADE_ENTRE_CONTAS = "ENTRE_CONTAS"
FINALIDADE_OUTRA = "OUTRA"
FINALIDADE_NAO_INFORMADA = "NAO_INFORMADA"

QUALIDADE_NAO_CONFIAVEL = "NAO_CONFIAVEL"


@dataclass(frozen=True)
class Regra:
    nome: str
    tipo: str
    padrao: str
    subtipo: str = ""


# Assinaturas descritivas. Todas sao aplicadas sobre o texto normalizado
# (sem acento, minusculo, espacos simples). Cada regra descreve uma frase
# que declara o tipo do documento.
REGRAS: tuple[Regra, ...] = (
    Regra("ferias_aviso_recibo", AVISO_RECIBO_FERIAS, r"aviso e recibo de ferias|aviso previo de ferias|\brecibo de ferias\b"),
    Regra("recibo_13", RECIBO_13_SALARIO,
          r"\brecibo (de|do) (pagamento (de|do) )?(13 ?[oº°]?\.? ?salario|decimo terceiro)"),
    Regra("comprovante_darf", COMPROVANTE_PAGAMENTO_TRIBUTO, r"comprovante de pagamento (de )?(darf|gps|das\b|tributo)|comprovante de transacao banc.ria imposto"),
    Regra("comprovante_transacao_boleto", COMPROVANTE_PAGAMENTO_BOLETO,
          # "boletos?": o leiaute de fev/2026 traz "Boletos de Cobranca" no plural.
          r"comprovante de transacao banc.ria.{0,600}?boletos? de cobran.a|boletos? de cobran.a.{0,600}?comprovante de transacao banc.ria"),
    # Decisao de 08/12/2026: conta de consumo nao e tipo proprio; e subtipo
    # de comprovante de pagamento (pago por codigo de barras, como boleto).
    Regra("comprovante_conta_consumo", COMPROVANTE_PAGAMENTO_BOLETO,
          r"comprovante de transacao banc.ria agua, luz, telefone e gas", "CONTA_CONSUMO"),
    Regra("comprovante_transacao_transferencia", COMPROVANTE_TRANSFERENCIA,
          r"comprovante de transacao banc.ria.{0,800}?(\bpix\b|\bted\b|transferencia|pagamento de folha|finalidade)"),
    # Leiaute de credito de salario (fev/2026): o produto nao declara a finalidade.
    Regra("comprovante_credito_salario", COMPROVANTE_TRANSFERENCIA,
          r"comprovante de pagamento credito em conta salario"),
    Regra("boleto_ficha", BOLETO_COBRANCA, r"recibo do (pagador|sacado)|ficha de compensacao"),
    Regra("boleto_pix", BOLETO_COBRANCA, r"pague (sua cobranca|agora) (via|com o seu) pix|\bboleto pix\b"),
    Regra("boleto_dda", BOLETO_COBRANCA, r"\bboleto dda\b|documento nao compensavel", "DDA"),
    Regra("nfe_danfe", NOTA_FISCAL, # Sem \b: o OCR costuma colar as palavras ("danfedocumentoauxiliar").
          r"danfe|denfe|documento ?auxiliar ?d[ae] ?nota ?fiscal ?eletronica(?! ?de ?servico)|consulta de autenticidade no portal nacional da nf-?e", "NFE"),
    Regra("nfse", NOTA_FISCAL, r"nota fiscal (fatura )?de servicos? eletronica|\bnfs-?e\b|\bdanfse\b|recibo provisorio de servico", "NFSE"),
    Regra("cte_dacte", NOTA_FISCAL, r"\bdacte\b|conhecimento de transporte eletronico", "CTE"),
    Regra("darf_documento", DOCUMENTO_ARRECADACAO, r"documento de arrecadacao de receitas federais", "DARF"),
    Regra("dae_estadual", DOCUMENTO_ARRECADACAO, r"documento de arrecadacao estadual", "DAE"),
    Regra("fgts_digital", DOCUMENTO_ARRECADACAO, r"guia do fgts digital|\bgfd\b", "FGTS_DIGITAL"),
    Regra("rpa", RECIBO_AUTONOMO, r"recibo de pagamento (a|de) autonomo"),  # "rpa" isolado aparece em resumos de folha
    Regra("fatura", FATURA, r"relatorio de faturas|fatura de (prestacao de )?servicos|fatura de importacao|protocolo de entrega fatura"),
    Regra("adm_orcamento", ADMINISTRATIVO_INTERNO, r"\borcamento\b ?-? ?n", "ORCAMENTO"),
    Regra("adm_viagem", ADMINISTRATIVO_INTERNO, r"adiantamento de viagem", "ADIANTAMENTO_VIAGEM"),
    Regra("adm_cheque", ADMINISTRATIVO_INTERNO, r"visualizacao do cheque", "CHEQUE"),
    Regra("adm_relacao_folha", ADMINISTRATIVO_INTERNO, r"relacao geral dos liquidos", "RELACAO_FOLHA"),
)

# Finalidade declarada em comprovantes de transferencia. A ordem importa:
# a primeira que casar no trecho da finalidade e a categoria.
FINALIDADES: tuple[tuple[str, str], ...] = (
    (FINALIDADE_13, r"13 ?[oº°]?\.? ?salario|decimo terceiro"),
    (FINALIDADE_FERIAS, r"\bferias\b"),
    (FINALIDADE_ADIANTAMENTO_SALARIO, r"adiantamento de salario"),
    (FINALIDADE_PENSAO, r"pensao alimenticia"),
    (FINALIDADE_FORNECEDOR, r"fornecedor"),
    (FINALIDADE_ENTRE_CONTAS, r"transf entre ctas|mesma titularidade|entre contas"),
    (FINALIDADE_FOLHA, r"\bfolha\b|\bsalario\b"),
)
CAMPO_FINALIDADE = re.compile(r"(?:finalidade|\bted)\s*:\s*\d*\s*-?\s*([^\n]{0,60})")
CAMPO_OPERACAO = re.compile(r"operacao e descricao\s*:\s*([^\n]{0,60})")

AGENDAMENTO = re.compile(r"confirmacao de agendamento")
TIPOS_ANEXO_DE_BOLETO = {NOTA_FISCAL, FATURA, RECIBO_AUTONOMO, ADMINISTRATIVO_INTERNO}
TIPOS_COMPROVANTE = {COMPROVANTE_PAGAMENTO_BOLETO, COMPROVANTE_TRANSFERENCIA, COMPROVANTE_PAGAMENTO_TRIBUTO}
TIPOS_COBRANCA = {BOLETO_COBRANCA, NOTA_FISCAL, FATURA, DOCUMENTO_ARRECADACAO, RECIBO_AUTONOMO}

TIPOS_COM_CODIGO_PAGAMENTO = {COMPROVANTE_PAGAMENTO_BOLETO, COMPROVANTE_PAGAMENTO_TRIBUTO, BOLETO_COBRANCA, DOCUMENTO_ARRECADACAO}


@dataclass(frozen=True)
class Classificacao:
    tipo: str
    subtipo: str
    finalidade: str
    estado: str
    tipos_candidatos: tuple[str, ...]
    evidencias: tuple[str, ...]
    motivos: tuple[str, ...] = ()
    alertas: tuple[str, ...] = ()
    versao_regras: str = VERSAO_REGRAS


@dataclass
class _Achado:
    tipo: str
    subtipos: set[str] = field(default_factory=set)
    evidencias: list[str] = field(default_factory=list)


def normalizar_linhas(texto: str) -> str:
    """Sem acento e minusculo, preservando quebras de linha (usadas nos campos)."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    linhas = (re.sub(r"[ \t]+", " ", linha).strip() for linha in sem_acento.casefold().splitlines())
    return "\n".join(linha for linha in linhas if linha)


def _trecho(texto: str, inicio: int, fim: int, limite: int = 60) -> str:
    return texto[inicio:min(fim, inicio + limite)].replace("\n", " ")


def identificar_finalidade(texto_linhas: str) -> tuple[str, tuple[str, ...]]:
    """Categoria da finalidade declarada e os trechos usados como evidencia."""
    trechos = [m.group(1).strip() for m in CAMPO_FINALIDADE.finditer(texto_linhas)]
    # Campo vazio: o leitor de PDF cola o rotulo vizinho ("finalidade: valor (r$): ...").
    trechos = [t for t in trechos if not t.startswith("valor")]
    trechos += [m.group(1).strip() for m in CAMPO_OPERACAO.finditer(texto_linhas)]
    if not trechos and re.search(r"pagamento de folha", texto_linhas):
        trechos = ["pagamento de folha"]
    categorias = set()
    for trecho in trechos:
        categoria = next((nome for nome, padrao in FINALIDADES if re.search(padrao, trecho)), FINALIDADE_OUTRA)
        categorias.add(categoria)
    # "pagamento de folha" acompanha a finalidade especifica (ferias, 13o...)
    # no mesmo comprovante: e contexto, nao conflito.
    if len(categorias) > 1:
        categorias.discard(FINALIDADE_FOLHA)
    if not categorias:
        return FINALIDADE_NAO_INFORMADA, ()
    if len(categorias) > 1:
        return "CONFLITO:" + "+".join(sorted(categorias)), tuple(trechos)
    return categorias.pop(), tuple(trechos)


def classificar(texto: str, codigos_validos: str = "", qualidade_ocr: str = "") -> Classificacao:
    """Classifica um documento a partir do texto extraido e das evidencias auxiliares.

    codigos_validos: resumo do inventario, por exemplo "CODIGO_PAGAMENTO:1;QR_PIX:1".
    qualidade_ocr: faixa do inventario (UTILIZAVEL, CONFERIR_CAMPOS, NAO_CONFIAVEL, SEM_OCR).
    """
    linhas = normalizar_linhas(texto)
    corrido = linhas.replace("\n", " ")
    achados: dict[str, _Achado] = {}
    for regra in REGRAS:
        encontrado = re.search(regra.padrao, corrido)
        if not encontrado:
            continue
        achado = achados.setdefault(regra.tipo, _Achado(regra.tipo))
        if regra.subtipo:
            achado.subtipos.add(regra.subtipo)
        achado.evidencias.append(f"{regra.nome}: {_trecho(corrido, encontrado.start(), encontrado.end())}")

    # Um comprovante bancario de boleto tambem cita transferencias/finalidades
    # genericas no rodape; quando a assinatura de boleto existe, ela prevalece
    # sobre a de transferencia (mesma familia: comprovante de transacao).
    if COMPROVANTE_PAGAMENTO_BOLETO in achados and COMPROVANTE_TRANSFERENCIA in achados:
        del achados[COMPROVANTE_TRANSFERENCIA]

    # Confirmacao de agendamento nao comprova pagamento: nunca vira comprovante.
    # Decisao de 08/12/2026: nada pode ser renomeado sem o comprovante de pagamento.
    agendamento = AGENDAMENTO.search(corrido)
    if agendamento:
        evidencias = (f"agendamento: {_trecho(corrido, agendamento.start(), agendamento.end())}",)
        alertas_ag = ("OCR_NAO_CONFIAVEL",) if qualidade_ocr == QUALIDADE_NAO_CONFIAVEL else ()
        return Classificacao(NAO_IDENTIFICADO, "", "", REVISAO_MANUAL, tuple(sorted(achados)), evidencias,
                             ("AGENDAMENTO_NAO_COMPROVA_PAGAMENTO",), alertas_ag)

    candidatos = tuple(sorted(achados))
    codigos = {item.split(":")[0] for item in codigos_validos.split(";") if item}
    alertas: list[str] = []
    if qualidade_ocr == QUALIDADE_NAO_CONFIAVEL:
        alertas.append("OCR_NAO_CONFIAVEL")

    # Decisao de 08/12/2026: em arquivo com varios documentos, o boleto e o
    # documento principal. Vale so quando os demais sao anexos sem valor de
    # pagamento (nota, fatura, RPA, administrativo); comprovante junto de
    # boleto continua em conflito.
    # Decisao de 14/12/2026: PDF com cobranca e comprovante juntos "vale como os
    # dois". O tipo e o da cobranca (o nome manual segue a cobranca); o alerta
    # CONTEM_COMPROVANTE faz o titulo contar como comprovado (completude.py).
    comprovantes = set(achados) & TIPOS_COMPROVANTE
    if comprovantes and set(achados) & TIPOS_COBRANCA:
        for tipo_comp in sorted(comprovantes):
            evidencias_comp = [f"comprovante junto {e}" for e in achados.pop(tipo_comp).evidencias]
            cobranca = sorted(set(achados) & TIPOS_COBRANCA)[0]
            achados[cobranca].evidencias.extend(evidencias_comp)
        alertas.append("CONTEM_COMPROVANTE:" + "+".join(sorted(comprovantes)))

    anexos = set(achados) - {BOLETO_COBRANCA}
    if BOLETO_COBRANCA in achados and anexos and anexos <= TIPOS_ANEXO_DE_BOLETO:
        evidencias_anexos = [f"anexo {e}" for t in sorted(anexos) for e in achados[t].evidencias]
        for tipo_anexo in anexos:
            del achados[tipo_anexo]
        achados[BOLETO_COBRANCA].evidencias.extend(evidencias_anexos)
        alertas.append("ARQUIVO_COMPOSTO:" + "+".join(sorted(anexos)))

    tipos = tuple(sorted(achados))

    if not tipos:
        motivos = ["SEM_ASSINATURA_DESCRITIVA"] + (["OCR_NAO_CONFIAVEL"] if "OCR_NAO_CONFIAVEL" in alertas else [])
        return Classificacao(NAO_IDENTIFICADO, "", "", INCONCLUSIVO, (), (), tuple(motivos), tuple(alertas))

    if len(tipos) > 1:
        evidencias = tuple(e for t in tipos for e in achados[t].evidencias)
        return Classificacao(NAO_IDENTIFICADO, "", "", REVISAO_MANUAL, tipos, evidencias,
                             ("CONFLITO_ENTRE_TIPOS",), tuple(alertas))

    tipo = tipos[0]
    achado = achados[tipo]
    evidencias = list(achado.evidencias)
    motivos: list[str] = []
    subtipo = "+".join(sorted(achado.subtipos))
    if len(achado.subtipos) > 1:
        motivos.append("CONFLITO_ENTRE_SUBTIPOS")

    finalidade = ""
    if tipo == COMPROVANTE_TRANSFERENCIA:
        finalidade, trechos = identificar_finalidade(linhas)
        evidencias += [f"finalidade: {t}" for t in trechos]
        if finalidade.startswith("CONFLITO:"):
            motivos.append("CONFLITO_DE_FINALIDADE")

    if tipo == NOTA_FISCAL and "CHAVE_FISCAL" in codigos:
        evidencias.append("codigo: CHAVE_FISCAL valida")
    if tipo in TIPOS_COM_CODIGO_PAGAMENTO and "CODIGO_PAGAMENTO" not in codigos:
        alertas.append("SEM_CODIGO_PAGAMENTO_VALIDO")

    if tipo == RECIBO_13_SALARIO:
        motivos.append("REGRA_13_SEM_EXEMPLOS_VALIDADOS")
    if "OCR_NAO_CONFIAVEL" in alertas:
        motivos.append("OCR_NAO_CONFIAVEL")

    estado = REVISAO_MANUAL if motivos else IDENTIFICADO
    return Classificacao(tipo, subtipo, finalidade, estado, candidatos, tuple(evidencias), tuple(motivos), tuple(alertas))
