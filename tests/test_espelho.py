import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from espelho import (
    Trecho, coluna_de, conferir_com_nomes, conferir_totais, interpretar_nome_manual,
    interpretar_paginas, localizar_espelhos, normalizar_nro_nf, trechos_da_linha, valor_decimal,
)

# Dados ficticios, nas posicoes horizontais do leiaute real do ERP.
CABECALHO_PAGINA = [
    [Trecho(987, 1156, "Empresa Ficticia - 01/01/26 - 10:00 - Pág.:1/1")],
    [Trecho(12, 173, "Relatório Contas a Pagar por Vencimento"), Trecho(1103, 1156, "Contas a pagar")],
    [Trecho(27, 90, "Vencimento/Pgto"), Trecho(98, 100, ":"), Trecho(103, 140, "05/02/2026")],
    [Trecho(27, 60, "Liquidado"), Trecho(98, 100, ":"), Trecho(103, 106, "S")],
    [Trecho(12, 56, "Lançamento"), Trecho(46, 77, "Emissão"), Trecho(97, 130, "Contador")],
]


def registro(contador, nf, fornecedor, obs, valor, forma="BoletoSim", lancamento="NFFO000001/1",
             emissao=Trecho(46, 87, "31/12/2025")):
    linha = [Trecho(12, 69, lancamento)]
    if emissao:
        linha.append(emissao)
    linha += [
        Trecho(105, 110, contador), Trecho(120, 168, nf), Trecho(179, 260, fornecedor),
        Trecho(267, 410, obs), Trecho(453, 484, valor), Trecho(500, 541, "05/02/2026"),
        Trecho(549, 565, "0,00"), Trecho(577, 593, "0,00"), Trecho(606, 622, "0,00"),
        Trecho(628, 643, "Sim"), Trecho(658, 699, forma), Trecho(704, 816, "Conta Ficticia"),
        Trecho(806, 824, "1234"), Trecho(910, 951, "05/02/2026"), Trecho(990, 1022, "0000001"),
        Trecho(1029, 1047, "5101"), Trecho(1074, 1109, "Empresa"), Trecho(1108, 1122, "S21"),
    ]
    return linha


def total(quantidade, valor):
    return [Trecho(103, 112, quantidade), Trecho(450, 486, valor), Trecho(500, 536, "0"),
            Trecho(549, 565, "0,00"), Trecho(1089, 1094, "0")]


def pagina_exemplo():
    return CABECALHO_PAGINA + [
        [Trecho(12, 80, "Vencimento/Pgto:"), Trecho(83, 120, "05/02/2026")],
        [Trecho(18, 60, "Descrição:"), Trecho(61, 110, "Banco A Web")],
        registro("1", "000111222/3", "Fornecedor Um", "PEDIDO DE MATERIAL -", "1.000,50"),
        [Trecho(267, 333, "SETOR X")],
        registro("2", "01.2026", "Fornecedor Dois", "CONTA MENSAL", "99,50"),
        total("2", "1.100,00"),
        [Trecho(18, 60, "Descrição:"), Trecho(61, 110, "Banco B Web")],
        registro("3", "05022026", "Banco B", "Tarifas", "18,00", forma="C.DébitoSim",
                 lancamento="CP1234505/02/2026", emissao=None),
        total("1", "18,00"),
        total("3", "1.118,00"),
        total("3", "1.118,00"),
    ]


class TestUtilitarios(unittest.TestCase):
    def test_valor_decimal(self):
        self.assertEqual(valor_decimal("2.689,78"), Decimal("2689.78"))
        self.assertEqual(valor_decimal("0,75"), Decimal("0.75"))
        self.assertIsNone(valor_decimal("05/02/2026"))
        self.assertIsNone(valor_decimal("abc"))

    def test_nro_nf_normalizado_como_nos_nomes_de_arquivo(self):
        self.assertEqual(normalizar_nro_nf("000492378/3"), "0004923783")
        self.assertEqual(normalizar_nro_nf("01.2026"), "01.2026")
        self.assertEqual(normalizar_nro_nf("OC22779"), "OC22779")

    def test_coluna_pelo_inicio(self):
        self.assertEqual(coluna_de(12), "lancamento")
        self.assertEqual(coluna_de(103), "contador")
        self.assertEqual(coluna_de(105), "contador")
        self.assertEqual(coluna_de(450), "valor")
        self.assertEqual(coluna_de(658), "forma_pgto")
        self.assertEqual(coluna_de(1108), "classificacao")

    def test_trechos_separam_campos_sobrepostos(self):
        # "NFFO1" (x 12-40) e "31/12/2025" (x 30-70) sobrepostos, intercalados na tela
        chars = [{"x0": 12 + i * 5, "x1": 17 + i * 5, "text": t} for i, t in enumerate("NFFO1")]
        chars += [{"x0": 30 + i * 4, "x1": 34 + i * 4, "text": t} for i, t in enumerate("31/12/2025")]
        textos = [t.texto for t in trechos_da_linha(chars)]
        self.assertEqual(textos, ["NFFO1", "31/12/2025"])

    def test_nf_longa_colada_no_fornecedor_e_cortada(self):
        chars = [{"x0": 150 + i * 4, "x1": 154 + i * 4, "text": t} for i, t in enumerate("REEMB.DESP.Fulano")]
        textos = [t.texto for t in trechos_da_linha(chars)]
        # o 8º caractere comeca em x=178, depois do inicio do fornecedor (177)
        self.assertEqual(textos, ["REEMB.D", "ESP.Fulano"])


