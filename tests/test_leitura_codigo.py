import io
import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf
import zxingcpp
from PIL import Image

from leitura_codigo import (
    _ignorar_espelho,
    Candidato,
    gerar_relatorio,
    identificar_codigo,
    localizar_candidatos_textuais,
)
import pdfplumber


class ExtracaoTextualTests(unittest.TestCase):
    def test_44_digitos_com_zeros_e_pontos(self):
        codigo = "00123456789012345678901234567890123456789012"
        achados, outro = localizar_candidatos_textuais(f"Código de barras: {codigo}")
        self.assertEqual([item.codigo for item in achados], [codigo])
        self.assertFalse(outro)

    def test_47_digitos_com_espacos_e_quebra_de_linha(self):
        codigo = "12345678901234567890123456789012345678901234567"
        formatado = " ".join((codigo[:5], codigo[5:10], codigo[10:20], codigo[20:30], codigo[30:]))
        achados, _ = localizar_candidatos_textuais(f"Linha digitável:\n{formatado}")
        self.assertEqual([item.codigo for item in achados], [codigo])
        self.assertEqual(achados[0].formato, "LINHA_DIGITAVEL_47")

    def test_nao_aceita_sequencia_sem_contexto(self):
        codigo = "1" * 44
        achados, _ = localizar_candidatos_textuais(f"Número do protocolo {codigo}")
        self.assertEqual(achados, [])

    def test_multiplos_candidatos(self):
        a, b = "1" * 44, "2" * 44
        achados, _ = localizar_candidatos_textuais(f"Boleto A código de barras {a}; boleto B código de barras {b}")
        self.assertEqual({item.codigo for item in achados}, {a, b})

    def test_formato_nao_contemplado(self):
        codigo = "7" * 50
        achados, outro = localizar_candidatos_textuais("Boleto: " + codigo)
        self.assertEqual([item.codigo for item in achados], [codigo])
        self.assertEqual(achados[0].classificacao, "FORMATO_DESCONHECIDO")
        self.assertTrue(outro)

    def test_candidato_alfanumerico_desconhecido_preservado(self):
        codigo = "AB12CD34EF56GH78IJ90"
        achados, outro = localizar_candidatos_textuais(f"Identificador do pagamento: {codigo}")
        self.assertEqual([item.codigo for item in achados], [codigo])
        self.assertTrue(outro)

    def test_44_digitos_sem_evidencia_estrutural_ficam_desconhecidos(self):
        codigo = "4" * 44
        achados, outro = localizar_candidatos_textuais(f"Codigo identificador: {codigo}")
        self.assertEqual(achados[0].formato, "FORMATO_DESCONHECIDO")
        self.assertTrue(outro)

    def test_divisao_com_pontos(self):
        codigo = "9" * 44
        formatado = ".".join((codigo[:11], codigo[11:22], codigo[22:33], codigo[33:]))
        achados, _ = localizar_candidatos_textuais(f"Representação numérica {formatado}")
        self.assertEqual(achados[0].codigo, codigo)


class PdfTests(unittest.TestCase):
    def fixture_path(self, name):
        path = Path(__file__).parent / name
        self.addCleanup(lambda: path.unlink(missing_ok=True))
        return path

    def test_leitor_visual_itf_conhecido(self):
        valor = "12345678901234567890123456789012345678901234"
        barcode = zxingcpp.create_barcode(valor, zxingcpp.BarcodeFormat.ITF)
        imagem = Image.fromarray(zxingcpp.write_barcode_to_image(barcode, scale=4))
        conteudo = io.BytesIO()
        imagem.save(conteudo, format="PNG")
        arquivo_pdf = self.fixture_path("_fixture_visual.pdf")
        doc = pymupdf.open()
        pagina = doc.new_page(width=600, height=180)
        pagina.insert_image(pymupdf.Rect(15, 25, 585, 155), stream=conteudo.getvalue())
        doc.save(arquivo_pdf)
        doc.close()
        hash_antes = hashlib.sha256(arquivo_pdf.read_bytes()).hexdigest()
        resultado = identificar_codigo(arquivo_pdf)
        hash_depois = hashlib.sha256(arquivo_pdf.read_bytes()).hexdigest()
        self.assertFalse(resultado.texto_extraivel)
        self.assertEqual(resultado.metodo, "imagem")
        self.assertEqual(resultado.status, "IDENTIFICADO")
        self.assertEqual(resultado.quantidade_digitos, 44)
        self.assertEqual(hash_antes, hash_depois)

    def test_pdf_sem_codigo_nao_e_erro(self):
        caminho = self.fixture_path("_fixture_sem_codigo.pdf")
        doc = pymupdf.open()
        doc.new_page()
        doc.save(caminho)
        doc.close()
        resultado = identificar_codigo(caminho)
        self.assertEqual(resultado.status, "NAO_IDENTIFICADO")
        self.assertFalse(resultado.texto_extraivel)

    def test_pdf_invalido_nao_interrompe_lote(self):
        raiz = Path(__file__).parent
        quebrado = self.fixture_path("_fixture_quebrado.pdf")
        valido = self.fixture_path("_fixture_valido.pdf")
        csv_path = self.fixture_path("_fixture_resultado.csv")
        quebrado.write_text("não é PDF")
        doc = pymupdf.open()
        doc.new_page()
        doc.save(valido)
        doc.close()
        metricas = gerar_relatorio(raiz, csv_path)
        self.assertEqual(metricas["pdfs_encontrados"], 2)
        self.assertEqual(metricas["erros"], 1)
        self.assertTrue(csv_path.exists())

    def test_espelho_ignorado(self):
        for nome in ("_EsPeLhO .pdf", "_ESPELHO _merged (4).pdf", "_ESPELHO (30).pdf",
                     "Relatório Contas a Pagar por Vencimento.pdf"):
            with self.subTest(nome=nome):
                self.assertEqual(identificar_codigo(Path(nome)).status, "IGNORADO")
        self.assertFalse(_ignorar_espelho(Path("05 Espelho de ponto.pdf")))

    def test_texto_e_imagem_sao_executados_e_divergencia_preservada(self):
        caminho = self.fixture_path("_fixture_texto_imagem.pdf")
        texto = "1" * 44
        imagem = "2" * 44
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), f"Codigo de barras: {texto}")
        doc.save(caminho)
        doc.close()
        candidato_visual = Candidato(
            imagem, imagem, "imagem", 1, "CODIGO_BARRAS_44",
            "FORMATO_RECONHECIDO", "VALIDACAO_PENDENTE",
        )
        with patch("leitura_codigo.decodificar_imagem", return_value=[candidato_visual]) as visual:
            resultado = identificar_codigo(caminho)
        visual.assert_called_once_with(caminho)
        self.assertEqual(resultado.status, "CANDIDATO_AMBIGUO")
        self.assertEqual({c.codigo for c in resultado.candidatos}, {texto, imagem})

    def test_regressao_extracao_pdfplumber(self):
        caminho = self.fixture_path("_fixture_texto.pdf")
        doc = pymupdf.open()
        pagina = doc.new_page()
        pagina.insert_text((72, 72), "Texto de regressão")
        doc.save(caminho)
        doc.close()
        with pdfplumber.open(caminho) as pdf:
            texto = "\n".join(p.extract_text() or "" for p in pdf.pages)
        self.assertIn("Texto de regressão", texto)


if __name__ == "__main__":
    unittest.main()
