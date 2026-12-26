"use strict";
const $ = id => document.getElementById(id);
const MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];
const brl = v => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const curto = v => "R$ " + v.toLocaleString("pt-BR", { notation: "compact", maximumFractionDigits: 1 });
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (a, b) => b ? (100 * a / b).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + "%" : "–";
const graficos = {};
let D = null, capaPronta = false;
const num = v => v.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const vari = (v, u = "%") => v == null ? '<span class="vz">–</span>'
  : `<span class="${v > 0 ? "up" : v < 0 ? "down" : "vz"}">${v > 0 ? "▲ +" : v < 0 ? "▼ " : ""}${num(v)}${u}</span>`;
const nomeMes = m => MESES[+m - 1];
const periodo = ms => ms.length > 1 ? `${nomeMes(ms[0])}–${nomeMes(ms.at(-1))}` : ms.length ? nomeMes(ms[0]) : "–";

const abreviado = v => curto(v).replace(/^(-?)R\$\s/, "$1");   // "43,4 mi"
// rótulo abreviado em todos os gráficos: ao lado nas barras deitadas, em pé nas estreitas
const rotulos = {
  id: "rotulos",
  afterDatasetsDraw(g) {
    const c = g.ctx, deitado = g.options.indexAxis === "y", linha = g.config.type === "line";
    const ultima = g.data.datasets.length - 1;
    c.save(); c.textBaseline = "middle";
    g.data.datasets.forEach((d, i) => {
      const meta = g.getDatasetMeta(i);
      if (meta.hidden) return;
      const fim = d.data.reduce((u, v, j) => v ? j : u, -1);
      meta.data.forEach((el, j) => {
        const v = d.data[j];
        // nas linhas, só o ano mais recente leva rótulo em todos os pontos; os outros, no último
        if (!v || (linha && i !== ultima && j !== fim)) return;
        // três anos lado a lado no celular não cabem: fica o mais recente (os outros no toque)
        if (!linha && !deitado && ultima > 1 && el.width < 8 && i !== ultima && d.data.length > 6 && g.data.datasets.slice(i + 1).some(o => o.data[j])) return;
        if (linha && i !== ultima && g.width < 500) return;   // no celular os finais se encavalam
        const t = abreviado(v), px = linha ? 10 : Math.max(8, Math.min(11, (deitado ? el.height : el.width) * .7));
        c.font = `600 ${px}px "Segoe UI",system-ui,sans-serif`;
        c.fillStyle = linha && d.borderColor !== "#a9c8e8" ? d.borderColor : linha ? "#4a729c" : "#17263a";
        if (deitado) { c.textAlign = "left"; c.fillText(t, Math.max(el.x, el.base) + 5, el.y); return; }
        if (linha && i !== ultima) {   // fim dos anos anteriores: acima e abaixo, para não se sobrepor
          c.textAlign = "right"; c.fillText(t, el.x, el.y + (i === ultima - 1 ? -12 : 18)); return;
        }
        const topo = linha ? el.y - 6 : Math.min(el.y, el.base) - 4;
        if (!linha && el.width > c.measureText(t).width + 4) { c.textAlign = "center"; c.fillText(t, el.x, topo - 4); return; }
        c.save(); c.translate(el.x, topo); c.rotate(-Math.PI / 2); c.textAlign = "left"; c.fillText(t, 0, 0); c.restore();
      });
    });
    c.restore();
  }
};
function grafico(id, cfg) { if (!window.Chart) return; graficos[id]?.destroy(); graficos[id] = new Chart($(id), { ...cfg, plugins: [rotulos] }); }


