import unittest

from leitura_codigo import Candidato, Resultado, _estado_documento, _ha_conflito, _linhas_relatorio, _validar_candidato
from validacao_codigos import (
    crc16_ccitt_false,
    dv_mod10,
    dv_mod11_arrecadacao,
    dv_mod11_boleto,
    dv_mod11_dfe,
    validar_arrecadacao_44,
    validar_arrecadacao_48,
    validar_boleto_44,
    validar_boleto_47,
    validar_candidato,
    validar_chave_dfe,
    validar_qr,
)


def montar_arrecadacao44(identificador="8", segmento="5"):
    base = "8" + segmento + identificador + "0" * 40
    algoritmo = dv_mod10 if identificador in "67" else dv_mod11_arrecadacao
    return base[:3] + algoritmo(base) + base[3:]


def montar_arrecadacao48(identificador="8"):
    codigo = montar_arrecadacao44(identificador)
    algoritmo = dv_mod10 if identificador in "67" else dv_mod11_arrecadacao
    grupos = [codigo[i:i + 11] for i in range(0, 44, 11)]
    return "".join(grupo + algoritmo(grupo) for grupo in grupos)


def montar_boleto44():
    base = "0019" + "0" + "12340000010000" + "0" * 25
    dv = dv_mod11_boleto(base[:4] + base[5:])
    return base[:4] + dv + base[5:]


def montar_linha47():
    codigo = montar_boleto44()
    campo1_dados = codigo[:4] + codigo[19:24]
    campo2_dados = codigo[24:34]
    campo3_dados = codigo[34:44]
    return (campo1_dados + dv_mod10(campo1_dados) + campo2_dados + dv_mod10(campo2_dados)
            + campo3_dados + dv_mod10(campo3_dados) + codigo[4] + codigo[5:19])


def montar_dfe(modelo="55"):
    base = "35" + "2607" + "12345678000195" + modelo + "001" + "000000001" + "1" + "00000001"
    return base + dv_mod11_dfe(base)


def tlv(tag, value):
    return f"{tag}{len(value):02d}{value}"


def montar_pix(modo="11", url="", gui="br.gov.bcb.pix"):
    conta = tlv("00", gui)
    conta += tlv("25", url) if modo == "12" else tlv("01", "chave-teste@example.com")
    root = tlv("00", "01") + tlv("01", modo) + tlv("26", conta)
    root += tlv("52", "0000") + tlv("53", "986") + tlv("58", "BR")
    root += tlv("59", "LOJA TESTE") + tlv("60", "SAO PAULO")
    root += tlv("62", tlv("05", "TX123"))
    prefix = root + "6304"
    return prefix + crc16_ccitt_false(prefix)


class ArrecadacaoTests(unittest.TestCase):
    def test_48_valido_reconstroi_44(self):
        codigo48 = montar_arrecadacao48()
        resultado = validar_arrecadacao_48(codigo48)
        self.assertEqual(resultado.status_validacao, "VALIDO")
        self.assertEqual(resultado.conteudo_reconstruido, montar_arrecadacao44())
        self.assertTrue(resultado.estrutura_reconhecida)

    def test_cada_dv_de_apresentacao_invalido(self):
        codigo = montar_arrecadacao48()
        for i in range(4):
            with self.subTest(grupo=i + 1):
                posicao = i * 12 + 11
                alterado = codigo[:posicao] + str((int(codigo[posicao]) + 1) % 10) + codigo[posicao + 1:]
                self.assertEqual(validar_arrecadacao_48(alterado).status_validacao, "INVALIDO")

    def test_dv_geral_invalido(self):
        codigo = montar_arrecadacao48()
        posicao = 3
        alterado = codigo[:posicao] + str((int(codigo[posicao]) + 1) % 10) + codigo[posicao + 1:]
        self.assertEqual(validar_arrecadacao_48(alterado).status_validacao, "INVALIDO")

    def test_modulo_10_e_modulo_11(self):
        for identificador in ("6", "7", "8", "9"):
            with self.subTest(identificador=identificador):
                resultado = validar_arrecadacao_44(montar_arrecadacao44(identificador))
                self.assertEqual(resultado.status_validacao, "VALIDO")

    def test_tamanho_e_caracteres_invalidos(self):
        self.assertEqual(validar_arrecadacao_48("123").status_validacao, "NAO_APLICAVEL")
        self.assertEqual(validar_arrecadacao_48("1" * 47 + "X").status_validacao, "INCONCLUSIVO")

    def test_produto_nao_arrecadacao_nao_e_reconhecido(self):
        self.assertFalse(validar_arrecadacao_44("1" * 44).estrutura_reconhecida)


