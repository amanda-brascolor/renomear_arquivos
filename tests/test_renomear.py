import csv
import tempfile
import unittest
from pathlib import Path

from espelho import localizar_espelhos
from inventario_documental import listar_pdfs
from renomear import (Plano, comparar_com_manual, copiar, cortar_fornecedor, limpar, nome_final, planejar,
                      resumo_comparacao, sem_colisao, titulos_do_nome)


def titulo(contador, nf="0001234567", fornecedor="Fornecedor Exemplo Ltda"):
    return {"contador": str(contador), "nro_nf": nf, "fornecedor": fornecedor}


def gravar_csv(caminho, linhas):
    with caminho.open("w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(linhas[0]))
        escritor.writeheader()
        escritor.writerows(linhas)


class NomeFinalTests(unittest.TestCase):
    def test_cobranca_e_comprovante(self):
        self.assertEqual(nome_final([titulo(7)], False), "07 0001234567 Fornecedor Exemplo Ltda.pdf")
        self.assertEqual(nome_final([titulo(7)], True), "07 COMP. 0001234567 Fornecedor Exemplo Ltda.pdf")

    def test_varios_titulos_usa_faixa_e_dados_do_primeiro(self):
        nome = nome_final([titulo(5, "222", "Beta"), titulo(3, "111", "Alfa"), titulo(4)], False)
        self.assertEqual(nome, "03-05 111 Alfa.pdf")

    def test_comprovante_de_varios_titulos_lista_cada_contador(self):
        nome = nome_final([titulo(9, "999"), titulo(1, "111", "Alfa"), titulo(2), titulo(5)], True)
        self.assertEqual(nome, "01, 02, 05, 09 COMP. 111 Alfa.pdf")

    def test_nf_com_barra_e_caracteres_proibidos(self):
        self.assertEqual(nome_final([titulo(12, "123/1", 'Empresa A/B: "X"')], False), "12 1231 Empresa A B X.pdf")

    def test_sem_nf(self):
        self.assertEqual(nome_final([titulo(1, "", "Alfa")], True), "01 COMP. Alfa.pdf")

    def test_fornecedor_longo_cortado_na_palavra(self):
        nome = cortar_fornecedor("Industria e Comercio de Embalagens Exemplo Ltda")
        self.assertLessEqual(len(nome), 30)
        self.assertEqual(nome, "Industria e Comercio de")

    def test_limpar(self):
        self.assertEqual(limpar("  a  <b>  "), "a b")

    def test_colisao_ganha_sufixo(self):
        usados = set()
        self.assertEqual(sem_colisao("01 X.pdf", usados), "01 X.pdf")
        self.assertEqual(sem_colisao("01 x.pdf", usados), "01 x (2).pdf")


class PlanejarECopiarTests(unittest.TestCase):
    def test_associado_renomeia_e_revisao_vai_para_subpasta(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            gravar_csv(base / "assoc.csv", [
                {"id_documento": "D1", "caminho_relativo": "Dia 01/scan1.pdf", "lote": "Dia 01", "tipo": "BOLETO_COBRANCA",
                 "status": "ASSOCIADO", "contador": "2"},
                {"id_documento": "D2", "caminho_relativo": "Dia 01/scan2.pdf", "lote": "Dia 01", "tipo": "COMPROVANTE_PAGAMENTO_BOLETO",
                 "status": "ASSOCIADO_PAR", "contador": "2"},
                {"id_documento": "D3", "caminho_relativo": "Dia 01/scan3.pdf", "lote": "Dia 01", "tipo": "NOTA_FISCAL",
                 "status": "REVISAO_EMPATE", "contador": ""},
            ])
            gravar_csv(base / "class.csv", [
                {"id_documento": "D1", "tipo": "BOLETO_COBRANCA"},
                {"id_documento": "D2", "tipo": "COMPROVANTE_PAGAMENTO_BOLETO"},
                {"id_documento": "D3", "tipo": "NOTA_FISCAL"},
            ])
            gravar_csv(base / "espelho.csv", [
                {"arquivo": "Dia 01/_ESPELHO.pdf", "contador": "2", "nro_nf": "555", "fornecedor": "Alfa", "valor": "10,00"},
            ])
            planos = planejar(base / "assoc.csv", base / "class.csv", base / "espelho.csv")
            self.assertEqual([(p.acao, p.destino) for p in planos], [
                ("RENOMEAR", "Dia 01/02 555 Alfa.pdf"),
                ("RENOMEAR", "Dia 01/02 COMP. 555 Alfa.pdf"),
                ("REVISAO", "Dia 01/_REVISAO/scan3.pdf"),
            ])
            origem, saida = base / "origem", base / "saida"
            (origem / "Dia 01").mkdir(parents=True)
            for n in ("scan1.pdf", "scan2.pdf", "scan3.pdf"):
                (origem / "Dia 01" / n).write_bytes(b"%PDF-1.4 teste")
            self.assertEqual(copiar(planos, origem, saida), 3)
            self.assertTrue((saida / "Dia 01" / "02 COMP. 555 Alfa.pdf").is_file())
            self.assertTrue((origem / "Dia 01" / "scan1.pdf").is_file())   # original intacto
            self.assertEqual(copiar(planos, origem, saida), 0)               # nao sobrescreve


class SaidaDentroDaPastaTests(unittest.TestCase):
    def test_subpastas_de_saida_nao_sao_lidas_como_entrada(self):
        with tempfile.TemporaryDirectory() as tmp:
            mes = Path(tmp) / "05) MAI"
            for rel in ("DIA 14/scan.pdf", "DIA 14/_ESPELHO.pdf", "_RENOMEADOS/DIA 14/01 X.pdf",
                        "_RENOMEADOS/DIA 14/_ESPELHO.pdf", "_RENOMEADOS/DIA 14/_REVISAO/scan.pdf"):
                (mes / rel).parent.mkdir(parents=True, exist_ok=True)
                (mes / rel).write_bytes(b"%PDF-1.4")
            self.assertEqual([p.relative_to(mes).as_posix() for p in listar_pdfs(mes)], ["DIA 14/scan.pdf"])
            self.assertEqual([p.relative_to(mes).as_posix() for p in localizar_espelhos(mes)], ["DIA 14/_ESPELHO.pdf"])


class ComparacaoComNomeManualTests(unittest.TestCase):
    def plano(self, original, destino, acao="RENOMEAR"):
        return Plano("D1", f"DIA 01/{original}", "DIA 01", "", "ASSOCIADO", f"DIA 01/{destino}", acao, "")

    def test_prefixo_do_nome(self):
        self.assertEqual(titulos_do_nome("07 COMP. 123 Alfa.pdf"), {7})
        self.assertEqual(titulos_do_nome("03 - 05 123 Alfa.pdf"), {3, 4, 5})
        self.assertEqual(titulos_do_nome("01, 02, 05 COMP. 123 Alfa.pdf"), {1, 2, 5})
        self.assertEqual(titulos_do_nome("08 e 09 Alfa.pdf"), {8, 9})
        self.assertEqual(titulos_do_nome("01-03 COMP. 1"), titulos_do_nome("01, 02, 03 COMP. 1"))
        self.assertIsNone(titulos_do_nome("0001234567 Alfa.pdf"))
        self.assertIsNone(titulos_do_nome("boleto.pdf"))

    def test_contagem(self):
        planos = [
            self.plano("07 Alfa.pdf", "07 123 Alfa.pdf"),
            self.plano("7 COMP. Alfa.pdf", "07 COMP. 123 Alfa.pdf"),
            self.plano("08 Comprovante Alfa.pdf", "08 COMP. 123 Alfa.pdf"),
            self.plano("09 Compesa.pdf", "10 123 Compesa.pdf"),
            self.plano("boleto.pdf", "11 123 Beta.pdf"),
            self.plano("12 Gama.pdf", "_REVISAO/12 Gama.pdf", acao="REVISAO"),
        ]
        contagem = comparar_com_manual(planos)
        self.assertEqual(contagem, {"MESMO_TITULO": 2, "SO_MARCA_COMP": 1, "TITULO_DIFERENTE": 1, "SEM_NOME_MANUAL": 1})
        self.assertIn("mesmo titulo em 75.0%", resumo_comparacao(contagem))

    def test_sem_nomes_manuais(self):
        contagem = comparar_com_manual([self.plano("boleto.pdf", "01 123 Alfa.pdf")])
        self.assertIn("nenhum arquivo com nome manual", resumo_comparacao(contagem))


class RelatorioRevisaoTests(unittest.TestCase):
    def test_planilha_com_motivo_claro_link_e_titulo_sem_comprovante(self):
        import zipfile
        from xml.dom.minidom import parseString
        from relatorio_revisao import motivo_claro
        from renomear import gerar_relatorio
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            gravar_csv(tmp / "assoc.csv", [{"id_documento": "D1", "candidatos": "3 4"}])
            gravar_csv(tmp / "esp.csv", [{"arquivo": "DIA 01/_ESPELHO.pdf", "contador": "5", "fornecedor": "Alfa",
                                          "nro_nf": "123", "valor": "10,00", "vencimento": "01/06/2026"}])
            gravar_csv(tmp / "tit.csv", [{"lote": "DIA 01", "contador": "5", "status": "SEM_COMPROVANTE",
                                          "forma_pgto": "Boleto", "em_revisao": "1"},
                                         {"lote": "DIA 01", "contador": "6", "status": "COMPROVANTE_OK"}])
            planos = [Plano("D1", "DIA 01/x.pdf", "DIA 01", "BOLETO_COBRANCA", "REVISAO_EMPATE",
                            "DIA 01/_REVISAO/x.pdf", "REVISAO", "REVISAO_EMPATE"),
                      Plano("D2", "DIA 01/y.pdf", "DIA 01", "", "ASSOCIADO", "DIA 01/05 y.pdf", "RENOMEAR", "")]
            destino = gerar_relatorio(planos, tmp / "assoc.csv", tmp / "esp.csv", tmp / "tit.csv",
                                      tmp / "saida" / "_RELATORIO_REVISAO.xlsx", None, copias=True)
            with zipfile.ZipFile(destino) as z:
                for nome in z.namelist():
                    parseString(z.read(nome))
                aba1 = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
                aba2 = z.read("xl/worksheets/sheet2.xml").decode("utf-8")
                rels = z.read("xl/worksheets/_rels/sheet1.xml.rels").decode("utf-8")
        self.assertIn(motivo_claro("REVISAO_EMPATE"), aba1)
        self.assertIn("3, 4", aba1)
        self.assertNotIn("y.pdf", aba1)
        self.assertIn('Target="DIA%2001/_REVISAO/x.pdf"', rels)
        self.assertIn("Alfa", aba2)
        self.assertEqual(aba2.count("<row "), 2)

    def test_motivo_desconhecido_fica_visivel(self):
        from relatorio_revisao import motivo_claro
        self.assertEqual(motivo_claro("NOVO_MOTIVO"), "NOVO_MOTIVO")


if __name__ == "__main__":
    unittest.main()
