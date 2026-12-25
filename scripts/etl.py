"""Coletor do portal de transparência da PM Boituva (Pronim TB).

Lê as telas de consulta (não baixa arquivos) e grava agregados em data/dados.json.

    python scripts/etl.py                 # de 2024 até o ano atual

Como o portal funciona:
- o exercício (ano) e o período ficam na SESSÃO, definidos pelo POST do formulário;
- depois disso, as demais consultas são GETs, mas os parâmetros de ano/período da URL são ignorados.
Por isso toda tabela lida é conferida contra o ano e o período pedidos antes de ser aceita.
"""
from __future__ import annotations
import calendar, csv, json, os, re, sys, time, unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from pathlib import Path
from urllib import parse, request

BASE = os.environ.get("PORTAL_URL", "https://webapp1-boituva.cidade360.cloud/pronimtb/")
ANO_INICIAL = 2024
ROOT = Path(__file__).resolve().parent.parent
DADOS = ROOT / "data" / "dados.json"
LOG_CSV = ROOT / "logs" / "atualizacoes.csv"
BRT = timezone(timedelta(hours=-3))
PAUSA = 0.2            # segundos entre requisições, para não sobrecarregar o portal
ENTIDADE = "Prefeitura Municipal de Boituva"


# ---------------------------------------------------------------- HTML
class Pagina(HTMLParser):
    """Extrai o primeiro formulário, as tabelas tbTabela*, o texto e os links de uma página."""

    def __init__(self, html: str):
        super().__init__(convert_charrefs=True)
        self.campos: dict[str, str] = {}
        self.opcoes: dict[str, list[tuple[str, str]]] = {}
        self.linhas: list[list[str]] = []
        self.links: list[str] = []
        self.texto: list[str] = []
        self._tab = 0          # profundidade dentro de tbTabela
        self._linha = self._cel = self._sel = self._opt = None
        self._pular = 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag in ("script", "style"):
            self._pular += 1
        elif tag == "input" and a.get("name"):
            tipo = a.get("type", "text").lower()
            if tipo in ("submit", "button", "reset", "image"):
                return
            if tipo in ("checkbox", "radio") and "checked" not in a:
                return
            self.campos[a["name"]] = a.get("value", "")
        elif tag == "select" and a.get("name"):
            self._sel = a["name"]
            self.opcoes[self._sel] = []
        elif tag == "option" and self._sel:
            self._opt = [a.get("value", ""), "", "selected" in a]
        elif tag == "table":
            if self._tab or a.get("id", "").startswith("tbTabela"):
                self._tab += 1
        elif tag == "tr" and self._tab:
            self._linha = []
        elif tag in ("td", "th") and self._linha is not None:
            self._cel = []
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._pular = max(0, self._pular - 1)
        elif tag == "option" and self._opt is not None:
            self._fecha_opcao()
        elif tag == "select" and self._sel:
            self._fecha_opcao()
            ops = self.opcoes[self._sel]
            marcada = next((v for v, _, s in self._marcas if s), ops[0][0] if ops else "")
            self.campos[self._sel] = marcada
            self._sel, self._marcas = None, []
        elif tag in ("td", "th") and self._cel is not None:
            self._linha.append(" ".join("".join(self._cel).split()))
            self._cel = None
        elif tag == "tr" and self._linha is not None:
            if self._linha:
                self.linhas.append(self._linha)
            self._linha = None
        elif tag == "table" and self._tab:
            self._tab -= 1

    _marcas: list = []

    def _fecha_opcao(self):
        if self._opt is None:
            return
        v, t, s = self._opt
        self.opcoes[self._sel].append((v, t.strip()))
        self._marcas = self._marcas + [(v, t, s)]
        self._opt = None

    def handle_data(self, data):
        if self._pular:
            return
        self.texto.append(data)
        if self._opt is not None:
            self._opt[1] += data
        if self._cel is not None:
            self._cel.append(data)

    @property
    def plano(self) -> str:
        return " ".join(" ".join(self.texto).split())


