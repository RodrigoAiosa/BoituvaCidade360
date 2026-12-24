"""Função serverless (Vercel, Python): GET /api/dados?ano=2025&mes=03

Lê data/dados.json (gerado por scripts/etl.py) e devolve KPIs, série mensal, comparação anual e rankings.
"""
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import json

DADOS = Path(__file__).resolve().parent.parent / "data" / "dados.json"


def _soma(linhas, i):
    return round(sum(l[i] for l in linhas), 2)


def _kpis(bloco):
    r, d = bloco.get("receita", []), bloco.get("natureza", [])
    k = {"arrecadado": _soma(r, 2), "empenhado": _soma(d, 1), "liquidado": _soma(d, 2), "pago": _soma(d, 3)}
    k["saldo"] = round(k["arrecadado"] - k["pago"], 2)
    return k


def montar(q, base):
    g = lambda c: (q.get(c) or [""])[0]
    anos = base["anos"]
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
        "serie": [{"mes": m, **_kpis(b)} for m, b in sorted(a["meses"].items())],
        "comparativo": [{"ano": y, "ate": anos[y]["ate"], **_kpis(anos[y]["total"])} for y in sorted(anos)],
        "receita_categoria": rank(bloco["receita"], 2),
        "receita_origem": rank(bloco["origem"], 2),
        "despesa": {c: rank(bloco[c], 3) for c in ("natureza", "funcao", "orgao", "fonte")},
        "credores": a["credores"],   # anual: não muda com o filtro de mês
    }


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            if not DADOS.exists():
                body, status = {"erro": "A primeira coleta de dados ainda não foi concluída."}, 503
            else:
                body, status = montar(parse_qs(urlparse(self.path).query), json.loads(DADOS.read_text(encoding="utf-8"))), 200
        except Exception as exc:  # noqa: BLE001
            body, status = {"erro": f"{type(exc).__name__}: {exc}"}, 500
        out = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "public, s-maxage=3600, stale-while-revalidate=86400" if status == 200 else "no-store")
        self.end_headers()
        self.wfile.write(out)
