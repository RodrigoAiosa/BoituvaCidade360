"""Sem rede: trechos no formato do detalhe de empenho (valores reais do empenho 8129/2026)."""
import importlib.util, unittest
from unittest import mock
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
def carregar(nome, caminho):
    spec = importlib.util.spec_from_file_location(nome, RAIZ / caminho)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

notas = carregar("notas_etl", "scripts/notas.py")
api = carregar("notas_api", "api/notas.py")

def tr(*c): return "<tr>" + "".join(f"<td>{x}</td>" for x in c) + "</tr>"
def tab(titulo, *linhas): return f"<table id='tbTabela'><tr><th><table><tr><td>{titulo}</td></tr></table></th></tr>{''.join(linhas)}</table>"

HTML = ("<table>" + tr("Desdobramento da Despesa:", "Usar o Ctrl para marcar mais de uma opção.") + tr("Unidade:", "SEC MUN EDUCAÇÃO") + tr("Desdobramento da Despesa:", "3.3.90.39.78 - LIMPEZA E CONSERVAÇÃO") + "</table>"
    + tab("Histórico do Empenho", tr("Item", "Quantidade", "Unidade", "Valor Unitário", "Total"),
          tr("ROÇADA MECANIZADA", "1,0000", "M2", "R$ 25.976,08", "R$ 25.976,08"), tr("Totais", "", "", "R$ 1,00", "R$ 1,00"))
    + tab("Documentos", tr("Data Liquidação", "Tipo do Documento", "Número", "Série", "Descrição", "Chave", "Emissão", "Valor", "Arquivo"),
          tr("13/10/2026", "1 - Nota Fiscal", "1187", "-", "0", "-", "15/09/2026", "R$ 25.976,08", "-"))
    + tab("Liquidações", tr("Data da Liquidação", "Número de Liquidação", "Complemento Histórico", "Valor Liquidado", "Valor Estornado"),
          tr("13/10/2026", "1298695", "NF - 1187 de 15/09/2026", "R$ 25.976,08", "-"))
    + tab("Pagamentos", tr("Data do Pagamento", "Número do Pagamento", "Número de liquidação", "Complemento", "Valor Pago", "Valor Estornado"),
          tr("23/11/2026", "1475741", "1298695", "x", "R$ 21.509,39", "-"))
    + tab("Retenções", tr("Data da Retenção", "Número da Retenção", "Número de liquidação", "Complemento", "Valor da Retenção", "Valor Estornado"),
          tr("13/10/2026", "1", "1298695", "", "R$ 623,43", "-"), tr("13/10/2026", "2", "1298695", "", "R$ 1.039,04", "-"),
          tr("13/10/2026", "3", "1298695", "", "R$ 2.804,22", "-")))


class Notas(unittest.TestCase):
    def test_cruzamento_e_busca(self):
        d = notas.detalhe(notas.Linhas(HTML).linhas)
        self.assertEqual(d["itens"], ["ROÇADA MECANIZADA"])
        self.assertEqual(d["secretaria"], "SEC MUN EDUCAÇÃO")
        l = d["liqs"][0]
        self.assertEqual((l["notas"][0][1], l["pago"], l["retido"], l["pago_em"]), ("1187", 21509.39, 4466.69, "23/11/2026"))
        d.update(fornecedor="PROPOSTA LTDA", numero="008129", data="30/07/2026", ug="PM", v=[25976.08, 25976.08, 25976.08, 0])
        base = {"empenhos": {"PM|008129": d}}
        r = api.montar({"q": ["rocada 1187"]}, base)
        self.assertEqual((r["total"], r["linhas"][0]["saldo"]), (1, 0))
        self.assertEqual(api.montar({"q": ["asfalto"]}, base)["total"], 0)

    def test_links_da_lista_de_empenhos(self):
        h = ("<table id='tbTabela1'><tr><td><a href=\"javascript:I();montaURL('/pronimtb/index.asp?acao=3&amp;item=10&amp;visao=3&amp;empenho=008129');\">30/07/2026</a></td>"
             + "".join(f"<td>{x}</td>" for x in ["008129", "PM", "X LTDA", "R$ 2,00", "R$ 0,00", "R$ 2,00", "R$ 1,00", "R$ 0,00"]) + "</tr></table>")
        e = notas.empenhos_da_lista(notas.Linhas(h).linhas)[0]
        self.assertEqual((e["numero"], e["v"]), ("008129", [2.0, 2.0, 1.0, 0.0]))
        self.assertIn("visao=3", e["url"])


if __name__ == "__main__":
    unittest.main()


