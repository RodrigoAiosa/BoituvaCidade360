"""Função serverless (Vercel, Python): GET /api/dados?ano=2025&mes=03

Lê data/dados.json (gerado por scripts/etl.py) e devolve KPIs, série mensal, comparação anual e rankings.
"""
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import calendar
import json

DADOS = Path(__file__).resolve().parent.parent / "data" / "dados.json"

PRIMEIRO_ANO = 2025   # o painel começa aqui; exercícios anteriores ficam só no arquivo de dados


def _soma(linhas, i):
    return round(sum(l[i] for l in linhas), 2)


def _kpis(bloco):
    r, d = bloco.get("receita", []), bloco.get("natureza", [])
    k = {"arrecadado": _soma(r, 2), "empenhado": _soma(d, 1), "liquidado": _soma(d, 2), "pago": _soma(d, 3)}
    k["saldo"] = round(k["arrecadado"] - k["pago"], 2)
    return k


def _var(atual, base):
    """Variação percentual; None quando não há base de comparação."""
    if atual is None or not base:
        return None
    return round(100 * (atual - base) / abs(base), 1)


def _meses_fechados(a):
    """Meses completos do exercício ('ate' = dd/mm/aaaa). O mês em andamento fica de fora."""
    dia, mes, ano = (int(x) for x in a["ate"].split("/"))
    limite = mes if dia == calendar.monthrange(ano, mes)[1] else mes - 1
    return [m for m in sorted(a["meses"]) if int(m) <= limite]


def _anterior(anos, ano, mes):
    """(ano, mês) do mês anterior, ou None se não houver dados."""
    y, m = (ano, f"{int(mes) - 1:02d}") if mes != "01" else (str(int(ano) - 1), "12")
    return (y, m) if y in anos and m in anos[y]["meses"] else None


def _por_nome(anos, periodos, chave, i):
    """Soma a coluna i por descrição nos períodos [(ano, mês)]; None se algum período não existir."""
    if not periodos or any(y not in anos or m not in anos[y]["meses"] for y, m in periodos):
        return None
    total = {}
    for y, m in periodos:
        for linha in anos[y]["meses"][m][chave]:
            total[linha[0]] = round(total.get(linha[0], 0) + linha[i], 2)
    return total


def _comparar(anos, ano, mes, chave, i):
    """Por descrição: valor do período, MoM, YoY e diferença em R$ sobre o ano anterior.

    Com mês escolhido compara o próprio mês. No ano inteiro, o YoY usa só os meses fechados
    (mesmos meses nos dois anos) e o MoM usa o último mês fechado.
    """
    fechados = _meses_fechados(anos[ano])
    ref = mes or (fechados[-1] if fechados else "")
    base = [mes] if mes else fechados
    valido = ref in fechados
    ant = str(int(ano) - 1)
    atual = _por_nome(anos, [(ano, m) for m in base], chave, i) or {}
    passado = _por_nome(anos, [(ant, m) for m in base], chave, i) if valido else None
    mom_atual = _por_nome(anos, [(ano, ref)], chave, i) if valido else None
    prev = _anterior(anos, ano, ref) if valido else None
    mom_base = _por_nome(anos, [prev], chave, i) if prev else None
    saida = {}
    for nome in set(atual) | set(passado or {}):
        v = atual.get(nome, 0)
        saida[nome] = {
            "atual": v,
            "anterior": None if passado is None else passado.get(nome, 0),
            "delta": None if passado is None else round(v - passado.get(nome, 0), 2),
            "yoy": None if passado is None else _var(v, passado.get(nome, 0)),
            "mom": None if mom_base is None else _var(mom_atual.get(nome, 0), mom_base.get(nome, 0)),
        }
    return saida


CAMPOS = ("arrecadado", "empenhado", "liquidado", "pago")


def _mesmo_periodo(anos, ano, mes):
    """Recorte do ano anterior (mesmos dias) para o mês em andamento; None se não houver."""
    p = anos[ano].get("parcial_anterior")
    return p if p and p["mes"] == mes and mes not in _meses_fechados(anos[ano]) else None


