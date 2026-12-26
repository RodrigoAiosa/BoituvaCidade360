"""Cruzamento de notas fiscais x pagamentos, empenho a empenho, dos maiores fornecedores.

    python scripts/notas.py [--minutos 25] [--limite N]

Caminho no portal: lista de credores -> empenhos do fornecedor (visao=2) -> detalhe do empenho (visao=3).
Grava data/notas-AAAA.json. A coleta é retomável: só relê empenho novo ou com valores alterados,
e o que não couber no tempo fica para a próxima execução. O ano atual vem primeiro, depois os anteriores.
"""
from __future__ import annotations
import json, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib import parse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import etl  # noqa: E402

PASTA = etl.ROOT / "data"
PARALELO = 4
# entes públicos e INSS não são fornecedores (repasses, folha e encargos, sem nota fiscal)
IGNORAR = re.compile(r"^(PREFEITURA|MUNICIPIO|CAMARA MUNICIPAL|INSTITUTO NACIONAL DO SEGURO SOCIAL)")


class Linhas(HTMLParser):
    """Todas as linhas de todas as tabelas (aninhadas ou não), com o primeiro link de cada linha."""

    def __init__(self, html: str):
        super().__init__(convert_charrefs=True)
        self.linhas: list[tuple[list[str], str]] = []
        self._pilha: list[dict] = [{"cel": None, "linha": None, "href": ""}]
        self._pular = 0
        self.feed(html)
        self.close()

    def _cel(self):
        n = self._pilha[-1]
        if n["cel"] is not None:
            n["linha"].append(" ".join("".join(n["cel"]).split()))
            n["cel"] = None

    def _linha(self):
        self._cel()
        n = self._pilha[-1]
        if n["linha"]:
            self.linhas.append((n["linha"], n["href"]))
        n["linha"], n["href"] = None, ""

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        n = self._pilha[-1]
        if tag in ("script", "style"):
            self._pular += 1
        elif tag == "table":
            self._pilha.append({"cel": None, "linha": None, "href": ""})
        elif tag == "tr":
            self._linha()
            n["linha"] = []
        elif tag in ("td", "th") and n["linha"] is not None:
            self._cel()
            n["cel"] = []
        elif tag == "a" and n["linha"] is not None and not n["href"]:
            n["href"] = a.get("href", "")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._pular = max(0, self._pular - 1)
        elif tag in ("td", "th"):
            self._cel()
        elif tag == "tr":
            self._linha()
        elif tag == "table" and len(self._pilha) > 1:
            self._linha()
            self._pilha.pop()

    def handle_data(self, data):
        if not self._pular and self._pilha[-1]["cel"] is not None:
            self._pilha[-1]["cel"].append(data)


def caminho(href: str, visao: int) -> str:
    """Endereço dentro do link 'javascript:...montaURLDetalhamentoItem('/pronimtb/index.asp?...')'."""
    m = re.search(rf"index\.asp\?[^']*visao={visao}[^']*", href)
    return parse.quote(m.group(0), safe="/?&=%.|") if m else ""


DATA = re.compile(r"\d{2}/\d{2}/\d{4}$")
dinheiro = lambda s: etl.reais(s) if etl.eh_valor(s) else 0.0


def empenhos_da_lista(linhas) -> list[dict]:
    """visao=2: data, número, unidade, credor, empenhado, em liquidação, liquidado, pago, anulado."""
    out = []
    for c, href in linhas:
        url = caminho(href, 3)
        if url and len(c) >= 9 and DATA.match(c[0]) and all(etl.eh_valor(x) for x in c[-5:]):
            v = [etl.reais(x) for x in c[-5:]]
            out.append({"data": c[0], "numero": c[1], "ug": c[2], "v": [v[0], v[2], v[3], v[4]], "url": url})
    return out


ROTULOS = {"Unidade:": "secretaria", "Função:": "funcao", "Desdobramento da Despesa:": "servico",
           "Contrato:": "contrato", "Licitação:": "licitacao"}
AJUDA = "Usar o Ctrl"


LEITURA = 3  # suba quando mudar a leitura do detalhe: o que foi lido antes é relido


def defasado(d: dict) -> bool:
    return d.get("leitura") != LEITURA


