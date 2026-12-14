import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import classificacao_documental as cd
from classificacao_documental import classificar, identificar_finalidade, normalizar_linhas

# Textos sinteticos: sem dados reais.
FERIAS = "EMPRESA TESTE LTDA\nAVISO E RECIBO DE FÉRIAS\nNome: Pessoa Teste\nPeríodo aquisitivo 01/01 a 31/12\n1/3 de férias\n13º salário adiantado"
COMPROVANTE_FERIAS = "Comprovante de Transação Bancária\nPagamento de folha\nFavorecido: Pessoa Teste\nFinalidade: 6 - Pagamento de Férias\nValor: 1.000,00"
COMPROVANTE_BOLETO = "Comprovante de Transação Bancária\nBoleto de Cobrança\nCódigo de barras: 1234\nValor 10,00\nTransferências para contas de outros bancos (TED)"
COMPROVANTE_PIX = "Comprovante de Transação Bancária\nPix\nTransferência / pagamento\nValor 5,00"


class TestTiposBasicos(unittest.TestCase):
    def test_aviso_de_ferias_identificado(self):
        resultado = classificar(FERIAS, "", "UTILIZAVEL")
        self.assertEqual(resultado.tipo, cd.AVISO_RECIBO_FERIAS)
        self.assertEqual(resultado.estado, cd.IDENTIFICADO)
        self.assertTrue(any(e.startswith("ferias_aviso_recibo") for e in resultado.evidencias))

    def test_mencao_a_13_no_corpo_nao_torna_documento_13(self):
        resultado = classificar(FERIAS, "", "UTILIZAVEL")
        self.assertNotIn(cd.RECIBO_13_SALARIO, resultado.tipos_candidatos)

    def test_comprovante_de_boleto_prevalece_sobre_rodape_de_ted(self):
        resultado = classificar(COMPROVANTE_BOLETO, "CODIGO_PAGAMENTO:1", "SEM_OCR")
        self.assertEqual(resultado.tipo, cd.COMPROVANTE_PAGAMENTO_BOLETO)
        self.assertEqual(resultado.estado, cd.IDENTIFICADO)
        self.assertEqual(resultado.alertas, ())

    def test_comprovante_de_boleto_sem_codigo_gera_alerta(self):
        resultado = classificar(COMPROVANTE_BOLETO, "", "SEM_OCR")
        self.assertIn("SEM_CODIGO_PAGAMENTO_VALIDO", resultado.alertas)
        self.assertEqual(resultado.estado, cd.IDENTIFICADO)

    def test_boleto_dda_com_subtipo(self):
        resultado = classificar("BOLETO DDA\nDocumento não compensável\nDados do boleto", "CODIGO_PAGAMENTO:1", "SEM_OCR")
        self.assertEqual((resultado.tipo, resultado.subtipo), (cd.BOLETO_COBRANCA, "DDA"))

    def test_darf(self):
        self.assertEqual(classificar("Comprovante de Pagamento DARF numerado", "CODIGO_PAGAMENTO:1").tipo,
                         cd.COMPROVANTE_PAGAMENTO_TRIBUTO)
        resultado = classificar("Documento de Arrecadação de Receitas Federais", "CODIGO_PAGAMENTO:1", "UTILIZAVEL")
        self.assertEqual((resultado.tipo, resultado.subtipo), (cd.DOCUMENTO_ARRECADACAO, "DARF"))

    def test_nota_fiscal_subtipos(self):
        self.assertEqual(classificar("DANFE documento auxiliar", "CHAVE_FISCAL:1").subtipo, "NFE")
        self.assertEqual(classificar("NOTA FISCAL DE SERVIÇOS ELETRÔNICA - NFS-e").subtipo, "NFSE")
        self.assertEqual(classificar("DACTE modal rodoviário").subtipo, "CTE")

    def test_danfe_com_palavras_coladas_pelo_ocr(self):
        self.assertEqual(classificar("DANFEDOCUMENTOAUXILIAR DA NOTA").subtipo, "NFE")
        self.assertEqual(classificar("denfedocumerttoauxiliar").subtipo, "NFE")

    def test_comprovante_com_acento_lido_errado_pelo_ocr(self):
        resultado = classificar("Comprovante de transação banc9ria\nPix\nValor", "", "UTILIZAVEL")
        self.assertEqual(resultado.tipo, cd.COMPROVANTE_TRANSFERENCIA)

    def test_nao_confunde_danfse_com_danfe(self):
        self.assertEqual(classificar("DANFSE v1.0").subtipo, "NFSE")

    def test_nota_fiscal_com_chave_registra_evidencia(self):
        resultado = classificar("DANFE", "CHAVE_FISCAL:1")
        self.assertIn("codigo: CHAVE_FISCAL valida", resultado.evidencias)

    def test_rpa_fatura_e_administrativo(self):
        self.assertEqual(classificar("RECIBO DE PAGAMENTO A AUTÔNOMO - RPA").tipo, cd.RECIBO_AUTONOMO)
        self.assertEqual(classificar("Relatório de Faturas").tipo, cd.FATURA)
        resultado = classificar("Visualização do cheque número 1234")
        self.assertEqual((resultado.tipo, resultado.subtipo), (cd.ADMINISTRATIVO_INTERNO, "CHEQUE"))