def reais(s: str) -> float:
    """'R$ -5.329.546,15' -> -5329546.15"""
    return float(s.replace("R$", "").replace(".", "").replace(",", ".").strip())


def eh_valor(s: str) -> bool:
    return bool(re.fullmatch(r"(R\$)?\s*-?\d{1,3}(\.\d{3})*,\d{2}", s.strip()))


def valores(linhas, n: int) -> list[tuple[str, list[float]]]:
    """Linhas de dados (descrição + as n últimas colunas numéricas), sem cabeçalhos nem a linha de totais."""
    out = []
    for c in linhas:
        if len(c) > n and all(eh_valor(x) for x in c[-n:]) and not c[0].lower().startswith("totais"):
            out.append((c[0], [reais(x) for x in c[-n:]]))
    return out


def conferir(p: Pagina, ano: int, ini: str, fim: str):
    """Aceita a página só se ela for do exercício e período pedidos."""
    t = p.plano
    a = re.search(r"Exerc[ií]cio\s*(\d{4})", t)
    per = re.search(r"Per[ií]odo\s*(\d{2}/\d{2}/\d{4})\s*a\s*(\d{2}/\d{2}/\d{4})", t)
    achado = (a and int(a.group(1)), per and per.group(1), per and per.group(2))
    if achado != (ano, ini, fim):
        raise RuntimeError(f"portal devolveu {achado}, pedido era {(ano, ini, fim)}")


# ---------------------------------------------------------------- portal
class Portal:
    def __init__(self):
        self.abrir = request.build_opener(request.HTTPCookieProcessor(CookieJar())).open
        self.pedidos = 0

    def texto(self, caminho: str, dados: dict | None = None) -> str:
        corpo = parse.urlencode(dados).encode() if dados is not None else None
        req = request.Request(BASE + caminho, data=corpo, headers={"User-Agent": "BoituvaCidade360 (painel de transparencia)"})
        for tentativa in range(3):
            try:
                time.sleep(PAUSA)
                self.pedidos += 1
                with self.abrir(req, timeout=90) as r:
                    cs = r.headers.get_content_charset() or "iso-8859-1"
                    return r.read().decode(cs, errors="replace")
            except OSError:
                if tentativa == 2:
                    raise
                time.sleep(5 * (tentativa + 1))
        raise AssertionError

    def selecionar(self, ano: int, ini: str, fim: str) -> Pagina:
        """Grava exercício e período na sessão e devolve a consulta de receitas desse período."""
        url = "index.asp?acao=3&item=8"
        form = Pagina(self.texto(url))
        chave = next((v for v, t in form.opcoes.get("cmbAno", []) if t == str(ano)), None)
        if not chave:
            raise RuntimeError(f"exercício {ano} não está disponível no portal")
        vazio = "&param2=undefined&param3=undefined&param4=undefined&param5=undefined"
        self.texto("acao.asp?acao=ConsultarUnidadeCP&param1=" + parse.quote(chave, safe="|") + vazio)
        self.texto("acao.asp?acao=UnidadeGestoraCP&param1=" + ini.replace("/", "|") + "&param2=" + fim.replace("/", "|")
                   + "&param3=cmbUnidadeGestora&param4=cmbUnidadeGestora&param5=" + parse.quote(chave, safe="|"))
        dados = dict(form.campos)
        dados.update(hndvisao="1", hndAno=str(ano), cmbAno=chave, hndUnidadeCP=ENTIDADE, cmbUnidadeCP=chave,
                     txtDataInicial=ini, txtDataFinal=fim, hndUnidadeGestora="CONSOLIDADA", cmbUnidadeGestora="-1", confirma="")
        p = Pagina(self.texto(url, dados))
        conferir(p, ano, ini, fim)
        return p

    def consulta(self, ano, ini, fim, extra: str) -> Pagina:
        iso = lambda d: d[6:] + d[3:5] + d[:2]
        p = Pagina(self.texto(f"index.asp?{extra}&ano={ano}&mesinicial={iso(ini)}&mesfinal={iso(fim)}"
                              "&unidadegestora=-1&fonterecurso=-1"))
        conferir(p, ano, ini, fim)
        return p