def _serie(anos, ano):
    fechados = _meses_fechados(anos[ano])
    saida = []
    for m, bloco in sorted(anos[ano]["meses"].items()):
        k = _kpis(bloco)
        ant = str(int(ano) - 1)
        prev = _anterior(anos, ano, m)
        kp = _kpis(anos[prev[0]]["meses"][prev[1]]) if prev else {}
        ky = _kpis(anos[ant]["meses"][m]) if ant in anos and m in anos[ant]["meses"] else {}
        fechado = m in fechados
        mp = _mesmo_periodo(anos, ano, m)
        if mp:
            ky = _kpis(mp["bloco"])
        saida.append({"mes": m, "parcial": not fechado, **k, "ate_anterior": mp["ate"] if mp else None,
                      "mom": {c: _var(k[c], kp.get(c)) if fechado else None for c in CAMPOS},
                      "yoy": {c: _var(k[c], ky.get(c)) if fechado or mp else None for c in CAMPOS}})
    return saida


def _variacao_kpis(anos, ano, mes):
    fechados = _meses_fechados(anos[ano])
    ref = mes or (fechados[-1] if fechados else "")
    base = [mes] if mes else fechados
    ant = str(int(ano) - 1)
    soma = lambda y, ms: {c: round(sum(_kpis(anos[y]["meses"][m])[c] for m in ms), 2) for c in CAMPOS}
    valido = ref in fechados
    yoy = valido and ant in anos and all(m in anos[ant]["meses"] for m in base)
    prev = _anterior(anos, ano, ref) if valido else None
    atual = soma(ano, base) if base else {}
    passado = soma(ant, base) if yoy else {}
    mom_atual = soma(ano, [ref]) if prev else {}
    mom_base = soma(prev[0], [prev[1]]) if prev else {}
    return {"mes_ref": ref, "meses": base, "parcial": bool(mes) and not valido,
            "yoy": {c: _var(atual.get(c), passado.get(c)) for c in CAMPOS},
            "mom": {c: _var(mom_atual.get(c), mom_base.get(c)) for c in CAMPOS}}


def _estudos(anos, ano):
    fechados = _meses_fechados(anos[ano])
    ant = str(int(ano) - 1)
    pago = {y: [_kpis(anos[y]["meses"][m])["pago"] for m in _meses_fechados(anos[y])] for y in sorted(anos)}
    acumulado = {y: [round(sum(v[:n + 1]), 2) for n in range(len(v))] for y, v in pago.items()}

    def indicadores(y):
        if y not in anos or not fechados:
            return None
        blocos = [anos[y]["meses"][m] for m in fechados]
        total = sum(_kpis(b)["pago"] for b in blocos)
        capital = sum(l[3] for b in blocos for l in b["natureza"] if l[0].startswith("4"))
        maior = max(range(len(blocos)), key=lambda i: _kpis(blocos[i])["pago"])
        return {"media_mensal": round(total / len(blocos), 2), "capital_pct": round(100 * capital / total, 1) if total else None,
                "pico_mes": fechados[maior], "pico_valor": _kpis(blocos[maior])["pago"]}

    mp = next((x for x in (_mesmo_periodo(anos, ano, m) for m in anos[ano]["meses"]) if x), None)
    mesmo_periodo = None
    if mp:
        por_funcao = {}
        for l in mp["bloco"]["funcao"]:
            por_funcao[l[0]] = round(por_funcao.get(l[0], 0) + l[3], 2)
        mesmo_periodo = {"mes": mp["mes"], "ate": mp["ate"], "funcao": por_funcao}

    funcoes = _por_nome(anos, [(ano, m) for m in sorted(anos[ano]["meses"])], "funcao", 3) or {}
    mapa = []
    for nome in sorted(funcoes, key=lambda n: -funcoes[n])[:12]:
        def pago_em(y, m):
            r = _por_nome(anos, [(y, m)], "funcao", 3)
            return None if r is None else r.get(nome, 0)

        meses = sorted(anos[ano]["meses"])
        # [nome, pago por mês, mesmo mês do ano anterior, dezembro do ano anterior]
        mapa.append([nome, [pago_em(ano, m) for m in meses], [pago_em(ant, m) for m in meses], pago_em(ant, "12")])
    return {"meses_base": fechados, "ano_anterior": ant if ant in anos else None,
            "mensal": pago, "acumulado": acumulado, "mesmo_periodo": mesmo_periodo,
            "indicadores": {"atual": indicadores(ano), "anterior": indicadores(ant)}, "mapa": mapa}


