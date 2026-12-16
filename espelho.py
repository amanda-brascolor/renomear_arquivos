"""Leitura estruturada do _ESPELHO (relatorio "Contas a Pagar por Vencimento" do ERP).

O _ESPELHO e um PDF mesclado: paginas do relatorio de contas a pagar (texto
digital) seguidas de extratos bancarios. Este modulo le somente as paginas do
relatorio e devolve um registro por titulo, com os totais impressos pelo ERP
para conferencia.

Por que coordenadas: no PDF, campos vizinhos se sobrepoem (o lancamento invade
a emissao, o fornecedor invade as observacoes). Agrupar os caracteres na ordem
do fluxo do PDF separa cada campo, que entao e atribuido a coluna pela posicao
horizontal de inicio.

Nao altera arquivos, nao associa documentos e nao le os extratos.
Saida interna (ignorada pelo Git): diagnostico_espelho.csv.
"""
from __future__ import annotations

import argparse
import csv
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pdfplumber

BASE_DIR = Path(__file__).resolve().parent
ARQUIVO_CSV = BASE_DIR / "diagnostico_espelho.csv"
PASTA_PADRAO = BASE_DIR / "amostra"
VERSAO_PARSER = "2026-12-10.1"

TITULO_RELATORIO = "Relatório Contas a Pagar por Vencimento"
TITULO_CURTO = "Contas a Pagar por Vencimento"
ROTULO_CABECALHO = "Lançamento"

# Inicio (x0, em pontos) de cada coluna no leiaute do ERP, medido no
# cabecalho; o relatorio usa pagina 843 x 624 pt em todos os arquivos vistos.
# Um campo pertence a coluna cujo inicio e o maior valor <= x0 do campo.
COLUNAS: tuple[tuple[float, str], ...] = (
    (0, "lancamento"),
    (44, "emissao"),
    (96, "contador"),
    (119, "nro_nf"),
    (177, "fornecedor"),
    (265, "observacoes"),
    (438, "valor"),
    (498, "vencimento"),
    (545, "acrescimos"),
    (569, "desconto"),
    (600, "adiantamento"),
    (626, "conferido"),
    (647, "forma_pgto"),
    (702, "descricao_conta"),
    (804, "codigo_fornecedor"),
    (852, "plano_contas"),
    (908, "dt_liquidacao"),
    (982, "conta"),
    (1027, "despesa"),
    (1072, "empresa"),
    (1106, "classificacao"),
)
# Colunas de texto livre que podem continuar na linha seguinte.
COLUNAS_CONTINUAVEIS = {"fornecedor", "observacoes", "descricao_conta"}

RE_DATA = re.compile(r"\d{2}/\d{2}/\d{4}")
RE_DATA_FINAL = re.compile(r"^(.*?)(\d{2}/\d{2}/\d{4})$")
RE_VALOR = re.compile(r"^-?\d{1,3}(\.\d{3})*,\d{2}$")
RE_FORMA_LIQUIDADO = re.compile(r"^(.*?)(Sim|Não)$")


@dataclass(frozen=True)
class Trecho:
    """Sequencia contigua de caracteres de um mesmo objeto de texto."""

    x0: float
    x1: float
    texto: str


@dataclass
class RegistroEspelho:
    arquivo: str
    pagina: int
    data_referencia: str
    grupo: str
    contador: str
    lancamento: str = ""
    emissao: str = ""
    nro_nf: str = ""
    fornecedor: str = ""
    observacoes: str = ""
    valor: str = ""
    vencimento: str = ""
    acrescimos: str = ""
    desconto: str = ""
    adiantamento: str = ""
    conferido: str = ""
    forma_pgto: str = ""
    liquidado: str = ""
    descricao_conta: str = ""
    codigo_fornecedor: str = ""
    plano_contas: str = ""
    dt_liquidacao: str = ""
    conta: str = ""
    despesa: str = ""
    empresa: str = ""
    classificacao: str = ""
    nro_nf_normalizado: str = ""
    alertas: str = ""


@dataclass
class TotalImpresso:
    pagina: int
    grupo: str
    quantidade: int
    valor: Decimal