class BoletoTests(unittest.TestCase):
    def test_linha47_valida_e_reconstroi(self):
        codigo = montar_boleto44()
        resultado = validar_boleto_47(montar_linha47())
        self.assertEqual(resultado.status_validacao, "VALIDO")
        self.assertEqual(resultado.conteudo_reconstruido, codigo)

    def test_contexto_codigo_barras_com_estrutura47(self):
        resultado = validar_candidato(montar_linha47(), contexto="Código de barras")
        self.assertEqual(resultado.formato, "BOLETO_BANCARIO_47")
        self.assertEqual(resultado.status_validacao, "VALIDO")

    def test_dvs_de_campo_individualmente(self):
        linha = montar_linha47()
        for posicao in (9, 20, 31):
            with self.subTest(posicao=posicao):
                alterado = linha[:posicao] + str((int(linha[posicao]) + 1) % 10) + linha[posicao + 1:]
                self.assertEqual(validar_boleto_47(alterado).status_validacao, "INVALIDO")

    def test_dv_geral_invalido(self):
        linha = montar_linha47()
        posicao = 32
        alterado = linha[:posicao] + str((int(linha[posicao]) + 1) % 10) + linha[posicao + 1:]
        self.assertEqual(validar_boleto_47(alterado).status_validacao, "INVALIDO")

    def test_boleto44_e_moeda(self):
        codigo = montar_boleto44()
        self.assertEqual(validar_boleto_44(codigo).status_validacao, "VALIDO")
        self.assertEqual(validar_boleto_44("0018" + codigo[4:]).status_validacao, "NAO_APLICAVEL")

    def test_zeros_esquerda_e_bancos_distintos(self):
        for banco in ("001", "237", "341"):
            codigo = montar_boleto44()
            base = banco + codigo[3:4] + "0" + codigo[5:]
            codigo = base[:4] + dv_mod11_boleto(base[:4] + base[5:]) + base[5:]
            self.assertEqual(validar_boleto_44(codigo).status_validacao, "VALIDO")
            self.assertEqual(codigo[:3], banco)


class DfeTests(unittest.TestCase):
    def test_modelos_55_e_57(self):
        for modelo in ("55", "57"):
            with self.subTest(modelo=modelo):
                resultado = validar_chave_dfe(montar_dfe(modelo))
                self.assertEqual(resultado.status_validacao, "VALIDO")
                self.assertEqual(dict(resultado.detalhes)["modelo"], modelo)
                self.assertEqual(resultado.tipo_identificador, "CHAVE_FISCAL")

    def test_dv_uf_mes_modelo_invalidos(self):
        chave = montar_dfe()
        alterado = chave[:-1] + str((int(chave[-1]) + 1) % 10)
        self.assertEqual(validar_chave_dfe(alterado).status_validacao, "INVALIDO")
        for inicio, fim, substituto in ((0, 2, "00"), (2, 6, "2613"), (20, 22, "00")):
            candidato = chave[:inicio] + substituto + chave[fim:]
            self.assertNotEqual(validar_chave_dfe(candidato).status_validacao, "VALIDO")

    def test_tamanho_incorreto(self):
        self.assertEqual(validar_chave_dfe("1" * 43).status_validacao, "NAO_APLICAVEL")


