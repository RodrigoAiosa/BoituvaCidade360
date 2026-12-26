"""GET /api/notas?ano=2026&q=roçada -> uma linha por liquidação: serviço, nota fiscal, retido, pago e saldo."""
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import json
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _estudos import estudar  # noqa: E402

PASTA = Path(__file__).resolve().parent.parent / "data"
MAXIMO = 200


def simples(t):
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()


def iso(d):
    return d[6:] + d[3:5] + d[:2]


def um(q, base):
    """Um empenho inteiro, para a página de detalhes de uma linha."""
    e = base["empenhos"].get((q.get("chave") or [""])[0])
    i = (q.get("i") or ["0"])[0]
    if not e or not i.isdigit() or int(i) >= len(e["liqs"]):
        return None
    return {"empenho": e, "i": int(i), "atualizado_em": base.get("atualizado_em", "")}


def montar(q, base):
    termos = simples((q.get("q") or [""])[0]).split()
    so_alerta = (q.get("alerta") or [""])[0] == "1"
    linhas = []
    for chave, e in base["empenhos"].items():
        if so_alerta and not e.get("conferir"):
            continue
        texto = simples(" ".join([e["fornecedor"], e["servico"], e["secretaria"], e["numero"], *e["itens"],
                                  *(n[1] for l in e["liqs"] for n in l["notas"])]))
        if not all(t in texto for t in termos):
            continue
        v = e.get("v", [0, 0, 0, 0])
        totais = {"empenhado": v[0], "liquidado": v[1], "pago": v[2],
                  "liquidado_detalhe": round(sum(l["valor"] for l in e["liqs"]), 2),
                  "pago_detalhe": round(sum(l["pago"] + l["retido"] for l in e["liqs"]), 2)}
        for i, l in enumerate(e["liqs"]):
            if not l["valor"] and not l["pago"] and not l["retido"]:
                continue
            linhas.append({"chave": chave, "i": i, "liquidacoes": len(e["liqs"]), "fornecedor": e["fornecedor"], "servico": e["servico"], "itens": e["itens"],
                           "secretaria": e["secretaria"], "contrato": e["contrato"], "empenho": e["numero"], "empenho_em": e.get("data", ""), "totais": totais,
                           "liquidado_em": l["data"], "notas": l["notas"], "valor": l["valor"], "retido": l["retido"],
                           "pago": l["pago"], "pago_em": l["pago_em"],
                           "saldo": round(l["valor"] - l["retido"] - l["pago"], 2), "conferir": e.get("conferir", False)})
    linhas.sort(key=lambda x: iso(x["liquidado_em"]), reverse=True)
    return {"total": len(linhas), "linhas": linhas[:MAXIMO],
            "soma": {c: round(sum(x[c] for x in linhas), 2) for c in ("valor", "retido", "pago", "saldo")},
            "fornecedores": len({e["fornecedor"] for e in base["empenhos"].values()}),
            "completo": base.get("completo", False), "faltam": base.get("faltam", 0),
            "atualizado_em": base.get("atualizado_em", "")}


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        ano = (q.get("ano") or [""])[0]
        try:
            arq = PASTA / f"notas-{int(ano)}.json"
            if arq.exists():
                base = json.loads(arq.read_text(encoding="utf-8"))
                body, status = ((um(q, base), 200) if "chave" in q else (estudar(base), 200) if "estudo" in q
                                else (montar(q, base), 200))
                if body is None:
                    body, status = {"erro": "Lançamento não encontrado."}, 404
            else:
                body, status = {"erro": f"As notas de {int(ano)} ainda não foram coletadas."}, 404
        except ValueError:
            body, status = {"erro": "ano inválido"}, 400
        out = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "public, s-maxage=600, stale-while-revalidate=86400" if status == 200 else "no-store")
        self.end_headers()
        self.wfile.write(out)
