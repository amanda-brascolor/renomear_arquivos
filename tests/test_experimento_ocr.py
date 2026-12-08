import sys
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experimento_ocr import binarizar, comparar, limiar_otsu


class TestOtsu(unittest.TestCase):
    def test_separa_dois_picos(self):
        histograma = [0] * 256
        histograma[30] = 500
        histograma[220] = 500
        limiar = limiar_otsu(histograma)
        self.assertGreaterEqual(limiar, 30)
        self.assertLess(limiar, 220)

    def test_histograma_vazio(self):
        self.assertEqual(limiar_otsu([0] * 256), 128)

    def test_um_unico_nivel(self):
        histograma = [0] * 256
        histograma[100] = 10
        self.assertEqual(limiar_otsu(histograma), 0)

    def test_binarizar_gera_apenas_preto_e_branco(self):
        imagem = Image.new("L", (4, 1))
        imagem.putdata([20, 40, 200, 230])
        resultado = binarizar(imagem)
        self.assertEqual([resultado.getpixel((x, 0)) for x in range(4)], [0, 0, 255, 255])


class TestComparar(unittest.TestCase):
    def test_textos_iguais_em_outra_ordem(self):
        self.assertEqual(comparar("Recibo de Férias 2026", "2026 ferias DE recibo"), (1.0, 1.0, 1.0))

    def test_palavras_faltando_e_sobrando(self):
        acerto, precisao, numeros = comparar("a b c d", "a b x")
        self.assertEqual(acerto, 0.5)
        self.assertEqual(precisao, 0.667)
        self.assertIsNone(numeros)

    def test_numero_errado(self):
        _, _, numeros = comparar("valor 1234 codigo 0056", "valor 1284 codigo 0056")
        self.assertEqual(numeros, 0.5)

    def test_preserva_zeros_a_esquerda(self):
        _, _, numeros = comparar("0056", "56")
        self.assertEqual(numeros, 0.0)

    def test_ocr_vazio(self):
        self.assertEqual(comparar("abc 12", ""), (0.0, 0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
