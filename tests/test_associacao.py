from dataclasses import replace
"""Testes da associacao, etapas 1 e 2 (dados ficticios)."""
import csv
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from associacao import (
    ASSOCIADO, ASSOCIADO_CHAVE, ler_correcoes, resultado_gabarito, ASSOCIADO_TOLERANTE, valores_tolerantes, DocumentoEmpate, associar_empates, ASSOCIADO_FAIXA, ASSOCIADO_LISTAGEM, numeros_nf_de_chaves, ASSOCIADO_ORDEM, ASSOCIADO_PAR, Listagem, associar_listagens, grupos_do_fornecedor, ASSOCIADO_PARCELA, numero_parcela, CONFIRMADO_PAR, DIVERGENCIA_PAR, HERDADO_PAR,
    REVISAO_DIVERGENCIA, SEM_PAR, DocumentoLote, verificar_pares, REVISAO_EMPATE, REVISAO_LOTE_COMPROVANTES, REVISAO_SEM_VALOR,
    SEM_ESPELHO, Associacao, soma_por_pagina,
    EvidenciasDocumento, associar, associar_faixa, comparar, executar, extrair_evidencias,
    registros_por_lote, resultado_gabarito, valor_de_codigo,
)


def reg(contador, valor, nf="", fornecedor="", acrescimos="", desconto="", arquivo="Dia 01/_ESPELHO.pdf"):
    return {"arquivo": arquivo, "contador": str(contador), "valor": valor, "nro_nf": nf,
            "nro_nf_normalizado": nf.replace("/", ""), "fornecedor": fornecedor,
            "acrescimos": acrescimos, "desconto": desconto}


def ev(valores=(), codigos=(), numeros=(), texto=""):
    return EvidenciasDocumento(frozenset(Decimal(v) for v in valores), frozenset(Decimal(v) for v in codigos),
                               frozenset(numeros), texto)


class ValorDeCodigoTests(unittest.TestCase):
    def test_boleto(self):
        barras = "2379" + "1" + "9999" + "0000012345" + "0" * 25
        self.assertEqual(valor_de_codigo("BOLETO_BANCARIO_47", barras), Decimal("123.45"))

    def test_arrecadacao_valor_real_e_referencia(self):
        com_valor = "8" + "5" + "6" + "0" + "00000098765" + "0" * 29
        self.assertEqual(valor_de_codigo("ARRECADACAO_48", com_valor), Decimal("987.65"))
        referencia = "8" + "5" + "7" + com_valor[3:]
        self.assertIsNone(valor_de_codigo("ARRECADACAO_48", referencia))

    def test_tamanho_errado(self):
        self.assertIsNone(valor_de_codigo("BOLETO_BANCARIO_47", "123"))


class ExtrairEvidenciasTests(unittest.TestCase):
    def test_valores_e_numeros(self):
        e = extrair_evidencias("Valor pago R$ 1.234,56\nNota 000.123/4 em 10/01/2026, tarifa 0,50")
        self.assertEqual(e.valores_texto, {Decimal("1234.56"), Decimal("0.50")})
        self.assertIn("1234", e.numeros)  # "000.123/4" sem pontuacao e zeros a esquerda
        self.assertEqual(e.valores_codigo, frozenset())


class CompararTests(unittest.TestCase):
    def test_valor_pago_com_acrescimo(self):
        r = reg(1, "100,00", acrescimos="2,50")
        self.assertIn("valor", comparar(ev(valores=["102.50"]), r))

    def test_fornecedor_palavra_inteira_e_generica_ignorada(self):
        r = reg(1, "1,00", fornecedor="Transportadora Acme Ltda")
        self.assertIn("fornecedor", comparar(ev(texto="favorecido acme transportes"), r))
        r2 = reg(2, "1,00", fornecedor="Acao Rapida")
        self.assertNotIn("fornecedor", comparar(ev(texto="dados da transacao"), r2))

    def test_nf_com_e_sem_parcela(self):
        r = reg(1, "1,00", nf="000123/4")
        self.assertIn("nf", comparar(ev(numeros={"1234"}), r))
        self.assertIn("nf", comparar(ev(numeros={"123"}), r))


