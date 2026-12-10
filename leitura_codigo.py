"""Identificação local, estrutural e diagnóstica de códigos em PDFs."""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
from PIL import Image, ImageEnhance, ImageOps

from validacao_codigos import validar_candidato

try:  # Optional native dependency; ZXing remains the Windows-friendly fallback.
    from pyzbar.pyzbar import decode as pyzbar_decode
except Exception:  # Includes missing ZBar DLL on Windows.
    pyzbar_decode = None

try:
    import zxingcpp
except ImportError:
    zxingcpp = None


BASE_DIR = Path(__file__).resolve().parent
PASTA_AMOSTRA = BASE_DIR / "amostra" / "arquivos_pdf"
ARQUIVO_CSV = BASE_DIR / "diagnostico_codigos.csv"
COLUNAS = (
    "arquivo", "pagina", "metodo_extracao", "conteudo_original",
    "conteudo_higienizado", "quantidade_caracteres", "tipo_caracteres",
    "simbologia", "formato", "classificacao", "validacao", "status_documento", "contexto", "observacao",
    "tipo_identificador", "estrutura_reconhecida", "evidencias_validacao", "verificacoes_validacao",
    "motivos_validacao", "versao_regra", "conteudo_reconstruido", "detalhes_validacao",
    "conteudo_normalizado_validacao", "comprimento_original", "comprimento_normalizado",
)

CONTEXT_RE = re.compile(
    r"linha\s+digit[aá]vel|c[oó]digo\s+de\s+barras|representa[cç][aã]o\s+num[eé]rica|"
    r"\bboleto\b|\bdarf\b|\bdas\b|\bgps\b|\barrecada[cç][aã]o\b|"
    r"pagamento\s+de\s+tributos|identificador\s+do\s+pagamento|c[oó]digo\s+(?:num[eé]rico|identificador)",
    re.IGNORECASE,
)
CONTROL_RE = re.compile(r"\b(?:n[º°o.]?|numero)\s+de\s+controle", re.IGNORECASE)
# Bounded groups of digits with common printed separators. Do not join across
# arbitrary text or concatenate unrelated numbers elsewhere in the document.
NUMERIC_SEQUENCE_RE = re.compile(r"(?<!\d)(?:\d[ .,/-]?){17,79}\d(?!\d)")
ALPHANUM_SEQUENCE_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]{18,80}(?![A-Za-z0-9])")


@dataclass(frozen=True)
class Candidato:
    conteudo_original: str
    conteudo_higienizado: str
    metodo_extracao: str
    pagina: int | None
    formato: str
    classificacao: str
    validacao: str
    contexto: str = ""
    observacao: str = ""
    simbologia: str = ""
    tipo_identificador: str = "IDENTIFICADOR_DESCONHECIDO"
    estrutura_reconhecida: bool = False
    evidencias_validacao: tuple[str, ...] = ()
    verificacoes_validacao: tuple[str, ...] = ()
    motivos_validacao: tuple[str, ...] = ()
    versao_regra: str = ""
    conteudo_reconstruido: str = ""
    detalhes_validacao: tuple[tuple[str, str], ...] = ()
    conteudo_normalizado_validacao: str = ""

    @property
    def codigo(self) -> str:  # Compatibility with the first prototype API.
        return self.conteudo_higienizado


@dataclass
class Resultado:
    arquivo: str
    texto_extraivel: bool
    metodo: str
    codigo_extraido: str
    quantidade_candidatos: int
    quantidade_digitos: int
    formato: str
    pagina: str
    status: str
    observacao: str
    candidatos: tuple[Candidato, ...] = ()
    status_documento: str = "LEITURA_INCONCLUSIVA"


def higienizar(conteudo: str) -> str:
    """Remove somente separadores visuais; mantém letras e zeros à esquerda."""
    return re.sub(r"[^A-Za-z0-9]", "", conteudo).upper()