class PixTests(unittest.TestCase):
    def test_qr_pix_estatico_dinamico(self):
        for payload, tipo in ((montar_pix(), "QR_PIX_ESTATICO"),
                              (montar_pix("12", "pix.exemplo/cob/token"), "QR_PIX_DINAMICO")):
            with self.subTest(tipo=tipo):
                resultado = validar_qr(payload)
                self.assertEqual(resultado.status_validacao, "VALIDO")
                self.assertEqual(resultado.formato, tipo)

    def test_gui_pix_reconhecido_em_varias_caixas(self):
        for gui in ("br.gov.bcb.pix", "BR.GOV.BCB.PIX", "Br.Gov.Bcb.Pix"):
            with self.subTest(gui=gui):
                payload = montar_pix("12", "pix.exemplo/cob/token", gui)
                resultado = validar_qr(payload)
                self.assertEqual(resultado.status_validacao, "VALIDO")
                self.assertEqual(resultado.formato, "QR_PIX_DINAMICO")
                self.assertEqual(resultado.conteudo_original, payload)
                self.assertEqual(resultado.conteudo_normalizado, payload)

    def test_gui_pix_estatico_em_varias_caixas(self):
        for gui in ("br.gov.bcb.pix", "BR.GOV.BCB.PIX", "Br.Gov.Bcb.Pix"):
            with self.subTest(gui=gui):
                payload = montar_pix("11", "", gui)
                resultado = validar_qr(payload)
                self.assertEqual(resultado.status_validacao, "VALIDO")
                self.assertEqual(resultado.formato, "QR_PIX_ESTATICO")

    def test_gui_pix_negativo_exige_identidade_exata(self):
        for gui in (
            "outro.dominio.pix",
            "br.gov.bcb.pixx",
            "br.gov.bcb.pi",
            "br.gov.bcb.pix.extra",
        ):
            with self.subTest(gui=gui):
                resultado = validar_qr(montar_pix("12", "pix.exemplo/cob/token", gui))
                self.assertNotEqual(resultado.status_validacao, "VALIDO")
                self.assertEqual(resultado.tipo_identificador, "IDENTIFICADOR_DESCONHECIDO")

    def test_gui_pix_ausente_nao_e_reconhecido(self):
        resultado = validar_qr(montar_pix("12", "pix.exemplo/cob/token", ""))
        self.assertNotEqual(resultado.status_validacao, "VALIDO")
        self.assertEqual(resultado.tipo_identificador, "IDENTIFICADOR_DESCONHECIDO")

    def test_crc_incorreto(self):
        payload = montar_pix()
        alterado = payload[:-1] + ("0" if payload[-1] != "0" else "1")
        self.assertEqual(validar_qr(alterado).status_validacao, "INVALIDO")

    def test_tlv_malformado_e_vazio(self):
        self.assertEqual(validar_qr("0005abc").status_validacao, "INCONCLUSIVO")
        self.assertEqual(validar_qr("").status_validacao, "INCONCLUSIVO")

    def test_qr_nao_pix_e_url_fiscal(self):
        self.assertEqual(validar_qr("https://nfe.fazenda.sp.gov.br/consulta").tipo_identificador, "URL_CONSULTA")
        com_bom = validar_qr("\ufeffhttps://nfe.fazenda.sp.gov.br/consulta")
        self.assertEqual(com_bom.tipo_identificador, "URL_CONSULTA")
        self.assertEqual(com_bom.conteudo_original[0], "\ufeff")
        self.assertFalse(com_bom.conteudo_normalizado.startswith("\ufeff"))
        self.assertEqual(validar_qr("https://site.example/consulta").status_validacao, "INCONCLUSIVO")
        self.assertEqual(validar_qr(tlv("00", "01")).tipo_identificador, "IDENTIFICADOR_DESCONHECIDO")

    def test_campos_obrigatorios(self):
        payload = "000201" + tlv("26", tlv("00", "br.gov.bcb.pix") + tlv("01", "chave"))
        payload += tlv("52", "0000") + tlv("63", "0000")
        self.assertEqual(validar_qr(payload).status_validacao, "INVALIDO")