class AssociarTests(unittest.TestCase):
    def setUp(self):
        self.lote = [reg(1, "500,00", "000111", "Alfa Teste"), reg(2, "500,00", "000222", "Beta Exemplo"),
                     reg(3, "75,10", "000333", "Gama Modelo")]

    def test_valor_unico(self):
        a = associar(ev(valores=["75.10"]), self.lote)
        self.assertEqual((a.status, a.contador), (ASSOCIADO, 3))

    def test_mesmo_valor_desempata_por_fornecedor(self):
        a = associar(ev(valores=["500.00"], texto="pagamento a beta exemplo"), self.lote)
        self.assertEqual((a.status, a.contador, a.candidatos), (ASSOCIADO, 2, (2, 1)))

    def test_codigo_vence_fornecedor(self):
        lote = [reg(1, "500,00", fornecedor="Alfa Teste"), reg(2, "510,00", fornecedor="Beta Exemplo")]
        a = associar(ev(valores=["500.00", "510.00"], codigos=["510.00"], texto="alfa teste"), lote)
        self.assertEqual(a.contador, 2)

    def test_empate_vai_para_revisao(self):
        a = associar(ev(valores=["500.00"]), self.lote)
        self.assertEqual((a.status, a.contador, a.candidatos), (REVISAO_EMPATE, None, (1, 2)))

    def test_sem_valor_vai_para_revisao_mesmo_com_nf(self):
        a = associar(ev(numeros={"111"}, texto="alfa teste"), self.lote)
        self.assertEqual(a.status, REVISAO_SEM_VALOR)


class FaixaTests(unittest.TestCase):
    def setUp(self):
        self.lote = [reg(1, "10,00", fornecedor="Alfa Teste"), reg(2, "95,00", fornecedor="Fretes Rapido"),
                     reg(3, "95,00", fornecedor="Fretes Rapido"), reg(4, "40,00", fornecedor="Fretes Rapido"),
                     reg(5, "7,00", fornecedor="Gama Modelo")]

    def test_soma_de_titulos_consecutivos(self):
        a = associar(ev(valores=["230.00"]), self.lote)
        self.assertEqual((a.status, a.faixa, a.contadores), (ASSOCIADO_FAIXA, (2, 3, 4), (2, 3, 4)))

    def test_nao_atravessa_fornecedor(self):
        self.assertEqual(associar(ev(valores=["105.00"]), self.lote).status, REVISAO_SEM_VALOR)  # 10 + 95

    def test_soma_ambigua_vai_para_revisao(self):
        lote = [reg(1, "50,00", fornecedor="Fretes Rapido"), reg(2, "50,00", fornecedor="Fretes Rapido"),
                reg(3, "50,00", fornecedor="Fretes Rapido")]
        self.assertEqual(associar_faixa(ev(valores=["100.00"]), lote), ())  # 1-2 ou 2-3

    def test_titulo_isolado_tem_prioridade(self):
        a = associar(ev(valores=["40.00", "230.00"]), self.lote)
        self.assertEqual((a.status, a.contador), (ASSOCIADO, 4))


class CodigoDaImagemTests(unittest.TestCase):
    def test_valor_do_codigo_lido_na_imagem(self):
        barras = "2379" + "1" + "9999" + "0000007510" + "0" * 25
        e = extrair_evidencias("comprovante sem valor legivel", [{"formato": "BOLETO_BANCARIO_47", "barras": barras}])
        self.assertEqual(e.valores_codigo, {Decimal("75.10")})
        a = associar(e, [reg(3, "75,10"), reg(4, "80,00")])
        self.assertEqual((a.status, a.contador, a.evidencias), (ASSOCIADO, 3, frozenset({"codigo"})))