@dataclass
class ResultadoEspelho:
    arquivo: str
    filtros: dict[str, str] = field(default_factory=dict)
    registros: list[RegistroEspelho] = field(default_factory=list)
    totais: list[TotalImpresso] = field(default_factory=list)
    paginas_relatorio: list[int] = field(default_factory=list)
    paginas_outras: list[int] = field(default_factory=list)
    erro: str = ""


# ---------------------------------------------------------------- utilitarios

def valor_decimal(texto: str) -> Decimal | None:
    """Converte '1.234,56' em Decimal; devolve None se nao for valor monetario."""
    texto = texto.strip()
    if not RE_VALOR.match(texto):
        return None
    try:
        return Decimal(texto.replace(".", "").replace(",", "."))
    except InvalidOperation:
        return None


def normalizar_nro_nf(nro_nf: str) -> str:
    """Forma usada nos nomes de arquivo: '000492378/3' -> '0004923783'.

    Remove apenas a barra da parcela; outros formatos (ex.: '01.2026',
    'OC22779') ficam como estao.
    """
    nro_nf = nro_nf.strip()
    if re.fullmatch(r"\d+/\d+", nro_nf):
        return nro_nf.replace("/", "")
    return nro_nf


def coluna_de(x0: float, colunas: tuple[tuple[float, str], ...] = COLUNAS) -> str:
    nome = colunas[0][1]
    for inicio, coluna in colunas:
        if x0 + 0.5 >= inicio:
            nome = coluna
        else:
            break
    return nome


# Inicio do fornecedor: um nº de NF longo encosta no nome do fornecedor sem
# espaco ("REEMB.DESP.Fulano"); o corte separa os dois pelo x do caractere.
CORTES_FORCADOS = (177.0,)


def trechos_da_linha(chars: list[dict], cortes: tuple[float, ...] = CORTES_FORCADOS) -> list[Trecho]:
    """Agrupa caracteres na ordem do fluxo do PDF.

    Um novo trecho comeca quando o caractere volta para tras ou salta para
    longe do anterior; assim campos sobrepostos visualmente ficam separados.
    Tambem corta quando o trecho atravessa um dos `cortes`.
    """
    trechos: list[Trecho] = []
    atual: list = []
    for c in chars:
        atravessa = atual and any(atual[0] < corte <= c["x0"] + 0.5 and atual[1] <= corte + 1 for corte in cortes)
        if atual and not atravessa and -0.5 < c["x0"] - atual[1] < 2.5:
            atual[1] = c["x1"]
            atual[2] += c["text"]
        else:
            if atual:
                trechos.append(Trecho(atual[0], atual[1], atual[2]))
            atual = [c["x0"], c["x1"], c["text"]]
    if atual:
        trechos.append(Trecho(atual[0], atual[1], atual[2]))
    return [t for t in trechos if t.texto.strip()]


def linhas_da_pagina(pagina) -> list[list[Trecho]]:
    por_topo: dict[int, list[dict]] = defaultdict(list)
    for c in pagina.chars:
        por_topo[round(c["top"])].append(c)
    # chars de uma mesma linha podem variar 1 pt no topo
    topos = sorted(por_topo)
    linhas: list[list[dict]] = []
    ultimo = None
    for topo in topos:
        if ultimo is not None and topo - ultimo <= 1:
            linhas[-1].extend(por_topo[topo])
        else:
            linhas.append(list(por_topo[topo]))
        ultimo = topo
    return [trechos_da_linha(chars) for chars in linhas]


# -------------------------------------------------------------- interpretacao

def _texto(trechos: list[Trecho]) -> str:
    return " ".join(t.texto.strip() for t in trechos)


