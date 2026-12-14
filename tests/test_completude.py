"""Testes da conferencia por titulo (dados ficticios)."""
import csv
import tempfile
import unittest
from pathlib import Path

from completude import (
    COMPROVADO_DDA, COMPROVANTE_OK, DEBITO_EM_CONTA, DISPENSADO_CAIXA, DISPENSADO_ENCONTRO,
    SEM_COMPROVANTE, executar, status_titulo,
)

COMP = ("COMPROVANTE_PAGAMENTO_BOLETO", "")
BOLETO = ("BOLETO_COBRANCA", "")
CHEQUE = ("ADMINISTRATIVO_INTERNO", "CHEQUE")
DDA = ("BOLETO_COBRANCA", "DDA")
NF_COM_COMP = ("NOTA_FISCAL", "NFE", "CONTEM_COMPROVANTE:COMPROVANTE_TRANSFERENCIA")


def titulo(grupo, forma=""):
    return {"grupo": grupo, "forma_pgto": forma}


class StatusTituloTests(unittest.TestCase):
    def test_comprovante_associado(self):
        self.assertEqual(status_titulo(titulo("Bradesco Web", "Boleto"), [BOLETO, COMP]), COMPROVANTE_OK)

    def test_falta_comprovante(self):
        self.assertEqual(status_titulo(titulo("Bradesco Web", "Boleto"), [BOLETO]), SEM_COMPROVANTE)
        self.assertEqual(status_titulo(titulo("Bradesco Web", "Boleto"), []), SEM_COMPROVANTE)

    def test_encontro_de_contas_dispensa_comprovante(self):
        self.assertEqual(status_titulo(titulo("Encontro de Contas"), [BOLETO]), DISPENSADO_ENCONTRO)

    def test_cheque_e_comprovante_no_caixa(self):
        self.assertEqual(status_titulo(titulo("Fundo Fixo - Brascolor", "Cheque"), [CHEQUE]), COMPROVANTE_OK)
        self.assertEqual(status_titulo(titulo("Caixa Financeiro", "Dinheiro"), []), DISPENSADO_CAIXA)

    def test_cheque_fora_do_caixa_nao_e_comprovante(self):
        self.assertEqual(status_titulo(titulo("Bradesco Web", "Boleto"), [CHEQUE]), SEM_COMPROVANTE)

    def test_debito_em_conta(self):
        self.assertEqual(status_titulo(titulo("Itaú Web", "C.Débito"), []), DEBITO_EM_CONTA)
        self.assertEqual(status_titulo(titulo("Santander  Web", "C.Débito"), []), DEBITO_EM_CONTA)
        self.assertEqual(status_titulo(titulo("Bradesco Web", "C.Débito"), []), DEBITO_EM_CONTA)
        self.assertEqual(status_titulo(titulo("Bradesco Web", "C.Débito"), [COMP]), COMPROVANTE_OK)


    def test_pdf_com_cobranca_e_comprovante_vale_como_os_dois(self):
        self.assertEqual(status_titulo(titulo("Bradesco Web", "TED"), [NF_COM_COMP]), COMPROVANTE_OK)

    def test_tela_dda_sem_outro_comprovante(self):
        self.assertEqual(status_titulo(titulo("Bradesco Web", "Boleto"), [DDA]), COMPROVADO_DDA)
        self.assertEqual(status_titulo(titulo("Bradesco Web", "Boleto"), [DDA, COMP]), COMPROVANTE_OK)


class ExecutarTests(unittest.TestCase):
    def test_ponta_a_ponta(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)

            def gravar(nome, linhas):
                with open(tmp / nome, "w", newline="", encoding="utf-8-sig") as f:
                    w = csv.DictWriter(f, fieldnames=list(linhas[0]))
                    w.writeheader()
                    w.writerows(linhas)

            gravar("assoc.csv", [
                {"id_documento": "D1", "lote": "Dia 01", "status": "ASSOCIADO", "contador": "1", "candidatos": ""},
                {"id_documento": "D2", "lote": "Dia 01", "status": "ASSOCIADO_PAR", "contador": "1", "candidatos": ""},
                {"id_documento": "D3", "lote": "Dia 01", "status": "REVISAO_EMPATE", "contador": "", "candidatos": "2 3"},
            ])
            gravar("cls.csv", [{"id_documento": "D1", "tipo": "BOLETO_COBRANCA", "subtipo": ""},
                               {"id_documento": "D2", "tipo": "COMPROVANTE_PAGAMENTO_BOLETO", "subtipo": ""},
                               {"id_documento": "D3", "tipo": "NOTA_FISCAL", "subtipo": ""}])
            esp = [{"arquivo": "Dia 01/_ESPELHO.pdf", "contador": str(c), "grupo": g, "forma_pgto": "Boleto"}
                   for c, g in ((1, "Bradesco Web"), (2, "Bradesco Web"), (3, "Encontro de Contas"))]
            gravar("esp.csv", esp)
            saida = executar(tmp / "assoc.csv", tmp / "cls.csv", tmp / "esp.csv", tmp / "out.csv")
            self.assertEqual([(s["contador"], s["status"], s["documentos"], s["em_revisao"]) for s in saida],
                             [("1", COMPROVANTE_OK, "D1 D2", "0"), ("2", SEM_COMPROVANTE, "", "1"),
                              ("3", DISPENSADO_ENCONTRO, "", "1")])


if __name__ == "__main__":
    unittest.main()