class SemanticaTests(unittest.TestCase):
    def candidato(self, codigo, contexto="", simbolo="", formato=""):
        return _validar_candidato(Candidato(codigo, codigo, "texto", 1, formato,
                                            "FORMATO_DESCONHECIDO", "VALIDACAO_PENDENTE",
                                            contexto=contexto, simbologia=simbolo))

    def test_numero_controle_nao_e_pagamento(self):
        candidato = self.candidato("123456789012345678", "N° de controle")
        self.assertEqual(candidato.tipo_identificador, "NUMERO_CONTROLE")
        self.assertEqual(candidato.validacao, "NAO_APLICAVEL")

    def test_controle_nao_cria_ambiguidade_com_linha(self):
        linha = self.candidato(montar_linha47(), "Linha digitável", formato="LINHA_DIGITAVEL_47")
        controle = self.candidato("123456789012345678", "N° de controle")
        self.assertFalse(_ha_conflito((linha, controle)))

    def test_tipos_diferentes_coexistem_e_mesmo_formato_divergente_conflita(self):
        boleto = self.candidato(montar_boleto44(), "Código de barras", simbolo="ITF")
        pix = self.candidato(montar_pix("12", "pix.exemplo/cob/token"), simbolo="QRCODE")
        fiscal = self.candidato(montar_dfe(), simbolo="CODE128")
        self.assertFalse(_ha_conflito((boleto, pix)))
        self.assertFalse(_ha_conflito((boleto, fiscal)))
        outro_boleto = self.candidato("341" + montar_boleto44()[3:], "Código de barras", simbolo="ITF")
        self.assertTrue(_ha_conflito((boleto, outro_boleto)))

    def test_classificacao_44_considera_estrutura_e_simbolo(self):
        arrec = _validar_candidato(Candidato(montar_arrecadacao44(), montar_arrecadacao44(), "imagem", 1,
                                             "CODIGO_BARRAS_44", "FORMATO_RECONHECIDO", "VALIDACAO_PENDENTE",
                                             simbologia="ITF"))
        bank = _validar_candidato(Candidato(montar_boleto44(), montar_boleto44(), "imagem", 1,
                                            "CODIGO_BARRAS_44", "FORMATO_RECONHECIDO", "VALIDACAO_PENDENTE",
                                            simbologia="ITF"))
        fiscal = _validar_candidato(Candidato(montar_dfe("57"), montar_dfe("57"), "imagem", 1,
                                              "CODIGO_BARRAS_44", "FORMATO_RECONHECIDO", "VALIDACAO_PENDENTE",
                                              simbologia="CODE128"))
        self.assertEqual((arrec.formato, arrec.tipo_identificador, arrec.validacao),
                         ("ARRECADACAO_44", "CODIGO_PAGAMENTO", "VALIDO"))
        self.assertEqual((bank.formato, bank.tipo_identificador, bank.validacao),
                         ("BOLETO_BANCARIO_44", "CODIGO_PAGAMENTO", "VALIDO"))
        self.assertEqual((fiscal.formato, fiscal.tipo_identificador, fiscal.validacao),
                         ("CHAVE_DFE_44", "CHAVE_FISCAL", "VALIDO"))

    def test_csv_inclui_resultados_individuais_sem_sobrescrever(self):
        candidato = self.candidato(montar_linha47(), "Linha digitável", formato="LINHA_DIGITAVEL_47")
        resultado = Resultado("doc.pdf", True, "texto", candidato.conteudo_higienizado, 1, 47,
                              candidato.formato, "1", "IDENTIFICADO", "ok", (candidato,), "CODIGO_IDENTIFICADO")
        linha = _linhas_relatorio(resultado)[0]
        self.assertEqual(linha["tipo_identificador"], "CODIGO_PAGAMENTO")
        self.assertEqual(linha["validacao"], "VALIDO")
        self.assertEqual(linha["conteudo_reconstruido"], montar_boleto44())
        self.assertEqual(linha["conteudo_normalizado_validacao"], montar_linha47())
        self.assertEqual(int(linha["comprimento_original"]), len(montar_linha47()))
        self.assertEqual(int(linha["comprimento_normalizado"]), len(montar_linha47()))
        self.assertTrue(linha["verificacoes_validacao"])

    def test_pix_e_boleto_coexistem(self):
        boleto = self.candidato(montar_linha47(), "Linha digitável", formato="LINHA_DIGITAVEL_47")
        pix_payload = montar_pix("12", "pix.exemplo/cob/token")
        pix = self.candidato(pix_payload, simbolo="QRCODE")
        self.assertEqual(boleto.validacao, "VALIDO")
        self.assertEqual(pix.tipo_identificador, "QR_PIX")
        self.assertEqual(pix.validacao, "VALIDO")
        self.assertNotEqual(boleto.conteudo_higienizado, pix.conteudo_higienizado)

    def test_code39_pendente_e_preservado(self):
        codigo = "E1234567890123456789A"
        candidato = self.candidato(codigo, simbolo="Code 39")
        self.assertEqual(candidato.validacao, "INCONCLUSIVO")
        self.assertEqual(candidato.conteudo_original, codigo)
        self.assertEqual(candidato.conteudo_normalizado_validacao, codigo)
        self.assertEqual(candidato.formato, "CODE39_21_DESCONHECIDO")

    def test_estado_documento_nao_infere_sem_codigo(self):
        self.assertEqual(_estado_documento(["texto genérico"], ()), "LEITURA_INCONCLUSIVA")
        self.assertEqual(_estado_documento(["Aviso e Recibo de Férias"], ()), "SEM_CODIGO_DE_PAGAMENTO_OBSERVADO")


if __name__ == "__main__":
    unittest.main()
