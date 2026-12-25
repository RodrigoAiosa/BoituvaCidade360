"""Temporário: o portal publica o arquivo ou a chave das notas fiscais?"""
import re, sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import etl, notas

ano, ini, fim = 2026, "01/01/2026", datetime.now(etl.BRT).strftime("%d/%m/%Y")
s = notas.Sessoes()
nomes = {"PLENA ALIMENTACAO E FACILITIES LTDA", "SOLUCOES SERVICOS TERCEIRIZADOS LTDA", "VR BENEFICIOS E SERVICOS DE PROCESSAMENTO S.A",
         "FUNDACAO LUIZ JOAO LABRONICI", "COMPANHIA PIRATININGA DE FORCA E LUZ"}
docs = com_arquivo = com_chave = 0
for nome, links in notas.fornecedores(s, ano, ini, fim, nomes).items():
    emps = [e for url, *_ in links for e in notas.empenhos(s, ano, ini, fim, url)]
    for e in emps[:8]:
        html = s.ler(ano, ini, fim, e["url"])
        a = html.find("Tipo do Documento")
        if a < 0:
            continue
        trecho = html[a:html.find("Valor Liquidado", a)]
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", trecho, re.S | re.I):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)
            if len(tds) < 9 or not re.search(r"\d\d/\d\d/\d{4}", tds[0]):
                continue
            docs += 1
            limpo = [re.sub(r"<[^>]+>|&nbsp;|\s+", " ", t).strip() for t in tds]
            chave, arq = limpo[5], tds[8]
            tem = bool(re.search(r"href|onclick|<img|<input|<button", arq, re.I))
            com_arquivo += tem
            com_chave += len(re.sub(r"\D", "", chave)) >= 40
            if docs <= 4 or tem or len(chave) > 2:
                print("SAIDA", nome[:25], e["numero"], "| tipo", limpo[1][:30], "| chave", chave[:60], "| arquivo", " ".join(arq.split())[:300])
    print("SAIDA fornecedor", nome[:30], "docs ate aqui", docs, "com arquivo", com_arquivo, "com chave", com_chave)
