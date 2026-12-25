"""Temporário: reproduz o caminho do coletor para um fornecedor."""
import sys, threading
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import etl, notas

ano, ini, fim = 2026, "01/01/2026", datetime.now(etl.BRT).strftime("%d/%m/%Y")
s = notas.Sessoes()
lista = notas.fornecedores(s, ano, ini, fim, {"PROPOSTA ENGENHARIA AMBIENTAL LTDA"})
print("SAIDA links", lista)

def testar(rotulo):
    for url, pago in [l for v in lista.values() for l in v]:
        h = s.ler(ano, ini, fim, url)
        ls = notas.Linhas(h).linhas
        print("SAIDA", rotulo, "bytes", len(h), "linhas", len(ls), "empenhos", len(notas.empenhos_da_lista(ls)), "links v3", h.count("visao=3"), "pago lista", pago, url)

LISTA = ("index.asp?acao=3&item=10&visao=1&nivel=0&datainicial=-1&datafinal=-1&numpag=1&ano=2026"
         f"&mesinicial=20260101&mesfinal={fim[6:]}{fim[3:5]}{fim[:2]}&unidadegestora=-1&fonterecurso=-1")
url = lista["PROPOSTA ENGENHARIA AMBIENTAL LTDA"][0][0]

def cenarios():
    n = notas.Sessoes(); n.portal = None
    h = s.ler(ano, ini, fim, url); es = notas.empenhos_da_lista(notas.Linhas(h).linhas)
    print("SAIDA frio empenhos", len(es))
    s.ler(ano, ini, fim, LISTA)
    h = s.ler(ano, ini, fim, url); es = notas.empenhos_da_lista(notas.Linhas(h).linhas)
    print("SAIDA apos pagina 1 da lista empenhos", len(es), sum(e["v"][2] for e in es))
    det = es[0]["url"]
    def frio():
        d = notas.detalhe(notas.Linhas(s.ler(ano, ini, fim, det)).linhas)
        print("SAIDA detalhe sessao fria liqs", d["liqs"][:2], d["secretaria"])
    t = threading.Thread(target=frio); t.start(); t.join()
    d = notas.detalhe(notas.Linhas(s.ler(ano, ini, fim, det)).linhas)
    print("SAIDA detalhe mesma sessao liqs", d["liqs"][:2], d["secretaria"])

t = threading.Thread(target=cenarios); t.start(); t.join()
