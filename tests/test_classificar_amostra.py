import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import classificacao_documental as cd
from cache_textos import gravar_cache, ler_cache
from classificar_amostra import executar

CAMPOS = ("id_documento", "caminho_relativo", "lote", "sha256", "duplicata_de", "origem_texto", "qualidade_ocr", "codigos_validos")


class TestClassificarAmostra(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name)
        self.cache = self.pasta / "cache"
        gravar_cache("aaa", ["Comprovante de Pagamento DARF numerado"], ["digital"], [], self.cache)
        gravar_cache("bbb", ["Recibo do pagador"], ["ocr"], [70.04], self.cache)
        self.inventario = self.pasta / "inventario.csv"
        linhas = [
            ("D1", "Dia 02/a.pdf", "Dia 02", "aaa", "", "digital", "SEM_OCR", "CODIGO_PAGAMENTO:1"),
            ("D2", "Dia 05/b.pdf", "Dia 05", "bbb", "", "ocr", "NAO_CONFIAVEL", "CODIGO_PAGAMENTO:1"),
            ("D3", "Dia 05/c.pdf", "Dia 05", "aaa", "D1", "digital", "SEM_OCR", "CODIGO_PAGAMENTO:1"),
            ("D4", "Dia 06/d.pdf", "Dia 06", "ccc", "", "ocr", "UTILIZAVEL", ""),
        ]
        with self.inventario.open("w", newline="", encoding="utf-8-sig") as arquivo:
            escritor = csv.writer(arquivo)
            escritor.writerow(CAMPOS)
            escritor.writerows(linhas)

    def tearDown(self):
        self._tmp.cleanup()

    def test_cache_ida_e_volta(self):
        self.assertEqual(ler_cache("bbb", self.cache)["confiancas_ocr"], [70.0])
        self.assertIsNone(ler_cache("zzz", self.cache))

    def test_executar(self):
        destino = self.pasta / "saida.csv"
        linhas = executar(self.inventario, destino, self.cache)
        por_id = {linha["id_documento"]: linha for linha in linhas}
        self.assertEqual(por_id["D1"]["tipo"], cd.COMPROVANTE_PAGAMENTO_TRIBUTO)
        self.assertEqual(por_id["D1"]["estado"], cd.IDENTIFICADO)
        self.assertEqual(por_id["D2"]["tipo"], cd.BOLETO_COBRANCA)
        self.assertEqual(por_id["D2"]["estado"], cd.REVISAO_MANUAL)
        self.assertEqual(por_id["D3"]["tipo"], por_id["D1"]["tipo"])  # copia identica
        self.assertEqual(por_id["D3"]["duplicata_de"], "D1")
        self.assertEqual((por_id["D4"]["estado"], por_id["D4"]["motivos"]), (cd.INCONCLUSIVO, "TEXTO_NAO_DISPONIVEL"))
        with destino.open(encoding="utf-8-sig") as arquivo:
            self.assertEqual(len(list(csv.DictReader(arquivo))), 4)


if __name__ == "__main__":
    unittest.main()
