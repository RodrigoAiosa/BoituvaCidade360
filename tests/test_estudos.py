import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))
import _estudos as estudos


def liq(data, valor, pago, pago_em, notas=(), lanc=()):
    return {"data": data, "valor": valor, "pago": pago, "retido": 0, "pago_em": pago_em,
            "notas": list(notas), "lancamentos": list(lanc)}


def emp(liqs, data="01/03/2026", licitacao="Dispensa por Limite", v=100):
    return {"fornecedor": "ACME LTDA", "secretaria": "S", "servico": "X", "numero": "1", "data": data,
            "licitacao": licitacao, "v": [v, v, v, v], "liqs": liqs}


class Estudos(unittest.TestCase):
    def test_prazo_e_saldo_aberto(self):
        base = {"ate": "31/03/2026", "empenhos": {"a": emp([
            liq("01/03/2026", 100, 100, "11/03/2026"), liq("01/03/2026", 50, 0, "")])}}
        p = estudos.prazos(base)
        self.assertEqual((p["mediana"], p["pagamentos"], p["aberto"]), (10, 1, 50))
        self.assertEqual(p["fornecedores"][0]["idade"], 30)

    def test_alertas(self):
        nota = ["NF", "007", "10/03/2026", 80.0]
        pg = ["05/03/2026", "Pagamento", "1", "", 100.0, 0.0]
        base = {"empenhos": {k: emp([liq("01/03/2026", 100, 100, "05/03/2026", [nota], [pg])]) for k in "abc"}}
        total = {b["tipo"]: b["total"] for b in estudos.alertas(base)}
        self.assertEqual(total, {"repetida": 1, "maior": 3, "antes": 3, "frac": 1})

    def test_sem_alerta(self):
        base = {"empenhos": {"a": emp([liq("01/03/2026", 80, 80, "12/03/2026", [["NF", "7", "10/03/2026", 80.0]])])}}
        self.assertEqual(sum(b["total"] for b in estudos.alertas(base)), 0)


if __name__ == "__main__":
    unittest.main()
