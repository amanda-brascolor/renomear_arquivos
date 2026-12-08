"""Validadores estruturais independentes da extração de candidatos.

Os resultados atestam somente consistência estrutural. Não confirmam existência,
titularidade, vigência ou pagamento de cobranças.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, replace
from urllib.parse import urlsplit


VERSAO_REGRA = "1.0"
SEPARADORES_NUMERICOS = frozenset(" .-/\t\r\n")
UFS_VALIDAS = frozenset({
    "11", "12", "13", "14", "15", "16", "17", "21", "22", "23", "24",
    "25", "26", "27", "28", "29", "31", "32", "33", "35", "41", "42",
    "43", "50", "51", "52", "53",
})
MODELOS_DFE = frozenset({"55", "57", "58", "65", "67"})
SEGMENTOS_ARRECADACAO = frozenset("12345679")


@dataclass(frozen=True)
class ResultadoValidacao:
    formato: str
    tipo_identificador: str
    status_validacao: str
    estrutura_reconhecida: bool
    evidencias: tuple[str, ...] = ()
    verificacoes: tuple[str, ...] = ()
    motivos: tuple[str, ...] = ()
    versao_regra: str = VERSAO_REGRA
    conteudo_original: str = ""
    conteudo_normalizado: str = ""
    conteudo_reconstruido: str = ""
    detalhes: tuple[tuple[str, str], ...] = ()

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def normalizar_numerico(valor: str) -> tuple[str | None, str | None]:
    """Aceita somente dígitos e separadores de apresentação explicitados."""
    if not isinstance(valor, str) or not valor:
        return None, "Conteúdo vazio ou não textual"
    if any(ch not in "0123456789" and ch not in SEPARADORES_NUMERICOS for ch in valor):
        return None, "Há caracteres fora dos dígitos e separadores permitidos"
    return "".join(ch for ch in valor if ch.isdigit()), None


def dv_mod10(numero: str) -> str:
    total = 0
    peso = 2
    for caractere in reversed(numero):
        produto = int(caractere) * peso
        total += produto // 10 + produto % 10
        peso = 1 if peso == 2 else 2
    resto = total % 10
    return str((10 - resto) % 10)


def dv_mod11_arrecadacao(numero: str) -> str:
    total = 0
    peso = 2
    for caractere in reversed(numero):
        total += int(caractere) * peso
        peso = 2 if peso == 9 else peso + 1
    resto = total % 11
    if resto in (0, 1):
        return "0"
    if resto == 10:
        return "1"
    return str(11 - resto)


def dv_mod11_boleto(numero: str) -> str:
    """DV geral bancário, módulo 11 com redutor documentado em leiautes bancários."""
    total = 0
    peso = 2
    for caractere in reversed(numero):
        total += int(caractere) * peso
        peso = 2 if peso == 9 else peso + 1
    dv = 11 - (total % 11)
    return "1" if dv in (0, 10, 11) else str(dv)


def dv_mod11_dfe(numero: str) -> str:
    total = 0
    peso = 2
    for caractere in reversed(numero):
        total += int(caractere) * peso
        peso = 2 if peso == 9 else peso + 1
    resto = total % 11
    return "0" if resto in (0, 1) else str(11 - resto)


def _resultado(
    original: str, normalizado: str, formato: str, tipo: str, status: str,
    reconhecida: bool, evidencias: list[str], verificacoes: list[str],
    motivos: list[str], reconstruido: str = "", detalhes: dict[str, str] | None = None,
) -> ResultadoValidacao:
    return ResultadoValidacao(
        formato, tipo, status, reconhecida, tuple(evidencias), tuple(verificacoes),
        tuple(motivos), VERSAO_REGRA, original, normalizado, reconstruido,
        tuple(sorted((detalhes or {}).items())),
    )


def validar_arrecadacao_44(valor: str) -> ResultadoValidacao:
    normalizado, erro = normalizar_numerico(valor)
    if erro:
        return _resultado(valor, "", "ARRECADACAO_44", "CODIGO_PAGAMENTO", "INCONCLUSIVO", False,
                          [], ["caracteres e comprimento"], [erro])
    assert normalizado is not None
    if len(normalizado) != 44:
        return _resultado(valor, normalizado, "ARRECADACAO_44", "CODIGO_PAGAMENTO", "NAO_APLICAVEL", False,
                          [], ["comprimento"], ["O candidato não tem 44 posições"])
    produto, segmento, identificador = normalizado[:3]
    evidencias = ["Comprimento de 44 posições", f"Produto observado: {produto}"]
    verificacoes = ["comprimento", "conteúdo numérico", "produto", "segmento", "identificador de valor/referência", "DV geral"]
    if produto != "8":
        return _resultado(valor, normalizado, "FORMATO_44_DESCONHECIDO", "IDENTIFICADOR_DESCONHECIDO",
                          "NAO_APLICAVEL", False, evidencias, verificacoes, ["Produto diferente de 8"])
    if segmento not in SEGMENTOS_ARRECADACAO:
        return _resultado(valor, normalizado, "ARRECADACAO_44", "CODIGO_PAGAMENTO", "INCONCLUSIVO", True,
                          evidencias, verificacoes, ["Segmento sem regra reconhecida nesta versão"])
    if identificador not in "6789":
        return _resultado(valor, normalizado, "ARRECADACAO_44", "CODIGO_PAGAMENTO", "INCONCLUSIVO", True,
                          evidencias, verificacoes, ["Identificador de valor/referência sem algoritmo documentado"])
    base = normalizado[:3] + normalizado[4:]
    algoritmo = dv_mod10 if identificador in "67" else dv_mod11_arrecadacao
    calculado = algoritmo(base)
    valido = calculado == normalizado[3]
    evidencias += [f"Segmento reconhecido: {segmento}", f"Identificador de valor: {identificador}"]
    motivo = [] if valido else ["DV geral não confere"]
    return _resultado(valor, normalizado, "ARRECADACAO_44", "CODIGO_PAGAMENTO",
                      "VALIDO" if valido else "INVALIDO", True, evidencias, verificacoes, motivo,
                      detalhes={"algoritmo_dv_geral": "MODULO_10" if identificador in "67" else "MODULO_11",
                                "dv_informado": normalizado[3], "dv_calculado": calculado,
                                "segmento": segmento, "identificador_valor": identificador})


def validar_arrecadacao_48(valor: str) -> ResultadoValidacao:
    normalizado, erro = normalizar_numerico(valor)
    if erro:
        return _resultado(valor, "", "ARRECADACAO_48", "CODIGO_PAGAMENTO", "INCONCLUSIVO", False,
                          [], ["caracteres e comprimento"], [erro])
    assert normalizado is not None
    if len(normalizado) != 48:
        return _resultado(valor, normalizado, "ARRECADACAO_48", "CODIGO_PAGAMENTO", "NAO_APLICAVEL", False,
                          [], ["comprimento"], ["O candidato não tem 48 posições"])
    grupos = [normalizado[i:i + 12] for i in range(0, 48, 12)]
    reconstruido = "".join(grupo[:11] for grupo in grupos)
    produto, segmento, identificador = reconstruido[:3]
    evidencias = ["Quatro grupos de 12 posições", f"Produto observado: {produto}"]
    verificacoes = ["comprimento", "conteúdo numérico", "DV dos quatro grupos", "produto", "segmento", "identificador", "DV geral"]
    if produto != "8":
        return _resultado(valor, normalizado, "FORMATO_48_DESCONHECIDO", "IDENTIFICADOR_DESCONHECIDO",
                          "NAO_APLICAVEL", False, evidencias, verificacoes, ["Produto diferente de 8"], reconstruido)
    if segmento not in SEGMENTOS_ARRECADACAO:
        return _resultado(valor, normalizado, "ARRECADACAO_48", "CODIGO_PAGAMENTO", "INCONCLUSIVO", True,
                          evidencias, verificacoes, ["Segmento sem regra reconhecida nesta versão"], reconstruido)
    if identificador not in "6789":
        return _resultado(valor, normalizado, "ARRECADACAO_48", "CODIGO_PAGAMENTO", "INCONCLUSIVO", True,
                          evidencias, verificacoes, ["Identificador sem algoritmo de DV documentado"], reconstruido)
    algoritmo = dv_mod10 if identificador in "67" else dv_mod11_arrecadacao
    dvs_grupos = []
    for indice, grupo in enumerate(grupos, 1):
        calculado = algoritmo(grupo[:11])
        informado = grupo[11]
        dvs_grupos.append((calculado, informado, calculado == informado))
        evidencias.append(f"DV de apresentação do grupo {indice}: {'válido' if calculado == informado else 'inválido'}")
    base = reconstruido[:3] + reconstruido[4:]
    dv_geral = algoritmo(base)
    geral_valido = dv_geral == reconstruido[3]
    evidencias.append(f"DV geral: {'válido' if geral_valido else 'inválido'}")
    falhas = [f"DV de apresentação do grupo {i} não confere" for i, (_, _, ok) in enumerate(dvs_grupos, 1) if not ok]
    if not geral_valido:
        falhas.append("DV geral não confere")
    status = "VALIDO" if not falhas else "INVALIDO"
    detalhes = {f"dv_grupo_{i}": f"informado={info};calculado={calc};valido={ok}"
                for i, (calc, info, ok) in enumerate(dvs_grupos, 1)}
    detalhes.update(algoritmo_dv="MODULO_10" if identificador in "67" else "MODULO_11",
                    dv_geral_informado=reconstruido[3], dv_geral_calculado=dv_geral,
                    segmento=segmento, identificador_valor=identificador)
    return _resultado(valor, normalizado, "ARRECADACAO_48", "CODIGO_PAGAMENTO", status, True,
                      evidencias, verificacoes, falhas, reconstruido, detalhes)


def validar_boleto_47(valor: str) -> ResultadoValidacao:
    normalizado, erro = normalizar_numerico(valor)
    if erro:
        return _resultado(valor, "", "BOLETO_BANCARIO_47", "CODIGO_PAGAMENTO", "INCONCLUSIVO", False,
                          [], ["caracteres e comprimento"], [erro])
    assert normalizado is not None
    if len(normalizado) != 47:
        return _resultado(valor, normalizado, "BOLETO_BANCARIO_47", "CODIGO_PAGAMENTO", "NAO_APLICAVEL", False,
                          [], ["comprimento"], ["O candidato não tem 47 posições"])
    campo1, campo2, campo3 = normalizado[:10], normalizado[10:21], normalizado[21:32]
    dv_geral, campo_final = normalizado[32], normalizado[33:]
    campos = (campo1, campo2, campo3)
    campos_ok = tuple(dv_mod10(campo[:-1]) == campo[-1] for campo in campos)
    codigo = campo1[:4] + dv_geral + campo_final + campo1[4:9] + campo2[:10] + campo3[:10]
    dv_calculado = dv_mod11_boleto(codigo[:4] + codigo[5:])
    geral_ok = dv_calculado == dv_geral
    campos_estruturais_ok = codigo[3] == "9" and codigo[:3].isdigit()
    falhas = [f"DV do campo {i} não confere" for i, ok in enumerate(campos_ok, 1) if not ok]
    if not geral_ok:
        falhas.append("DV geral módulo 11 não confere")
    if not campos_estruturais_ok:
        falhas.append("Campos bancários/moeda não correspondem à estrutura bancária adotada")
    status = "VALIDO" if not falhas else "INVALIDO"
    return _resultado(valor, normalizado, "BOLETO_BANCARIO_47", "CODIGO_PAGAMENTO", status, True,
                      ["47 posições", "campos de linha digitável"],
                      ["comprimento", "numérico", "três DVs locais módulo 10", "reconstrução de 44 posições",
                       "DV geral módulo 11", "indicador de moeda"], falhas, codigo,
                      {f"dv_campo_{i}": str(ok) for i, ok in enumerate(campos_ok, 1)} |
                      {"dv_geral_informado": dv_geral, "dv_geral_calculado": dv_calculado,
                       "codigo_banco": codigo[:3], "moeda": codigo[3],
                       "fator_valor_preservados": codigo[5:19]})


def validar_boleto_44(valor: str) -> ResultadoValidacao:
    normalizado, erro = normalizar_numerico(valor)
    if erro or normalizado is None:
        return _resultado(valor, normalizado or "", "BOLETO_BANCARIO_44", "CODIGO_PAGAMENTO", "INCONCLUSIVO", False,
                          [], ["comprimento", "conteúdo numérico"], [erro or "O candidato não tem 44 posições"])
    if len(normalizado) != 44:
        return _resultado(valor, normalizado, "BOLETO_BANCARIO_44", "CODIGO_PAGAMENTO", "NAO_APLICAVEL", False,
                          [], ["comprimento"], ["O candidato não tem 44 posições"])
    if normalizado[3] != "9":
        return _resultado(valor, normalizado, "BOLETO_BANCARIO_44", "CODIGO_PAGAMENTO", "NAO_APLICAVEL", False,
                          [], ["indicador de moeda"], ["Indicador de moeda não corresponde ao boleto bancário"])
    dv_calculado = dv_mod11_boleto(normalizado[:4] + normalizado[5:])
    valido = dv_calculado == normalizado[4]
    return _resultado(valor, normalizado, "BOLETO_BANCARIO_44", "CODIGO_PAGAMENTO",
                      "VALIDO" if valido else "INVALIDO", True,
                      ["Indicador de moeda bancária", f"Código bancário: {normalizado[:3]}"],
                      ["comprimento", "numérico", "DV geral módulo 11"],
                      [] if valido else ["DV geral não confere"],
                      detalhes={"codigo_banco": normalizado[:3], "moeda": normalizado[3],
                                "dv_informado": normalizado[4], "dv_calculado": dv_calculado,
                                "fator_valor_preservados": normalizado[5:19]})


def validar_chave_dfe(valor: str) -> ResultadoValidacao:
    normalizado, erro = normalizar_numerico(valor)
    if erro or normalizado is None:
        return _resultado(valor, normalizado or "", "CHAVE_DFE_44", "CHAVE_FISCAL", "INCONCLUSIVO", False,
                          [], ["comprimento", "conteúdo numérico"], [erro or "A chave não tem 44 posições"])
    if len(normalizado) != 44:
        return _resultado(valor, normalizado, "CHAVE_DFE_44", "CHAVE_FISCAL", "NAO_APLICAVEL", False,
                          [], ["comprimento"], ["A chave não tem 44 posições"])
    campos = {
        "uf": normalizado[:2], "aamm": normalizado[2:6], "identificador_emitente": normalizado[6:20],
        "modelo": normalizado[20:22], "serie": normalizado[22:25], "numero": normalizado[25:34],
        "forma_emissao": normalizado[34], "codigo_numerico": normalizado[35:43], "dv": normalizado[43],
    }
    falhas = []
    if campos["uf"] not in UFS_VALIDAS:
        falhas.append("Código UF não reconhecido")
    if not ("01" <= campos["aamm"][2:] <= "12"):
        falhas.append("Mês de emissão fora de 01 a 12")
    if campos["modelo"] not in MODELOS_DFE:
        falhas.append("Modelo fiscal fora dos modelos implementados")
    dv_calculado = dv_mod11_dfe(normalizado[:43])
    dv_ok = dv_calculado == campos["dv"]
    if not dv_ok:
        falhas.append("DV de acesso módulo 11 não confere")
    reconhecida = campos["uf"] in UFS_VALIDAS and campos["modelo"] in MODELOS_DFE
    return _resultado(valor, normalizado, "CHAVE_DFE_44", "CHAVE_FISCAL",
                      "VALIDO" if reconhecida and not falhas else ("INVALIDO" if reconhecida else "INCONCLUSIVO"),
                      reconhecida, ["Campos posicionais de chave DFe"],
                      ["comprimento", "numérico", "UF", "AAMM", "modelo", "DV módulo 11"],
                      falhas, detalhes=campos | {"dv_calculado": dv_calculado})


def parse_tlv(payload: str) -> tuple[dict[str, str], str | None]:
    campos: dict[str, str] = {}
    indice = 0
    while indice < len(payload):
        if indice + 4 > len(payload) or not payload[indice:indice + 4].isdigit():
            return campos, "Cabeçalho TLV incompleto ou não numérico"
        tag = payload[indice:indice + 2]
        tamanho = int(payload[indice + 2:indice + 4])
        inicio = indice + 4
        fim = inicio + tamanho
        if fim > len(payload):
            return campos, f"Comprimento TLV excede payload na tag {tag}"
        if tag in campos:
            return campos, f"Tag TLV duplicada: {tag}"
        campos[tag] = payload[inicio:fim]
        indice = fim
    return campos, None


def crc16_ccitt_false(texto: str) -> str:
    crc = 0xFFFF
    for byte in texto.encode("utf-8"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def _url_sintaticamente_valida(valor: str) -> bool:
    if not valor or any(ch.isspace() for ch in valor):
        return False
    partes = urlsplit(valor if "://" in valor else "https://" + valor)
    return bool(partes.hostname) and not partes.username and not partes.password


def _gui_pix_valido(valor: str) -> bool:
    """Compara o GUI estrutural do Pix por igualdade, normalizando somente sua caixa."""
    return valor.casefold() == "br.gov.bcb.pix"


def _validar_qr_payload(payload: str) -> ResultadoValidacao:
    if re.match(r"https?://", payload, re.I):
        host = (urlsplit(payload).hostname or "").casefold()
        if _url_sintaticamente_valida(payload) and (host == "nfe.fazenda.sp.gov.br" or host.endswith(".nfe.fazenda.sp.gov.br")):
            return _resultado(payload, payload, "QR_URL_CONSULTA", "URL_CONSULTA", "VALIDO", True,
                              ["URL em domínio de consulta NF-e paulista"], ["sintaxe de URL", "domínio permitido"], [])
        return _resultado(payload, payload, "QR_CODE_URL", "IDENTIFICADOR_DESCONHECIDO", "INCONCLUSIVO", True,
                          ["Payload é URL; nenhum acesso foi realizado"], ["sintaxe de URL"],
                          ["Domínio não classificado"] if _url_sintaticamente_valida(payload) else ["URL malformada"])
    raiz, erro = parse_tlv(payload)
    if erro:
        return _resultado(payload, payload, "QR_CODE_DESCONHECIDO", "IDENTIFICADOR_DESCONHECIDO", "INCONCLUSIVO",
                          False, [], ["parse TLV"], [erro])
    if not raiz:
        return _resultado(payload, payload, "QR_CODE_DESCONHECIDO", "IDENTIFICADOR_DESCONHECIDO", "INCONCLUSIVO",
                          False, [], ["parse TLV"], ["Payload vazio"])
    pix_template = None
    pix_tag = None
    nested_error = None
    for tag, valor in raiz.items():
        if tag.isdigit() and 26 <= int(tag) <= 51:
            subcampos, nested_error = parse_tlv(valor)
            if nested_error:
                break
            if _gui_pix_valido(subcampos.get("00", "")):
                pix_template, pix_tag = subcampos, tag
                break
    if nested_error:
        return _resultado(payload, payload, "QR_CODE_DESCONHECIDO", "IDENTIFICADOR_DESCONHECIDO", "INCONCLUSIVO",
                          False, [], ["parse do template de conta"], [nested_error])
    if pix_template is None:
        url = next((value for value in raiz.values() if re.match(r"https?://", value, re.I)), "")
        host = (urlsplit(url).hostname or "").casefold() if url else ""
        if host == "nfe.fazenda.sp.gov.br" or host.endswith(".nfe.fazenda.sp.gov.br"):
            return _resultado(payload, payload, "QR_URL_CONSULTA", "URL_CONSULTA", "VALIDO", True,
                              ["URL em domínio de consulta NF-e paulista"], ["parse TLV", "sintaxe de URL", "domínio permitido"], [])
        if url and _url_sintaticamente_valida(url):
            return _resultado(payload, payload, "QR_CODE_URL", "IDENTIFICADOR_DESCONHECIDO", "INCONCLUSIVO", True,
                              ["Campo contém URL; domínio não classificado"], ["parse TLV", "sintaxe de URL"],
                              ["Sem regra de domínio para classificar como consulta"])
        return _resultado(payload, payload, "QR_CODE_DESCONHECIDO", "IDENTIFICADOR_DESCONHECIDO", "INCONCLUSIVO",
                          True, ["Payload TLV válido sem GUI Pix reconhecida"], ["parse TLV", "GUI"],
                          ["GUI Pix não encontrada"])

    obrigatorias = {"00": "01", "52": None, "53": None, "58": None, "59": None, "60": None, "62": None, "63": None}
    ausentes = [tag for tag in obrigatorias if tag not in raiz]
    if ausentes:
        return _resultado(payload, payload, "QR_PIX", "QR_PIX", "INVALIDO", True,
                          [f"GUI Pix em template {pix_tag}"], ["parse TLV", "GUI", "campos obrigatórios"],
                          ["Tags obrigatórias ausentes: " + ",".join(ausentes)])
    if raiz["00"] != "01":
        return _resultado(payload, payload, "QR_PIX", "QR_PIX", "INVALIDO", True,
                          ["GUI Pix reconhecida"], ["versão do payload"], ["Formato de payload não suportado"])
    campos_adicionais, erro_adicional = parse_tlv(raiz["62"])
    if erro_adicional or not campos_adicionais:
        return _resultado(payload, payload, "QR_PIX", "QR_PIX", "INVALIDO", True,
                          ["GUI Pix reconhecida"], ["TLV do campo adicional 62"],
                          [erro_adicional or "Campo adicional 62 sem subcampo"])
    modo = raiz.get("01", "11")
    if modo not in {"11", "12"}:
        return _resultado(payload, payload, "QR_PIX", "QR_PIX", "INCONCLUSIVO", True,
                          ["GUI Pix reconhecida"], ["modo de iniciação"], ["Modo Pix fora do suporte atual"])
    if raiz["53"] != "986" or raiz["58"] != "BR":
        return _resultado(payload, payload, "QR_PIX", "QR_PIX", "INVALIDO", True,
                          ["GUI Pix reconhecida"], ["moeda", "país"], ["Moeda/país não correspondem ao BR Code Pix"])
    location = pix_template.get("25", "") if modo == "12" else ""
    pix_key = pix_template.get("01", "") if modo == "11" else ""
    if modo == "12" and not _url_sintaticamente_valida(location):
        return _resultado(payload, payload, "QR_PIX_DINAMICO", "QR_PIX", "INVALIDO", True,
                          ["GUI Pix reconhecida", "Point of Initiation Method dinâmico"],
                          ["TLV", "GUI", "URL dinâmica", "CRC16"], ["Location dinâmica inválida"],
                          detalhes={"location": location})
    if modo == "11" and not pix_key:
        return _resultado(payload, payload, "QR_PIX_ESTATICO", "QR_PIX", "INVALIDO", True,
                          ["GUI Pix reconhecida"], ["TLV", "chave Pix", "CRC16"], ["Chave Pix ausente"])
    crc_tag = raiz["63"]
    crc_input = payload[:payload.rfind("6304") + 4] if payload.endswith("6304" + crc_tag) else ""
    crc_calc = crc16_ccitt_false(crc_input) if crc_input else ""
    crc_ok = len(crc_tag) == 4 and crc_tag.upper() == crc_calc
    if not crc_ok:
        return _resultado(payload, payload, "QR_PIX_DINAMICO" if modo == "12" else "QR_PIX_ESTATICO", "QR_PIX",
                          "INVALIDO", True, ["GUI Pix reconhecida"], ["TLV", "GUI", "CRC16/CCITT-FALSE"],
                          ["CRC informado não confere"], detalhes={"crc_informado": crc_tag, "crc_calculado": crc_calc,
                                                                   "modo": "DINAMICO" if modo == "12" else "ESTATICO",
                                                                   "template_pix": pix_tag,
                                                                   "location": location})
    return _resultado(payload, payload, "QR_PIX_DINAMICO" if modo == "12" else "QR_PIX_ESTATICO", "QR_PIX",
                      "VALIDO", True, ["GUI br.gov.bcb.pix", "BR Code EMV", "CRC16 válido"],
                      ["TLV", "GUI", "modo", "campos obrigatórios", "CRC16/CCITT-FALSE"], [],
                      detalhes={"modo": "DINAMICO" if modo == "12" else "ESTATICO",
                                "template_pix": pix_tag, "location": location})


def validar_qr(payload: str) -> ResultadoValidacao:
    """Valida o payload, permitindo somente remover BOM UTF-8 inicial de transporte."""
    normalizado = payload.removeprefix("\ufeff")
    resultado = _validar_qr_payload(normalizado)
    return replace(resultado, conteudo_original=payload, conteudo_normalizado=normalizado)


def validar_candidato(valor: str, *, contexto: str = "", simbologia: str = "",
                      metodo: str = "", formato_preliminar: str = "") -> ResultadoValidacao:
    """Despacha cada candidato para validação específica sem eliminar evidências."""
    simbolo = simbologia.casefold().replace("_", "").replace("-", "").replace(" ", "")
    if "qr" in simbolo or "qrcode" in simbolo:
        return validar_qr(valor)
    if "code39" in simbolo:
        bruto = valor.strip()
        sem_delimitadores = bruto[1:-1] if len(bruto) >= 2 and bruto.startswith("*") and bruto.endswith("*") else bruto
        if len(sem_delimitadores) == 21:
            return _resultado(valor, sem_delimitadores, "CODE39_21_DESCONHECIDO", "IDENTIFICADOR_DESCONHECIDO",
                              "INCONCLUSIVO", True, ["Simbologia Code 39", "Conteúdo com 21 caracteres"],
                              ["simbologia", "delimitadores Code 39", "comprimento"],
                              ["Regra de domínio não confirmada"])
    contexto_norm = contexto.casefold()
    if re.search(r"n[º°o.]?\s*de\s*controle|numero\s+de\s+controle", contexto_norm):
        normalizado, erro = normalizar_numerico(valor)
        if not erro and normalizado and len(normalizado) == 18:
            return _resultado(valor, normalizado, "NUMERO_CONTROLE_18", "NUMERO_CONTROLE", "NAO_APLICAVEL", True,
                              ["Rótulo contextual explícito de número de controle"], ["rótulo", "comprimento"], [])
    normalizado, erro = normalizar_numerico(valor)
    if not erro and normalizado is not None:
        if len(normalizado) == 48:
            return validar_arrecadacao_48(valor)
        if len(normalizado) == 47 and (
            "linha" in contexto_norm or "barras" in contexto_norm or "boleto" in contexto_norm
            or formato_preliminar == "LINHA_DIGITAVEL_47"
        ):
            return validar_boleto_47(valor)
        if len(normalizado) == 44:
            dfe = validar_chave_dfe(valor)
            is_code128 = "code128" in simbolo
            has_fiscal_context = bool(re.search(r"chave\s+(?:de\s+)?acesso|danfe|nf-?e|ct-?e", contexto_norm))
            if dfe.estrutura_reconhecida and (dfe.status_validacao == "VALIDO" or is_code128 or has_fiscal_context):
                return dfe
            has_arrec_context = bool(re.search(r"arrecada|darf|das|gps|tribut|guia", contexto_norm))
            has_barcode_context = bool(re.search(r"c[oó]digo\s+de\s+barras|boleto|barra", contexto_norm))
            is_itf = bool(re.search(r"ITF|I25|INTERLEAVED|I-?2\s*OF\s*5", simbologia, re.I))
            if normalizado[0] == "8" and (has_arrec_context or has_barcode_context or is_itf):
                return validar_arrecadacao_44(valor)
            if normalizado[3] == "9" and (has_barcode_context or is_itf):
                return validar_boleto_44(valor)
            if dfe.estrutura_reconhecida or has_fiscal_context:
                return dfe
            return _resultado(valor, normalizado, "FORMATO_44_DESCONHECIDO", "IDENTIFICADOR_DESCONHECIDO",
                              "INCONCLUSIVO", False, ["Comprimento 44 sem evidência suficiente para classificar"],
                              ["comprimento", "contexto", "simbologia"], ["Nenhuma estrutura de domínio foi confirmada"])
        if len(normalizado) == 18 and re.search(r"controle", contexto_norm):
            return _resultado(valor, normalizado, "NUMERO_CONTROLE_18", "NUMERO_CONTROLE", "NAO_APLICAVEL", True,
                              ["Contexto de controle"], ["rótulo contextual"], [])
        if len(normalizado) == 21 and "code39" in simbolo:
            return _resultado(valor, normalizado, "CODE39_21_DESCONHECIDO", "IDENTIFICADOR_DESCONHECIDO",
                              "INCONCLUSIVO", True, ["Simbologia Code 39", "Comprimento de 21 dígitos"],
                              ["simbologia", "comprimento"], ["Regra de domínio não confirmada"])
    motivo = erro or "Sem validador estrutural aplicável"
    return _resultado(valor, normalizado or "", "FORMATO_DESCONHECIDO", "IDENTIFICADOR_DESCONHECIDO",
                      "INCONCLUSIVO", False, [], ["despacho de formato"], [motivo])

