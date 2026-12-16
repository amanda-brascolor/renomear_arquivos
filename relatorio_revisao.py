"""Planilha de revisao do mes para a equipe de contas a pagar (KAN-130).

Duas abas, em linguagem da equipe:
  "Documentos em revisao"   cada PDF que o sistema nao renomeou, com o motivo em frase
                            clara, os titulos candidatos e um link para abrir o PDF.
  "Titulos sem comprovante" titulos do _ESPELHO que exigem comprovante e nao tem nenhum
                            documento de comprovante associado.

O .xlsx e montado com zipfile (sem bibliotecas externas). Contem dados reais: fica na
pasta de saida (rede interna) ou em trabalho/, nunca no Git.
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from xml.sax.saxutils import escape

MOTIVOS = {
    "REVISAO_SEM_VALOR": "Nenhum valor do _ESPELHO do dia foi encontrado no documento "
                         "(texto ilegível, valor diferente ou título de outro dia).",
    "REVISAO_EMPATE": "Mais de um título do _ESPELHO combina com o documento. "
                      "Escolha o certo entre os candidatos.",
    "REVISAO_LOTE_COMPROVANTES": "PDF com vários comprovantes: a soma não corresponde a um único título.",
    "REVISAO_DIVERGENCIA": "O documento e o seu par (mesmo codigo de barras) apontam para títulos diferentes.",
    "SEM_ESPELHO": "Não foi possível ler o _ESPELHO do dia: ele não está na pasta ou foi salvo sem texto "
                   "(ex.: Microsoft Print to PDF). Veja a etapa 5 do processamento.",
    "SEM_TEXTO": "Não foi possível ler o texto do documento.",
    "TITULO_FORA_DO_ESPELHO": "O título encontrado não está no _ESPELHO lido deste dia.",
}


def motivo_claro(codigo: str) -> str:
    return MOTIVOS.get(codigo, codigo or "Motivo não informado.")


# ---------------------------------------------------------------- xlsx minimo

_INVALIDOS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
NS = ('xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
TIPO_LINK = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
ESTILOS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="3"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><name val="Calibri"/></font><font><u/><sz val="10"/><color rgb="FF0563C1"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFD9E1F2"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf><xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment vertical="top"/></xf></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""
CABECALHO, TEXTO, LINK = 1, 2, 3


def _letra(i: int) -> str:
    s, i = "", i + 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _celula(ref: str, valor: str, estilo: int) -> str:
    if not valor:
        return f'<c r="{ref}" s="{estilo}"/>'
    texto = escape(_INVALIDOS.sub(" ", valor))
    return f'<c r="{ref}" s="{estilo}" t="inlineStr"><is><t xml:space="preserve">{texto}</t></is></c>'


def _aba(cabecalho: list[tuple[str, int]], linhas: list[list[str]], coluna_link: int | None,
         links: list[str]) -> tuple[str, str]:
    ultima = f"{_letra(len(cabecalho) - 1)}{len(linhas) + 1}"
    partes = [f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet {NS}>',
              f'<dimension ref="A1:{ultima}"/>',
              '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
              'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>',
              "<cols>" + "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
                                 for i, (_, w) in enumerate(cabecalho, start=1)) + "</cols>",
              "<sheetData>",
              '<row r="1">' + "".join(_celula(f"{_letra(i)}1", t, CABECALHO)
                                      for i, (t, _) in enumerate(cabecalho)) + "</row>"]
    for r, valores in enumerate(linhas, start=2):
        partes.append(f'<row r="{r}">' + "".join(
            _celula(f"{_letra(i)}{r}", v, LINK if i == coluna_link and links[r - 2] else TEXTO)
            for i, v in enumerate(valores)) + "</row>")
    partes.append("</sheetData>")
    partes.append(f'<autoFilter ref="A1:{ultima}"/>')
    relacoes = []
    if coluna_link is not None:
        refs = [(r, alvo) for r, alvo in enumerate(links, start=2) if alvo]
        if refs:
            partes.append("<hyperlinks>" + "".join(
                f'<hyperlink ref="{_letra(coluna_link)}{r}" r:id="rId{n}"/>'
                for n, (r, _) in enumerate(refs, start=1)) + "</hyperlinks>")
            relacoes = [f'<Relationship Id="rId{n}" Type="{TIPO_LINK}" '
                        f'Target="{escape(alvo, {chr(34): "&quot;"})}" TargetMode="External"/>'
                        for n, (_, alvo) in enumerate(refs, start=1)]
    partes.append("</worksheet>")
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(relacoes) + "</Relationships>")
    return "".join(partes), rels


def gravar_xlsx(destino: Path, abas: list[tuple[str, list[tuple[str, int]], list[list[str]], int | None, list[str]]]) -> None:
    """abas: (nome, [(titulo, largura)], linhas, indice da coluna de link ou None, links por linha)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                             for n in range(1, len(abas) + 1)) + "</Types>")
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                   "</Relationships>")
        z.writestr("xl/workbook.xml",
                   f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook {NS}><sheets>'
                   + "".join(f'<sheet name="{escape(nome[:31])}" sheetId="{n}" r:id="rId{n}"/>'
                             for n, (nome, *_) in enumerate(abas, start=1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{n}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{n}.xml"/>'
                             for n in range(1, len(abas) + 1))
                   + f'<Relationship Id="rId{len(abas) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                   "</Relationships>")
        z.writestr("xl/styles.xml", ESTILOS)
        for n, (_, cabecalho, linhas, coluna_link, links) in enumerate(abas, start=1):
            folha, rels = _aba(cabecalho, linhas, coluna_link, links)
            z.writestr(f"xl/worksheets/sheet{n}.xml", folha)
            z.writestr(f"xl/worksheets/_rels/sheet{n}.xml.rels", rels)


# ---------------------------------------------------------------- conteudo

def link_para(alvo: str) -> str:
    return quote(alvo.replace("\\", "/"), safe="/():")


def montar(planos, candidatos: dict[str, str], titulos: list[dict[str, str]],
           espelho_por_lote: dict[str, dict[str, dict[str, str]]], links: dict[str, str]):
    """planos: renomear.Plano; candidatos: id_documento -> contadores; links: id_documento -> alvo."""
    docs, docs_links = [], []
    for p in sorted((p for p in planos if p.acao == "REVISAO"), key=lambda p: (p.lote, p.caminho_relativo)):
        docs.append([p.lote, PurePosixPath(p.caminho_relativo).name, "Abrir PDF" if links.get(p.id_documento) else "",
                     p.tipo.replace("_", " ").lower(), motivo_claro(p.motivo),
                     ", ".join(candidatos.get(p.id_documento, "").split()), ""])
        docs_links.append(links.get(p.id_documento, ""))
    sem = []
    for t in titulos:
        if t.get("status") != "SEM_COMPROVANTE":
            continue
        r = espelho_por_lote.get(t["lote"], {}).get(t["contador"], {})
        sem.append([t["lote"], t["contador"].zfill(2), r.get("fornecedor", ""), r.get("nro_nf", ""),
                    r.get("valor", ""), r.get("vencimento", ""), t.get("forma_pgto", ""),
                    t.get("em_revisao", "0"), ""])
    sem.sort(key=lambda l: (l[0], int(l[1] or 0)))
    return [
        ("Documentos em revisão",
         [("Dia", 14), ("Arquivo original", 45), ("Abrir", 10), ("Tipo do documento", 24),
          ("Motivo", 60), ("Títulos candidatos", 18), ("Observação da equipe", 30)],
         docs, 2, docs_links),
        ("Títulos sem comprovante",
         [("Dia", 14), ("Contador", 9), ("Fornecedor", 35), ("NF", 14), ("Valor", 12),
          ("Vencimento", 12), ("Forma de pagamento", 18), ("Docs em revisão que podem ser dele", 16),
          ("Observação da equipe", 30)],
         sem, None, [""] * len(sem)),
    ]