class LoteDeComprovantesTests(unittest.TestCase):
    paginas = ["Comprovante de transferencia Valor 1.000,00", "Comprovante Valor 2.500,50",
               "Comprovante Valor 1.000,00"]

    def test_soma_por_pagina(self):
        self.assertEqual(soma_por_pagina(self.paginas), Decimal("4500.50"))  # repetidos contam
        self.assertIsNone(soma_por_pagina(self.paginas[:1]))                  # uma pagina so
        self.assertIsNone(soma_por_pagina(["Valor 10,00 tarifa 1,00", "Valor 5,00"]))
        self.assertIsNone(soma_por_pagina(["Valor 10,00", "Valor 10,00"]))   # copia, nao lote

    def test_folha_associa_pela_soma(self):
        e = extrair_evidencias("\n".join(self.paginas), paginas=self.paginas)
        a = associar(e, [reg(1, "4.500,50", fornecedor="Folha"), reg(2, "1.000,00", fornecedor="Outro")])
        self.assertEqual((a.status, a.contador, a.evidencias), (ASSOCIADO, 1, frozenset({"soma_paginas"})))

    def test_valor_de_um_funcionario_nao_decide(self):
        e = extrair_evidencias("\n".join(self.paginas), paginas=self.paginas)
        a = associar(e, [reg(2, "1.000,00", fornecedor="Outro")])
        self.assertEqual(a.status, REVISAO_LOTE_COMPROVANTES)


class GabaritoTests(unittest.TestCase):
    def test_faixa(self):
        self.assertEqual(resultado_gabarito(Associacao(ASSOCIADO_FAIXA, faixa=(1, 2, 3)), "01-03 Fretes.pdf"), ("1 2 3", "CERTO"))
        self.assertEqual(resultado_gabarito(Associacao(ASSOCIADO_FAIXA, faixa=(1, 2)), "01-03 Fretes.pdf"), ("1 2 3", "ERRADO"))

    def test_conferencia(self):
        self.assertEqual(resultado_gabarito(Associacao(ASSOCIADO, 3), "03 COMP. 000333 Gama.pdf"), ("3", "CERTO"))
        self.assertEqual(resultado_gabarito(Associacao(ASSOCIADO, 4), "01-03 Fretes.pdf"), ("1 2 3", "ERRADO"))
        self.assertEqual(resultado_gabarito(Associacao(REVISAO_EMPATE), "03 Gama.pdf"), ("3", "REVISAO"))
        self.assertEqual(resultado_gabarito(Associacao(ASSOCIADO, 1), "scanner (61).pdf"), ("", "SEM_GABARITO"))


class ParcelaTests(unittest.TestCase):
    def test_numero_parcela_aceita_so_nf_barra_parcela(self):
        self.assertEqual(numero_parcela(reg(1, "1,00", nf="000024248/2")), "24248")
        self.assertEqual(numero_parcela(reg(1, "1,00", nf="01/2026")), "")    # competencia, nao parcela
        self.assertEqual(numero_parcela(reg(1, "1,00", nf="000024248")), "")  # sem parcela
        self.assertEqual(numero_parcela(reg(1, "1,00", nf="12/3")), "")       # numero curto demais

    def test_sem_valor_associa_a_parcela_unica(self):
        regs = [reg(1, "500,00", nf="000777123/1"), reg(2, "300,00", nf="000888456/2")]
        a = associar(ev(valores=["800.00"], numeros=["888456"]), regs)
        self.assertEqual((a.status, a.contador, a.evidencias), (ASSOCIADO_PARCELA, 2, frozenset({"nf_parcela"})))

    def test_duas_parcelas_no_documento_vai_para_revisao(self):
        regs = [reg(1, "500,00", nf="000777123/1"), reg(2, "300,00", nf="000888456/2")]
        self.assertEqual(associar(ev(numeros=["777123", "888456"]), regs).status, REVISAO_SEM_VALOR)

    def test_valor_unico_tem_precedencia_sobre_parcela(self):
        regs = [reg(1, "500,00", nf="000777123/1"), reg(2, "300,00", nf="000888456/2")]
        a = associar(ev(valores=["500.00"], numeros=["888456"]), regs)
        self.assertEqual((a.status, a.contador), (ASSOCIADO, 1))