def _campos(trechos: list[Trecho], colunas: tuple[tuple[float, str], ...] = COLUNAS) -> dict[str, str]:
    campos: dict[str, str] = {}
    for t in trechos:
        coluna = coluna_de(t.x0, colunas)
        texto = t.texto.strip()
        campos[coluna] = f"{campos[coluna]} {texto}" if coluna in campos else texto
    # Lancamento curto pode vir colado a emissao no mesmo trecho.
    if "lancamento" in campos and "emissao" not in campos:
        m = RE_DATA_FINAL.match(campos["lancamento"])
        if m and m.group(1):
            campos["lancamento"], campos["emissao"] = m.group(1).strip(), m.group(2)
    # Formas longas ("Pix dinâmico") comecam antes da coluna e colam no
    # conferido: "Sim Pix dinâmicoSim".
    if "conferido" in campos:
        m = re.match(r"^(Sim|Não)\s+(.+)$", campos["conferido"])
        if m and "forma_pgto" not in campos:
            campos["conferido"], campos["forma_pgto"] = m.group(1), m.group(2)
    # Despesa e empresa podem sair no mesmo trecho ("2204 Brascolor").
    if "despesa" in campos and "empresa" not in campos:
        m = re.match(r"^(\d+)\s+(\D.*)$", campos["despesa"])
        if m:
            campos["despesa"], campos["empresa"] = m.group(1), m.group(2)
    # Forma de pagamento e "liquidado" saem colados ("BoletoSim").
    if "forma_pgto" in campos:
        m = RE_FORMA_LIQUIDADO.match(campos["forma_pgto"])
        if m:
            campos["forma_pgto"], campos["liquidado"] = m.group(1).strip(), m.group(2)
    return campos


def interpretar_paginas(arquivo: str, paginas: list[tuple[int, list[list[Trecho]]]],
                        colunas_por_pagina: dict[int, tuple[tuple[float, str], ...]] | None = None) -> ResultadoEspelho:
    """Interpreta paginas ja reduzidas a linhas de trechos (testavel sem PDF).

    colunas_por_pagina: inicio das colunas medido no cabecalho de cada pagina (paginas lidas
    por OCR, cujo leiaute pode variar); as demais usam COLUNAS.
    """
    colunas_por_pagina = colunas_por_pagina or {}
    resultado = ResultadoEspelho(arquivo=arquivo)
    data_referencia = ""
    grupo = ""
    ultimo: RegistroEspelho | None = None

    for numero, linhas in paginas:
        texto_pagina = "\n".join(_texto(linha) for linha in linhas[:3])
        if TITULO_RELATORIO not in texto_pagina and TITULO_CURTO not in texto_pagina:
            resultado.paginas_outras.append(numero)
            continue
        resultado.paginas_relatorio.append(numero)
        colunas = colunas_por_pagina.get(numero, COLUNAS)
        for linha in linhas:
            if not linha:
                continue
            texto = _texto(linha)
            primeiro = linha[0]
            if texto.startswith(ROTULO_CABECALHO[:4]) or TITULO_CURTO in texto or "Pág.:" in texto:
                ultimo = None
                continue
            m_filtro = re.match(r"^(Vencimento/Pgto|Liquidado|Empresa)\s*:\s*(.*)$", texto)
            if m_filtro and primeiro.x0 > 20:
                resultado.filtros.setdefault(m_filtro.group(1), m_filtro.group(2).strip())
                continue
            if m_filtro and m_filtro.group(1) == "Vencimento/Pgto":
                data_referencia = m_filtro.group(2).strip()
                ultimo = None
                continue
            if texto.startswith("Descrição:"):
                grupo = texto.split(":", 1)[1].strip()
                ultimo = None
                continue
            campos = _campos(linha, colunas)
            if "lancamento" in campos and "contador" in campos:
                registro = RegistroEspelho(
                    arquivo=arquivo, pagina=numero, data_referencia=data_referencia,
                    grupo=grupo, contador=campos["contador"],
                )
                for nome, valor in campos.items():
                    if hasattr(registro, nome):
                        setattr(registro, nome, valor)
                registro.nro_nf_normalizado = normalizar_nro_nf(registro.nro_nf)
                alertas = []
                if valor_decimal(registro.valor) is None:
                    alertas.append("VALOR_ILEGIVEL")
                if not registro.contador.isdigit():
                    alertas.append("CONTADOR_ILEGIVEL")
                registro.alertas = ";".join(alertas)
                resultado.registros.append(registro)
                ultimo = registro
                continue
            if "contador" in campos and "valor" in campos and "lancamento" not in campos:
                quantidade, valor = campos["contador"], valor_decimal(campos["valor"])
                if quantidade.isdigit() and valor is not None:
                    resultado.totais.append(TotalImpresso(numero, grupo, int(quantidade), valor))
                ultimo = None
                continue
            if ultimo is not None and set(campos) <= COLUNAS_CONTINUAVEIS:
                for nome, valor in campos.items():
                    atual = getattr(ultimo, nome)
                    setattr(ultimo, nome, f"{atual} {valor}".strip())
    return resultado