class TestEstados(unittest.TestCase):
    def test_sem_assinatura_e_inconclusivo(self):
        resultado = classificar("texto qualquer sem descricao")
        self.assertEqual((resultado.tipo, resultado.estado), (cd.NAO_IDENTIFICADO, cd.INCONCLUSIVO))
        self.assertEqual(resultado.motivos, ("SEM_ASSINATURA_DESCRITIVA",))

    def test_texto_vazio(self):
        self.assertEqual(classificar("").estado, cd.INCONCLUSIVO)

    def test_dois_tipos_vao_para_revisao(self):
        resultado = classificar("DANFE\nRelatório de faturas")
        self.assertEqual(resultado.estado, cd.REVISAO_MANUAL)
        self.assertEqual(resultado.tipos_candidatos, (cd.FATURA, cd.NOTA_FISCAL))
        self.assertIn("CONFLITO_ENTRE_TIPOS", resultado.motivos)

    def test_arquivo_composto_boleto_e_principal(self):
        resultado = classificar("Recibo do pagador\nDANFE\nRelatório de faturas", "CODIGO_PAGAMENTO:1", "SEM_OCR")
        self.assertEqual((resultado.tipo, resultado.estado), (cd.BOLETO_COBRANCA, cd.IDENTIFICADO))
        self.assertEqual(resultado.tipos_candidatos, (cd.BOLETO_COBRANCA, cd.FATURA, cd.NOTA_FISCAL))
        self.assertIn("ARQUIVO_COMPOSTO:FATURA+NOTA_FISCAL", resultado.alertas)
        self.assertTrue(any(e.startswith("anexo nfe_danfe") for e in resultado.evidencias))

    def test_arquivo_composto_com_ocr_ruim_continua_em_revisao(self):
        resultado = classificar("Recibo do pagador\nDANFE", "CODIGO_PAGAMENTO:1", "NAO_CONFIAVEL")
        self.assertEqual((resultado.tipo, resultado.estado), (cd.BOLETO_COBRANCA, cd.REVISAO_MANUAL))

    def test_boleto_junto_de_comprovante_vale_como_os_dois(self):
        # Decisao de 14/12/2026: tipo da cobranca, com alerta de comprovante junto.
        resultado = classificar("Recibo do pagador\n" + COMPROVANTE_BOLETO, "CODIGO_PAGAMENTO:2", "SEM_OCR")
        self.assertEqual((resultado.tipo, resultado.estado), (cd.BOLETO_COBRANCA, cd.IDENTIFICADO))
        self.assertIn("CONTEM_COMPROVANTE:COMPROVANTE_PAGAMENTO_BOLETO", resultado.alertas)

    def test_nota_fiscal_com_comprovante_junto(self):
        resultado = classificar("DANFE\n" + COMPROVANTE_PIX, "", "SEM_OCR")
        self.assertEqual((resultado.tipo, resultado.estado), (cd.NOTA_FISCAL, cd.IDENTIFICADO))
        self.assertIn("CONTEM_COMPROVANTE:COMPROVANTE_TRANSFERENCIA", resultado.alertas)
        self.assertTrue(any(e.startswith("comprovante junto") for e in resultado.evidencias))

    def test_comprovante_com_documento_que_nao_e_cobranca_continua_em_conflito(self):
        resultado = classificar(FERIAS + "\n" + COMPROVANTE_PIX, "", "SEM_OCR")
        self.assertIn("CONFLITO_ENTRE_TIPOS", resultado.motivos)

    def test_conta_de_consumo_e_subtipo_de_comprovante(self):
        texto = "Comprovante de Transação Bancária\nÁgua, Luz, Telefone e Gás\nData da operação"
        resultado = classificar(texto, "CODIGO_PAGAMENTO:1", "SEM_OCR")
        self.assertEqual((resultado.tipo, resultado.subtipo), (cd.COMPROVANTE_PAGAMENTO_BOLETO, "CONTA_CONSUMO"))
        self.assertEqual(resultado.estado, cd.IDENTIFICADO)

    def test_ocr_nao_confiavel_mantem_tipo_mas_exige_revisao(self):
        resultado = classificar("Recibo do pagador", "CODIGO_PAGAMENTO:1", "NAO_CONFIAVEL")
        self.assertEqual(resultado.tipo, cd.BOLETO_COBRANCA)
        self.assertEqual(resultado.estado, cd.REVISAO_MANUAL)
        self.assertIn("OCR_NAO_CONFIAVEL", resultado.motivos)

    def test_ocr_nao_confiavel_sem_assinatura(self):
        resultado = classificar("xx yy", "", "NAO_CONFIAVEL")
        self.assertEqual(resultado.estado, cd.INCONCLUSIVO)
        self.assertIn("OCR_NAO_CONFIAVEL", resultado.motivos)

    def test_recibo_13_sempre_em_revisao(self):
        resultado = classificar("RECIBO DE 13º SALÁRIO\nNome: Pessoa Teste", "", "SEM_OCR")
        self.assertEqual(resultado.tipo, cd.RECIBO_13_SALARIO)
        self.assertEqual(resultado.estado, cd.REVISAO_MANUAL)
        self.assertIn("REGRA_13_SEM_EXEMPLOS_VALIDADOS", resultado.motivos)

    def test_versao_registrada(self):
        self.assertEqual(classificar("DANFE").versao_regras, cd.VERSAO_REGRAS)