COD_A = "1" * 44
COD_B = "2" * 44


def doc(chave, assoc, *codigos):
    return DocumentoLote(chave, assoc, frozenset(codigos))


class VerificarParesTests(unittest.TestCase):
    def test_pares_concordantes_sao_confirmados(self):
        r = verificar_pares([doc("b", Associacao(ASSOCIADO, 3), COD_A), doc("x", Associacao(ASSOCIADO, 9), COD_B),
                             doc("c", Associacao(ASSOCIADO, 3), COD_A)])
        self.assertEqual([v for _, v in r], [CONFIRMADO_PAR, SEM_PAR, CONFIRMADO_PAR])

    def test_pares_divergentes_vao_para_revisao(self):
        r = verificar_pares([doc("b", Associacao(ASSOCIADO, 3), COD_A), doc("c", Associacao(ASSOCIADO, 4), COD_A)])
        self.assertEqual([(a.status, a.candidatos, v) for a, v in r],
                         [(REVISAO_DIVERGENCIA, (3, 4), DIVERGENCIA_PAR)] * 2)

    def test_empate_herda_titulo_do_par(self):
        r = verificar_pares([doc("b", Associacao(ASSOCIADO, 3), COD_A),
                             doc("c", Associacao(REVISAO_EMPATE, candidatos=(3, 4)), COD_A, COD_B)])
        self.assertEqual((r[1][0].status, r[1][0].contador, r[1][1]), (ASSOCIADO_PAR, 3, HERDADO_PAR))
        self.assertEqual(r[0][1], SEM_PAR)  # titulo herdado nao confirma quem o deu (seria circular)

    def test_empate_nao_herda_titulo_fora_dos_candidatos(self):
        r = verificar_pares([doc("b", Associacao(ASSOCIADO, 7), COD_A),
                             doc("c", Associacao(REVISAO_EMPATE, candidatos=(3, 4)), COD_A)])
        self.assertEqual((r[1][0].status, r[1][1]), (REVISAO_EMPATE, SEM_PAR))

    def test_sem_valor_herda_titulo_do_par(self):
        r = verificar_pares([doc("b", Associacao(ASSOCIADO, 5), COD_A), doc("c", Associacao(REVISAO_SEM_VALOR), COD_A)])
        self.assertEqual((r[1][0].status, r[1][0].contador), (ASSOCIADO_PAR, 5))

    def test_copia_identica_nao_conta_como_par(self):
        r = verificar_pares([doc("b", Associacao(ASSOCIADO, 3), COD_A), doc("b", Associacao(ASSOCIADO, 3), COD_A)])
        self.assertEqual([v for _, v in r], [SEM_PAR, SEM_PAR])

    def test_par_sem_titulo_nao_decide(self):
        r = verificar_pares([doc("b", Associacao(REVISAO_EMPATE, candidatos=(1, 2)), COD_A),
                             doc("c", Associacao(REVISAO_SEM_VALOR), COD_A)])
        self.assertEqual([(a.status, v) for a, v in r], [(REVISAO_EMPATE, SEM_PAR), (REVISAO_SEM_VALOR, SEM_PAR)])

    def test_herdado_conta_como_associado_no_gabarito(self):
        self.assertEqual(resultado_gabarito(Associacao(ASSOCIADO_PAR, 3), "03 COMP. 123 Gama.pdf"), ("3", "CERTO"))


from validacao_codigos import dv_mod11_dfe


def chave_nf(numero):
    """Chave de acesso ficticia e valida (UF 26, modelo 55) com o numero de NF dado."""
    base = "26" + "2601" + "12345678000195" + "55" + "001" + numero.zfill(9) + "1" + "12345678"
    return base + dv_mod11_dfe(base)