# ---------------------------------------------------------- _ESPELHO sem texto

# Rotulo do cabecalho (inicio da palavra lida por OCR) -> coluna. O _ESPELHO
# "impresso" (ex.: Microsoft Print to PDF) desenha as letras e pode mudar o leiaute
# (outra largura de pagina, coluna "Data inclusao", colunas cortadas a direita);
# por isso as colunas sao medidas no cabecalho de cada pagina.
ROTULOS_OCR: tuple[tuple[str, str], ...] = (
    ("lanç", "lancamento"), ("lanc", "lancamento"), ("emiss", "emissao"), ("conta", "contador"),
    ("nro", "nro_nf"), ("nome", "fornecedor"), ("observ", "observacoes"), ("valor", "valor"),
    ("vencim", "vencimento"), ("acrés", "acrescimos"), ("acres", "acrescimos"), ("descri", "descricao_conta"), ("desc", "desconto"),
    ("adian", "adiantamento"), ("conf", "conferido"), ("forma", "forma_pgto"), ("liqu", "liquidado"),
    ("data", "data_inclusao"),
)
MARGEM_COLUNA = 3.0      # o campo pode comecar um pouco antes do rotulo
DPI_OCR_ESPELHO = 300


def colunas_do_cabecalho(palavras: list[tuple[str, float]]) -> tuple[tuple[float, str], ...]:
    """(texto, x0) das palavras da linha de cabecalho -> inicio de cada coluna."""
    colunas: dict[str, float] = {}
    for texto, x0 in sorted(palavras, key=lambda p: p[1]):
        chave = texto.strip().casefold()
        for prefixo, coluna in ROTULOS_OCR:
            # "Conta" e o contador (antes do Nro NF); "Descricao conta" ja foi tratado por "descri".
            if chave.startswith(prefixo) and coluna not in colunas:
                if coluna == "contador" and "nro_nf" in colunas:
                    continue
                colunas[coluna] = max(0.0, x0 - MARGEM_COLUNA)
                break
    colunas["lancamento"] = 0.0
    return tuple(sorted(((x, c) for c, x in colunas.items()), key=lambda i: i[0]))


def linhas_ocr(palavras: list[tuple[str, float, float, float]], tolerancia: float = 3.0) -> list[list[Trecho]]:
    """(texto, x0, topo, x1) em pontos -> linhas de trechos, agrupando pela altura."""
    linhas: list[list[tuple[str, float, float, float]]] = []
    for palavra in sorted(palavras, key=lambda p: (p[2], p[1])):
        if linhas and abs(palavra[2] - linhas[-1][0][2]) <= tolerancia:
            linhas[-1].append(palavra)
        else:
            linhas.append([palavra])
    return [[Trecho(x0, x1, texto) for texto, x0, _, x1 in sorted(linha, key=lambda p: p[1])] for linha in linhas]


def _palavras_ocr(pagina_pdfium, tesseract: Path) -> list[tuple[str, float, float, float]]:
    import io
    from avaliacao_ocr import _png, _tesseract

    escala = DPI_OCR_ESPELHO / 72
    imagem = pagina_pdfium.render(scale=escala).to_pil().convert("L")
    tsv = _tesseract(tesseract, _png(imagem), ["-l", "por", "--psm", "6", "tsv"])
    palavras = []
    for r in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        texto = (r.get("text") or "").strip()
        if r.get("level") == "5" and texto:
            esquerda, largura, topo = int(r["left"]), int(r["width"]), int(r["top"])
            palavras.append((texto, esquerda / escala, topo / escala, (esquerda + largura) / escala))
    return palavras


def ler_espelho_por_ocr(caminho: Path, tesseract: Path) -> ResultadoEspelho:
    """Le um _ESPELHO sem texto digital por OCR; colunas medidas no cabecalho de cada pagina."""
    import pypdfium2 as pdfium

    documento = pdfium.PdfDocument(str(caminho))
    paginas, colunas_por_pagina = [], {}
    for numero in range(1, len(documento) + 1):
        linhas = linhas_ocr(_palavras_ocr(documento[numero - 1], tesseract))
        for linha in linhas:
            if linha and linha[0].texto.casefold().startswith(("lanç", "lanc")) and len(linha) >= 5:
                colunas_por_pagina[numero] = colunas_do_cabecalho([(t.texto, t.x0) for t in linha])
                break
        paginas.append((numero, linhas))
    documento.close()
    resultado = interpretar_paginas(str(caminho), paginas, colunas_por_pagina)
    resultado.registros = limpar_registros_ocr(resultado.registros)
    resultado.filtros["leitura"] = "OCR"
    if not resultado.paginas_relatorio:
        resultado.erro = SEM_TEXTO_DIGITAL + " O OCR tambem nao encontrou o relatorio."
    return resultado


