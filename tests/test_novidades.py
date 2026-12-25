import sys, unittest
from datetime import datetime
from unittest import mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import etl


class Novidades(unittest.TestCase):
    base = {"2026": {"ate": "24/12/2026", "portal_atualizado_em": "a", "total": {"receita": [["x", 1.0]]}}}

    def test_so_datas_nao_e_novidade(self):
        outro = {"2026": dict(self.base["2026"], ate="25/12/2026", portal_atualizado_em="b")}
        self.assertEqual(etl.numeros(self.base), etl.numeros(outro))

    def test_valor_diferente_e_novidade(self):
        outro = {"2026": dict(self.base["2026"], total={"receita": [["x", 2.0]]})}
        self.assertNotEqual(etl.numeros(self.base), etl.numeros(outro))

    def test_falha_nos_credores_mantem_lista_anterior(self):
        antiga = {"top": [["ACME LTDA", 10.0]], "outras_organizacoes": 0, "pessoas_e_nao_identificados": 0}
        cheio = {"receita": [["x", 1, 1, 1]], "natureza": [["y", 1, 1, 1, 1]]}

        def falha(*_):
            raise OSError("timed out")

        with mock.patch.object(etl, "ANO_INICIAL", 2026), \
                mock.patch.object(etl, "coletar_periodo", lambda *_: dict(cheio)), \
                mock.patch.object(etl, "coletar_credores", falha):
            anos, _, avisos = etl.coletar(datetime(2026, 1, 5), {"2026": {"credores": antiga, "meses": {}}}, False, False)
        self.assertEqual(anos["2026"]["credores"], antiga)
        self.assertEqual(len(avisos), 1)

    def test_mes_em_andamento_compara_mesmo_periodo(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))
        import dados
        bloco = lambda v: {"receita": [["r", v, v, v]], "natureza": [["3", v, v, v, v]], "funcao": [["Saúde", v, v, v, v]]}
        anos = {"2025": {"ate": "31/12/2025", "meses": {"12": bloco(400.0)}},
                "2026": {"ate": "25/12/2026", "meses": {"12": bloco(110.0)},
                         "parcial_anterior": {"mes": "12", "ate": "25/12/2025", "bloco": bloco(100.0)}}}
        s = dados._serie(anos, "2026")[0]
        self.assertEqual((s["yoy"]["pago"], s["ate_anterior"]), (10.0, "25/12/2025"))
        self.assertEqual(dados._estudos(anos, "2026")["mesmo_periodo"]["funcao"], {"Saúde": 100.0})


if __name__ == "__main__":
    unittest.main()