def detalhe(linhas) -> dict:
    """visao=3: identificação do serviço, itens, notas, liquidações, pagamentos e retenções."""
    d = {k: "" for k in ROTULOS.values()}
    itens, notas, liqs, movs, secao = [], [], {}, {"pagos": [], "retido": []}, ""
    for c, _ in linhas:
        for i, cel in enumerate(c[:-1]):
            # o formulário de pesquisa da página repete os rótulos, seguidos do texto de ajuda da lista
            if cel in ROTULOS and not d[ROTULOS[cel]] and not c[i + 1].startswith(AJUDA):
                d[ROTULOS[cel]] = c[i + 1]
        cab = set(c)
        novo = ("itens" if {"Item", "Quantidade"} <= cab else
                "notas" if "Tipo do Documento" in cab else
                "liqs" if {"Data da Liquidação", "Valor Liquidado"} <= cab else
                "pagos" if "Data do Pagamento" in cab else
                "retido" if "Data da Retenção" in cab else "")
        if novo:
            secao = novo
            continue
        datada = bool(c) and bool(DATA.match(c[0]))
        if secao == "itens" and len(c) == 5 and etl.eh_valor(c[4]) and not c[0].startswith("Totais"):
            itens.append(c[0])
        elif secao == "notas" and datada and len(c) >= 8:
            notas.append({"liq_data": c[0], "tipo": c[1].split("-")[-1].strip(), "num": c[2], "data": c[6], "valor": dinheiro(c[7])})
        elif secao == "liqs" and datada and len(c) >= 5:
            liqs[c[1]] = {"data": c[0], "hist": c[2], "valor": dinheiro(c[3]) - dinheiro(c[4])}
        elif secao in movs and datada and len(c) >= 6:
            movs[secao].append(c)

    # no estorno, a coluna da liquidação traz o número do pagamento (ou retenção) que está sendo desfeito
    pagos, retido, lancs = {}, {}, {}
    for nome, destino in (("pagos", pagos), ("retido", retido)):
        origem = {c[1]: c[2] for c in movs[nome] if c[2] in liqs}
        for c in movs[nome]:
            liq = origem.get(c[2], c[2])
            lancs.setdefault(liq, []).append([c[0], "Pagamento" if nome == "pagos" else "Retenção", c[1], c[3],
                                              round(dinheiro(c[4]), 2), round(dinheiro(c[5]), 2)])
            p = destino.setdefault(liq, [0.0, ""])
            p[0] += dinheiro(c[4]) - dinheiro(c[5])
            if dinheiro(c[4]) and c[0][6:] + c[0][3:5] + c[0][:2] > p[1][6:] + p[1][3:5] + p[1][:2]:
                p[1] = c[0]

    # cada nota vai para a liquidação da mesma data que cite o número dela; senão, a de mesmo valor
    for n in notas:
        mesmas = [k for k, l in liqs.items() if l["data"] == n["liq_data"]]
        achou = (next((k for k in mesmas if re.search(rf"\b0*{re.escape(n['num'].lstrip('0') or '0')}\b", liqs[k]["hist"])), None)
                 or next((k for k in mesmas if abs(liqs[k]["valor"] - n["valor"]) < 0.01), None)
                 or (mesmas[0] if len(mesmas) == 1 else None))
        if achou:
            liqs[achou].setdefault("notas", []).append([n["tipo"], n["num"], n["data"], round(n["valor"], 2)])
    d["itens"] = list(dict.fromkeys(itens))[:12]
    d["liqs"] = [{"data": l["data"], "valor": round(l["valor"], 2), "notas": l.get("notas", []),
                  "pago": round(pagos.get(k, [0])[0], 2), "retido": round(retido.get(k, [0])[0], 2),
                  "pago_em": pagos.get(k, [0, ""])[1],
                  "num": k, "hist": l["hist"], "lancamentos": lancs.get(k, [])} for k, l in liqs.items()]
    return d


# ---------------------------------------------------------------- portal
class Sessoes(threading.local):
    """Uma sessão do portal por thread, já com o exercício selecionado."""
    portal = None
    ano = None

    def ler(self, ano: int, ini: str, fim: str, url: str) -> str:
        for tentativa in (1, 2):
            try:
                if self.portal is None or self.ano != ano:
                    self.portal = etl.Portal()
                    self.portal.selecionar(ano, ini, fim)
                    # o portal só devolve os empenhos (visao=2) a uma sessão que já abriu a lista de credores
                    self.portal.texto(lista_credores(ano, ini, fim, 1))
                    self.ano = ano
                html = self.portal.texto(url)
                etl.conferir(etl.Pagina(html), ano, ini, fim)
                return html
            except (OSError, RuntimeError):
                self.portal = None
                if tentativa == 2:
                    raise


