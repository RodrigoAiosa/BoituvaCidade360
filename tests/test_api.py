import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("dados", Path(__file__).resolve().parent.parent / "api" / "dados.py")
dados = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dados)


def bloco(pago, receita=100):
    d = [["3 - CORRENTES", pago, pago, pago, 0]]
    return {"receita": [["1", receita, receita, 0]], "origem": [["1.1", receita, receita, 0]],
            "natureza": d, "funcao": [["Saúde", pago, pago, pago, 0]], "orgao": d, "fonte": d}


def base():
    def ano(valores, ate):
        meses = {f"{i:02d}": bloco(v) for i, v in enumerate(valores, 1)}
        total = bloco(sum(valores), 100 * len(valores))
        return {"meses": meses, "total": total, "ate": ate, "portal_atualizado_em": "",
                "credores": {"top": [["ACME", sum(valores)]], "outras_organizacoes": 0, "pessoas_e_nao_identificados": 0}}
    return {"atualizado_em": "", "origem": "",
            "anos": {"2025": ano([100] * 12, "31/12/2025"), "2026": ano([110, 121, 5], "10/03/2026")}}


class Variacoes(unittest.TestCase):
    def test_yoy_do_ano_usa_so_meses_fechados(self):
        r = dados.montar({"ano": ["2026"]}, base())
        self.assertEqual(r["variacao"]["meses"], ["01", "02"])
        self.assertEqual(r["variacao"]["yoy"]["pago"], 15.5)
        self.assertEqual(r["variacao"]["mom"]["pago"], 10.0)

    def test_mes_parcial_nao_compara(self):
        r = dados.montar({"ano": ["2026"], "mes": ["03"]}, base())
        self.assertIsNone(r["variacao"]["yoy"]["pago"])
        self.assertIsNone(r["serie"][2]["mom"]["pago"])
        self.assertIsNone(r["var_despesa"]["funcao"]["Saúde"]["yoy"])

    def test_janeiro_compara_com_dezembro_anterior(self):
        r = dados.montar({"ano": ["2026"], "mes": ["01"]}, base())
        self.assertEqual(r["var_despesa"]["funcao"]["Saúde"], {"atual": 110, "anterior": 100, "delta": 10, "yoy": 10.0, "mom": 10.0})

    def test_primeiro_ano_sem_base(self):
        r = dados.montar({"ano": ["2025"]}, base())
        self.assertIsNone(r["variacao"]["yoy"]["pago"])
        self.assertFalse(r["credores"]["comparavel"])

    def test_credores_sem_yoy_no_ano_em_andamento(self):
        self.assertIsNone(dados.montar({"ano": ["2026"]}, base())["credores"]["top"][0][3])


if __name__ == "__main__":
    unittest.main()