def contador_ocr(texto: str) -> str:
    """Ruido tipico do OCR no contador: borda da tabela ('| 20') e letras no lugar de digitos ('I0')."""
    limpo = re.sub(r"[|\s]", "", texto).translate(str.maketrans("IlOo", "1100"))
    return limpo if limpo.isdigit() else texto


def limpar_registros_ocr(registros: list[RegistroEspelho]) -> list[RegistroEspelho]:
    """Corrige o contador e descarta linhas que o OCR tomou por titulo sem contador nem valor.

    O ERP numera os titulos em sequencia (1, 2, 3...). Um contador ilegivel ('1º') e
    deduzido dos vizinhos quando a sequencia nao deixa duvida; senao fica com alerta.
    """
    candidatos = []
    for r in registros:
        r.contador = contador_ocr(r.contador)
        if not r.contador.isdigit() and valor_decimal(r.valor) is None:
            continue
        candidatos.append(r)
    for i, r in enumerate(candidatos):
        if r.contador.isdigit():
            continue
        anterior = candidatos[i - 1].contador if i > 0 else "0"
        seguinte = candidatos[i + 1].contador if i + 1 < len(candidatos) else ""
        if anterior.isdigit() and seguinte.isdigit() and int(seguinte) == int(anterior) + 2:
            r.contador = str(int(anterior) + 1)
        elif anterior.isdigit() and not seguinte and re.sub(r"\D", "", r.contador) == str(int(anterior) + 1):
            r.contador = str(int(anterior) + 1)
    limpos = []
    for r in candidatos:
        alertas = [a for a in r.alertas.split(";") if a and not (a == "CONTADOR_ILEGIVEL" and r.contador.isdigit())]
        r.alertas = ";".join(alertas)
        limpos.append(r)
    return limpos


def _tesseract_padrao() -> Path | None:
    import os
    from avaliacao_ocr import TESSERACT_PADRAO

    caminho = Path(os.environ.get("TESSERACT_CMD", TESSERACT_PADRAO))
    return caminho if caminho.is_file() else None


SEM_TEXTO_DIGITAL = ("SEM_TEXTO: o PDF nao tem texto (as letras foram desenhadas como imagem, "
                     "ex.: Microsoft Print to PDF). Salve o relatorio do ERP como PDF com texto.")


def ler_espelho(caminho: Path) -> ResultadoEspelho:
    caminho = Path(caminho)
    try:
        with pdfplumber.open(caminho) as pdf:
            sem_texto = not any(p.chars for p in pdf.pages)
            paginas = [] if sem_texto else [(i, linhas_da_pagina(p)) for i, p in enumerate(pdf.pages, start=1)]
        if sem_texto:
            # Letras desenhadas (ex.: Microsoft Print to PDF): le por OCR, se o Tesseract existir.
            tesseract = _tesseract_padrao()
            if tesseract is None:
                return ResultadoEspelho(arquivo=str(caminho), erro=SEM_TEXTO_DIGITAL)
            return ler_espelho_por_ocr(caminho, tesseract)
    except Exception as exc:  # PDF corrompido ou ilegivel: registra e segue
        return ResultadoEspelho(arquivo=str(caminho), erro=f"{type(exc).__name__}: {exc}")
    return interpretar_paginas(str(caminho), paginas)


# ----------------------------------------------------------------- conferencia