function opcoes(horizontal) {
  const valor = { beginAtZero: true, ticks: { callback: curto }, grace: horizontal ? "18%" : "20%" };   // folga para o rótulo
  const cat = { grid: { display: false }, ticks: { autoSkip: false } };
  return {
    responsive: true, maintainAspectRatio: false, indexAxis: horizontal ? "y" : "x",
    plugins: { tooltip: { callbacks: { label: c => `${c.dataset.label}: ${brl(c.raw)}` } } },
    scales: horizontal ? { x: valor, y: { grid: { display: false }, ticks: { autoSkip: false, callback(v) { const t = this.getLabelForValue(v); const max = this.chart.width < 500 ? 22 : 34;
      return t.length > max ? t.slice(0, max - 1) + "…" : t; } } } } : { x: cat, y: valor }
  };
}
const barras = (id, nomes, series, horizontal) => grafico(id, {
  type: "bar", options: opcoes(horizontal),
  data: { labels: nomes, datasets: series.map(([label, data, cor]) => ({ label, data, backgroundColor: cor, borderRadius: 4 })) }
});

// busca em tempo real nas tabelas longas (ignora acentos e maiúsculas)
const BUSCAS = { tForn: "Buscar organização (entre as 50 maiores)", tRec: "Buscar origem da receita", tDesp: "Buscar descrição",
  tPart: "Buscar função", tMapa: "Buscar função" };
const simples = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

function filtrar(id) {
  const campo = document.getElementById("busca-" + id);
  if (!campo) return;
  const termos = simples(campo.value).split(/\s+/).filter(Boolean);
  const linhas = [...$(id).querySelectorAll("tbody tr")];
  let n = 0;
  linhas.forEach(tr => {
    const nome = simples(tr.cells[0].textContent), ok = termos.every(t => nome.includes(t));
    tr.hidden = !ok; if (ok) n++;
  });
  campo.nextElementSibling.textContent = !termos.length ? "" : n ? `${n} de ${linhas.length}` : "Nada encontrado";
}

Object.entries(BUSCAS).forEach(([id, texto]) => {
  const d = document.createElement("div");
  d.className = "busca";
  d.innerHTML = `<input type="search" id="busca-${id}" placeholder="${texto}…" aria-label="${texto}" autocomplete="off"><span aria-live="polite"></span>`;
  const t = document.getElementById(id);
  (t.closest(".rol") || t).before(d);
  d.firstChild.addEventListener("input", () => filtrar(id));
});

function tabela(id, cab, linhas) {
  $(id).innerHTML = `<thead><tr>${cab.map(c => `<th>${c}</th>`).join("")}</tr></thead><tbody>` +
    (linhas.length ? linhas.map(l => `<tr>${l.map((v, i) => `<td>${i ? v : esc(v)}</td>`).join("")}</tr>`).join("")
      : `<tr><td colspan="${cab.length}">Sem movimento no período.</td></tr>`) + "</tbody>";
  filtrar(id);
}