def _credores(anos, ano):
    """YoY por fornecedor só entre exercícios encerrados (os dados de fornecedor são anuais)."""
    a, ant = anos[ano], str(int(ano) - 1)
    c = a["credores"]
    if not c.get("top"):
        return {"top": [], "comparavel": False, "outras_organizacoes": c.get("outras_organizacoes", 0),
                "pessoas_e_nao_identificados": c.get("pessoas_e_nao_identificados", 0)}
    encerrado = len(_meses_fechados(a)) == 12
    passado = dict(anos[ant]["credores"].get("top", [])) if encerrado and ant in anos else {}
    total = sum(v for _, v in c["top"]) + c["outras_organizacoes"] + c["pessoas_e_nao_identificados"]
    return {**c, "comparavel": bool(passado),
            "top": [[n, v, round(100 * v / total, 1) if total else None, _var(v, passado.get(n))] for n, v in c["top"]]}


def montar(q, base):
    g = lambda c: (q.get(c) or [""])[0]
    anos = {y: v for y, v in base["anos"].items() if int(y) >= PRIMEIRO_ANO}
    ano = g("ano") if g("ano") in anos else max(anos)
    a = anos[ano]
    mes = g("mes") if g("mes") in a["meses"] else ""
    bloco = a["meses"][mes] if mes else a["total"]
    rank = lambda linhas, i: sorted([l for l in linhas if any(l[1:4])], key=lambda l: -l[i])
    kpis = _kpis(bloco)
    kpis["previsto"] = _soma(a["total"]["receita"], 3)
    kpis["dotacao"] = _soma(a["total"]["natureza"], 4)
    return {
        "meta": {"atualizado_em": base["atualizado_em"], "portal_atualizado_em": a["portal_atualizado_em"],
                 "ate": a["ate"], "origem": base["origem"]},
        "opcoes": {"anos": sorted(anos, reverse=True), "meses": list(a["meses"])},
        "filtro": {"ano": ano, "mes": mes},
        "kpis": kpis,
        "serie": _serie(anos, ano),
        "variacao": _variacao_kpis(anos, ano, mes),
        "estudos": _estudos(anos, ano),
        "var_receita": _comparar(anos, ano, mes, "origem", 2),
        "var_despesa": {c: _comparar(anos, ano, mes, c, 3) for c in ("natureza", "funcao", "orgao", "fonte")},
        "comparativo": [{"ano": y, "ate": anos[y]["ate"], **_kpis(anos[y]["total"])} for y in sorted(anos)],
        "receita_categoria": rank(bloco["receita"], 2),
        "receita_origem": rank(bloco["origem"], 2),
        "despesa": {c: rank(bloco[c], 3) for c in ("natureza", "funcao", "orgao", "fonte")},
        "credores": _credores(anos, ano),   # anual: não muda com o filtro de mês
    }


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            if not DADOS.exists():
                body, status = {"erro": "A primeira coleta de dados ainda não foi concluída."}, 503
            else:
                body, status = montar(parse_qs(urlparse(self.path).query), json.loads(DADOS.read_text(encoding="utf-8"))), 200
                verificacao = DADOS.with_name("verificacao.json")
                body["meta"]["verificado_em"] = (json.loads(verificacao.read_text(encoding="utf-8"))["verificado_em"]
                                                 if verificacao.exists() else body["meta"]["atualizado_em"])
        except Exception as exc:  # noqa: BLE001
            body, status = {"erro": f"{type(exc).__name__}: {exc}"}, 500
        out = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "public, s-maxage=3600, stale-while-revalidate=86400" if status == 200 else "no-store")
        self.end_headers()
        self.wfile.write(out)
