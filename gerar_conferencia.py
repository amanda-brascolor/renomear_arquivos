"""Gera a planilha de conferência humana por amostragem da classificação documental.

Somente leitura: lê o CSV interno de classificação e grava um .xlsx interno
(fora do Git). Não abre, move nem altera os PDFs; os links apenas apontam
para eles. Não usa bibliotecas externas: o .xlsx é montado com zipfile.

Uso:
    python gerar_conferencia.py
    python gerar_conferencia.py --classificacao diagnostico_classificacao_documental.csv \
        --saida diagnostico_conferencia_classificacao.xlsx --semente 20261208
"""

from __future__ import annotations

import argparse
import csv
import random
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

import classificacao_documental as cd
from classificacao_documental import IDENTIFICADO, INCONCLUSIVO, REVISAO_MANUAL

# Os 11 tipos aprovados (relatorio_inventario_documental.md, seção 10.7).
TIPOS_DOCUMENTAIS = (
    cd.AVISO_RECIBO_FERIAS, cd.RECIBO_13_SALARIO, cd.COMPROVANTE_PAGAMENTO_BOLETO,
    cd.COMPROVANTE_TRANSFERENCIA, cd.COMPROVANTE_PAGAMENTO_TRIBUTO, cd.BOLETO_COBRANCA,
    cd.NOTA_FISCAL, cd.DOCUMENTO_ARRECADACAO, cd.RECIBO_AUTONOMO, cd.FATURA,
    cd.ADMINISTRATIVO_INTERNO,
)

BASE_DIR = Path(__file__).resolve().parent
CLASSIFICACAO_PADRAO = BASE_DIR / "diagnostico_classificacao_documental.csv"
SAIDA_PADRAO = BASE_DIR / "diagnostico_conferencia_classificacao.xlsx"
PASTA_PDFS_PADRAO = "amostra"
SEMENTE_PADRAO = 20261208

TIPO_GRANDE = 50          # tipos com pelo menos isto de documentos recebem a cota maior
COTA_TIPO_GRANDE = 10
COTA_TIPO_PEQUENO = 5
COTA_ARQUIVO_COMPOSTO = 5
COTA_POR_MOTIVO = 10
COTA_INCONCLUSIVO = 10
LIMITE_EVIDENCIAS = 1000  # caracteres exibidos por célula

SIM_NAO = ("Sim", "Não")
SIM_NAO_NA = ("Sim", "Não", "N.A.")
TIPOS_REAIS = tuple(TIPOS_DOCUMENTAIS) + ("OUTRO", "NAO_SEI")


@dataclass(frozen=True)
class Coluna:
    titulo: str
    largura: int
    preencher: bool = False
    opcoes: tuple[str, ...] = ()


COLUNAS = (
    Coluna("n", 5),
    Coluna("grupo", 28),
    Coluna("id_documento", 14),
    Coluna("abrir_pdf", 11),
    Coluna("caminho_relativo", 40),
    Coluna("lote", 12),
    Coluna("tipo", 26),
    Coluna("subtipo", 14),
    Coluna("finalidade", 16),
    Coluna("estado", 15),
    Coluna("motivos", 26),
    Coluna("alertas", 26),
    Coluna("evidencias", 60),
    Coluna("tipo_correto", 12, True, SIM_NAO),
    Coluna("tipo_real", 26, True, TIPOS_REAIS),
    Coluna("finalidade_correta", 12, True, SIM_NAO_NA),
    Coluna("revisao_necessaria", 12, True, SIM_NAO_NA),
    Coluna("observacao", 40, True),
)