def classificar_candidato(
    conteudo: str, contexto: str = "", simbologia: str = ""
) -> tuple[str, str, str]:
    """Classifica com comprimento e evidência de contexto/simbologia; não valida por tamanho."""
    limpo = higienizar(conteudo)
    tem_contexto_barras = bool(re.search(r"c[oó]digo\s+de\s+barras|representa[cç][aã]o\s+num[eé]rica", contexto, re.I))
    tem_contexto_linha = bool(re.search(r"linha\s+digit[aá]vel", contexto, re.I))
    simbologia_itf = bool(re.search(r"\b(?:ITF|I25|INTERLEAVED\s*2\s*OF\s*5|I[- ]?2\s*OF\s*5)\b", simbologia, re.I))
    if limpo.isdigit() and len(limpo) == 44 and (tem_contexto_barras or simbologia_itf):
        return "CODIGO_BARRAS_44", "FORMATO_RECONHECIDO", "VALIDACAO_PENDENTE"
    if limpo.isdigit() and len(limpo) == 47 and tem_contexto_linha:
        return "LINHA_DIGITAVEL_47", "FORMATO_RECONHECIDO", "VALIDACAO_PENDENTE"
    return "FORMATO_DESCONHECIDO", "FORMATO_DESCONHECIDO", "VALIDACAO_PENDENTE"


def _candidatos_em_texto(texto: str, pagina: int) -> list[Candidato]:
    achados: dict[str, Candidato] = {}
    for padrao in (NUMERIC_SEQUENCE_RE, ALPHANUM_SEQUENCE_RE):
        for match in padrao.finditer(texto):
            bruto = match.group().strip(" .,/-:")
            limpo = higienizar(bruto)
            if len(limpo) < 18 or sum(ch.isdigit() for ch in limpo) < 10:
                continue
            inicio, fim = max(0, match.start() - 100), min(len(texto), match.end() + 100)
            contexto = re.sub(r"\s+", " ", texto[inicio:fim]).strip()
            contexto_encontrado = CONTROL_RE.search(contexto) or CONTEXT_RE.search(contexto)
            if not contexto_encontrado:
                continue
            formato, classificacao, validacao = classificar_candidato(limpo, contexto)
            achados.setdefault(limpo, Candidato(
                bruto, limpo, "texto", pagina, formato, classificacao, validacao,
                contexto_encontrado.group(0), "Estrutura não validada; revisar antes de uso operacional",
            ))
    return list(achados.values())


def localizar_candidatos_textuais(texto: str) -> tuple[list[Candidato], bool]:
    """API legada para testes/clientes; retorna candidatos sem descartar formatos desconhecidos."""
    candidatos = _candidatos_em_texto(texto, 1)
    outro = any(c.formato == "FORMATO_DESCONHECIDO" for c in candidatos)
    return candidatos, outro


def _decodificar_pillow(imagem: Image.Image) -> list[tuple[str, str]]:
    valores: list[tuple[str, str]] = []
    if pyzbar_decode is not None:
        try:
            valores.extend(
                (item.data.decode("utf-8", errors="replace"), str(item.type))
                for item in pyzbar_decode(imagem)
            )
        except Exception:
            pass
    if zxingcpp is not None:
        try:
            valores.extend((item.text, str(item.format)) for item in zxingcpp.read_barcodes(imagem, try_rotate=True))
        except Exception:
            pass
    return valores


def decodificar_imagem(caminho_pdf: Path) -> list[Candidato]:
    """Renderiza todas as páginas em memória e tenta decodificar versões controladas."""
    encontrados: dict[tuple[str, int], Candidato] = {}
    documento = pdfium.PdfDocument(str(caminho_pdf))
    try:
        for indice in range(len(documento)):
            pagina = documento[indice]
            try:
                for dpi in (180, 300):
                    original = pagina.render(scale=dpi / 72).to_pil().convert("RGB")
                    gray = ImageOps.grayscale(original)
                    variantes = (
                        original,
                        ImageEnhance.Contrast(gray).enhance(1.7),
                        gray.point(lambda px: 255 if px > 170 else 0).convert("RGB"),
                    )
                    pagina_com_codigo = False
                    for imagem in variantes:
                        for valor, simbologia in _decodificar_pillow(imagem):
                            eh_qr = "qr" in simbologia.casefold().replace("_", "").replace("-", "")
                            limpo = valor if eh_qr else higienizar(valor)
                            if (not limpo if eh_qr else (len(limpo) < 18 or sum(ch.isdigit() for ch in limpo) < 10)):
                                continue
                            formato, classificacao, validacao = classificar_candidato(limpo, simbologia=simbologia)
                            encontrados[(limpo, indice + 1)] = Candidato(
                                valor, limpo, "imagem", indice + 1, formato, classificacao,
                                validacao, "", "Decodificado visualmente; estrutura ainda requer validação",
                                simbologia=simbologia,
                            )
                            pagina_com_codigo = True
                        if pagina_com_codigo:
                            break
                    original.close()
                    gray.close()
                    if pagina_com_codigo:
                        break
            finally:
                pagina.close()
    finally:
        documento.close()
    return list(encontrados.values())


