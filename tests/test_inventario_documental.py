import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from inventario_documental import (
    camada_ilegivel, faixa_qualidade_ocr, linhas_descritivas, linhas_iniciais, origem_do_texto, resumir_codigos,
)


def candidato(tipo, validacao):
    return SimpleNamespace(tipo_identificador=tipo, validacao=validacao)


class TestFaixaQualidade(unittest.TestCase):
    def test_limites(self):
        self.assertEqual(faixa_qualidade_ocr(None), "SEM_OCR")
        self.assertEqual(faixa_qualidade_ocr(90.0), "UTILIZAVEL")
        self.assertEqual(faixa_qualidade_ocr(89.9), "CONFERIR_CAMPOS")
        self.assertEqual(faixa_qualidade_ocr(85.0), "CONFERIR_CAMPOS")
        self.assertEqual(faixa_qualidade_ocr(84.9), "NAO_CONFIAVEL")
        self.assertEqual(faixa_qualidade_ocr(0.0), "NAO_CONFIAVEL")


class TestOrigem(unittest.TestCase):
    def test_combinacoes(self):
        self.assertEqual(origem_do_texto(2, 0, 0), "digital")
        self.assertEqual(origem_do_texto(0, 1, 0), "ocr")
        self.assertEqual(origem_do_texto(1, 1, 1), "digital+ocr+sem_texto")
        self.assertEqual(origem_do_texto(0, 0, 0), "sem_paginas")


class TestCamadaIlegivel(unittest.TestCase):
    def test_texto_legivel(self):
        texto = "Nota fiscal de servico emitida em 10/01/2026 com valor total de R$ 1.234,56 " * 2
        self.assertFalse(camada_ilegivel(texto))

    def test_simbolos_soltos(self):
        texto = "|°LeLD;='p:: ^°s°:mE];:; L^Cs I pr\"¥`ft ,`)VnRN^r)I)R __+_ ` , ,. I)I '\\9-` " * 2
        self.assertTrue(camada_ilegivel(texto))

    def test_palavras_soltas_sem_nenhuma_palavra_comum(self):
        texto = "XQRT ZWEQ PLMN KJHG ASDF QWER TYUI ZXCV BNML POIU LKJH MNBV QAZX WSXE EDCR RFVT"
        self.assertTrue(camada_ilegivel(texto))

    def test_texto_curto_nao_e_avaliado(self):
        self.assertFalse(camada_ilegivel("^`~ ;;; |||"))


class TestLinhas(unittest.TestCase):
    def test_iniciais_ignora_vazias_e_compacta_espacos(self):
        self.assertEqual(linhas_iniciais("\n  A   B \n\nC\nD\nE"), ["A B", "C", "D"])

    def test_descritivas_sem_acento_e_sem_repeticao(self):
        texto = "Empresa X\nRECIBO DE FÉRIAS\nNome: Fulano\nrecibo de ferias\nAdiantamento 13º salário"
        self.assertEqual(linhas_descritivas(texto), ["RECIBO DE FÉRIAS", "Adiantamento 13º salário"])

    def test_descritivas_preserva_texto_original(self):
        self.assertEqual(linhas_descritivas("Comprovante de Transferência"), ["Comprovante de Transferência"])

    def test_descritivas_limite(self):
        texto = "\n".join(f"pagamento {i}" for i in range(20))
        self.assertEqual(len(linhas_descritivas(texto)), 6)

    def test_sem_texto(self):
        self.assertEqual(linhas_descritivas(""), [])
        self.assertEqual(linhas_iniciais(""), [])


class TestResumoCodigos(unittest.TestCase):
    def test_separa_validos_dos_demais(self):
        validos, outros = resumir_codigos([
            candidato("CODIGO_PAGAMENTO", "VALIDO"),
            candidato("CODIGO_PAGAMENTO", "VALIDO"),
            candidato("NUMERO_CONTROLE", "NAO_APLICAVEL"),
            candidato("IDENTIFICADOR_DESCONHECIDO", "INCONCLUSIVO"),
        ])
        self.assertEqual(validos, "CODIGO_PAGAMENTO:2")
        self.assertEqual(outros, "IDENTIFICADOR_DESCONHECIDO/INCONCLUSIVO:1;NUMERO_CONTROLE/NAO_APLICAVEL:1")

    def test_campos_vazios(self):
        self.assertEqual(resumir_codigos([candidato("", "")]), ("", "SEM_TIPO/SEM_VALIDACAO:1"))

    def test_sem_candidatos(self):
        self.assertEqual(resumir_codigos([]), ("", ""))


class TestArquivosEDuplicatas(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name)
        (self.pasta / "Dia 02").mkdir()
        (self.pasta / "Dia 05").mkdir()
        (self.pasta / "Dia 02" / "b.pdf").write_bytes(b"conteudo-1")
        (self.pasta / "Dia 05" / "a.pdf").write_bytes(b"conteudo-1")  # copia identica
        (self.pasta / "Dia 05" / "c.PDF").write_bytes(b"conteudo-2")
        (self.pasta / "Dia 05" / "_ESPELHO .pdf").write_bytes(b"espelho")
        (self.pasta / "Dia 05" / "notas.txt").write_bytes(b"x")

    def tearDown(self):
        self._tmp.cleanup()

    def test_listar_ignora_espelho_e_nao_pdf_e_ordena_por_caminho(self):
        import inventario_documental as inv
        nomes = [p.relative_to(self.pasta).as_posix() for p in inv.listar_pdfs(self.pasta)]
        self.assertEqual(nomes, ["Dia 02/b.pdf", "Dia 05/a.pdf", "Dia 05/c.PDF"])

    def test_sha256_igual_para_conteudo_igual(self):
        import inventario_documental as inv
        self.assertEqual(inv.sha256_arquivo(self.pasta / "Dia 02" / "b.pdf"),
                         inv.sha256_arquivo(self.pasta / "Dia 05" / "a.pdf"))
        self.assertNotEqual(inv.sha256_arquivo(self.pasta / "Dia 02" / "b.pdf"),
                            inv.sha256_arquivo(self.pasta / "Dia 05" / "c.PDF"))

    def test_executar_processa_copia_uma_vez_e_marca_duplicata(self):
        import csv
        from unittest import mock

        import inventario_documental as inv
        chamadas = []

        def falso_inventariar(caminho, id_documento, tesseract, sha256=""):
            chamadas.append(caminho.name)
            return inv.ItemInventario(id_documento, caminho.name, 1, 1, 0, 0, "digital", None, "SEM_OCR",
                                      "", "", "CODIGO_IDENTIFICADO", "", "", "")

        destino = self.pasta / "saida.csv"
        with mock.patch.object(inv, "inventariar", side_effect=falso_inventariar):
            itens = inv.executar(self.pasta, destino, None)
        self.assertEqual(chamadas, ["b.pdf", "c.PDF"])
        self.assertEqual([i.id_documento for i in itens], ["D01", "D02", "D03"])
        self.assertEqual([i.duplicata_de for i in itens], ["", "D01", ""])
        self.assertEqual(itens[1].arquivo, "a.pdf")
        self.assertEqual(itens[1].lote, "Dia 05")
        self.assertEqual(itens[1].caminho_relativo, "Dia 05/a.pdf")
        with destino.open(encoding="utf-8-sig") as arquivo:
            self.assertEqual(len(list(csv.DictReader(arquivo))), 3)


if __name__ == "__main__":
    unittest.main()