// ano sem notas coletadas: os cartões que dependem delas (e seus atalhos) somem
function semNotas(sem) {
  ["tNF", "tPrazo", "alertas"].forEach(id => {
    const card = $(id).closest(".card"), titulo = card.querySelector("h2").textContent;
    card.hidden = sem;
    document.querySelectorAll("#p-fornecedores .atalhos button").forEach(b => { if (b.textContent === titulo) b.hidden = sem; });
  });
}
async function carregarNF() {
  const ano = D.filtro.ano, q = $("buscaNF").value.trim(), vez = carregarNF.vez = (carregarNF.vez || 0) + 1;
  const cab = ["Fornecedor e serviço", "Nota fiscal", "Liquidações do empenho", "Liquidado em", "Valor", "Retido", "Pago", "Saldo"];
  try {
    const r = await fetch("/api/notas?" + new URLSearchParams({ ano, q, alerta: $("nfAlerta").getAttribute("aria-pressed") === "true" ? 1 : 0 }));
    const j = await r.json();
    if (vez !== carregarNF.vez) return;
    semNotas(r.status === 404);
    if (!r.ok) throw new Error(j.erro);
    carregarNF.linhas = j.linhas; dicaNF.hidden = true;
    $("tNF").innerHTML = `<thead><tr>${cab.map(c => `<th>${c}</th>`).join("")}</tr></thead><tbody>` + (j.linhas.map((l, i) => `<tr class="nf-linha" data-i="${i}">
      <td><a href="${esc(paginaNF(l))}" target="_blank" rel="noopener"><b>${esc(l.fornecedor)}</b></a><small>${esc(l.servico.replace(/^[\d.]+ - /, ""))} · ${esc(l.secretaria)} · empenho ${esc(l.empenho)}${l.conferir ? ` <span class="nf-al">⚠</span>` : ""}</small></td>
      <td>${l.notas.map(n => `${esc(n[1])} <small>${esc(n[2])}</small>`).join("") || '<span class="vz">sem nota</span>'}</td>
      <td>${l.liquidacoes}</td><td>${esc(l.liquidado_em)}</td><td>${brl(l.valor)}</td><td>${brl(l.retido)}</td>
      <td>${brl(l.pago)}${l.pago_em ? `<small>${esc(l.pago_em)}</small>` : ""}</td><td>${brl(l.saldo)}</td></tr>`).join("")
      || `<tr><td colspan="8">Nada encontrado.</td></tr>`) + "</tbody>";
    $("nfQtd").textContent = j.total > j.linhas.length ? `${j.linhas.length} mais recentes de ${j.total}` : `${j.total} linhas`;
    const s = j.soma;
    $("nfNota").textContent = `Soma do filtro: ${brl(s.valor)} liquidado, ${brl(s.retido)} retido, ${brl(s.pago)} pago, ${brl(s.saldo)} de saldo. ${j.fornecedores} fornecedores coletados.` +
      (j.completo ? "" : " A coleta deste ano ainda está em andamento: a lista e as somas estão incompletas.");
  } catch (e) {
    if (vez !== carregarNF.vez) return;
    $("tNF").innerHTML = ""; $("nfQtd").textContent = ""; $("nfNota").textContent = e.message;
  }
}
// linha da nota: o mouse sobre ela mostra o tooltip; o clique abre a página de detalhes
const paginaNF = l => "nota.html?" + new URLSearchParams({ ano: D.filtro.ano, chave: l.chave, i: l.i });
const dicaNF = document.body.appendChild(Object.assign(document.createElement("div"), { id: "dicaNF", hidden: true }));
dicaNF.setAttribute("role", "tooltip");

function abrirDicaNF(tr, x, y) {
  const l = carregarNF.linhas[tr.dataset.i], t = l.totais;
  const par = (r, v) => v ? `<div><span>${r}</span><b>${v}</b></div>` : "";
  const difere = (a, b) => Math.abs(a - b) > 1;
  const confere = !l.conferir ? "" : `<p class="alerta">⚠ O detalhe não fecha com os totais do empenho no portal.</p>` +
    (difere(t.liquidado, t.liquidado_detalhe) ? par("Liquidado no empenho", brl(t.liquidado)) + par("Soma das liquidações", brl(t.liquidado_detalhe)) : "") +
    (difere(t.pago, t.pago_detalhe) ? par("Pago no empenho", brl(t.pago)) + par("Pago + retido no detalhe", brl(t.pago_detalhe)) : "");
  dicaNF.innerHTML = `<h4>${esc(l.fornecedor)}</h4>` +
    (l.notas.map(n => par(`${esc(n[0])} ${esc(n[1])}`, `${brl(n[3])} · emitida em ${esc(n[2])}`)).join("") || par("Nota fiscal", "não informada")) +
    par("Liquidação", `${esc(l.liquidado_em)} · ${brl(l.valor)}`) + par("Retido", brl(l.retido)) +
    par("Pago ao fornecedor", brl(l.pago) + (l.pago_em ? ` em ${esc(l.pago_em)}` : "")) + par("Saldo", brl(l.saldo)) +
    par("Empenho", `${esc(l.empenho)}${l.empenho_em ? ` de ${esc(l.empenho_em)}` : ""}`) +
    par("Secretaria", esc(l.secretaria)) + par("Contrato", esc(l.contrato)) + par("Serviço", esc(l.servico)) +
    par("Itens", esc(l.itens.join("; ").slice(0, 300))) + confere + `<p class="dica-clique">Clique na linha para ver todos os detalhes.</p>`;
  dicaNF.hidden = false;
  posicionarDicaNF(tr, x, y);
}
// acompanha o mouse; no teclado, fica junto da linha
function posicionarDicaNF(tr, x, y) {
  if (x === undefined) { const r = tr.getBoundingClientRect(); x = r.left; y = r.bottom; }
  const w = dicaNF.offsetWidth, h = dicaNF.offsetHeight, larg = document.documentElement.clientWidth;
  dicaNF.style.left = Math.max(8, x + 16 + w > larg ? x - w - 16 : x + 16) + "px";
  dicaNF.style.top = Math.max(8, Math.min(y + 12, innerHeight - h - 8)) + "px";
}
const fecharDicaNF = () => { dicaNF.hidden = true; };
const linhaNF = e => e.target.closest("tr.nf-linha");
// no toque não há "passar o mouse": o toque abre a página
$("tNF").addEventListener("pointerover", e => { const tr = linhaNF(e); if (tr && e.pointerType === "mouse" && !tr.contains(e.relatedTarget)) abrirDicaNF(tr, e.clientX, e.clientY); });
$("tNF").addEventListener("pointermove", e => { if (linhaNF(e) && !dicaNF.hidden) posicionarDicaNF(linhaNF(e), e.clientX, e.clientY); });
$("tNF").addEventListener("pointerout", e => { const tr = linhaNF(e); if (tr && !tr.contains(e.relatedTarget)) fecharDicaNF(); });
$("tNF").addEventListener("focusin", e => { if (linhaNF(e) && e.target.matches(":focus-visible")) abrirDicaNF(linhaNF(e)); });
$("tNF").addEventListener("focusout", fecharDicaNF);
$("tNF").addEventListener("click", e => {
  const tr = linhaNF(e);
  if (!tr || e.target.closest("a") || String(getSelection())) return;   // o link abre sozinho; não atrapalha quem seleciona texto
  fecharDicaNF(); window.open(paginaNF(carregarNF.linhas[tr.dataset.i]), "_blank", "noopener");
});
document.addEventListener("keydown", e => { if (e.key === "Escape") fecharDicaNF(); });
addEventListener("scroll", fecharDicaNF, true);

