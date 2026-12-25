import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import limites  # noqa: E402


def i(conta, coluna, valor, cod=""):
    return {"conta": conta, "coluna": coluna, "valor": valor, "cod_conta": cod}


EDU = "Mínimo Anual de <18% / 25%> das Receitas de Impostos na Manutenção e Desenvolvimento do Ensino"
SAUDE = "Despesas com Ações e Serviços Públicos de Saúde Executadas com Recursos de Impostos"


class Limites(unittest.TestCase):
    def test_minimos(self):
        r = limites.minimos([i(EDU, "Valor Apurado Até o Bimestre", 95.0), i(EDU, "% Mínimo a Aplicar no Exercício", 25),
                             i(EDU, "% Aplicado Até o Bimestre", 31.76), i(SAUDE, "% Aplicado Até o Bimestre", 26.78)])
        self.assertEqual(r["educacao"], {"pct": 31.76, "valor": 95.0, "min": 25})
        self.assertEqual(r["saude"]["pct"], 26.78)
        self.assertNotIn("fundeb", r)

    def test_pessoal(self):
        r = limites.pessoal([i("DTP", "Valor", 185.0, "DespesaComPessoalTotal"),
                             i("DTP", "% sobre a RCL Ajustada", 43.61, "DespesaComPessoalTotal"),
                             i("MAX", "% sobre a RCL Ajustada", 54, "LimiteMaximoDespesaComPessoalTotal")])
        self.assertEqual((r["pct"], r["valor"], r["max"]), (43.61, 185.0, 54))
        self.assertEqual(limites.pessoal([]), {})

    def test_coletar_ignora_periodo_sem_publicacao(self):
        r = limites.coletar(2024, buscar=lambda *a, **k: [], pausa=0)
        self.assertEqual(r, {"2024": {"rreo": {}, "rgf": {}}})


if __name__ == "__main__":
    unittest.main()