def conferir_totais(resultado: ResultadoEspelho) -> list[str]:
    """Confere os registros lidos contra os totais impressos pelo ERP.

    O ERP imprime um total apos cada grupo (banco) e, no fim, o total do dia
    e o total geral (iguais quando ha uma unica data). Cada total e
    comparado com a soma dos registros que o antecedem no mesmo escopo.
    """
    problemas: list[str] = []
    if resultado.erro:
        return [f"ERRO_LEITURA: {resultado.erro}"]
    if not resultado.paginas_relatorio:
        return ["SEM_PAGINA_DE_RELATORIO"]
    if not resultado.totais:
        return ["SEM_TOTAIS_IMPRESSOS"]

    registros = resultado.registros
    soma_total = sum((valor_decimal(r.valor) or Decimal(0)) for r in registros)
    n_total = len(registros)

    # Totais por grupo: agrupa registros consecutivos por (data, grupo).
    blocos: list[tuple[str, list[RegistroEspelho]]] = []
    for r in registros:
        chave = f"{r.data_referencia}|{r.grupo}"
        if blocos and blocos[-1][0] == chave:
            blocos[-1][1].append(r)
        else:
            blocos.append((chave, [r]))
    esperados_grupo = [
        (len(rs), sum((valor_decimal(r.valor) or Decimal(0)) for r in rs)) for _, rs in blocos
    ]
    impressos = [(t.quantidade, t.valor) for t in resultado.totais]

    # Os primeiros totais correspondem aos grupos, na ordem; os demais sao
    # subtotais por data ou o total geral.
    for i, esperado in enumerate(esperados_grupo):
        if i >= len(impressos):
            problemas.append(f"GRUPO_SEM_TOTAL: {blocos[i][0]}")
            continue
        if impressos[i] != esperado:
            problemas.append(
                f"TOTAL_GRUPO_DIVERGENTE: {blocos[i][0]} lido={esperado[0]}/{esperado[1]} "
                f"impresso={impressos[i][0]}/{impressos[i][1]}"
            )
    if impressos[-1] != (n_total, soma_total):
        problemas.append(
            f"TOTAL_GERAL_DIVERGENTE: lido={n_total}/{soma_total} impresso={impressos[-1][0]}/{impressos[-1][1]}"
        )
    contadores = [r.contador for r in registros]
    repetidos = sorted({c for c in contadores if contadores.count(c) > 1}, key=lambda c: (len(c), c))
    if repetidos:
        problemas.append(f"CONTADOR_REPETIDO: {','.join(repetidos)}")
    if any(r.alertas for r in registros):
        problemas.append("REGISTRO_COM_ALERTA")
    return problemas


# ------------------------------------------- conferencia com nomes ja dados

RE_PREFIXO_NOME = re.compile(r"^\s*(\d{1,3})(?:\s*-\s*(\d{1,3}))?\s+(.*)$")
# "COMP.", "COMP", "comp." e a abreviacao "com" (visto em "82 com 0000...").
RE_MARCA_COMPROVANTE = re.compile(r"^comp?\b\.?\s*", re.IGNORECASE)


@dataclass
class NomeManual:
    """Nome dado manualmente na pasta: '<contador> [COMP.] <nf> <fornecedor>'."""

    arquivo: str
    contadores: tuple[int, ...]
    comprovante: bool
    resto: str


def interpretar_nome_manual(nome: str) -> NomeManual | None:
    """'01 COMP.  0004923783 Bignardi.pdf' -> contadores (1,), comprovante.

    '01-12 ...' cobre os contadores 1 a 12 (um documento para varios titulos).
    Devolve None se o nome nao comeca com contador.
    """
    stem = Path(nome).stem
    m = RE_PREFIXO_NOME.match(stem)
    if not m:
        return None
    inicio = int(m.group(1))
    fim = int(m.group(2)) if m.group(2) else inicio
    if fim < inicio:
        return None
    resto = m.group(3).strip()
    comprovante = bool(RE_MARCA_COMPROVANTE.match(resto))
    if comprovante:
        resto = RE_MARCA_COMPROVANTE.sub("", resto, count=1).strip()
    return NomeManual(nome, tuple(range(inicio, fim + 1)), comprovante, resto)