let esperaNF;
$("nfAlerta").addEventListener("click", e => {
  const b = e.currentTarget;
  b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") !== "true");
  if (D) carregarNF();
});
$("buscaNF").addEventListener("input", () => { clearTimeout(esperaNF); esperaNF = setTimeout(() => D && carregarNF(), 300); });

function render() {
  const k = D.kpis, f = D.filtro;
  const cartao = (t, v, s, campo, cls = "") => {
    const x = D.variacao;
    const linha = campo ? `<div class="s">MoM ${x.mes_ref ? nomeMes(x.mes_ref) : ""} ${vari(x.mom[campo])}<br>YoY ${periodo(x.meses)} ${vari(x.yoy[campo])}</div>` : "";
    const destino = { Arrecadado: "receitas", Empenhado: "despesas", Liquidado: "despesas", Pago: "despesas" }[t];
    return `<div class="card kpi"${destino ? ` data-ir="${destino}" role="link" tabindex="0" title="Ver ${destino}"` : ""}><div class="t">${t}${destino ? " ›" : ""}</div><div class="v ${cls}">${curto(v)}</div><div class="s" title="${brl(v)}">${s}</div>${linha}</div>`;
  };
  $("kpis").innerHTML =
    cartao("Arrecadado", k.arrecadado, f.mes ? "no mês" : `${pct(k.arrecadado, k.previsto)} do previsto`, "arrecadado") +
    cartao("Empenhado", k.empenhado, f.mes ? "no mês" : `${pct(k.empenhado, k.dotacao)} da dotação`, "empenhado") +
    cartao("Liquidado", k.liquidado, `${pct(k.liquidado, k.empenhado)} do empenhado`, "liquidado") +
    cartao("Pago", k.pago, `${pct(k.pago, k.liquidado)} do liquidado`, "pago") +
    cartao("Saldo", k.saldo, "arrecadado − pago", null, k.saldo < 0 ? "neg" : "");

  const meses = D.serie.map(s => MESES[+s.mes - 1]);
  barras("cSerie", meses, [["Arrecadado", D.serie.map(s => s.arrecadado), "#0372c4"], ["Pago", D.serie.map(s => s.pago), "#ffa82d"]]);
  barras("cAnos", D.comparativo.map(c => c.ano), [["Arrecadado", D.comparativo.map(c => c.arrecadado), "#0372c4"], ["Pago", D.comparativo.map(c => c.pago), "#ffa82d"]]);
  const ult = D.comparativo.at(-1);
  $("subComp").textContent = `Total de cada ano. ${ult.ano} vai até ${ult.ate}.`;
  const mp = D.serie.find(s => s.ate_anterior);
  const marca = (s, h) => s.ate_anterior ? `<span class="mp" title="Comparado com 01 a ${s.ate_anterior}">${h}</span>` : h;
  tabela("tMes", ["Mês", "Arrecadado", "MoM", "YoY", "Empenhado", "Liquidado", "Pago", "MoM", "YoY", "Saldo"],
    D.serie.map(s => [nomeMes(s.mes) + (s.ate_anterior ? ` (até ${D.meta.ate.slice(0, 5)}) ★` : s.parcial ? " (parcial)" : ""), brl(s.arrecadado), vari(s.mom.arrecadado),
      marca(s, vari(s.yoy.arrecadado)), brl(s.empenhado), brl(s.liquidado), brl(s.pago), vari(s.mom.pago), marca(s, vari(s.yoy.pago)), brl(s.saldo)]));
  if (mp) $("tMes").querySelectorAll("tbody tr")[D.serie.indexOf(mp)].classList.add("mp-linha");
  const aviso = mp ? `★ ${nomeMes(mp.mes)} em andamento: o YoY compara 01 a ${D.meta.ate} com 01 a ${mp.ate_anterior}.` : "";
  ["notaMes", "notaMapa"].forEach(id => { $(id).textContent = aviso; $(id).hidden = !mp; });

  const o = D.receita_origem, tot = o.reduce((a, l) => a + l[2], 0);
  barras("cOrigem", o.map(l => l[0]), [["Arrecadação líquida", o.map(l => l[2]), "#0372c4"]], true);
  const vr = D.var_receita;
  tabela("tRec", ["Origem", "Bruta", "Líquida", "% do total", "MoM", "YoY"], o.map(l => [l[0], brl(l[1]), brl(l[2]), pct(l[2], tot), vari(vr[l[0]]?.mom), vari(vr[l[0]]?.yoy)]));

  renderDespesa();
  renderAnalises();
  const c = D.credores;
  tabela("tForn", ["Organização", "Pago no ano", "% do total", "YoY"], c.top.map(l => [l[0], brl(l[1]), l[2] == null ? "–" : num(l[2]) + "%", vari(l[3])]));
  $("forn").textContent = `Demais organizações: ${brl(c.outras_organizacoes)}. Pessoas físicas, MEIs e não identificados: ${brl(c.pessoas_e_nao_identificados)}.` +
    (c.comparavel ? " YoY em traço: a organização não estava entre as 50 maiores no ano anterior." : " Sem YoY: este exercício não tem base anual comparável.");

  const quando = v => v ? new Date(v).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }).replace(",", " às") + " (Brasília)" : "–";
  if (!capaPronta) {   // a capa mostra sempre o exercício mais recente
    capaPronta = true;
    $("capaAte").textContent = D.meta.ate; $("capaCarga").textContent = quando(D.meta.atualizado_em); $("capaVerif").textContent = quando(D.meta.verificado_em);
  }
  $("datas").textContent = `Dados até ${D.meta.ate}. Portal atualizado em ${D.meta.portal_atualizado_em || "data não informada"}. Coleta em ${new Date(D.meta.atualizado_em).toLocaleString("pt-BR")}.`;
  $("fonte").href = D.meta.origem;
}