INSTRUCOES = (
    "Conferência humana por amostragem da classificação documental",
    "",
    "1. Abra cada PDF pelo link da coluna abrir_pdf (a planilha precisa estar na pasta do projeto, ao lado de 'amostra').",
    "2. tipo_correto: Sim se o tipo sugerido está certo; Não se está errado. Para NAO_IDENTIFICADO, Sim significa que o documento de fato não pertence a nenhum dos 11 tipos.",
    "3. tipo_real: preencha só quando tipo_correto = Não (use OUTRO para tipos fora da lista e NAO_SEI quando não for possível decidir).",
    "4. finalidade_correta: só para comprovantes de transferência; nos demais, N.A.",
    "5. revisao_necessaria: o documento realmente precisaria de revisão manual? (por exemplo, OCR ilegível ou dois documentos no mesmo arquivo). N.A. se não souber.",
    "6. observacao: texto livre; não copie nomes, valores ou códigos dos documentos.",
    "",
    "Não renomeie, mova ou altere os PDFs. A planilha é interna e não vai para o Git.",
)

_CARACTERES_INVALIDOS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _sem_duplicatas(linhas: list[dict]) -> list[dict]:
    return sorted((l for l in linhas if not l.get("duplicata_de")), key=lambda l: l["id_documento"])


def _itens(campo: str) -> list[str]:
    return [p for p in (campo or "").split(" | ") if p]


def selecionar_amostra(linhas: list[dict], semente: int = SEMENTE_PADRAO) -> list[tuple[str, dict]]:
    """Retorna (grupo, linha) por estrato, sem repetir documentos.

    Estratos: tipos identificados (com arquivo composto à parte), cada motivo de
    revisão manual (dos mais raros para os mais comuns) e inconclusivos.
    """
    unicos = _sem_duplicatas(linhas)
    sorteio = random.Random(semente)
    usados: set[str] = set()
    amostra: list[tuple[str, dict]] = []

    def sortear(grupo: str, candidatos: list[dict], cota: int) -> None:
        livres = [l for l in candidatos if l["id_documento"] not in usados]
        escolhidos = sorteio.sample(livres, min(cota, len(livres)))
        for linha in sorted(escolhidos, key=lambda l: l["id_documento"]):
            usados.add(linha["id_documento"])
            amostra.append((grupo, linha))

    identificados = [l for l in unicos if l["estado"] == IDENTIFICADO]
    compostos = [l for l in identificados if any(a.startswith("ARQUIVO_COMPOSTO") for a in _itens(l["alertas"]))]
    sortear("IDENTIFICADO: arquivo composto", compostos, COTA_ARQUIVO_COMPOSTO)

    for tipo in TIPOS_DOCUMENTAIS:
        do_tipo = [l for l in identificados if l["tipo"] == tipo]
        cota = COTA_TIPO_GRANDE if len(do_tipo) >= TIPO_GRANDE else COTA_TIPO_PEQUENO
        sortear(f"IDENTIFICADO: {tipo}", do_tipo, cota)

    revisoes = [l for l in unicos if l["estado"] == REVISAO_MANUAL]
    por_motivo: dict[str, list[dict]] = {}
    for linha in revisoes:
        for motivo in _itens(linha["motivos"]):
            por_motivo.setdefault(motivo, []).append(linha)
    for motivo in sorted(por_motivo, key=lambda m: (len(por_motivo[m]), m)):
        sortear(f"REVISAO_MANUAL: {motivo}", por_motivo[motivo], COTA_POR_MOTIVO)

    inconclusivos = [l for l in unicos if l["estado"] == INCONCLUSIVO]
    sortear("INCONCLUSIVO", inconclusivos, COTA_INCONCLUSIVO)
    return amostra


# ---------------------------------------------------------------- xlsx mínimo

def _texto(valor: str) -> str:
    return escape(_CARACTERES_INVALIDOS.sub(" ", valor))


def _coluna_letra(indice: int) -> str:
    letras = ""
    indice += 1
    while indice:
        indice, resto = divmod(indice - 1, 26)
        letras = chr(65 + resto) + letras
    return letras


def _celula(ref: str, valor: str, estilo: int = 0) -> str:
    atributo = f' s="{estilo}"' if estilo else ""
    if valor == "":
        return f'<c r="{ref}"{atributo}/>'
    return f'<c r="{ref}"{atributo} t="inlineStr"><is><t xml:space="preserve">{_texto(valor)}</t></is></c>'