def conferir_com_nomes(registros: list[RegistroEspelho], nomes: list[str]) -> dict[str, list[str]]:
    """Compara os contadores do _ESPELHO com os prefixos dos arquivos da pasta.

    Serve para medir o leitor contra a renomeacao manual ja existente; nao
    associa nem renomeia nada.
    """
    por_contador: dict[int, list[NomeManual]] = defaultdict(list)
    sem_prefixo: list[str] = []
    for nome in nomes:
        manual = interpretar_nome_manual(nome)
        if manual is None:
            sem_prefixo.append(nome)
            continue
        for c in manual.contadores:
            por_contador[c].append(manual)

    contadores_espelho = {int(r.contador) for r in registros if r.contador.isdigit()}
    sem_arquivo, sem_comprovante, nf_divergente, em_faixa = [], [], [], []
    for r in registros:
        if not r.contador.isdigit():
            continue
        contador = int(r.contador)
        arquivos = por_contador.get(contador, [])
        if not arquivos:
            sem_arquivo.append(r.contador)
            continue
        if not any(a.comprovante for a in arquivos):
            sem_comprovante.append(r.contador)
        if any(len(a.contadores) > 1 for a in arquivos):
            em_faixa.append(r.contador)
        # Nome de faixa ("01-37 ...") leva a NF do primeiro titulo apenas.
        proprios = [a for a in arquivos if a.contadores[0] == contador]
        nf = r.nro_nf_normalizado.casefold()
        if nf and proprios and not any(nf in a.resto.casefold() for a in proprios):
            nf_divergente.append(r.contador)
    prefixo_sem_registro = sorted(c for c in por_contador if c not in contadores_espelho)
    return {
        "registro_sem_arquivo": sem_arquivo,
        "registro_sem_comprovante_nomeado": sem_comprovante,
        "registro_em_arquivo_de_faixa": em_faixa,
        "nf_do_nome_diferente": nf_divergente,
        "prefixo_sem_registro": [str(c) for c in prefixo_sem_registro],
        "arquivo_sem_prefixo": sem_prefixo,
    }


# ------------------------------------------------------------------ execucao

def localizar_espelhos(pasta: Path) -> list[Path]:
    """Arquivos cujo nome comeca com '_ESPELHO' (aceita espacos e sufixos)."""
    return sorted(
        p for p in Path(pasta).rglob("*")
        if p.is_file() and p.suffix.lower() == ".pdf"
        and re.sub(r"\s+", "", p.stem).casefold().startswith("_espelho")
        and not any(parte.startswith("_") for parte in p.relative_to(pasta).parts[:-1])
    )


def gravar_csv(registros: list[RegistroEspelho], destino: Path) -> None:
    campos = list(asdict(registros[0]).keys()) if registros else list(RegistroEspelho.__dataclass_fields__)
    with open(destino, "w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(f, fieldnames=campos)
        escritor.writeheader()
        for r in registros:
            escritor.writerow(asdict(r))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pasta", type=Path, default=PASTA_PADRAO)
    parser.add_argument("--saida", type=Path, default=ARQUIVO_CSV)
    parser.add_argument("--conferir-nomes", action="store_true",
                        help="compara os contadores com os prefixos dos PDFs ja renomeados na pasta")
    args = parser.parse_args()

    todos: list[RegistroEspelho] = []
    for caminho in localizar_espelhos(args.pasta):
        resultado = ler_espelho(caminho)
        problemas = conferir_totais(resultado)
        relativo = caminho.relative_to(args.pasta) if caminho.is_relative_to(args.pasta) else caminho
        for r in resultado.registros:
            r.arquivo = str(relativo)
        todos.extend(resultado.registros)
        situacao = "OK" if not problemas else "; ".join(problemas)
        print(f"{relativo}: {len(resultado.registros)} registros, "
              f"paginas do relatorio {resultado.paginas_relatorio}"
              f"{' (lido por OCR)' if resultado.filtros.get('leitura') == 'OCR' else ''} -> {situacao}")
        if args.conferir_nomes:
            vizinhos = [p.name for p in caminho.parent.iterdir()
                        if p.is_file() and p.suffix.lower() == ".pdf" and p != caminho
                        and p not in localizar_espelhos(caminho.parent)]
            conferencia = conferir_com_nomes(resultado.registros, vizinhos)
            resumo = ", ".join(f"{k}={len(v)}" for k, v in conferencia.items())
            print(f"    nomes manuais ({len(vizinhos)} PDFs): {resumo}")
            for k, v in conferencia.items():
                if v and k not in ("arquivo_sem_prefixo", "registro_em_arquivo_de_faixa"):
                    print(f"      {k}: {', '.join(v)}")
    gravar_csv(todos, args.saida)
    print(f"{len(todos)} registros gravados em {args.saida}")


if __name__ == "__main__":
    main()