class Estorno(unittest.TestCase):
    def test_estorno_cita_o_numero_do_pagamento_e_nao_o_da_liquidacao(self):
        cab = tr("Data do Pagamento", "Número do Pagamento", "Número de liquidação", "Complemento", "Valor Pago", "Valor Estornado")
        html = (tab("Liquidações", tr("Data da Liquidação", "Número de Liquidação", "Complemento Histórico", "Valor Liquidado", "Valor Estornado"),
                    tr("04/08/2026", "953849", "NF 638", "R$ 22.000,00", "-"))
                + tab("Pagamentos", cab, tr("07/08/2026", "983250", "953849", "x", "R$ 22.000,00", "-"),
                    tr("07/08/2026", "983263", "983250", "ESTORNO", "-", "R$ 22.000,00"),
                    tr("10/08/2026", "1017855", "953849", "x", "R$ 22.000,00", "-"),
                    tr("10/08/2026", "1191477", "953849", "x", "R$ 22.000,00", "-"),
                    tr("11/08/2026", "1191435", "1017855", "estorno", "-", "R$ 22.000,00")))
        liq = notas.detalhe(notas.Linhas(html).linhas)["liqs"][0]
        self.assertEqual((liq["pago"], liq["pago_em"]), (22000.0, "10/08/2026"))


class PaginaDeDetalhe(unittest.TestCase):
    def test_guarda_lancamentos_e_devolve_o_empenho_da_linha(self):
        d = notas.detalhe(notas.Linhas(HTML).linhas)
        l = d["liqs"][0]
        self.assertEqual((l["num"], l["hist"], len(l["lancamentos"])), ("1298695", "NF - 1187 de 15/09/2026", 4))
        base = {"empenhos": {"P|1": d}}
        self.assertEqual(api.um({"chave": ["P|1"], "i": ["0"]}, base)["empenho"], d)
        d.update(fornecedor="X", numero="1", secretaria="S", servico="s", contrato="", v=[0, 0, 0, 0])
        self.assertEqual(api.montar({}, base)["linhas"][0]["liquidacoes"], len(d["liqs"]))
        self.assertIsNone(api.um({"chave": ["P|1"], "i": ["9"]}, base))
        self.assertIsNone(api.um({"chave": ["x"]}, base))


class SessaoNova(unittest.TestCase):
    def test_abre_a_lista_de_credores_antes_de_qualquer_pagina(self):
        pedidos = []

        class Falso:
            def selecionar(self, *a):
                pass

            def texto(self, url):
                pedidos.append(url)
                return ""

        with mock.patch.object(notas.etl, "Portal", Falso), mock.patch.object(notas.etl, "conferir"), \
                mock.patch.object(notas.etl, "Pagina"):
            notas.Sessoes().ler(2026, "01/01/2026", "25/12/2026", "index.asp?visao=2")
        self.assertIn("visao=1", pedidos[0])
        self.assertEqual(pedidos[1], "index.asp?visao=2")


class ColetaPorFornecedor(unittest.TestCase):
    def test_grava_por_lote_e_nao_rele_fornecedor_sem_mudanca(self):
        lista = {"A": [("u1", 10.0, ["R$ 10,00"] * 5)], "B": [("u2", 5.0, ["R$ 5,00"] * 5)]}
        emp = lambda s, a, i, f, url: [{"data": "01/01/2026", "numero": url, "ug": "PM", "v": [1, 1, 10.0 if url == "u1" else 5.0, 0], "url": "d" + url}]

        class Sessao:
            def ler(self, *a):
                return ""

        class Pool:
            map = staticmethod(lambda f, itens: [f(x) for x in itens])

        import tempfile, time
        from datetime import datetime
        with tempfile.TemporaryDirectory() as pasta, mock.patch.object(notas, "PASTA", Path(pasta)), \
                mock.patch.object(notas, "fornecedores", lambda *a: lista), \
                mock.patch.object(notas, "empenhos", side_effect=emp) as listou:
            args = (Sessao(), Pool(), 2026, datetime(2026, 12, 25), ["A", "B"], time.time() + 60, 100)
            self.assertEqual(notas.coletar_ano(*args), (2, 0))
            self.assertEqual(notas.coletar_ano(*args), (0, 0))
            self.assertEqual(listou.call_count, 2)


class FiltroDeAlerta(unittest.TestCase):
    def test_so_empenhos_que_nao_fecham(self):
        liq = {"data": "01/01/2026", "valor": 1, "notas": [], "pago": 1, "retido": 0, "pago_em": ""}
        e = lambda n, c: {"fornecedor": "F", "servico": "", "secretaria": "", "contrato": "", "numero": n, "itens": [], "v": [1, 1, 1, 0], "liqs": [liq], **c}
        base = {"empenhos": {"a": e("1", {"conferir": True}), "b": e("2", {})}}
        self.assertEqual([l["empenho"] for l in api.montar({"alerta": ["1"]}, base)["linhas"]], ["1"])
        self.assertEqual(api.montar({"alerta": ["0"]}, base)["total"], 2)