def lista_credores(ano, ini: str, fim: str, pagina: int) -> str:
    iso = lambda d: d[6:] + d[3:5] + d[:2]
    return (f"index.asp?acao=3&item=10&visao=1&nivel=0&datainicial=-1&datafinal=-1&numpag={pagina}"
            f"&ano={ano}&mesinicial={iso(ini)}&mesfinal={iso(fim)}&unidadegestora=-1&fonterecurso=-1")


def fornecedores(sessao: Sessoes, ano, ini, fim, nomes: set[str]) -> dict[str, list[tuple[str, float]]]:
    """nome -> [(link dos empenhos, pago no ano, valores da linha)], lendo a lista de credores."""
    achados: dict[str, list] = {}
    anterior = None
    for n in range(1, 301):
        html = sessao.ler(ano, ini, fim, lista_credores(ano, ini, fim, n))
        linhas = [(c, h) for c, h in Linhas(html).linhas if len(c) >= 6 and all(etl.eh_valor(x) for x in c[-5:]) and caminho(h, 2)]
        if not linhas or [c for c, _ in linhas] == anterior:
            break
        anterior = [c for c, _ in linhas]
        for c, h in linhas:
            if c[0] in nomes:
                achados.setdefault(c[0], []).append((caminho(h, 2), etl.reais(c[-2]), c[-5:]))
        if f"numpag={n + 1}" not in html:
            break
    return achados


def empenhos(sessao: Sessoes, ano, ini, fim, url: str) -> list[dict]:
    out, vistos = [], set()
    for n in range(2, 62):
        html = sessao.ler(ano, ini, fim, url)
        novos = [e for e in empenhos_da_lista(Linhas(html).linhas) if e["url"] not in vistos]
        out += novos
        vistos |= {e["url"] for e in novos}
        prox = next((caminho(h, 2) for h in re.findall(r'href="([^"]*)"', html.replace("&amp;", "&"))
                     if re.search(rf"visao=2.*[?&]numpag={n}\b", h)), "")
        if not novos or not prox:
            break
        url = prox
    return out