def link_relativo(pasta_pdfs: str, caminho_relativo: str) -> str:
    caminho = f"{pasta_pdfs}/{caminho_relativo}".replace("\\", "/")
    return quote(caminho, safe="/()")


ESTILO_CABECALHO, ESTILO_TEXTO, ESTILO_PREENCHER, ESTILO_LINK = 1, 2, 3, 4

ESTILOS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="3"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><name val="Calibri"/></font><font><u/><sz val="10"/><color rgb="FF0563C1"/><name val="Calibri"/></font></fonts>
<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFD9E1F2"/><bgColor indexed="64"/></patternFill></fill><fill><patternFill patternType="solid"><fgColor rgb="FFFFF2CC"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf><xf numFmtId="0" fontId="0" fillId="3" borderId="0" xfId="0" applyFill="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf><xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment vertical="top"/></xf></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""

NS_PLANILHA = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
TIPO_LINK = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"


def _linhas_conferencia(amostra: list[tuple[str, dict]], pasta_pdfs: str) -> tuple[list[list[str]], list[str]]:
    linhas, links = [], []
    for numero, (grupo, l) in enumerate(amostra, start=1):
        evidencias = l.get("evidencias", "")
        if len(evidencias) > LIMITE_EVIDENCIAS:
            evidencias = evidencias[:LIMITE_EVIDENCIAS] + " …"
        linhas.append([
            str(numero), grupo, l["id_documento"], "Abrir PDF", l["caminho_relativo"], l.get("lote", ""),
            l.get("tipo", ""), l.get("subtipo", ""), l.get("finalidade", ""), l.get("estado", ""),
            l.get("motivos", ""), l.get("alertas", ""), evidencias, "", "", "", "", "",
        ])
        links.append(link_relativo(pasta_pdfs, l["caminho_relativo"]))
    return linhas, links


