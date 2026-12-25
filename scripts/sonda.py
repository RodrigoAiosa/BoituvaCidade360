"""Temporário: mostra o HTML real da lista de empenhos de um fornecedor."""
import re, sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import etl, notas

ano, ini, fim = 2026, "01/01/2026", datetime.now(etl.BRT).strftime("%d/%m/%Y")
s = notas.Sessoes()
q = ("index.asp?acao=3&item=10&visao=1&nivel=0&datainicial=-1&datafinal=-1&numpag=1&ano=2026"
     f"&mesinicial=20260101&mesfinal={fim[6:]}{fim[3:5]}{fim[:2]}&unidadegestora=-1&fonterecurso=-1")
html = s.ler(ano, ini, fim, q)
linha = next((c, h) for c, h in notas.Linhas(html).linhas if "PROPOSTA ENG" in " ".join(c))
url = notas.caminho(linha[1], 2)
print("LINK1", linha[1][:600]); print("URL", url)
h2 = s.ler(ano, ini, fim, url)
ls = notas.Linhas(h2).linhas
print("linhas", len(ls), "bytes", len(h2))
for c, h in ls[-12:]:
    print("LINHA", c[:10], "|", h[:400])
i = h2.find("011698")
print("TRECHO", repr(h2[max(0, i - 900):i + 500]))