class ChaveDeAcessoTests(unittest.TestCase):
    REGS = [reg(1, "500,00", nf="000024248"), reg(2, "300,00", nf="000031000/2")]

    def test_numero_da_nf_vem_de_chave_valida_em_grupos(self):
        c = chave_nf("24248")
        self.assertEqual(numeros_nf_de_chaves(" ".join(c[i:i + 4] for i in range(0, 44, 4))), {"24248"})

    def test_chave_com_dv_errado_nao_conta(self):
        c = chave_nf("24248")
        self.assertEqual(numeros_nf_de_chaves(c[:-1] + str((int(c[-1]) + 1) % 10)), frozenset())

    def test_sem_valor_associa_pela_chave(self):
        e = extrair_evidencias("DANFE\nValor total 1.234,56\nChave de acesso " + chave_nf("24248"))
        a = associar(e, self.REGS)
        self.assertEqual((a.status, a.contador), (ASSOCIADO_CHAVE, 1))

    def test_numero_solto_no_texto_nao_basta(self):
        a = associar(extrair_evidencias("DANFE Nº 000.024.248 Valor total 1.234,56"), self.REGS)
        self.assertEqual(a.status, REVISAO_SEM_VALOR)

    def test_chave_vence_titulo_ligado_so_pelo_valor(self):
        # Decidido com a area em 15/12/2026: o valor sozinho coincidia com frete ou imposto retido.
        a = associar(extrair_evidencias("Total 300,00 chave " + chave_nf("24248")), self.REGS)
        self.assertEqual((a.status, a.contador), (ASSOCIADO_CHAVE, 1))


def frete(contador, fornecedor, codigo="77", valor="10,00"):
    r = reg(contador, valor, fornecedor=fornecedor)
    r["codigo_fornecedor"] = codigo
    return r


LISTA = "portal da acmelog\nfatura emissao vencimento\n000001/2026 01/01/2026 10/01/2026"


