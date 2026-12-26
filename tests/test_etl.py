"""Testes sem rede: o parser lê trechos no formato das telas do portal (valores reais de 2024)."""
import importlib.util, unittest
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
def carregar(nome, caminho):
    spec = importlib.util.spec_from_file_location(nome, RAIZ / caminho)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

etl = carregar("etl", "scripts/etl.py")
api = carregar("dados", "api/dados.py")

FILTROS = "<table id='tbFiltros'><tr><td>Exercício</td><td>2024</td><td>Período</td><td>01/02/2024 a 29/02/2024</td></tr></table>"
def linha(*c): return "<tr>" + "".join(f"<td><a href='#'>{x}</a></td>" for x in c) + "</tr>"
RECEITA = FILTROS + "<table id='tbTabela'><tr><th colspan=9>Receita</th></tr>" + linha(
    " 1 - Receitas Correntes", "R$ 384.404.000,00", "R$ 34.414.000,00", "R$ 0,00", "R$ 349.990.000,00",
    "R$ 40.503.302,18", "R$ 3.229.506,53", "R$ 996.680,77", "R$ 36.277.114,88") + "</table>"


class Parser(unittest.TestCase):
    def test_reais(self):
        self.assertEqual(etl.reais("R$ -5.329.546,15"), -5329546.15)

    def test_linha_de_receita(self):
        v = etl.valores(etl.Pagina(RECEITA).linhas, 8)
        self.assertEqual(v[0][0], "1 - Receitas Correntes")
        self.assertEqual(v[0][1][-1], 36277114.88)

    def test_codigo_interno_da_categoria(self):
        l = lambda n: f"<a href=\"javascript:x('/pronimtb/index.asp?acao=3&amp;item=8&amp;visao=3&amp;ano=2024&amp;nivel=2&amp;idNatureza={n}');\">v</a>"
        self.assertEqual(etl.ids_natureza(etl.Pagina(l(1) + l(1) + l(41))), ["1", "41"])

    def test_ignora_totais(self):
        h = "<table id='tbTabela'>" + linha("Totais", "R$ 1,00", "R$ 2,00") + linha("Saúde", "R$ 1,00", "R$ 2,00") + "</table>"
        self.assertEqual([n for n, _ in etl.valores(etl.Pagina(h).linhas, 2)], ["Saúde"])

    def test_recusa_ano_errado(self):
        p = etl.Pagina(RECEITA)
        etl.conferir(p, 2024, "01/02/2024", "29/02/2024")
        with self.assertRaises(RuntimeError):
            etl.conferir(p, 2025, "01/02/2025", "28/02/2025")

    def test_formulario(self):
        p = etl.Pagina("<form><input type=hidden name=hndAcao value=3><select name=cmbAno>"
                       "<option value='2027|A|'>2027</option><option value='2024|B|'>2024</option></select></form>")
        self.assertEqual(p.campos, {"hndAcao": "3", "cmbAno": "2027|A|"})
        self.assertEqual(p.opcoes["cmbAno"][1], ("2024|B|", "2024"))

    def test_pessoas_nao_aparecem_pelo_nome(self):
        self.assertTrue(etl.eh_organizacao("4R TECNOLOGIA DA INFORMAÇÃO LTDA"))
        self.assertFalse(etl.eh_organizacao("38.106.197 CLEITON ALEX TEILOR BELINATI"))
        self.assertFalse(etl.eh_organizacao("MARIA DA SILVA"))


class Api(unittest.TestCase):
    def test_montar(self):
        bloco = {"receita": [["1", 110, 100, 90]], "origem": [], "natureza": [["3", 80, 70, 60, 200]],
                 "funcao": [], "orgao": [], "fonte": []}
        base = {"atualizado_em": "x", "origem": "y", "anos": {"2025": {
            "ate": "31/12/2025", "portal_atualizado_em": "", "total": bloco, "meses": {"01": bloco}, "credores": {}}}}
        r = api.montar({}, base)
        self.assertEqual(r["kpis"], {"arrecadado": 100, "empenhado": 80, "liquidado": 70, "pago": 60,
                                     "saldo": 40, "previsto": 90, "dotacao": 200})


if __name__ == "__main__":
    unittest.main()