def _planilha_conferencia(linhas: list[list[str]], n_links: int) -> str:
    ultima_coluna = _coluna_letra(len(COLUNAS) - 1)
    ultima_linha = len(linhas) + 1
    partes = [f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet {NS_PLANILHA}>']
    partes.append(f'<dimension ref="A1:{ultima_coluna}{ultima_linha}"/>')
    partes.append('<sheetViews><sheetView workbookViewId="0" tabSelected="1"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>')
    partes.append("<cols>" + "".join(
        f'<col min="{i}" max="{i}" width="{c.largura}" customWidth="1"/>' for i, c in enumerate(COLUNAS, start=1)
    ) + "</cols>")
    partes.append("<sheetData>")
    partes.append('<row r="1">' + "".join(
        _celula(f"{_coluna_letra(i)}1", c.titulo, ESTILO_CABECALHO) for i, c in enumerate(COLUNAS)
    ) + "</row>")
    coluna_link = [c.titulo for c in COLUNAS].index("abrir_pdf")
    for r, valores in enumerate(linhas, start=2):
        celulas = []
        for i, (coluna, valor) in enumerate(zip(COLUNAS, valores)):
            estilo = ESTILO_PREENCHER if coluna.preencher else (ESTILO_LINK if i == coluna_link else ESTILO_TEXTO)
            celulas.append(_celula(f"{_coluna_letra(i)}{r}", valor, estilo))
        partes.append(f'<row r="{r}">' + "".join(celulas) + "</row>")
    partes.append("</sheetData>")
    partes.append(f'<autoFilter ref="A1:{ultima_coluna}{ultima_linha}"/>')

    validacoes = []
    for i, coluna in enumerate(COLUNAS):
        if not coluna.opcoes:
            continue
        letra = _coluna_letra(i)
        if coluna.titulo == "tipo_real":
            formula = f"listas!$A$2:$A${len(TIPOS_REAIS) + 1}"
        else:
            formula = '"' + ",".join(coluna.opcoes) + '"'
        validacoes.append(
            f'<dataValidation type="list" allowBlank="1" showErrorMessage="1" sqref="{letra}2:{letra}{ultima_linha}">'
            f"<formula1>{escape(formula)}</formula1></dataValidation>"
        )
    if validacoes:
        partes.append(f'<dataValidations count="{len(validacoes)}">' + "".join(validacoes) + "</dataValidations>")

    letra_link = _coluna_letra(coluna_link)
    partes.append("<hyperlinks>" + "".join(
        f'<hyperlink ref="{letra_link}{r}" r:id="rId{r - 1}"/>' for r in range(2, n_links + 2)
    ) + "</hyperlinks>")
    partes.append("</worksheet>")
    return "".join(partes)


def _relacoes_links(links: list[str]) -> str:
    itens = "".join(
        f'<Relationship Id="rId{n}" Type="{TIPO_LINK}" Target="{escape(alvo, {chr(34): "&quot;"})}" TargetMode="External"/>'
        for n, alvo in enumerate(links, start=1)
    )
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{itens}</Relationships>')


def _planilha_simples(linhas: list[str], cabecalho: str | None, largura: int) -> str:
    partes = [f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet {NS_PLANILHA}>']
    partes.append(f'<cols><col min="1" max="1" width="{largura}" customWidth="1"/></cols><sheetData>')
    valores = ([cabecalho] if cabecalho else []) + list(linhas)
    for r, valor in enumerate(valores, start=1):
        estilo = ESTILO_CABECALHO if r == 1 else ESTILO_TEXTO
        partes.append(f'<row r="{r}">{_celula(f"A{r}", valor, estilo)}</row>')
    partes.append("</sheetData></worksheet>")
    return "".join(partes)


def gravar_xlsx(destino: Path, amostra: list[tuple[str, dict]], pasta_pdfs: str = PASTA_PDFS_PADRAO) -> None:
    linhas, links = _linhas_conferencia(amostra, pasta_pdfs)
    abas = (("conferencia", _planilha_conferencia(linhas, len(links))),
            ("instrucoes", _planilha_simples(list(INSTRUCOES[1:]), INSTRUCOES[0], 120)),
            ("listas", _planilha_simples(list(TIPOS_REAIS), "tipo_real", 34)))
    tipos_conteudo = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(1, len(abas) + 1)
    )
    arquivos = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        f"{tipos_conteudo}</Types>",
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>",
        "xl/workbook.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook {NS_PLANILHA}><sheets>'
        + "".join(f'<sheet name="{nome}" sheetId="{i}" r:id="rId{i}"/>' for i, (nome, _) in enumerate(abas, start=1))
        + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(abas) + 1)
        )
        + f'<Relationship Id="rId{len(abas) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>",
        "xl/styles.xml": ESTILOS,
        "xl/worksheets/_rels/sheet1.xml.rels": _relacoes_links(links),
    }
    for i, (_, conteudo) in enumerate(abas, start=1):
        arquivos[f"xl/worksheets/sheet{i}.xml"] = conteudo
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as pacote:
        for nome, conteudo in arquivos.items():
            pacote.writestr(nome, conteudo.encode("utf-8"))


def executar(classificacao: Path, destino: Path, semente: int, pasta_pdfs: str) -> list[tuple[str, dict]]:
    with classificacao.open(encoding="utf-8-sig", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))
    amostra = selecionar_amostra(linhas, semente)
    gravar_xlsx(destino, amostra, pasta_pdfs)
    return amostra


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--classificacao", type=Path, default=CLASSIFICACAO_PADRAO)
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    parser.add_argument("--semente", type=int, default=SEMENTE_PADRAO)
    parser.add_argument("--pasta-pdfs", default=PASTA_PDFS_PADRAO,
                        help="pasta dos PDFs, relativa ao local da planilha (padrão: amostra)")
    args = parser.parse_args()
    amostra = executar(args.classificacao, args.saida, args.semente, args.pasta_pdfs)
    contagem: dict[str, int] = {}
    for grupo, _ in amostra:
        contagem[grupo] = contagem.get(grupo, 0) + 1
    for grupo, total in contagem.items():
        print(f"{total:3d}  {grupo}")
    print(f"{len(amostra)} documentos na planilha {args.saida}")


if __name__ == "__main__":
    main()