class ListagemTests(unittest.TestCase):
    # Mesma transportadora com dois nomes no _ESPELHO (mesmo codigo): dois grupos.
    # Grupo 1-3: valores 10, 11 e 12 (exclusivo: 11 e 12). Grupo 7-8: 10 e 13 (exclusivo: 13).
    REGS = ([frete(1, "Acmelog Ltda", valor="10,00"), frete(2, "Acmelog Ltda", valor="11,00"),
             frete(3, "Acmelog Ltda", valor="12,00")] + [frete(4, "Outra Ltda", "88")]
            + [frete(5, "Acmelog Ltda")] + [frete(6, "Outra Ltda", "88")]
            + [frete(7, "A & B Transportes", valor="10,00"), frete(8, "A & B Transportes", valor="13,00")])

    def test_grupos_ignoram_titulo_isolado(self):
        self.assertEqual(grupos_do_fornecedor("77", self.REGS), [(1, 2, 3), (7, 8)])

    def test_valor_decide_antes_da_ordem(self):
        docs = [Listagem(LISTA, Associacao(REVISAO_EMPATE), 10.0, frozenset({Decimal("10.00"), Decimal("13.00")})),
                Listagem(LISTA, Associacao(REVISAO_EMPATE), 20.0, frozenset({Decimal("10.00"), Decimal("11.00")}))]
        novas = associar_listagens(docs, self.REGS)
        self.assertEqual({i: (a.status, a.faixa) for i, a in novas.items()},
                         {0: (ASSOCIADO_LISTAGEM, (7, 8)), 1: (ASSOCIADO_LISTAGEM, (1, 2, 3))})

    def test_valor_de_um_grupo_e_ordem_para_o_resto(self):
        docs = [Listagem(LISTA, Associacao(REVISAO_EMPATE), 10.0, frozenset({Decimal("10.00")})),
                Listagem(LISTA, Associacao(REVISAO_EMPATE), 20.0, frozenset({Decimal("12.00")}))]
        novas = associar_listagens(docs, self.REGS)
        self.assertEqual({i: (a.status, a.faixa) for i, a in novas.items()},
                         {1: (ASSOCIADO_LISTAGEM, (1, 2, 3)), 0: (ASSOCIADO_ORDEM, (7, 8))})

    def test_copias_com_os_mesmos_valores_vao_pela_ordem(self):
        todos = frozenset(Decimal(v) for v in ("10.00", "11.00", "12.00", "13.00"))
        docs = [Listagem(LISTA, Associacao(REVISAO_EMPATE), 20.0, todos),
                Listagem(LISTA, Associacao(REVISAO_EMPATE), 10.0, todos)]
        novas = associar_listagens(docs, self.REGS)
        self.assertEqual({i: (a.status, a.faixa) for i, a in novas.items()},
                         {1: (ASSOCIADO_ORDEM, (1, 2, 3)), 0: (ASSOCIADO_ORDEM, (7, 8))})

    def test_liga_pela_ordem_de_entrada(self):
        docs = [Listagem(LISTA, Associacao(REVISAO_EMPATE), ordem=20.0),
                Listagem(LISTA, Associacao(REVISAO_SEM_VALOR), ordem=10.0)]
        novas = associar_listagens(docs, self.REGS)
        self.assertEqual({i: (a.status, a.faixa) for i, a in novas.items()},
                         {1: (ASSOCIADO_ORDEM, (1, 2, 3)), 0: (ASSOCIADO_ORDEM, (7, 8))})

    def test_numero_de_listagens_diferente_do_de_grupos_nao_decide(self):
        self.assertEqual(associar_listagens([Listagem(LISTA, Associacao(REVISAO_EMPATE), 1.0)], self.REGS), {})

    def test_listagem_unica_decidida_pelo_valor(self):
        docs = [Listagem(LISTA, Associacao(REVISAO_EMPATE), 1.0, frozenset({Decimal("13.00")}))]
        self.assertEqual(associar_listagens(docs, self.REGS)[0].faixa, (7, 8))

    def test_listagem_ja_associada_nao_muda(self):
        docs = [Listagem(LISTA, Associacao(ASSOCIADO, 1), 1.0), Listagem(LISTA, Associacao(REVISAO_EMPATE), 2.0)]
        self.assertEqual(associar_listagens(docs, self.REGS), {})

    def test_sem_leiaute_de_listagem_nao_decide(self):
        docs = [Listagem("acmelog boleto", Associacao(REVISAO_EMPATE), 1.0),
                Listagem("acmelog boleto", Associacao(REVISAO_EMPATE), 2.0)]
        self.assertEqual(associar_listagens(docs, self.REGS), {})


def pago(contador, vencimento):
    r = reg(contador, "100,00", fornecedor="Pessoa Teste")
    r["vencimento"] = vencimento
    return r


def empate(texto, ordem, papel="comprovante", candidatos=(1, 2)):
    return DocumentoEmpate(texto, Associacao(REVISAO_EMPATE, candidatos=candidatos), ordem, papel)


