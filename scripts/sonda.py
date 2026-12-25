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

testar("mesma sessao")
t = threading.Thread(target=testar, args=("sessao nova",)); t.start(); t.join()