class TestCamposColados(unittest.TestCase):
    def test_pix_dinamico_e_despesa_com_empresa(self):
        linha = registro("1", "123", "Fornecedor", "OBS", "10,00")
        linha = [t for t in linha if t.x0 not in (628, 658, 1029, 1074, 1108)]
        linha += [Trecho(628, 690, "Sim Pix dinâmicoSim"), Trecho(1029, 1080, "2204 Empresa"),
                  Trecho(1108, 1122, "S21")]
        r = interpretar_paginas("x.pdf", [(1, CABECALHO_PAGINA + [linha])]).registros[0]
        self.assertEqual((r.conferido, r.forma_pgto, r.liquidado), ("Sim", "Pix dinâmico", "Sim"))
        self.assertEqual((r.despesa, r.empresa), ("2204", "Empresa"))


class TestInterpretacao(unittest.TestCase):
    def setUp(self):
        self.resultado = interpretar_paginas("x.pdf", [(1, pagina_exemplo()), (2, [[Trecho(10, 90, "Extrato Mensal")]])])

    def test_paginas(self):
        self.assertEqual(self.resultado.paginas_relatorio, [1])
        self.assertEqual(self.resultado.paginas_outras, [2])

    def test_filtros_do_cabecalho(self):
        self.assertEqual(self.resultado.filtros["Vencimento/Pgto"], "05/02/2026")
        self.assertEqual(self.resultado.filtros["Liquidado"], "S")

    def test_registros_e_campos(self):
        regs = self.resultado.registros
        self.assertEqual([r.contador for r in regs], ["1", "2", "3"])
        r1 = regs[0]
        self.assertEqual(r1.grupo, "Banco A Web")
        self.assertEqual(r1.data_referencia, "05/02/2026")
        self.assertEqual(r1.nro_nf_normalizado, "0001112223")
        self.assertEqual(r1.fornecedor, "Fornecedor Um")
        self.assertEqual(r1.observacoes, "PEDIDO DE MATERIAL - SETOR X")  # continuacao
        self.assertEqual(r1.valor, "1.000,50")
        self.assertEqual(r1.forma_pgto, "Boleto")
        self.assertEqual(r1.liquidado, "Sim")
        self.assertEqual(r1.dt_liquidacao, "05/02/2026")
        self.assertEqual(r1.empresa, "Empresa")
        self.assertEqual(r1.classificacao, "S21")
        self.assertEqual(r1.alertas, "")

    def test_lancamento_colado_na_emissao(self):
        r3 = self.resultado.registros[2]
        self.assertEqual(r3.lancamento, "CP12345")
        self.assertEqual(r3.emissao, "05/02/2026")
        self.assertEqual(r3.forma_pgto, "C.Débito")
        self.assertEqual(r3.grupo, "Banco B Web")

    def test_totais_conferem(self):
        self.assertEqual(len(self.resultado.totais), 4)
        self.assertEqual(conferir_totais(self.resultado), [])

    def test_divergencia_de_total_e_detectada(self):
        self.resultado.registros.pop(1)
        problemas = conferir_totais(self.resultado)
        self.assertTrue(any(p.startswith("TOTAL_GRUPO_DIVERGENTE") for p in problemas))
        self.assertTrue(any(p.startswith("TOTAL_GERAL_DIVERGENTE") for p in problemas))

    def test_contador_repetido(self):
        self.resultado.registros[1].contador = "1"
        self.assertTrue(any(p.startswith("CONTADOR_REPETIDO: 1") for p in conferir_totais(self.resultado)))

    def test_sem_relatorio(self):
        vazio = interpretar_paginas("y.pdf", [(1, [[Trecho(10, 90, "Extrato Mensal")]])])
        self.assertEqual(conferir_totais(vazio), ["SEM_PAGINA_DE_RELATORIO"])