def _ignorar_espelho(caminho: Path) -> bool:
    """_ESPELHO e o relatorio do ERP avulso nao sao documentos a renomear.

    Aceita variacoes como "_ESPELHO _merged (4)", "_ESPELHO (30)" e "_Espelho ".
    """
    nome = re.sub(r"\s+", "", caminho.stem).casefold()
    return nome.startswith("_espelho") or nome.startswith("relatóriocontasapagar")


def identificar_codigo(caminho_pdf: Path) -> Resultado:
    """Executa extração textual e visual independentemente e consolida por valor/página."""
    caminho_pdf = Path(caminho_pdf)
    if _ignorar_espelho(caminho_pdf):
        return Resultado(caminho_pdf.name, False, "nenhum", "", 0, 0, "", "", "IGNORADO", "Arquivo _ESPELHO fora do escopo", status_documento="IGNORADO")
    try:
        with pdfplumber.open(caminho_pdf) as pdf:
            text_pages = [(page.extract_text() or "") for page in pdf.pages]
        textual = [c for n, text in enumerate(text_pages, 1) for c in _candidatos_em_texto(text, n)]
        visual = decodificar_imagem(caminho_pdf)
        merged: dict[tuple[str, int | None], Candidato] = {}
        for item in textual + visual:
            key = (item.conteudo_higienizado, item.pagina)
            old = merged.get(key)
            if old:
                merged[key] = Candidato(old.conteudo_original, old.conteudo_higienizado, "ambos", old.pagina,
                    old.formato, old.classificacao, old.validacao, old.contexto or item.contexto,
                    "Encontrado por texto e imagem; validação estrutural pendente",
                    old.simbologia or item.simbologia)
            else:
                merged[key] = item
        # Same value on different pages remains separately traceable.
        candidatos = tuple(_validar_candidato(c) for c in merged.values())
        methods = {c.metodo_extracao for c in candidatos}
        metodo = "ambos" if "ambos" in methods or ("texto" in methods and "imagem" in methods) else (next(iter(methods)) if methods else "nenhum")
        conflito = _ha_conflito(candidatos)
        if conflito:
            status, obs = "CANDIDATO_AMBIGUO", "Candidatos divergentes preservados; revisão necessária"
        elif candidatos and any(c.classificacao == "FORMATO_DESCONHECIDO" for c in candidatos):
            status, obs = "FORMATO_DESCONHECIDO", "Candidato preservado para investigação; estrutura desconhecida"
        elif candidatos:
            status, obs = "IDENTIFICADO", "Candidato identificado; validação específica ainda pendente"
        else:
            status, obs = "NAO_IDENTIFICADO", f"Nenhum candidato contextual; texto e imagem executados em {len(text_pages)} página(s)"
        pagamentos_validos = [c for c in candidatos if c.tipo_identificador in ("CODIGO_PAGAMENTO", "QR_PIX") and c.validacao == "VALIDO"]
        unico = pagamentos_validos[0] if len(pagamentos_validos) == 1 else (candidatos[0] if len(candidatos) == 1 else None)
        estado = _estado_documento(text_pages, candidatos)
        return Resultado(caminho_pdf.name, any(t.strip() for t in text_pages), metodo,
            unico.conteudo_higienizado if unico else "", len(candidatos), len(unico.conteudo_higienizado) if unico else 0,
            unico.formato if unico else ("MULTIPLOS" if candidatos else ""), str(unico.pagina or "") if unico else "",
            status, obs, candidatos, estado)
    except Exception as erro:
        return Resultado(caminho_pdf.name, False, "nenhum", "", 0, 0, "", "", "ERRO_PROCESSAMENTO", type(erro).__name__, status_documento="LEITURA_INCONCLUSIVA")