# ---------------------------------------------------------------- coleta
def ids_natureza(p: Pagina) -> list[str]:
    """Código interno de cada categoria de receita, lido do link "Mostrar Detalhes" (capital não é 2)."""
    achados = (re.search(r"item=8&visao=3[^']*&idNatureza=(\d+)", h) for h in p.links)
    return list(dict.fromkeys(m.group(1) for m in achados if m))


# despesas: nome da visão -> consulta. Colunas finais: inicial, créditos, atualizada, empenhado, em liquidação, liquidado, pago
DESPESAS = {
    "natureza": "acao=3&item=2&visao=2&nivel=1",
    "funcao": "acao=3&item=7&visao=1&nivel=0",
    "orgao": "acao=3&item=4&visao=1&nivel=0",
    "fonte": "acao=3&item=6&visao=1&nivel=0",
}


def coletar_periodo(portal: Portal, ano: int, ini: str, fim: str) -> dict:
    pag = portal.selecionar(ano, ini, fim)
    # receita: prev bruta, ded fundeb, ded demais, prev líquida, arrec bruta, ded fundeb, ded demais, arrec líquida
    receita = valores(pag.linhas, 8)
    origem = []
    for cod in ids_natureza(pag):
        sub = portal.consulta(ano, ini, fim, f"acao=3&item=8&visao=3&nivel=2&idNatureza={cod}")
        origem += valores(sub.linhas, 8)
    out = {"receita": [[n, v[4], v[7], v[3]] for n, v in receita],          # nome, bruta, líquida, prevista
           "origem": [[n, v[4], v[7], v[3]] for n, v in origem]}
    for nome, q in DESPESAS.items():
        linhas = valores(portal.consulta(ano, ini, fim, q).linhas, 7)
        out[nome] = [[n, v[3], v[5], v[6], v[2]] for n, v in linhas]         # nome, empenhado, liquidado, pago, dotação

    # conferências: as visões precisam fechar entre si
    soma = lambda chave, i: sum(l[i] for l in out[chave])
    for chave in ("funcao", "orgao", "fonte"):
        for i in (1, 2, 3):
            if abs(soma(chave, i) - soma("natureza", i)) > 1:
                raise RuntimeError(f"{ano} {ini}: despesa por {chave} não fecha com natureza "
                                   f"(coluna {i}: {soma(chave, i):.2f} x {soma('natureza', i):.2f})")
    if receita and abs(soma("origem", 2) - soma("receita", 2)) > 1:
        raise RuntimeError(f"{ano} {ini}: receita por origem não fecha com categoria")
    upd = re.search(r"ltima Atualiza\S+ em:?\s*(\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2})", pag.plano)
    out["atualizado"] = upd.group(1) if upd else ""
    return out


EMPRESA = re.compile(r"\b(LTDA|S\.?A|S/A|ME|EPP|EIRELI|SLU|ASSOCIACAO|ASSOC|FUNDACAO|INSTITUTO|COOPERATIVA|CONSORCIO|"
                     r"COMPANHIA|CIA|SOCIEDADE|FEDERACAO|CONFEDERACAO|SINDICATO|IRMANDADE|SANTA CASA|BANCO|CAIXA ECONOMICA|"
                     r"SECRETARIA|PREFEITURA|MUNICIPIO|CAMARA|TRIBUNAL|MINISTERIO|DEPARTAMENTO|INSS|FGTS)\b")


def eh_organizacao(nome: str) -> bool:
    """Só organizações aparecem pelo nome; pessoas físicas e MEI (CNPJ no nome) são somadas em 'demais'."""
    n = unicodedata.normalize("NFKD", nome.upper()).encode("ascii", "ignore").decode()
    return not re.match(r"^\d{2}\.?\d{3}\.?\d{3}", n) and bool(EMPRESA.search(n))