function renderDespesa() {
  const l = D.despesa[$("visao").value], tot = l.reduce((a, x) => a + x[3], 0);
  barras("cDesp", l.slice(0, 15).map(x => x[0]), [["Pago", l.slice(0, 15).map(x => x[3]), "#0372c4"]], true);
  const v = D.var_despesa[$("visao").value];
  tabela("tDesp", ["Descrição", "Empenhado", "Liquidado", "Pago", "% do pago", "MoM", "YoY"],
    l.map(x => [x[0], brl(x[1]), brl(x[2]), brl(x[3]), pct(x[3], tot), vari(v[x[0]]?.mom), vari(v[x[0]]?.yoy)]));
}

function renderAnalises() {
  const e = D.estudos, x = D.variacao, ant = e.ano_anterior, ano = D.filtro.ano;
  const base = periodo(x.meses);
  $("baseAn").textContent = x.parcial ? "O mês escolhido ainda está em andamento, por isso não há comparação."
    : `Comparações: ${base}/${ano}` + (ant ? ` contra ${base}/${ant}.` : ". Não há ano anterior nos dados.");

  const { atual: a, anterior: p } = e.indicadores;
  const cartao = (t, v, s) => `<div class="card kpi"><div class="t">${t}</div><div class="v">${v}</div><div class="s">${s}</div></div>`;
  const varia = (n, o) => o ? Math.round(1000 * (n - o) / Math.abs(o)) / 10 : null;
  $("kpisAn").innerHTML = !a ? "" :
    cartao("Média mensal paga", curto(a.media_mensal), `YoY ${vari(varia(a.media_mensal, p?.media_mensal))}`) +
    cartao("Mês de maior gasto", nomeMes(a.pico_mes), `${curto(a.pico_valor)} pagos`) +
    cartao("Peso do investimento", a.capital_pct == null ? "–" : num(a.capital_pct) + "%", `despesas de capital · ${vari(p ? a.capital_pct - p.capital_pct : null, " p.p.")}`) +
    cartao("Pago no período", curto(a.media_mensal * e.meses_base.length), `${periodo(e.meses_base)}/${ano}`);

  const cores = ["#a9c8e8", "#ffa82d", "#134077"], anos = Object.keys(e.mensal);
  const cor = i => cores[cores.length - anos.length + i] || "#888";
  barras("cMensal", MESES, anos.map((y, i) => [y, e.mensal[y], cor(i)]));
  grafico("cAcum", { type: "line", options: opcoes(false),
    data: { labels: MESES, datasets: anos.map((y, i) => ({ label: y, data: e.acumulado[y], borderColor: cor(i), backgroundColor: cor(i), tension: .2 })) } });

  const f = Object.entries(D.var_despesa.funcao);
  const mov = f.filter(([, v]) => v.delta != null);
  const linha = ([n, v]) => [n, ...[v.anterior, v.atual, v.delta].map(z => `<span title="${brl(z)}">${curto(z)}</span>`), vari(v.yoy)];
  const cab = ["Função", ant || "Anterior", ano, "Diferença", "YoY"];
  tabela("tAlta", cab, mov.filter(([, v]) => v.delta > 0).sort((m, n) => n[1].delta - m[1].delta).slice(0, 6).map(linha));
  tabela("tQueda", cab, mov.filter(([, v]) => v.delta < 0).sort((m, n) => m[1].delta - n[1].delta).slice(0, 6).map(linha));

  const tA = f.reduce((s, [, v]) => s + v.atual, 0), tP = f.reduce((s, [, v]) => s + (v.anterior || 0), 0);
  tabela("tPart", ["Função", "Pago", "Participação", "No ano anterior", "Mudança"],
    f.filter(([, v]) => v.atual || v.anterior).sort((m, n) => n[1].atual - m[1].atual).map(([n, v]) => {
      const sa = tA ? 100 * v.atual / tA : 0, sp = v.anterior != null && tP ? 100 * v.anterior / tP : null;
      return [n, brl(v.atual), `<span class="barra" style="width:${sa}px"></span>${num(sa)}%`, sp == null ? "–" : num(sp) + "%", vari(sp == null ? null : sa - sp, " p.p.")];
    }));

  const fechados = D.serie.map(s => !s.parcial);
  // tooltip do mapa: o que a célula não mostra (diferenças em R$, ano anterior e peso no mês)
  const anoSel = +$("ano").value;
  const contra = (n, base, rotulo) => {
    if (base == null) return `vs. ${rotulo}: –`;
    const p = varia(n, base), d = n - base;
    const pct = p == null ? "–" : `${p > 0 ? "▲" : p < 0 ? "▼" : ""} ${p.toLocaleString("pt-BR", { minimumFractionDigits: 1 })}%`;
    return `vs. ${rotulo}: ${pct} (${d > 0 ? "+" : ""}${brl(d)})`;
  };
  tabela("tMapa", ["Função", ...D.serie.map(s => nomeMes(s.mes) + (s.parcial ? "*" : ""))],
    e.mapa.map(([nome, v, passado, dez]) => {
      const max = Math.max(...v, 1);
      return [nome, ...v.map((n, i) => {
        const s = D.serie[i], mes = nomeMes(s.mes);
        const linhas = [`${nome} · ${mes}/${anoSel}`, `Pago: ${brl(n)}`];
        const cmp = e.mesmo_periodo && e.mesmo_periodo.mes === s.mes ? e.mesmo_periodo : null;
        const antes = cmp ? cmp.funcao[nome] || 0 : null;
        if (cmp) linhas.push(`★ Parcial, até ${D.meta.ate}`, contra(n, antes, `01 a ${cmp.ate}`));
        else if (!fechados[i]) linhas.push("Mês parcial: sem comparação");
        else linhas.push(
          contra(n, i ? v[i - 1] : dez, i ? nomeMes(D.serie[i - 1].mes) : `Dez/${anoSel - 1}`),
          contra(n, passado[i], `${mes}/${anoSel - 1}`));
        if (s.pago) linhas.push(`${(100 * n / s.pago).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}% do total pago no mês`);
        const rodape = cmp ? `★ ${vari(varia(n, antes))}` : i && fechados[i] ? vari(varia(n, v[i - 1])) : "&nbsp;";
        return `<div class="cel${cmp ? " mp-cel" : ""}" style="background:rgba(3,114,196,${(.45 * Math.max(n, 0) / max).toFixed(2)})" title="${linhas.join("&#10;")}">${curto(n)}<small>${rodape}</small></div>`;
      })];
    }));
}