def _validar_candidato(candidato: Candidato) -> Candidato:
    resultado = validar_candidato(
        candidato.conteudo_original,
        contexto=candidato.contexto,
        simbologia=candidato.simbologia,
        metodo=candidato.metodo_extracao,
        formato_preliminar=candidato.formato,
    )
    classificacao = "FORMATO_RECONHECIDO" if (resultado.estrutura_reconhecida or candidato.classificacao == "FORMATO_RECONHECIDO") else "FORMATO_DESCONHECIDO"
    observacao = "Validação estrutural concluída" if resultado.status_validacao in ("VALIDO", "INVALIDO") else "Validação estrutural inconclusiva ou não aplicável"
    return replace(
        candidato,
        formato=resultado.formato,
        classificacao=classificacao,
        validacao=resultado.status_validacao,
        observacao=observacao,
        tipo_identificador=resultado.tipo_identificador,
        estrutura_reconhecida=resultado.estrutura_reconhecida,
        evidencias_validacao=resultado.evidencias,
        verificacoes_validacao=resultado.verificacoes,
        motivos_validacao=resultado.motivos,
        versao_regra=resultado.versao_regra,
        conteudo_reconstruido=resultado.conteudo_reconstruido,
        detalhes_validacao=resultado.detalhes,
        conteudo_normalizado_validacao=resultado.conteudo_normalizado,
    )


def _ha_conflito(candidatos: tuple[Candidato, ...]) -> bool:
    """Divergência só ocorre entre conteúdos do mesmo formato; controle não compete."""
    grupos: dict[str, set[str]] = {}
    for candidato in candidatos:
        if candidato.tipo_identificador != "NUMERO_CONTROLE":
            grupos.setdefault(candidato.formato, set()).add(candidato.conteudo_higienizado)
    return any(len(valores) > 1 for valores in grupos.values())


def _estado_documento(textos: list[str], candidatos: tuple[Candidato, ...]) -> str:
    if any(c.tipo_identificador in ("CODIGO_PAGAMENTO", "QR_PIX") and c.validacao == "VALIDO" for c in candidatos):
        return "CODIGO_IDENTIFICADO"
    if candidatos:
        if any(c.validacao in ("INVALIDO", "INCONCLUSIVO") for c in candidatos):
            return "LEITURA_INCONCLUSIVA"
        if any(c.tipo_identificador in ("CHAVE_FISCAL", "NUMERO_CONTROLE", "URL_CONSULTA") for c in candidatos):
            return "OUTRO_IDENTIFICADOR_IDENTIFICADO"
        return "FORMATO_DESCONHECIDO"
    texto = " ".join(textos).casefold()
    documento_nao_financeiro = re.search(
        r"comprovante\s+de\s+(?:transa[cç][aã]o|transfer[eê]ncia)|aviso\s+(?:e|/)\s*recibo\s+de\s+f[eé]rias|"
        r"recibo\s+de\s+f[eé]rias|pedido\s+de\s+compra", texto,
    )
    return "SEM_CODIGO_DE_PAGAMENTO_OBSERVADO" if documento_nao_financeiro else "LEITURA_INCONCLUSIVA"


def _linhas_relatorio(resultado: Resultado) -> list[dict[str, object]]:
    if not resultado.candidatos:
        return [{"arquivo": resultado.arquivo, "pagina": "", "metodo_extracao": resultado.metodo,
                 "conteudo_original": "", "conteudo_higienizado": "", "quantidade_caracteres": 0,
                 "tipo_caracteres": "", "formato": resultado.formato, "classificacao": resultado.status,
                 "validacao": "", "status_documento": resultado.status_documento, "contexto": "", "observacao": resultado.observacao,
                 "tipo_identificador": "", "estrutura_reconhecida": "", "evidencias_validacao": "[]",
                 "verificacoes_validacao": "[]", "motivos_validacao": "[]", "versao_regra": "",
                 "conteudo_reconstruido": "", "detalhes_validacao": "{}",
                 "conteudo_normalizado_validacao": "", "comprimento_original": 0, "comprimento_normalizado": 0}]
    linhas = []
    for c in resultado.candidatos:
        row = asdict(c)
        row.update(arquivo=resultado.arquivo, status_documento=resultado.status_documento,
                   quantidade_caracteres=len(c.conteudo_higienizado),
                   comprimento_original=len(c.conteudo_original),
                   comprimento_normalizado=len(c.conteudo_normalizado_validacao),
                   tipo_caracteres="numerico" if c.conteudo_higienizado.isdigit() else "alfanumerico",
                   evidencias_validacao=json.dumps(c.evidencias_validacao, ensure_ascii=False),
                   verificacoes_validacao=json.dumps(c.verificacoes_validacao, ensure_ascii=False),
                   motivos_validacao=json.dumps(c.motivos_validacao, ensure_ascii=False),
                   detalhes_validacao=json.dumps(dict(c.detalhes_validacao), ensure_ascii=False))
        linhas.append({key: row.get(key, "") for key in COLUNAS})
    return linhas


