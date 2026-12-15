"""Inventario documental da amostra (somente leitura, sem classificar).

Para cada PDF registra as evidencias disponiveis para a futura classificacao:
origem do texto (digital ou OCR local) e sua qualidade, codigos encontrados
pelo modulo de leitura/validacao existente, expressoes caracteristicas e as
linhas descritivas do documento.

Nao classifica, nao associa documentos e nao usa o _ESPELHO.
Saida interna (ignorada pelo Git): diagnostico_inventario_documental.csv.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import re
from collections import Counter
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium

from avaliacao_ocr import MIN_CARACTERES_TEXTO_DIGITAL, TESSERACT_PADRAO, _ocr, expressoes_em, normalizar
from leitura_codigo import _ignorar_espelho, identificar_codigo

BASE_DIR = Path(__file__).resolve().parent
ARQUIVO_CSV = BASE_DIR / "diagnostico_inventario_documental.csv"
PASTA_PADRAO = BASE_DIR / "amostra"
DPI_OCR = 300

# Faixas preliminares calibradas em relatorio_avaliacao_ocr.md (secao 10.5).
CONF_UTILIZAVEL = 90.0
CONF_CONFERIR = 85.0

# Camada de texto ilegivel (14/12/2026, KAN-218): alguns scanners gravam uma camada
# de texto que existe mas nao se le. Essas paginas tambem passam pelo OCR, e o
# texto do OCR e SOMADO ao original (substituir perdia valores ainda legiveis).
# As confiancas desse OCR nao entram na qualidade_ocr: o texto base segue digital.
ORIGEM_DIGITAL_COM_OCR = "digital_ocr"
_TOKEN_BEM_FORMADO = re.compile(r"[A-Za-zÀ-ú]{2,}[.,:;]?|[\d.,/:-]+")
_PALAVRAS_COMUNS = re.compile(
    r"\b(de|da|do|e|a|o|valor|data|nota|fiscal|total|cnpj|pagamento|banco|conta|ltda|emissao|vencimento)\b",
    re.IGNORECASE)
MIN_TOKENS_CAMADA = 15
MIN_PROPORCAO_BEM_FORMADOS = 0.5
MIN_PALAVRAS_COMUNS = 3


def camada_ilegivel(texto: str) -> bool:
    """Texto digital que existe mas nao se le (ex.: camada de texto ruim do scanner)."""
    tokens = texto.split()
    if len(tokens) < MIN_TOKENS_CAMADA:
        return False
    bons = sum(1 for t in tokens if _TOKEN_BEM_FORMADO.fullmatch(t))
    return bons / len(tokens) < MIN_PROPORCAO_BEM_FORMADOS or len(_PALAVRAS_COMUNS.findall(texto)) < MIN_PALAVRAS_COMUNS

# Termos que costumam compor a descricao do tipo do documento. Servem apenas
# para selecionar linhas a inspecionar; nao determinam o tipo.
TERMOS_DESCRITIVOS = re.compile(
    r"recibo|ferias|13|decimo|salario|comprovante|transferencia|\bpix\b|\bted\b|\bdoc\b|"
    r"pagamento|boleto|nota fiscal|danfe|nf-?e|ct-?e|darf|\bgps\b|\bdas\b|guia|tributo|"
    r"fatura|duplicata|aviso|demonstrativo|extrato|recolhimento"
)
MAX_LINHAS_INICIAIS = 3
MAX_LINHAS_DESCRITIVAS = 6
MAX_CARACTERES_LINHA = 120


@dataclass
class ItemInventario:
    id_documento: str
    arquivo: str
    paginas: int
    paginas_texto_digital: int
    paginas_ocr: int
    paginas_sem_texto: int
    origem_texto: str
    ocr_conf_minima: float | None
    qualidade_ocr: str
    codigos_validos: str
    codigos_outros: str
    status_leitura_codigos: str
    expressoes: str
    linhas_iniciais: str
    linhas_descritivas: str
    erro: str = ""
    caminho_relativo: str = ""
    lote: str = ""
    sha256: str = ""
    duplicata_de: str = ""


def faixa_qualidade_ocr(conf_minima: float | None) -> str:
    """Faixa preliminar da pior pagina com OCR do documento."""
    if conf_minima is None:
        return "SEM_OCR"
    if conf_minima >= CONF_UTILIZAVEL:
        return "UTILIZAVEL"
    if conf_minima >= CONF_CONFERIR:
        return "CONFERIR_CAMPOS"
    return "NAO_CONFIAVEL"


def origem_do_texto(digitais: int, ocr: int, sem_texto: int) -> str:
    origens = [nome for nome, qtd in (("digital", digitais), ("ocr", ocr), ("sem_texto", sem_texto)) if qtd]
    return "+".join(origens) or "sem_paginas"


def _linhas(texto: str) -> list[str]:
    return [re.sub(r"\s+", " ", linha).strip()[:MAX_CARACTERES_LINHA] for linha in texto.splitlines() if linha.strip()]


def linhas_iniciais(texto: str) -> list[str]:
    return _linhas(texto)[:MAX_LINHAS_INICIAIS]


def linhas_descritivas(texto: str) -> list[str]:
    """Linhas com termos descritivos, na ordem do documento, sem repeticao."""
    vistas: set[str] = set()
    selecionadas: list[str] = []
    for linha in _linhas(texto):
        chave = normalizar(linha)
        if chave in vistas or not TERMOS_DESCRITIVOS.search(chave):
            continue
        vistas.add(chave)
        selecionadas.append(linha)
        if len(selecionadas) == MAX_LINHAS_DESCRITIVAS:
            break
    return selecionadas


def resumir_codigos(candidatos) -> tuple[str, str]:
    """Conta tipos de identificador validos e os demais, sem expor o conteudo."""
    validos: Counter[str] = Counter()
    outros: Counter[str] = Counter()
    for candidato in candidatos:
        tipo = candidato.tipo_identificador or "SEM_TIPO"
        if candidato.validacao == "VALIDO":
            validos[tipo] += 1
        else:
            outros[f"{tipo}/{candidato.validacao or 'SEM_VALIDACAO'}"] += 1
    formatar = lambda contagem: ";".join(f"{k}:{v}" for k, v in sorted(contagem.items()))  # noqa: E731
    return formatar(validos), formatar(outros)


def textos_por_pagina(caminho: Path, tesseract: Path | None) -> tuple[list[str], list[str], list[float]]:
    """Devolve texto e origem de cada pagina e as confiancas do OCR usado."""
    with pdfplumber.open(caminho) as pdf:
        digitais = [pagina.extract_text() or "" for pagina in pdf.pages]
    textos, origens, confiancas = [], [], []
    documento = pdfium.PdfDocument(str(caminho)) if tesseract else None
    try:
        for indice, digital in enumerate(digitais):
            if len(re.sub(r"\s", "", digital)) >= MIN_CARACTERES_TEXTO_DIGITAL:
                if documento is not None and camada_ilegivel(digital):
                    imagem = documento[indice].render(scale=DPI_OCR / 72).to_pil().convert("L")
                    textos.append(digital + "\n" + _ocr(tesseract, imagem)[0])
                    origens.append(ORIGEM_DIGITAL_COM_OCR)
                    continue
                textos.append(digital)
                origens.append("digital")
            elif documento is not None:
                imagem = documento[indice].render(scale=DPI_OCR / 72).to_pil().convert("L")
                texto, conf_palavras = _ocr(tesseract, imagem)
                textos.append(texto)
                origens.append("ocr")
                confiancas.append(sum(conf_palavras) / len(conf_palavras) if conf_palavras else 0.0)
            else:
                textos.append("")
                origens.append("sem_texto")
    finally:
        if documento is not None:
            documento.close()
    return textos, origens, confiancas


def _textos_com_cache(caminho: Path, tesseract: Path | None, sha256: str) -> tuple[list[str], list[str], list[float]]:
    """Le o texto do cache (textos_cache/<sha256>.json) ou faz a leitura/OCR e grava o cache.

    Assim o OCR e feito uma unica vez: cache_textos.py e as proximas execucoes reaproveitam."""
    from cache_textos import gravar_cache, ler_cache  # import local: cache_textos importa este modulo
    cache = ler_cache(sha256) if sha256 else None
    if cache is not None:
        return cache["textos"], cache["origens"], cache["confiancas_ocr"]
    textos, origens, confiancas = textos_por_pagina(caminho, tesseract)
    if sha256 and tesseract is not None:
        gravar_cache(sha256, textos, origens, confiancas)
    return textos, origens, confiancas


def inventariar(caminho: Path, id_documento: str, tesseract: Path | None, sha256: str = "") -> ItemInventario:
    try:
        textos, origens, confiancas = _textos_com_cache(caminho, tesseract, sha256)
        resultado_codigos = identificar_codigo(caminho)
    except Exception as erro:  # um PDF problematico nao deve interromper o inventario
        return ItemInventario(id_documento, caminho.name, 0, 0, 0, 0, "erro", None, "SEM_OCR", "", "", "", "", "", "",
                              erro=str(erro)[:200])
    texto_total = "\n".join(textos)
    conf_minima = round(min(confiancas), 1) if confiancas else None
    validos, outros = resumir_codigos(resultado_codigos.candidatos)
    contagem = Counter(origens)
    return ItemInventario(
        id_documento=id_documento,
        arquivo=caminho.name,
        paginas=len(textos),
        paginas_texto_digital=contagem["digital"] + contagem[ORIGEM_DIGITAL_COM_OCR],
        paginas_ocr=contagem["ocr"],
        paginas_sem_texto=contagem["sem_texto"],
        origem_texto=origem_do_texto(contagem["digital"] + contagem[ORIGEM_DIGITAL_COM_OCR], contagem["ocr"],
                                     contagem["sem_texto"]),
        ocr_conf_minima=conf_minima,
        qualidade_ocr=faixa_qualidade_ocr(conf_minima),
        codigos_validos=validos,
        codigos_outros=outros,
        status_leitura_codigos=resultado_codigos.status_documento,
        expressoes=";".join(expressoes_em(texto_total)),
        linhas_iniciais=" | ".join(linhas_iniciais(textos[0] if textos else "")),
        linhas_descritivas=" | ".join(linhas_descritivas(texto_total)),
    )


def sha256_arquivo(caminho: Path) -> str:
    """Hash do conteudo, so leitura; identifica copias identicas em pastas diferentes."""
    resumo = hashlib.sha256()
    with caminho.open("rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1 << 20), b""):
            resumo.update(bloco)
    return resumo.hexdigest()


PASTA_SAIDA_PADRAO = "_RENOMEADOS"   # saida do fluxo dentro da pasta do mes


def em_pasta_de_saida(arquivo: Path, pasta: Path) -> bool:
    """Arquivo dentro de uma subpasta gerada pelo fluxo (_RENOMEADOS, _REVISAO...): nao e entrada."""
    return any(parte.startswith("_") for parte in arquivo.relative_to(pasta).parts[:-1])


def listar_pdfs(pasta: Path) -> list[Path]:
    """PDFs ativos (sem _ESPELHO nem subpastas de saida '_...'), em ordem estavel pelo caminho relativo."""
    return sorted(
        (p for p in pasta.rglob("*") if p.is_file() and p.suffix.casefold() == ".pdf" and not _ignorar_espelho(p)
         and not em_pasta_de_saida(p, pasta)),
        key=lambda p: p.relative_to(pasta).as_posix().casefold(),
    )


def executar(pasta: Path, destino: Path, tesseract: Path | None) -> list[ItemInventario]:
    arquivos = listar_pdfs(pasta)
    largura = max(2, len(str(len(arquivos))))
    primeiro_por_hash: dict[str, ItemInventario] = {}
    itens = []
    with destino.open("w", newline="", encoding="utf-8-sig") as saida:
        escritor = csv.DictWriter(saida, fieldnames=list(ItemInventario.__dataclass_fields__))
        escritor.writeheader()
        for indice, caminho in enumerate(arquivos, start=1):
            id_documento = f"D{indice:0{largura}d}"
            relativo = caminho.relative_to(pasta)
            origem = {"caminho_relativo": relativo.as_posix(), "lote": relativo.parent.as_posix()}
            try:
                hash_conteudo = sha256_arquivo(caminho)
            except OSError as erro:
                hash_conteudo = ""
                item = ItemInventario(id_documento, caminho.name, 0, 0, 0, 0, "erro", None, "SEM_OCR",
                                      "", "", "", "", "", "", erro=f"leitura: {erro}"[:200], **origem)
            if hash_conteudo and hash_conteudo in primeiro_por_hash:
                # Copia identica: reaproveita as evidencias, sem reprocessar.
                original = primeiro_por_hash[hash_conteudo]
                item = replace(original, id_documento=id_documento, arquivo=caminho.name, sha256=hash_conteudo,
                               duplicata_de=original.id_documento, **origem)
            elif hash_conteudo:
                item = replace(inventariar(caminho, id_documento, tesseract, hash_conteudo), sha256=hash_conteudo, **origem)
                primeiro_por_hash[hash_conteudo] = item
            itens.append(item)
            escritor.writerow(asdict(item))
            saida.flush()
            marca = f"copia de {item.duplicata_de}" if item.duplicata_de else item.origem_texto
            print(f"{id_documento}/{len(arquivos)}: {marca} {item.erro}", flush=True)
    return itens

def main() -> None:
    parser = argparse.ArgumentParser(description="Inventario documental da amostra (sem classificar)")
    parser.add_argument("--pasta", type=Path, default=PASTA_PADRAO)
    parser.add_argument("--saida", type=Path, default=ARQUIVO_CSV)
    parser.add_argument("--tesseract", type=Path, default=Path(os.environ.get("TESSERACT_CMD", TESSERACT_PADRAO)))
    parser.add_argument("--sem-ocr", action="store_true", help="Nao usar OCR em paginas sem texto digital")
    args = parser.parse_args()
    tesseract = None if args.sem_ocr else args.tesseract
    if tesseract is not None and not tesseract.is_file():
        raise SystemExit(f"tesseract.exe nao encontrado em {tesseract}; use --tesseract, TESSERACT_CMD ou --sem-ocr")
    itens = executar(args.pasta, args.saida, tesseract)
    print(f"{len(itens)} documentos inventariados em {args.saida}")


if __name__ == "__main__":
    main()