// cada aba tem endereço próprio: o botão Voltar, o recarregar e o link copiado mantêm o lugar
const ABAS = ["geral", "receitas", "despesas", "analises", "fornecedores", "limites", "metodologia"];
const hashDa = t => "#" + (t === "geral" ? "painel" : t);
const irPara = t => { if (location.hash === hashDa(t)) window.scrollTo(0, 0); else location.hash = hashDa(t); };
function marcarAba(t) {
  $("painel").dataset.aba = t;   // o CSS decide quais cartões aparecem
  document.querySelectorAll(".tab").forEach(x => {
    const on = x.dataset.t === (t === "analises" ? "despesas" : t);
    x.classList.toggle("on", on);
    if (on) x.setAttribute("aria-current", "page"); else x.removeAttribute("aria-current");
  });
  document.querySelectorAll(".pane").forEach(p => p.classList.toggle("on", p.id === "p-" + t));
}
document.querySelectorAll(".tab").forEach(b => b.onclick = () => irPara(b.dataset.t));
function rota() {
  const h = location.hash.slice(1);
  const aba = h === "painel" ? "geral" : h === "notas" ? "fornecedores" : ABAS.includes(h) ? h : "";
  const painel = !!aba;
  if (painel) marcarAba(aba);
  $("capa").style.display = painel ? "none" : ""; $("painel").style.display = painel ? "block" : "none";
  window.scrollTo(0, 0);
  if (painel) {
    document.querySelector(".tab.on").scrollIntoView({ block: "nearest", inline: "nearest" });
    requestAnimationFrame(() => Object.values(graficos).forEach(g => g.resize()));
  }
}
addEventListener("hashchange", rota); rota();
document.addEventListener("click", e => {
  const b = e.target.closest(".capa .i");
  document.querySelectorAll(".capa .dt.aberto").forEach(x => { if (!b || x !== b.parentElement) x.classList.remove("aberto"); });
  if (b) b.parentElement.classList.toggle("aberto");
});