class TestFinalidade(unittest.TestCase):
    def test_ferias_com_pagamento_de_folha_nao_e_conflito(self):
        resultado = classificar(COMPROVANTE_FERIAS, "", "SEM_OCR")
        self.assertEqual((resultado.tipo, resultado.finalidade), (cd.COMPROVANTE_TRANSFERENCIA, cd.FINALIDADE_FERIAS))
        self.assertEqual(resultado.estado, cd.IDENTIFICADO)

    def test_adiantamento_de_13_conta_como_13(self):
        texto = "Comprovante de Transação Bancária\nPagamento de folha\nFinalidade: 9 - Adiantamento de 13o. Salário"
        self.assertEqual(classificar(texto).finalidade, cd.FINALIDADE_13)

    def test_13_salario(self):
        texto = "Comprovante de Transação Bancária\nFinalidade: 9 - 13º Salário"
        self.assertEqual(classificar(texto).finalidade, cd.FINALIDADE_13)

    def test_adiantamento_de_salario_nao_e_13(self):
        texto = "Comprovante de Transação Bancária\nFinalidade: 9 - Adiantamento de Salário"
        self.assertEqual(classificar(texto).finalidade, cd.FINALIDADE_ADIANTAMENTO_SALARIO)

    def test_ted_pensao_e_fornecedor(self):
        self.assertEqual(identificar_finalidade(normalizar_linhas("TED: 103 - Pensão Alimentícia"))[0], cd.FINALIDADE_PENSAO)
        self.assertEqual(identificar_finalidade(normalizar_linhas("TED: 10 - Pagamento de Fornecedor"))[0], cd.FINALIDADE_FORNECEDOR)

    def test_entre_contas(self):
        self.assertEqual(identificar_finalidade(normalizar_linhas("TED: 101 - Transf entre ctas mm t"))[0], cd.FINALIDADE_ENTRE_CONTAS)

    def test_folha_sem_finalidade_especifica(self):
        self.assertEqual(identificar_finalidade(normalizar_linhas("Pagamento de folha\nValor 1,00"))[0], cd.FINALIDADE_FOLHA)

    def test_pix_sem_finalidade(self):
        self.assertEqual(classificar(COMPROVANTE_PIX).finalidade, cd.FINALIDADE_NAO_INFORMADA)

    def test_finalidades_incompativeis_vao_para_revisao(self):
        texto = "Comprovante de Transação Bancária\nFinalidade: 1 - Pagamento de Férias\nFinalidade: 2 - Pensão Alimentícia"
        resultado = classificar(texto)
        self.assertTrue(resultado.finalidade.startswith("CONFLITO:"))
        self.assertEqual(resultado.estado, cd.REVISAO_MANUAL)

    def test_finalidade_desconhecida(self):
        self.assertEqual(identificar_finalidade(normalizar_linhas("Finalidade: 5 - Aluguel"))[0], cd.FINALIDADE_OUTRA)


