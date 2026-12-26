"""Prazo de pagamento e alertas, calculados sobre as notas coletadas de um ano."""
from datetime import date, datetime
from statistics import median

MAXIMO = 100   # itens listados por tipo de alerta


def dia(t: str) -> date | None:
    try:
        return datetime.strptime(t, "%d/%m/%Y").date()
    except (ValueError, TypeError):
        return None


def prazos(base: dict) -> dict:
    """Dias entre a liquidação e o último pagamento, por fornecedor e por mês da liquidação."""
    hoje = dia(base.get("ate", "")) or date.today()
    forn, meses, todos = {}, {}, []
    for e in base["empenhos"].values():
        f = forn.setdefault(e["fornecedor"], {"dias": [], "peso": 0.0, "soma": 0.0, "aberto": 0.0, "idade": 0})
        for l in e["liqs"]:
            liq, pg = dia(l["data"]), dia(l["pago_em"])
            if not liq:
                continue
            if pg and l["pago"] > 0:
                d = (pg - liq).days
                f["dias"].append(d)
                f["peso"] += l["pago"]
                f["soma"] += d * l["pago"]
                todos.append(d)
                meses.setdefault(f"{liq.month:02d}", []).append(d)
            saldo = l["valor"] - l["retido"] - l["pago"]
            if saldo > 0.01:
                f["aberto"] += saldo
                f["idade"] = max(f["idade"], (hoje - liq).days)
    lista = [{"fornecedor": n, "pagamentos": len(f["dias"]),
              "mediana": median(f["dias"]) if f["dias"] else None,
              "media_valor": round(f["soma"] / f["peso"], 1) if f["peso"] else None,
              "maior": max(f["dias"], default=None),
              "aberto": round(f["aberto"], 2), "idade": f["idade"]}
             for n, f in forn.items() if f["dias"] or f["aberto"]]
    lista.sort(key=lambda x: (x["mediana"] is None, -(x["mediana"] or 0), -x["aberto"]))
    return {"mediana": median(todos) if todos else None, "pagamentos": len(todos),
            "acima_30": sum(d > 30 for d in todos),
            "aberto": round(sum(x["aberto"] for x in lista), 2),
            "meses": [[m, median(v), len(v)] for m, v in sorted(meses.items())],
            "fornecedores": lista}


def alertas(base: dict) -> list[dict]:
    """Sinais para conferir no portal. Nenhum deles prova irregularidade."""
    repetidas, maior, antes, dispensas = {}, [], [], {}
    for chave, e in base["empenhos"].items():
        repasse = any(t in e.get("servico", "").upper() for t in ("CONVÊNIO", "FOMENTO", "SUBVEN", "COLABORAÇÃO"))
        if e.get("servico") and "dispensa" in e.get("licitacao", "").lower() and not repasse and dia(e.get("data", "")):
            dispensas.setdefault((e["fornecedor"], e["secretaria"], e["servico"]), []).append(
                (dia(e["data"]), e.get("v", [0])[0], chave, e["numero"]))
        for i, l in enumerate(e["liqs"]):
            if not l["valor"]:   # liquidação anulada
                continue
            link = {"chave": chave, "i": i, "fornecedor": e["fornecedor"], "secretaria": e["secretaria"]}
            for _, numero, emissao, valor in l["notas"]:
                if numero.strip("0 ") and valor:
                    repetidas.setdefault((e["fornecedor"], numero.lstrip("0"), emissao, round(valor, 2)), []).append({**link, "liq": l["valor"]})
            total = sum(n[3] for n in l["notas"])
            saiu = l["pago"] + l["retido"]
            if total > 0 and saiu > total + 0.01:
                maior.append({**link, "valor": round(saiu - total, 2),
                              "texto": f"Pago R$ {br(saiu)} para notas que somam R$ {br(total)}"})
            emissoes = [d for d in (dia(n[2]) for n in l["notas"]) if d]
            pagos = [d for d in (dia(x[0]) for x in l.get("lancamentos", []) if x[1] == "Pagamento" and x[4] > 0) if d]
            if emissoes and pagos and min(pagos) < min(emissoes):
                antes.append({**link, "valor": round(l["pago"], 2),
                              "texto": f"Pago em {min(pagos):%d/%m/%Y}, nota emitida em {min(emissoes):%d/%m/%Y}"})

    rep = []
    for (fornecedor, numero, emissao, valor), usos in repetidas.items():
        # nota dividida entre dotações aparece várias vezes, mas as liquidações somam o valor dela: não conta
        usos = list({(u["chave"], u["i"]): u for u in usos}.values())
        soma = sum(u["liq"] for u in usos)
        if len(usos) > 1 and soma > valor + 0.01:
            rep.append({**{k: v for k, v in usos[0].items() if k != "liq"}, "valor": valor,
                        "texto": f"Nota {numero}, de {emissao}, em {len(usos)} liquidações que somam R$ {br(soma)}"})

    frac = []
    for (fornecedor, secretaria, servico), lista in dispensas.items():
        lista.sort()
        i = 0
        while i < len(lista):
            grupo = [x for x in lista[i:] if (x[0] - lista[i][0]).days <= 30]
            if len(grupo) >= 3:
                frac.append({"chave": grupo[0][2], "i": 0, "fornecedor": fornecedor, "secretaria": secretaria,
                             "valor": round(sum(x[1] for x in grupo), 2),
                             "texto": f"{len(grupo)} empenhos por dispensa entre {grupo[0][0]:%d/%m} e {grupo[-1][0]:%d/%m}, "
                                      f"mesmo serviço: {servico}"})
            i += len(grupo) if len(grupo) >= 3 else 1

    def bloco(tipo, titulo, explica, itens):
        itens.sort(key=lambda x: -x["valor"])
        return {"tipo": tipo, "titulo": titulo, "explica": explica, "total": len(itens), "itens": itens[:MAXIMO]}

    return [
        bloco("repetida", "Nota repetida", "Mesmo fornecedor, número, data e valor em liquidações que, somadas, passam do valor da nota.", rep),
        bloco("maior", "Pago acima da nota", "Pago mais retido passa da soma das notas. O valor é a diferença.", maior),
        bloco("antes", "Pago antes da emissão", "Primeiro pagamento com data anterior à da nota. Pode ser data digitada errada no portal.", antes),
        bloco("frac", "Dispensas em sequência", "Três ou mais empenhos por dispensa em 30 dias, mesmo fornecedor, secretaria e serviço. Repasses e convênios ficam de fora.", frac),
    ]


def br(v: float) -> str:
    return f"{v:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def estudar(base: dict) -> dict:
    return {"prazos": prazos(base), "alertas": alertas(base), "faltam": base.get("faltam", 0),
            "completo": base.get("completo", False), "ate": base.get("ate", "")}