async function carregar() {
  try {
    const r = await fetch("/api/dados?" + new URLSearchParams({ ano: $("ano").value || new URLSearchParams(location.search).get("ano") || "", mes: $("mes").value || (D ? "" : new URLSearchParams(location.search).get("mes") || "") }));
    const j = await r.json();
    if (!r.ok) throw new Error(j.erro);
    D = j;
    $("aviso").style.display = "none";
    $("ano").innerHTML = D.opcoes.anos.map(a => `<option>${a}</option>`).join("");
    $("ano").value = D.filtro.ano;
    $("mes").innerHTML = '<option value="">Ano inteiro</option>' + D.opcoes.meses.map(m => `<option value="${m}">${MESES[+m - 1]}</option>`).join("");
    $("mes").value = D.filtro.mes;
    const q = new URLSearchParams({ ano: D.filtro.ano, ...(D.filtro.mes && { mes: D.filtro.mes }) });
    history.replaceState(null, "", "?" + q + location.hash);
    render();
    window.renderLimites?.(D.filtro.ano);
    window.renderEstudos?.(D.filtro.ano);
    await carregarNF();
    if (location.hash === "#notas") {   // só rola depois que as tabelas acima têm altura
      history.replaceState(null, "", "#fornecedores");
      requestAnimationFrame(() => $("cardNF").scrollIntoView());
    }
  } catch (e) {
    $("aviso").textContent = "Não foi possível carregar os dados. " + e.message;
    $("aviso").style.display = "block";
  }
}

