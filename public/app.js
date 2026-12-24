"use strict";
const $ = id => document.getElementById(id);
const MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];
const brl = v => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const curto = v => "R$ " + v.toLocaleString("pt-BR", { notation: "compact", maximumFractionDigits: 1 });
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (a, b) => b ? (100 * a / b).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + "%" : "–";
const graficos = {};
let D = null;

function grafico(id, cfg) { if (!window.Chart) return; graficos[id]?.destroy(); graficos[id] = new Chart($(id), cfg); }

function opcoes(horizontal) {
  const valor = { beginAtZero: true, ticks: { callback: curto } };
  const cat = { grid: { display: false }, ticks: { autoSkip: false } };
  return {
    responsive: true, maintainAspectRatio: false, indexAxis: horizontal ? "y" : "x",
    plugins: { tooltip: { callbacks: { label: c => `${c.dataset.label}: ${brl(c.raw)}` } } },
    scales: horizontal ? { x: valor, y: { grid: { display: false }, ticks: { autoSkip: false, callback(v) { const t = this.getLabelForValue(v); return t.length > 34 ? t.slice(0, 33) + "…" : t; } } } } : { x: cat, y: valor }
  };
}
const barras = (id, rotulos, series, horizontal) => grafico(id, {
  type: "bar", options: opcoes(horizontal),
  data: { labels: rotulos, datasets: series.map(([label, data, cor]) => ({ label, data, backgroundColor: cor, borderRadius: 4 })) }
});

function tabela(id, cab, linhas) {
  $(id).innerHTML = `<thead><tr>${cab.map(c => `<th>${c}</th>`).join("")}</tr></thead><tbody>` +
    (linhas.length ? linhas.map(l => `<tr>${l.map((v, i) => `<td>${i ? v : esc(v)}</td>`).join("")}</tr>`).join("")
      : `<tr><td colspan="${cab.length}">Sem movimento no período.</td></tr>`) + "</tbody>";
}

function render() {
  const k = D.kpis, f = D.filtro;
  const cartao = (t, v, s, cls = "") => `<div class="card kpi"><div class="t">${t}</div><div class="v ${cls}">${curto(v)}</div><div class="s" title="${brl(v)}">${s}</div></div>`;
  $("kpis").innerHTML =
    cartao("Arrecadado", k.arrecadado, f.mes ? "no mês" : `${pct(k.arrecadado, k.previsto)} do previsto`) +
    cartao("Empenhado", k.empenhado, f.mes ? "no mês" : `${pct(k.empenhado, k.dotacao)} da dotação`) +
    cartao("Liquidado", k.liquidado, `${pct(k.liquidado, k.empenhado)} do empenhado`) +
    cartao("Pago", k.pago, `${pct(k.pago, k.liquidado)} do liquidado`) +
    cartao("Saldo", k.saldo, "arrecadado − pago", k.saldo < 0 ? "neg" : "");

  const meses = D.serie.map(s => MESES[+s.mes - 1]);
  barras("cSerie", meses, [["Arrecadado", D.serie.map(s => s.arrecadado), "#2e7d4f"], ["Pago", D.serie.map(s => s.pago), "#e0a030"]]);
  barras("cAnos", D.comparativo.map(c => c.ano), [["Arrecadado", D.comparativo.map(c => c.arrecadado), "#2e7d4f"], ["Pago", D.comparativo.map(c => c.pago), "#e0a030"]]);
  const ult = D.comparativo.at(-1);
  $("subComp").textContent = `Total de cada ano. ${ult.ano} vai até ${ult.ate}.`;
  tabela("tMes", ["Mês", "Arrecadado", "Empenhado", "Liquidado", "Pago", "Saldo"],
    D.serie.map(s => [MESES[+s.mes - 1], brl(s.arrecadado), brl(s.empenhado), brl(s.liquidado), brl(s.pago), brl(s.saldo)]));

  const o = D.receita_origem, tot = o.reduce((a, l) => a + l[2], 0);
  barras("cOrigem", o.map(l => l[0]), [["Arrecadação líquida", o.map(l => l[2]), "#2e7d4f"]], true);
  tabela("tRec", ["Origem", "Bruta", "Líquida", "% do total"], o.map(l => [l[0], brl(l[1]), brl(l[2]), pct(l[2], tot)]));

  renderDespesa();
  const c = D.credores;
  tabela("tForn", ["Organização", "Pago no ano"], c.top.map(l => [l[0], brl(l[1])]));
  $("forn").textContent = `Demais organizações: ${brl(c.outras_organizacoes)}. Pessoas físicas, MEIs e não identificados: ${brl(c.pessoas_e_nao_identificados)}.`;

  $("datas").textContent = `Dados até ${D.meta.ate}. Portal atualizado em ${D.meta.portal_atualizado_em || "data não informada"}. Coleta em ${new Date(D.meta.atualizado_em).toLocaleString("pt-BR")}.`;
  $("fonte").href = D.meta.origem;
}

function renderDespesa() {
  const l = D.despesa[$("visao").value], tot = l.reduce((a, x) => a + x[3], 0);
  barras("cDesp", l.slice(0, 15).map(x => x[0]), [["Pago", l.slice(0, 15).map(x => x[3]), "#2e7d4f"]], true);
  tabela("tDesp", ["Descrição", "Empenhado", "Liquidado", "Pago", "% do pago"], l.map(x => [x[0], brl(x[1]), brl(x[2]), brl(x[3]), pct(x[3], tot)]));
}

async function carregar() {
  try {
    const r = await fetch("/api/dados?" + new URLSearchParams({ ano: $("ano").value, mes: $("mes").value }));
    const j = await r.json();
    if (!r.ok) throw new Error(j.erro);
    D = j;
    $("aviso").style.display = "none";
    $("ano").innerHTML = D.opcoes.anos.map(a => `<option>${a}</option>`).join("");
    $("ano").value = D.filtro.ano;
    $("mes").innerHTML = '<option value="">Ano inteiro</option>' + D.opcoes.meses.map(m => `<option value="${m}">${MESES[+m - 1]}</option>`).join("");
    $("mes").value = D.filtro.mes;
    render();
  } catch (e) {
    $("aviso").textContent = "Não foi possível carregar os dados. " + e.message;
    $("aviso").style.display = "block";
  }
}

document.querySelectorAll(".tab").forEach(b => b.onclick = () => {
  document.querySelectorAll(".tab").forEach(x => x.classList.toggle("on", x === b));
  document.querySelectorAll(".pane").forEach(p => p.classList.toggle("on", p.id === "p-" + b.dataset.t));
});
$("ano").onchange = $("mes").onchange = carregar;
$("visao").onchange = () => D && renderDespesa();
carregar();