class TestNomesManuais(unittest.TestCase):
    def test_interpretar_nome(self):
        n = interpretar_nome_manual("01 COMP.  0001112223 Fornecedor Um.pdf")
        self.assertEqual((n.contadores, n.comprovante, n.resto), ((1,), True, "0001112223 Fornecedor Um"))
        n = interpretar_nome_manual("12  COMP 0001 X.PDF")
        self.assertEqual((n.contadores, n.comprovante), ((12,), True))
        n = interpretar_nome_manual("02 comp. 0001 X.pdf")
        self.assertTrue(n.comprovante)
        n = interpretar_nome_manual("01-03  0001 X.pdf")
        self.assertEqual((n.contadores, n.comprovante), ((1, 2, 3), False))
        n = interpretar_nome_manual("05 COMPESA conta.pdf")  # "COMP" dentro de palavra nao e marca
        self.assertFalse(n.comprovante)
        n = interpretar_nome_manual("82 com 0000012345 Fornecedor.pdf")
        self.assertEqual((n.comprovante, n.resto), (True, "0000012345 Fornecedor"))
        self.assertFalse(interpretar_nome_manual("07 Comercial X.pdf").comprovante)
        n = interpretar_nome_manual("80 -81  Imposto Municipio.pdf")
        self.assertEqual(n.contadores, (80, 81))
        self.assertIsNone(interpretar_nome_manual("90-83 CHEQUE FUNDO FIXO.pdf"))  # faixa invertida: nao adivinhar
        self.assertIsNone(interpretar_nome_manual("Relatório Contas a Pagar.pdf"))

    def test_conferir_com_nomes(self):
        regs = interpretar_paginas("x.pdf", [(1, pagina_exemplo())]).registros
        nomes = [
            "01 0001112223 Fornecedor Um.pdf", "01 COMP. 0001112223 Fornecedor Um.pdf",
            "02 01.2026 Fornecedor Dois.pdf",
            "04 9999 Outro.pdf", "sem prefixo.pdf",
        ]
        r = conferir_com_nomes(regs, nomes)
        self.assertEqual(r["registro_sem_arquivo"], ["3"])
        self.assertEqual(r["registro_sem_comprovante_nomeado"], ["2"])
        self.assertEqual(r["nf_do_nome_diferente"], [])
        self.assertEqual(r["prefixo_sem_registro"], ["4"])
        self.assertEqual(r["arquivo_sem_prefixo"], ["sem prefixo.pdf"])
        self.assertEqual(r["registro_em_arquivo_de_faixa"], [])

    def test_faixa_so_confere_nf_do_primeiro(self):
        regs = interpretar_paginas("x.pdf", [(1, pagina_exemplo())]).registros
        r = conferir_com_nomes(regs, ["01-03 0001112223 Fornecedor Um.pdf", "01-03 COMP. 0001112223 F.pdf"])
        self.assertEqual(r["registro_sem_arquivo"], [])
        self.assertEqual(r["registro_em_arquivo_de_faixa"], ["1", "2", "3"])
        self.assertEqual(r["nf_do_nome_diferente"], [])


class TestLocalizacao(unittest.TestCase):
    def test_variacoes_de_nome(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for nome in ["_ESPELHO .pdf", "_ESPELHO.pdf", "_ESPELHO _merged (4).pdf", "01 COMP. X.pdf", "espelho.pdf"]:
                (base / nome).write_bytes(b"%PDF-1.4")
            nomes = [p.name for p in localizar_espelhos(base)]
            self.assertEqual(sorted(nomes), sorted(["_ESPELHO .pdf", "_ESPELHO.pdf", "_ESPELHO _merged (4).pdf"]))


class TestEspelhoSemTexto(unittest.TestCase):
    def test_pdf_com_letras_desenhadas_avisa_sem_texto(self):
        import tempfile
        import fitz
        from espelho import SEM_TEXTO_DIGITAL, conferir_totais, ler_espelho
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "_ESPELHO.pdf"
            doc = fitz.open()
            pagina = doc.new_page()
            pagina.draw_line((50, 50), (300, 50))  # so desenho, nenhum caractere
            doc.save(caminho)
            doc.close()
            resultado = ler_espelho(caminho)
        self.assertEqual(resultado.erro, SEM_TEXTO_DIGITAL)
        self.assertEqual(resultado.registros, [])
        self.assertIn("Print to PDF", conferir_totais(resultado)[0])


if __name__ == "__main__":
    unittest.main()
