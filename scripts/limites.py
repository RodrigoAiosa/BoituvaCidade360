"""Limites legais de Boituva a partir dos demonstrativos oficiais (Siconfi/Tesouro Nacional).

RREO Anexo 14 (bimestral): mínimos de educação, FUNDEB e saúde.
RGF Anexo 01 (quadrimestral): despesa com pessoal do Executivo.
Grava public/limites.json. Se alguma consulta falhar, não altera o arquivo.
"""
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/"
ENTE = 3507001  # Boituva (código IBGE)
DESTINO = Path(__file__).resolve().parent.parent / "public" / "limites.json"


def buscar(caminho, **params):
    url = API + caminho + "?" + urllib.parse.urlencode({**params, "id_ente": ENTE}, quote_via=urllib.parse.quote)
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)["items"]
        except Exception:
            if tentativa == 2:
                raise
            time.sleep(5 * (tentativa + 1))


def valor(itens, contem, coluna):
    """Primeiro valor cuja conta tem todos os trechos e cuja coluna começa com `coluna`."""
    for i in itens:
        conta = i["conta"].lower()
        if i["coluna"].lower().startswith(coluna.lower()) and all(t.lower() in conta for t in contem):
            return i["valor"]
    return None


def minimos(itens):
    saida = {}
    for chave, contem in (("educacao", ("receitas de impostos", "ensino")),
                          ("fundeb", ("fundeb", "remunera")),
                          ("saude", ("saúde", "impostos"))):
        pct = valor(itens, contem, "% Aplicado")
        if pct is not None:
            saida[chave] = {"pct": pct, "valor": valor(itens, contem, "Valor Apurado"),
                            "min": valor(itens, contem, "% Mínimo")}
    return saida


def pessoal(itens):
    def linha(cod, coluna):
        return next((i["valor"] for i in itens
                     if i["cod_conta"] == cod and i["coluna"].lower().startswith(coluna)), None)

    pct = linha("DespesaComPessoalTotal", "% sobre")
    if pct is None:
        return {}
    return {"pct": pct, "valor": linha("DespesaComPessoalTotal", "valor"),
            "rcl": linha("ReceitaCorrenteLiquidaAjustada", "valor"),
            "max": linha("LimiteMaximoDespesaComPessoalTotal", "% sobre"),
            "prudencial": linha("LimitePrudencialDespesaComPessoalTotal", "% sobre"),
            "alerta": linha("LimiteDeAlertaDespesaComPessoalTotal", "% sobre")}


def coletar(ano_atual, buscar=buscar, pausa=1.1):
    anos = {}
    for ano in range(2024, ano_atual + 1):
        a = {"rreo": {}, "rgf": {}}
        for n in range(1, 7):
            itens = buscar("rreo", an_exercicio=ano, nr_periodo=n,
                           co_tipo_demonstrativo="RREO", no_anexo="RREO-Anexo 14")
            time.sleep(pausa)
            dados = minimos(itens)
            if dados:
                a["rreo"][str(n)] = dados
            elif itens:
                print(f"RREO {ano}/{n}: nenhuma linha reconhecida", sorted({i["conta"] for i in itens}))
        for n in range(1, 4):
            itens = buscar("rgf", an_exercicio=ano, in_periodicidade="Q", nr_periodo=n,
                           co_tipo_demonstrativo="RGF", no_anexo="RGF-Anexo 01", co_poder="E")
            time.sleep(pausa)
            dados = pessoal(itens)
            if dados:
                a["rgf"][str(n)] = dados
        anos[str(ano)] = a
        print(ano, "RREO", list(a["rreo"]), "RGF", list(a["rgf"]))
    return anos


def main():
    agora = datetime.now(timezone(timedelta(hours=-3)))
    anos = coletar(agora.year)
    if not any(a["rreo"] or a["rgf"] for a in anos.values()):
        raise SystemExit("Nenhum demonstrativo encontrado; arquivo mantido.")
    antes = json.loads(DESTINO.read_text("utf-8")) if DESTINO.exists() else {}
    if antes.get("anos") == anos:
        print("Sem novidades.")
        return
    DESTINO.write_text(json.dumps({"atualizado_em": agora.strftime("%d/%m/%Y"), "anos": anos},
                                  ensure_ascii=False, indent=1), "utf-8")
    print("Gravado", DESTINO.name)


if __name__ == "__main__":
    main()