def coletar_credores(portal: Portal, ano: int, ini: str, fim: str) -> dict:
    portal.selecionar(ano, ini, fim)
    orgs: dict[str, float] = {}
    demais, anterior = 0.0, None
    for n in range(1, 301):
        p = portal.consulta(ano, ini, fim, f"acao=3&item=10&visao=1&nivel=0&datainicial=-1&datafinal=-1&numpag={n}")
        linhas = valores(p.linhas, 5)   # empenhado, em liquidação, liquidado, pago, anulado
        if not linhas or linhas == anterior:
            break
        anterior = linhas
        for nome, v in linhas:
            if eh_organizacao(nome):
                orgs[nome] = orgs.get(nome, 0) + v[3]
            else:
                demais += v[3]
        if not any(f"numpag={n + 1}" in h for h in p.links):
            break
    else:
        raise RuntimeError("paginação de credores passou de 300 páginas")
    top = sorted(orgs.items(), key=lambda x: -x[1])
    return {"top": [[k, round(v, 2)] for k, v in top[:50] if v],
            "outras_organizacoes": round(sum(v for _, v in top[50:]), 2), "pessoas_e_nao_identificados": round(demais, 2)}


SEM_CREDORES = {"top": [], "outras_organizacoes": 0, "pessoas_e_nao_identificados": 0}
PARALELO = 4   # sessões simultâneas; cada tarefa tem a sua (o ano e o período ficam na sessão)


def coletar(hoje: datetime, antigos: dict, rapido: bool, tudo: bool) -> tuple[dict, int, list[str]]:
    """rapido: só os totais anuais. Anos encerrados já completos são reaproveitados (use --tudo para refazer)."""
    portais, avisos, anos, tarefas, parciais = [], [], {}, {}, {}

    def nova() -> Portal:
        portais.append(Portal())
        return portais[-1]

    def periodo(ano, ini, fim):
        for tentativa in (1, 2, 3):
            try:
                r = coletar_periodo(nova(), ano, ini, fim)
                break
            except (OSError, RuntimeError) as e:     # o portal às vezes devolve visões que não fecham
                if tentativa == 3:
                    raise
                print(f"{ini} a {fim}: {e}; nova tentativa", flush=True)
                time.sleep(20 * tentativa)
        print(f"{ini} a {fim} ok", flush=True)
        return r

    def credores(ano, ini, fim):
        portal = nova()
        try:
            return coletar_credores(portal, ano, ini, fim)
        except Exception as e:  # noqa: BLE001  (fornecedores não derrubam o resto do painel)
            avisos.append(f"credores {ano}: {e}")
            print(avisos[-1], flush=True)
            # falha do portal não apaga a lista já coletada
            return antigos.get(str(ano), {}).get("credores", SEM_CREDORES)

    with ThreadPoolExecutor(PARALELO) as pool:
        for ano in range(ANO_INICIAL, hoje.year + 1):
            velho = antigos.get(str(ano))
            if not tudo and ano < hoje.year and velho and len(velho["meses"]) == 12 and velho["credores"]["top"]:
                anos[str(ano)] = velho
                continue
            a, b = f"01/01/{ano}", hoje.strftime("%d/%m/%Y") if ano == hoje.year else f"31/12/{ano}"
            meses = {}
            if not rapido:
                for m in range(1, (hoje.month if ano == hoje.year else 12) + 1):
                    ultimo = hoje.day if (ano, m) == (hoje.year, hoje.month) else calendar.monthrange(ano, m)[1]
                    meses[f"{m:02d}"] = pool.submit(periodo, ano, f"01/{m:02d}/{ano}", f"{ultimo:02d}/{m:02d}/{ano}")
            # mês em andamento: coleta o mesmo intervalo de dias no ano anterior
            if not rapido and ano == hoje.year and ano > ANO_INICIAL and hoje.day < calendar.monthrange(ano, hoje.month)[1]:
                dia = min(hoje.day, calendar.monthrange(ano - 1, hoje.month)[1])
                ate_ant = f"{dia:02d}/{hoje.month:02d}/{ano - 1}"
                mesmo = (f"{hoje.month:02d}", ate_ant, pool.submit(periodo, ano - 1, f"01/{hoje.month:02d}/{ano - 1}", ate_ant))
                parciais[ano] = mesmo
            tarefas[ano] = (b, pool.submit(periodo, ano, a, b), meses, None if rapido else pool.submit(credores, ano, a, b))
        for ano, (ate, total, meses, cred) in tarefas.items():
            t = total.result()
            if not t["receita"] and not t["natureza"]:
                raise RuntimeError(f"{ano}: nenhuma linha lida; o layout do portal mudou?")
            anos[str(ano)] = {"ate": ate, "portal_atualizado_em": t.pop("atualizado", ""), "total": t,
                              "meses": {m: {k: v for k, v in f.result().items() if k != "atualizado"} for m, f in meses.items()},
                              "credores": cred.result() if cred else SEM_CREDORES}
        for ano, (mes, ate_ant, f) in parciais.items():
            try:
                bloco = {k: v for k, v in f.result().items() if k != "atualizado"}
                anos[str(ano)]["parcial_anterior"] = {"mes": mes, "ate": ate_ant, "bloco": bloco}
            except Exception as e:  # noqa: BLE001  (o recorte não derruba a coleta)
                avisos.append(f"recorte {ate_ant}: {e}")
                velho = antigos.get(str(ano), {}).get("parcial_anterior")
                if velho and velho["mes"] == mes:
                    anos[str(ano)]["parcial_anterior"] = velho
    return anos, sum(p.pedidos for p in portais), avisos