def salvar(arq: Path, dados: dict):
    arq.parent.mkdir(exist_ok=True)
    dados["atualizado_em"] = datetime.now(etl.BRT).isoformat(timespec="seconds")
    arq.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def coletar_ano(sessao, pool, ano: int, hoje: datetime, top: list[str], prazo: float, limite: int) -> tuple[int, int]:
    """Devolve (empenhos lidos agora, empenhos que faltam)."""
    ini, fim = f"01/01/{ano}", hoje.strftime("%d/%m/%Y") if ano == hoje.year else f"31/12/{ano}"
    arq = PASTA / f"notas-{ano}.json"
    dados = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {"ano": ano, "empenhos": {}}
    if ano < hoje.year and dados.get("completo"):
        return 0, 0
    nomes = {n for n in top if not IGNORAR.match(n.upper())}
    for tentativa in range(1, 4):        # o portal às vezes demora demais para responder
        try:
            lista = fornecedores(sessao, ano, ini, fim, nomes)
            break
        except OSError as e:             # URLError e tempo esgotado
            if tentativa == 3:
                raise
            print(f"{ano} lista de credores: {e}; nova tentativa", flush=True)
            time.sleep(30 * tentativa)
    print(f"{ano}: {len(lista)} de {len(nomes)} fornecedores localizados", flush=True)

    def do_fornecedor(item):
        nome, links = item
        if time.time() > prazo:
            return nome, None
        try:
            return nome, [e for url, *_ in links for e in empenhos(sessao, ano, ini, fim, url)]
        except Exception as e:  # noqa: BLE001
            print(f"{ano} empenhos de {nome}: {e}", flush=True)
            return nome, None

    def do_empenho(p):
        chave, nome, e = p
        if time.time() > prazo:
            return chave, None
        try:
            d = detalhe(Linhas(sessao.ler(ano, ini, fim, e["url"])).linhas)
        except Exception as err:  # noqa: BLE001
            print(f"{ano} empenho {e['numero']}: {err}", flush=True)
            return chave, None
        d.update(leitura=LEITURA, fornecedor=nome, numero=e["numero"], data=e["data"], ug=e["ug"], v=e["v"])
        liquidado, pago = e["v"][1], e["v"][2]
        if abs(sum(l["valor"] for l in d["liqs"]) - liquidado) > 1 or abs(sum(l["pago"] + l["retido"] for l in d["liqs"]) - pago) > 1:
            d["conferir"] = True     # o detalhe não fecha com os totais do empenho
        return chave, d

    # fornecedor já lido por inteiro e sem mudança na lista de credores não é relido
    feitos = dados.setdefault("feitos", {})
    marca = lambda links: sorted(list(v) for _, _, v in links)
    reler = {d.get("fornecedor") for d in dados["empenhos"].values() if defasado(d)}
    fila = [(n, l) for n, l in sorted(lista.items(), key=lambda x: -sum(p for _, p, _ in x[1])) if feitos.get(n) != marca(l) or n in reler]
    print(f"{ano}: {len(fila)} fornecedores a conferir", flush=True)
    lidos = divergentes = pendentes_conhecidos = tratados = 0
    # um lote por vez: lista os empenhos, lê os detalhes e grava, para o tempo não se esgotar só nas listas
    for i in range(0, len(fila), PARALELO):
        if time.time() > prazo or lidos >= limite:
            break
        lote, pendentes = fila[i:i + PARALELO], []
        chaves = {}
        for nome, emps in pool.map(do_fornecedor, lote):
            pago_lista = sum(p for _, p, _ in lista[nome])
            if emps is None or (not emps and abs(pago_lista) > 1):
                continue             # falha de leitura: tenta de novo na próxima execução
            tratados += 1
            soma = sum(e["v"][2] for e in emps)
            if abs(soma - pago_lista) > 1:
                print(f"{ano} {nome}: empenhos somam {soma:.2f}, lista de credores diz {pago_lista:.2f}", flush=True)
            chaves[nome] = []
            for e in emps:
                chave = f"{e['ug']}|{e['numero']}"
                velho = dados["empenhos"].get(chave)
                if not velho or velho["v"] != e["v"] or velho.get("servico", "").startswith(AJUDA) or defasado(velho):
                    pendentes.append((chave, nome, e))
                    chaves[nome].append(chave)
        lidas = set()
        for chave, d in pool.map(do_empenho, pendentes[:limite - lidos]):
            if d is None:
                continue
            dados["empenhos"][chave] = d
            lidas.add(chave)
            lidos += 1
            divergentes += d.get("conferir", False)
            if lidos % 50 == 0:
                salvar(arq, dados)
                print(f"{ano}: {lidos} lidos", flush=True)
        pendentes_conhecidos += len(pendentes) - len(lidas)
        for nome, cs in chaves.items():
            if lidas.issuperset(cs):
                feitos[nome] = marca(lista[nome])
        salvar(arq, dados)
    fornecedores_faltando = len(fila) - tratados + len(nomes) - len(lista)
    faltam = pendentes_conhecidos + fornecedores_faltando
    dados.update(ate=fim, faltam=faltam, completo=faltam == 0)
    salvar(arq, dados)
    print(f"{ano}: {lidos} lidos, {pendentes_conhecidos} empenhos e {fornecedores_faltando} fornecedores pendentes, "
          f"{divergentes} não fecham com o empenho", flush=True)
    return lidos, faltam


PRIMEIRO_ANO = 2025   # o painel não mostra exercícios anteriores


def main():
    arg = lambda nome, padrao: int(sys.argv[sys.argv.index(nome) + 1]) if nome in sys.argv else padrao
    prazo = time.time() + 60 * arg("--minutos", 25)
    limite = arg("--limite", 10**9)
    hoje = datetime.now(etl.BRT)
    anos = json.loads(etl.DADOS.read_text(encoding="utf-8"))["anos"]
    lidos = faltam = 0
    sessao = Sessoes()
    with ThreadPoolExecutor(PARALELO) as pool:
        so = arg("--ano", 0)     # pedido de um exercício específico, para passar na frente
        for ano in [so] if so else range(hoje.year, PRIMEIRO_ANO - 1, -1):
            top = [n for n, _ in anos.get(str(ano), {}).get("credores", {}).get("top", [])]
            if not top or time.time() > prazo:
                faltam += 1
                continue
            a, b = coletar_ano(sessao, pool, ano, hoje, top, prazo, limite)
            lidos, faltam = lidos + a, faltam + b
            if b:
                break     # termina o ano atual antes de passar aos anteriores
    with open(etl.ROOT / "data" / "status-notas.json", "w", encoding="utf-8") as f:
        json.dump({"lidos": lidos, "faltam": faltam}, f)


if __name__ == "__main__":
    main()