class TestLeiautesFevereiro(unittest.TestCase):
    """Leiautes que ficavam sem tipo em fevereiro/2026 (textos sinteticos)."""

    def test_boletos_no_plural(self):
        texto = "Comprovante de Transação Bancária\nBoletos de Cobrança\nData da operação: 01/02/2026\nValor: 10,00"
        self.assertEqual(classificar(texto).tipo, cd.COMPROVANTE_PAGAMENTO_BOLETO)

    def test_credito_em_conta_salario(self):
        texto = ("Comprovante de Pagamento\nCrédito em Conta Salário\nNº de Controle: 123 | Autenticação Bancária:\n"
                 "Funcionário: Pessoa Teste\nFinalidade: Valor (R$): 1.000,00")
        resultado = classificar(texto, "", "SEM_OCR")
        self.assertEqual(resultado.tipo, cd.COMPROVANTE_TRANSFERENCIA)
        self.assertEqual(resultado.estado, cd.IDENTIFICADO)

    def test_rotulo_de_valor_nao_e_finalidade(self):
        texto = "Comprovante de Pagamento\nCrédito em Conta Salário\nFinalidade: Valor (R$): 1.000,00"
        self.assertEqual(classificar(texto).finalidade, cd.FINALIDADE_NAO_INFORMADA)

    def test_comprovante_de_pagamento_generico_continua_sem_tipo(self):
        self.assertEqual(classificar("Comprovante de Pagamento\nValor 1,00").tipo, cd.NAO_IDENTIFICADO)


class TestRegrasDaAmostraAmpliada(unittest.TestCase):
    def test_confirmacao_de_agendamento_nunca_e_comprovante(self):
        texto = ("Comprovante de Transação Bancária\nBoleto de Cobrança\nConfirmação de agendamento\n"
                 "O comprovante de transação bancária poderá ser emitido, após o débito em conta")
        resultado = classificar(texto, "CODIGO_PAGAMENTO:1", "SEM_OCR")
        self.assertEqual((resultado.tipo, resultado.estado), (cd.NAO_IDENTIFICADO, cd.REVISAO_MANUAL))
        self.assertIn("AGENDAMENTO_NAO_COMPROVA_PAGAMENTO", resultado.motivos)

    def test_rodape_sobre_operacoes_agendadas_nao_bloqueia(self):
        texto = COMPROVANTE_PIX + "\nTransferência realizada é para as operações agendadas"
        self.assertEqual(classificar(texto).estado, cd.IDENTIFICADO)

    def test_comprovante_de_imposto(self):
        texto = "Comprovante de Transação Bancária\nImposto/Taxas\nData da operação"
        self.assertEqual(classificar(texto, "CODIGO_PAGAMENTO:1").tipo, cd.COMPROVANTE_PAGAMENTO_TRIBUTO)

    def test_boleto_com_cedilha_lida_errada(self):
        texto = "Comprovante de Transação Bancária\nBoleto de Cobranga"
        self.assertEqual(classificar(texto, "CODIGO_PAGAMENTO:1").tipo, cd.COMPROVANTE_PAGAMENTO_BOLETO)

    def test_dae_estadual(self):
        resultado = classificar("Documento de Arrecadação Estadual", "CODIGO_PAGAMENTO:1", "UTILIZAVEL")
        self.assertEqual((resultado.tipo, resultado.subtipo), (cd.DOCUMENTO_ARRECADACAO, "DAE"))

    def test_rodape_de_danfe(self):
        self.assertEqual(classificar("Consulta de autenticidade no portal nacional da NF-e").subtipo, "NFE")

    def test_documento_auxiliar_de_nfse_nao_e_danfe(self):
        resultado = classificar("Documento auxiliar da nota fiscal eletrônica de serviços - NFS-e")
        self.assertEqual(resultado.subtipo, "NFSE")

    def test_rpa_isolado_nao_e_recibo_de_autonomo(self):
        self.assertEqual(classificar("Resumo RPA rend. bruto").tipo, cd.NAO_IDENTIFICADO)

    def test_relacao_de_folha(self):
        resultado = classificar("Relação geral dos líquidos")
        self.assertEqual((resultado.tipo, resultado.subtipo), (cd.ADMINISTRATIVO_INTERNO, "RELACAO_FOLHA"))


class TestNormalizacao(unittest.TestCase):
    def test_preserva_linhas_e_remove_acentos(self):
        self.assertEqual(normalizar_linhas("  FÉRIAS   e\n\n Pensão "), "ferias e\npensao")


if __name__ == "__main__":
    unittest.main()