class EmpatePorDataEOrdemTests(unittest.TestCase):
    def test_mesma_data_vai_pela_ordem_de_entrada(self):
        regs = [pago(1, "10/01/2026"), pago(2, "10/01/2026")]
        novas = associar_empates([empate("pago 10/01/2026", 20.0), empate("pago 10/01/2026", 10.0)], regs)
        self.assertEqual({i: (a.status, a.contador) for i, a in novas.items()},
                         {1: (ASSOCIADO_ORDEM, 1), 0: (ASSOCIADO_ORDEM, 2)})

    def test_data_diferente_decide_antes_da_ordem(self):
        regs = [pago(1, "12/01/2026"), pago(2, "10/01/2026")]
        novas = associar_empates([empate("venc 12/01/2026", 10.0), empate("venc 10/01/2026", 20.0)], regs)
        self.assertEqual({i: a.contador for i, a in novas.items()}, {0: 1, 1: 2})

    def test_datas_diferentes_sem_data_no_documento_nao_decide(self):
        regs = [pago(1, "12/01/2026"), pago(2, "10/01/2026")]
        self.assertEqual(associar_empates([empate("sem data", 10.0), empate("venc 10/01/2026", 20.0)], regs), {})

    def test_papeis_separados_e_contagem_igual(self):
        regs = [pago(1, "10/01/2026"), pago(2, "10/01/2026")]
        docs = [empate("x", 1.0), empate("x", 2.0), empate("x", 3.0, "cobranca")]
        self.assertEqual(sorted(associar_empates(docs, regs)), [0, 1])

    def test_mais_documentos_que_titulos_nao_decide(self):
        regs = [pago(1, "10/01/2026"), pago(2, "10/01/2026")]
        self.assertEqual(associar_empates([empate("x", 1.0), empate("x", 2.0), empate("x", 3.0)], regs), {})


class ValorToleranteTests(unittest.TestCase):
    def test_formatos_de_ocr(self):
        v = valores_tolerantes("Total 1234,56 outro 2 345,10 ponto 3.456.78 letras 4.5O7,9O")
        self.assertTrue({Decimal("1234.56"), Decimal("2345.10"), Decimal("3456.78"), Decimal("4507.90")} <= v)

    def test_ultimo_recurso_associa_valor_unico(self):
        regs = [reg(1, "1.234,56", fornecedor="Gama"), reg(2, "80,00")]
        a = associar(extrair_evidencias("Total a pagar 1234,56"), regs)
        self.assertEqual((a.status, a.contador), (ASSOCIADO_TOLERANTE, 1))

    def test_redondo_e_baixo_sem_fornecedor_nao_decide(self):
        regs = [reg(1, "400,00", fornecedor="Gama Servicos"), reg(2, "80,00")]
        self.assertEqual(associar(extrair_evidencias("valor 400.00"), regs).status, REVISAO_SEM_VALOR)

    def test_redondo_e_baixo_com_fornecedor_decide(self):
        regs = [reg(1, "400,00", fornecedor="Gama Servicos"), reg(2, "80,00")]
        self.assertEqual(associar(extrair_evidencias("Gama valor 400.00"), regs).contador, 1)


class IrmaosSoPelaNfTests(unittest.TestCase):
    def test_mesmo_fornecedor_e_valor_separados_so_pela_nf_viram_empate(self):
        regs = [reg(1, "500,00", nf="1111", fornecedor="Delta Cargas"), reg(2, "500,00", nf="2222", fornecedor="Delta Cargas")]
        a = associar(extrair_evidencias("Delta Cargas NF 2222 valor 500,00"), regs)
        self.assertEqual((a.status, a.candidatos), (REVISAO_EMPATE, (1, 2)))

    def test_fornecedores_diferentes_continuam_pela_nf(self):
        regs = [reg(1, "500,00", nf="1111", fornecedor="Delta Cargas"), reg(2, "500,00", nf="2222", fornecedor="Omega Pecas")]
        a = associar(extrair_evidencias("NF 2222 valor 500,00"), regs)
        self.assertEqual((a.status, a.contador), (ASSOCIADO, 2))


class NfRotuladaTests(unittest.TestCase):
    """NF de poucos digitos so conta quando o documento a escreve com rotulo ("NF 07")."""

    def setUp(self):
        self.lote = [reg(1, "2.500,00", nf="000061997", fornecedor="Alfa Transportes"),
                     reg(2, "2.500,00", nf="000000007", fornecedor="Beta Representacoes")]

    def test_nf_curta_rotulada_desempata(self):
        a = associar(extrair_evidencias("Nome: BR REPRESENTACAO LTDA Valor: R$ 2.500,00 Descricao: NF 07"), self.lote)
        self.assertEqual((a.status, a.contador), (ASSOCIADO, 2))

    def test_numero_curto_sem_rotulo_nao_desempata(self):
        a = associar(extrair_evidencias("Agencia 07 Valor: R$ 2.500,00"), self.lote)
        self.assertEqual(a.status, REVISAO_EMPATE)

    def test_nf_curta_sozinha_nao_associa_sem_valor(self):
        a = associar(extrair_evidencias("Descricao: NF 07"), self.lote)
        self.assertEqual(a.status, REVISAO_SEM_VALOR)