def numeros(anos: dict) -> dict:
    """O que conta como novidade: os valores. A data final do período e o carimbo do portal mudam sozinhos."""
    def limpo(d):
        out = {k: v for k, v in d.items() if k not in ("ate", "portal_atualizado_em")}
        if "parcial_anterior" in out:     # a data do recorte também anda sozinha
            out["parcial_anterior"] = {k: v for k, v in out["parcial_anterior"].items() if k != "ate"}
        return out

    return {a: limpo(d) for a, d in anos.items()}


def registrar(**st):
    cols = ["data_hora_brasilia", "status", "gatilho", "run_id", "requisicoes", "duracao_segundos", "mensagem"]
    LOG_CSV.parent.mkdir(exist_ok=True)
    novo = not LOG_CSV.exists() or LOG_CSV.stat().st_size == 0
    with open(LOG_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if novo:
            w.writeheader()
        w.writerow({"data_hora_brasilia": datetime.now(BRT).isoformat(timespec="seconds"),
                    "gatilho": os.environ.get("GITHUB_EVENT_NAME", "manual"), "run_id": os.environ.get("GITHUB_RUN_ID", ""), **st})


def main():
    t0 = time.time()
    rapido, tudo = "--rapido" in sys.argv, "--tudo" in sys.argv
    try:
        antigo = json.loads(DADOS.read_text(encoding="utf-8")) if DADOS.exists() else {}
        if rapido and antigo:
            print("já há dados; carga rápida dispensada")
            return
        anos, pedidos, avisos = coletar(datetime.now(BRT), antigo.get("anos", {}), rapido, tudo)
        mudou = numeros(antigo.get("anos", {})) != numeros(anos)
        if mudou:
            DADOS.parent.mkdir(exist_ok=True)
            DADOS.write_text(json.dumps({"atualizado_em": datetime.now(BRT).isoformat(timespec="seconds"), "origem": BASE,
                                         "anos": anos}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (DADOS.parent / "verificacao.json").write_text(json.dumps(
            {"verificado_em": datetime.now(BRT).isoformat(timespec="seconds")}), encoding="utf-8")
        registrar(status="atualizado" if mudou else "sem_novidades", requisicoes=pedidos,
                  duracao_segundos=round(time.time() - t0), mensagem=("totais anuais " if rapido else "") + "; ".join(avisos)[:250])
    except Exception as e:  # noqa: BLE001
        registrar(status="erro", requisicoes="", duracao_segundos=round(time.time() - t0), mensagem=f"{type(e).__name__}: {e}"[:300])
        raise


if __name__ == "__main__":
    sys.exit(main())
