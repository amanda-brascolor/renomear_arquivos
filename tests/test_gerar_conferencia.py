import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gerar_conferencia as gc  # noqa: E402

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def linha(id_doc, estado, tipo="NAO_IDENTIFICADO", motivos="", alertas="", duplicata=""):
    return {
        "id_documento": id_doc, "caminho_relativo": f"01) JAN/Dia 02/{id_doc} ação.pdf", "lote": "01) JAN",
        "duplicata_de": duplicata, "tipo": tipo, "subtipo": "", "finalidade": "", "estado": estado,
        "motivos": motivos, "alertas": alertas, "evidencias": "regra: trecho\x0b com <sinal> & aspas\"",
    }


def base():
    linhas = [linha(f"B{i:03d}", "IDENTIFICADO", "BOLETO_COBRANCA") for i in range(60)]
    linhas += [linha(f"F{i:03d}", "IDENTIFICADO", "FATURA") for i in range(3)]
    linhas += [linha(f"C{i:03d}", "IDENTIFICADO", "BOLETO_COBRANCA", alertas="ARQUIVO_COMPOSTO:NOTA_FISCAL") for i in range(8)]
    linhas += [linha(f"O{i:03d}", "REVISAO_MANUAL", "NOTA_FISCAL", motivos="OCR_NAO_CONFIAVEL") for i in range(30)]
    linhas += [linha(f"A{i:03d}", "REVISAO_MANUAL", motivos="AGENDAMENTO_NAO_COMPROVA_PAGAMENTO | OCR_NAO_CONFIAVEL") for i in range(4)]
    linhas += [linha(f"I{i:03d}", "INCONCLUSIVO", motivos="SEM_ASSINATURA_DESCRITIVA") for i in range(25)]
    linhas += [linha("D001", "IDENTIFICADO", "FATURA", duplicata="F000")]
    return linhas


class TestSelecao(unittest.TestCase):
    def test_cotas_por_estrato(self):
        amostra = gc.selecionar_amostra(base())
        grupos = {}
        for grupo, _ in amostra:
            grupos[grupo] = grupos.get(grupo, 0) + 1
        self.assertEqual(grupos["IDENTIFICADO: arquivo composto"], 5)
        self.assertEqual(grupos["IDENTIFICADO: BOLETO_COBRANCA"], 10)  # 60 + 3 compostos restantes >= 50
        self.assertEqual(grupos["IDENTIFICADO: FATURA"], 3)
        self.assertEqual(grupos["REVISAO_MANUAL: AGENDAMENTO_NAO_COMPROVA_PAGAMENTO"], 4)
        self.assertEqual(grupos["REVISAO_MANUAL: OCR_NAO_CONFIAVEL"], 10)
        self.assertEqual(grupos["INCONCLUSIVO"], 10)

    def test_sem_documentos_repetidos_nem_copias(self):
        ids = [l["id_documento"] for _, l in gc.selecionar_amostra(base())]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertNotIn("D001", ids)

    def test_motivo_raro_e_sorteado_antes(self):
        amostra = gc.selecionar_amostra(base())
        ocr = [l for g, l in amostra if g == "REVISAO_MANUAL: OCR_NAO_CONFIAVEL"]
        self.assertTrue(all(l["id_documento"].startswith("O") for l in ocr))

    def test_semente_fixa_e_reprodutivel(self):
        a = [l["id_documento"] for _, l in gc.selecionar_amostra(base(), 1)]
        b = [l["id_documento"] for _, l in gc.selecionar_amostra(base(), 1)]
        self.assertEqual(a, b)


class TestXlsx(unittest.TestCase):
    def test_link_relativo_codificado(self):
        self.assertEqual(gc.link_relativo("amostra", "01) JAN/Dia 02/a ç.pdf"),
                         "amostra/01)%20JAN/Dia%2002/a%20%C3%A7.pdf")

    def test_coluna_letra(self):
        self.assertEqual([gc._coluna_letra(i) for i in (0, 25, 26, 27)], ["A", "Z", "AA", "AB"])

    def test_pacote_valido(self):
        amostra = gc.selecionar_amostra(base())
        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / "conf.xlsx"
            gc.gravar_xlsx(destino, amostra)
            with zipfile.ZipFile(destino) as pacote:
                self.assertIsNone(pacote.testzip())
                for nome in pacote.namelist():
                    ElementTree.fromstring(pacote.read(nome))  # todo XML bem formado
                folha = ElementTree.fromstring(pacote.read("xl/worksheets/sheet1.xml"))
                rels = pacote.read("xl/worksheets/_rels/sheet1.xml.rels").decode("utf-8")
        linhas = folha.findall("m:sheetData/m:row", NS)
        self.assertEqual(len(linhas), len(amostra) + 1)
        cabecalho = [c.find("m:is/m:t", NS).text for c in linhas[0]]
        self.assertEqual(cabecalho, [c.titulo for c in gc.COLUNAS])
        self.assertEqual(len(folha.findall("m:hyperlinks/m:hyperlink", NS)), len(amostra))
        self.assertEqual(len(folha.findall("m:dataValidations/m:dataValidation", NS)), 4)
        self.assertIn('TargetMode="External"', rels)
        self.assertNotIn("\x0b", rels)


if __name__ == "__main__":
    unittest.main()