class ChaveVenceValorTests(unittest.TestCase):
    def test_chave_de_acesso_vence_titulo_ligado_so_pelo_valor(self):
        regs = [reg(1, "95,00", fornecedor="Transportes Zeta"), reg(2, "1.009,00", nf="1376953", fornecedor="Alfa")]
        ev_ = replace(ev(valores=["95.00"]), nf_chave=frozenset({"1376953"}))
        a = associar(ev_, regs)
        self.assertEqual((a.status, a.contador), (ASSOCIADO_CHAVE, 2))

    def test_codigo_de_barras_continua_valendo_mais(self):
        regs = [reg(1, "95,00"), reg(2, "1.009,00", nf="1376953")]
        ev_ = replace(ev(valores=["95.00"], codigos=["95.00"]), nf_chave=frozenset({"1376953"}))
        self.assertEqual(associar(ev_, regs).contador, 1)


class CorrecaoGabaritoTests(unittest.TestCase):
    def test_correcao_confirmada_substitui_o_nome_manual(self):
        a = Associacao(ASSOCIADO, 23)
        self.assertEqual(resultado_gabarito(a, "04 0000001242 Fornecedor X.pdf"), ("4", "ERRADO"))
        self.assertEqual(resultado_gabarito(a, "04 0000001242 Fornecedor X.pdf", (23,)), ("23", "CERTO"))

    def test_ler_correcoes(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "correcoes.csv"
            caminho.write_text("caminho_relativo;contadores_corretos;fonte\nDia 01/04 x.pdf;23;area\nDia 01/05 y.pdf;;\n",
                               encoding="utf-8-sig")
            self.assertEqual(ler_correcoes(caminho), {"Dia 01/04 x.pdf": (23,)})
        self.assertEqual(ler_correcoes(None), {})


class ExecutarTests(unittest.TestCase):
    def test_ponta_a_ponta(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            cache = tmp / "cache"
            cache.mkdir()
            (cache / "abc.json").write_text(json.dumps({"textos": ["Total R$ 75,10"]}), encoding="utf-8")

            def gravar(nome, linhas):
                with open(tmp / nome, "w", newline="", encoding="utf-8-sig") as f:
                    w = csv.DictWriter(f, fieldnames=list(linhas[0]))
                    w.writeheader()
                    w.writerows(linhas)

            gravar("inv.csv", [
                {"id_documento": "D1", "caminho_relativo": "Dia 01/03 Gama.pdf", "lote": "Dia 01", "sha256": "abc"},
                {"id_documento": "D2", "caminho_relativo": "Dia 09/x.pdf", "lote": "Dia 09", "sha256": "abc"},
            ])
            gravar("cls.csv", [{"id_documento": "D1", "tipo": "BOLETO_COBRANCA"}])
            gravar("esp.csv", [reg(3, "75,10"), reg(4, "80,00")])
            saida = executar(tmp / "inv.csv", tmp / "cls.csv", tmp / "esp.csv", tmp / "out.csv", cache)
            self.assertEqual([(s["status"], s["contador"], s["conferencia_gabarito"]) for s in saida],
                             [(ASSOCIADO, "3", "CERTO"), (SEM_ESPELHO, "", "SEM_GABARITO")])
            self.assertTrue((tmp / "out.csv").exists())

    def test_lote_aceita_barra_invertida(self):
        self.assertIn("01) JAN/Dia 02", registros_por_lote([reg(1, "1,00", arquivo="01) JAN\\Dia 02\\_ESPELHO.pdf")]))


if __name__ == "__main__":
    unittest.main()
