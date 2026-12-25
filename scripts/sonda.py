"""Temporário: mostra as tabelas de liquidações, pagamentos e retenções do empenho 007981/2026."""
import sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import etl, notas

ano, ini, fim = 2026, "01/01/2026", datetime.now(etl.BRT).strftime("%d/%m/%Y")
s = notas.Sessoes()
lista = notas.fornecedores(s, ano, ini, fim, {"FUNDACAO LUIZ JOAO LABRONICI"})
for url, *_ in lista["FUNDACAO LUIZ JOAO LABRONICI"]:
    achou = [e for e in notas.empenhos(s, ano, ini, fim, url) if e["numero"] == "007981"]
    if achou:
        ligado = False
        for c, _ in notas.Linhas(s.ler(ano, ini, fim, achou[0]["url"])).linhas:
            t = " | ".join(c)
            ligado = ligado or "Data da Liquida" in t
            if ligado:
                print("SAIDA", t[:260])
        break