$("ano").onchange = $("mes").onchange = carregar;
$("visao").onchange = () => D && renderDespesa();
carregar();

// ---------------- navegação: topo fixo, atalhos e caminhos diretos
const topo = document.querySelector(".topo");
// em tela estreita a linha dos filtros rola para fora e só as abas ficam presas
const fixarTopo = () => { topo.style.top = innerWidth <= 700 ? -topo.querySelector(".topo-l").offsetHeight + "px" : ""; };
addEventListener("resize", fixarTopo); new ResizeObserver(fixarTopo).observe(topo.querySelector(".topo-l"));
marcarAba(ABAS.find(t => $("p-" + t).classList.contains("on")));
const abaInicial = location.hash.slice(1); if (ABAS.includes(abaInicial)) marcarAba(abaInicial);

["click", "keydown"].forEach(ev => $("kpis").addEventListener(ev, e => {
  const c = e.target.closest("[data-ir]");
  if (c && (ev === "click" || e.key === "Enter")) irPara(c.dataset.ir);
}));

// seções das abas longas: um botão leva direto a cada uma
["analises", "fornecedores"].forEach(t => {
  const pane = $("p-" + t), secoes = [...pane.querySelectorAll(".card h2")];
  const nav = Object.assign(document.createElement("nav"), { className: "atalhos" });
  nav.setAttribute("aria-label", "Ir para a seção");
  secoes.forEach(h => {
    const b = Object.assign(document.createElement("button"), { type: "button", textContent: h.textContent });
    b.onclick = () => h.closest(".card").scrollIntoView({ behavior: "smooth" });
    nav.append(b);
  });
  pane.prepend(nav);
});

// clicar em um recebedor mostra as notas dele
$("tForn").addEventListener("click", e => {
  const td = e.target.closest("tbody td:first-child");
  if (!td || td.colSpan > 1) return;
  $("buscaNF").value = td.textContent.trim();
  carregarNF().then(() => $("cardNF").scrollIntoView({ behavior: "smooth" }));
});

// Despesas reúne o detalhe e as análises
["despesas", "analises"].forEach(t => {
  const nav = Object.assign(document.createElement("nav"), { className: "subabas" });
  nav.setAttribute("aria-label", "Visões da despesa");
  nav.innerHTML = [["despesas", "Detalhe"], ["analises", "Análises"]]
    .map(([v, n]) => `<a href="#${v}"${v === t ? ' aria-current="page"' : ""}>${n}</a>`).join("");
  $("p-" + t).prepend(nav);
});