def gerar_relatorio(pasta: Path = PASTA_AMOSTRA, destino: Path = ARQUIVO_CSV) -> dict[str, object]:
    inicio = time.perf_counter()
    arquivos = sorted((p for p in pasta.rglob("*") if p.is_file() and p.suffix.casefold() == ".pdf"), key=lambda p: p.name.casefold())
    resultados = [identificar_codigo(p) for p in arquivos]
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS)
        escritor.writeheader()
        for result in resultados:
            escritor.writerows(_linhas_relatorio(result))
    ativos = [r for r in resultados if r.status != "IGNORADO"]
    todos = [c for r in ativos for c in r.candidatos]
    por_formato: dict[str, int] = {}
    for candidato in todos:
        por_formato[candidato.formato] = por_formato.get(candidato.formato, 0) + 1
    por_tipo: dict[str, int] = {}
    for candidato in todos:
        por_tipo[candidato.tipo_identificador] = por_tipo.get(candidato.tipo_identificador, 0) + 1
    por_estado_documento: dict[str, int] = {}
    for resultado in ativos:
        por_estado_documento[resultado.status_documento] = por_estado_documento.get(resultado.status_documento, 0) + 1
    return {
        "pdfs_encontrados": len(arquivos), "ignorados": len(resultados) - len(ativos), "analisados": len(ativos),
        "documentos_com_candidato": sum(bool(r.candidatos) for r in ativos),
        "candidatos_texto": sum(c.metodo_extracao in ("texto", "ambos") for c in todos),
        "candidatos_imagem": sum(c.metodo_extracao in ("imagem", "ambos") for c in todos),
        "candidatos_ambos": sum(c.metodo_extracao == "ambos" for c in todos),
        "formatos_reconhecidos": sum(c.classificacao == "FORMATO_RECONHECIDO" for c in todos),
        "formatos_desconhecidos": sum(c.classificacao == "FORMATO_DESCONHECIDO" for c in todos),
        "candidatos_validos": sum(c.validacao == "VALIDO" for c in todos),
        "candidatos_invalidos": sum(c.validacao == "INVALIDO" for c in todos),
        "candidatos_inconclusivos": sum(c.validacao == "INCONCLUSIVO" for c in todos),
        "candidatos_nao_aplicaveis": sum(c.validacao == "NAO_APLICAVEL" for c in todos),
        "identificadores_nao_financeiros": sum(c.tipo_identificador in ("CHAVE_FISCAL", "NUMERO_CONTROLE", "URL_CONSULTA") for c in todos),
        "documentos_leitura_inconclusiva": sum(r.status_documento == "LEITURA_INCONCLUSIVA" for r in ativos),
        "candidatos_por_formato": por_formato,
        "candidatos_por_tipo_identificador": por_tipo,
        "documentos_por_estado": por_estado_documento,
        "documentos_multiplos_candidatos": sum(r.quantidade_candidatos > 1 for r in ativos),
        "ambiguos": sum(r.status == "CANDIDATO_AMBIGUO" for r in ativos),
        "sem_candidato": sum(r.status == "NAO_IDENTIFICADO" for r in ativos),
        "erros": sum(r.status == "ERRO_PROCESSAMENTO" for r in ativos),
        "tempo_segundos": round(time.perf_counter() - inicio, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pasta", type=Path, default=PASTA_AMOSTRA, help="Pasta da amostra de PDFs")
    parser.add_argument("--saida", type=Path, default=ARQUIVO_CSV, help="Destino local do CSV")
    args = parser.parse_args()
    print(gerar_relatorio(args.pasta, args.saida))
    print(f"Relatório local: {args.saida}")


if __name__ == "__main__":
    main()
