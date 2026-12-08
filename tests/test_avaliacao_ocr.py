import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from avaliacao_ocr import expressoes_em, interpretar_osd, interpretar_tsv, normalizar, similaridade

CABECALHO = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"


def _linha(level, bloco, par, linha, palavra, conf, texto):
    return f"{level}\t1\t{bloco}\t{par}\t{linha}\t{palavra}\t0\t0\t0\t0\t{conf}\t{texto}"


class TestNormalizacao(unittest.TestCase):
    def test_remove_acento_caixa_e_espacos(self):
        self.assertEqual(normalizar("  RECIBO  de\nFÉRIAS "), "recibo de ferias")

    def test_expressoes_sem_acento(self):
        self.assertEqual(expressoes_em("Recibo de Férias"), ["recibo", "ferias"])

    def test_13_salario_variantes(self):
        for texto in ("13º SALÁRIO", "13o salario", "13 salário", "Décimo Terceiro"):
            self.assertIn("13_salario", expressoes_em(texto), texto)

    def test_nao_confunde_palavra_parcial(self):
        self.assertEqual(expressoes_em("pixel tedioso"), [])

    def test_texto_vazio(self):
        self.assertEqual(expressoes_em(""), [])


class TestTsv(unittest.TestCase):
    def test_reconstroi_linhas_e_confiancas(self):
        tsv = "\n".join([
            CABECALHO,
            _linha(4, 1, 1, 1, 0, -1, ""),
            _linha(5, 1, 1, 1, 1, 95.5, "RECIBO"),
            _linha(5, 1, 1, 1, 2, 90, "DE"),
            _linha(5, 1, 1, 2, 1, 40, "FÉRIAS"),
        ])
        texto, confiancas = interpretar_tsv(tsv)
        self.assertEqual(texto, "RECIBO DE\nFÉRIAS")
        self.assertEqual(confiancas, [95.5, 90.0, 40.0])

    def test_ignora_palavras_vazias_e_conf_invalida(self):
        tsv = "\n".join([CABECALHO, _linha(5, 1, 1, 1, 1, 80, "  "), _linha(5, 1, 1, 1, 2, "x", "A")])
        texto, confiancas = interpretar_tsv(tsv)
        self.assertEqual(texto, "A")
        self.assertEqual(confiancas, [])

    def test_tsv_vazio(self):
        self.assertEqual(interpretar_tsv(CABECALHO), ("", []))


class TestOsdESimilaridade(unittest.TestCase):
    def test_osd(self):
        saida = "Page number: 0\nOrientation in degrees: 270\nRotate: 90\nOrientation confidence: 12.34\n"
        self.assertEqual(interpretar_osd(saida), (90, 12.34))

    def test_osd_incompleto(self):
        self.assertEqual(interpretar_osd("erro"), (None, None))

    def test_similaridade_ignora_acento_e_espacos(self):
        self.assertEqual(similaridade("Férias  2026", "ferias 2026"), 1.0)
        self.assertLess(similaridade("abc", "xyz"), 0.5)


if __name__ == "__main__":
    unittest.main()
