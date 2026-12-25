const esc = t => String(t ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const brl = v => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const dl = pares => `<dl>${pares.filter(p => p[1]).map(([r, v]) => `<dt>${r}</dt><dd>${v}</dd>`).join("")}</dl>`;
const tabela = (cab, linhas) => `<div class="rol"><table><thead><tr>${cab.map(c => `<th>${c}</th>`).join("")}</tr></thead><tbody>${linhas.join("")}</tbody></table></div>`;
const cartao = (titulo, corpo) => `<div class="card"><h2>${titulo}</h2>${corpo}</div>`;
const soma = (l, f) => l.reduce((a, x) => a + f(x), 0);

function montar({ empenho: e, i }) {
  const l = e.liqs[i], v = e.v, saldo = l.valor - l.retido - l.pago;
  const notas = l.notas.length
    ? tabela(["Tipo", "Número", "Emissão", "Valor"], l.notas.map(n => `<tr><td>${esc(n[0])}</td><td>${esc(n[1])}</td><td>${esc(n[2])}</td><td>${brl(n[3])}</td></tr>`))
    : "<p>Nota fiscal não informada no portal.</p>";
  const lanc = l.lancamentos
    ? (l.lancamentos.length
      ? tabela(["Data", "Tipo", "Número", "Histórico", "Valor", "Estornado"], [...l.lancamentos]
        .sort((a, b) => (a[0].split("/").reverse().join("") + a[2]).localeCompare(b[0].split("/").reverse().join("") + b[2]))
        .map(m => `<tr><td>${esc(m[0])}</td><td>${esc(m[1])}</td><td>${esc(m[2])}</td><td>${esc(m[3])}</td><td>${m[4] ? brl(m[4]) : "–"}</td><td>${m[5] ? brl(m[5]) : "–"}</td></tr>`))
      : "<p>Nenhum pagamento ou retenção lançado.</p>")
    : "<p>Ainda não coletado para este empenho. Aparece após a próxima atualização.</p>";
  const difLiq = Math.abs(soma(e.liqs, x => x.valor) - v[1]) > 1, difPago = Math.abs(soma(e.liqs, x => x.pago + x.retido) - v[2]) > 1;
  const alerta = e.conferir && (difLiq || difPago)
    ? `<p class="aviso-nf">⚠ O detalhe não fecha com os totais do empenho no portal.` +
      (difLiq ? ` Liquidado no empenho ${brl(v[1])}; soma das liquidações ${brl(soma(e.liqs, x => x.valor))}.` : "") +
      (difPago ? ` Pago no empenho ${brl(v[2])}; pago + retido no detalhe ${brl(soma(e.liqs, x => x.pago + x.retido))}.` : "") + "</p>" : "";

  return `<h1>${esc(e.fornecedor)}</h1>` + alerta +
    cartao("Este lançamento", dl([["Liquidado em", esc(l.data)], ["Número da liquidação", esc(l.num)], ["Valor liquidado", brl(l.valor)],
      ["Retido", brl(l.retido)], ["Pago ao fornecedor", brl(l.pago) + (l.pago_em ? ` em ${esc(l.pago_em)}` : "")], ["Saldo", brl(saldo)], ["Histórico", esc(l.hist)]])) +
    cartao("Notas fiscais", notas) +
    cartao("Pagamentos, retenções e estornos", lanc) +
    cartao("Empenho", dl([["Número", esc(e.numero)], ["Data", esc(e.data)], ["Unidade gestora", esc(e.ug)], ["Secretaria", esc(e.secretaria)],
      ["Função", e.funcao === "SELECIONE" ? "" : esc(e.funcao)], ["Serviço", esc(e.servico)], ["Contrato", esc(e.contrato)], ["Licitação", esc(e.licitacao)],
      ["Empenhado", brl(v[0])], ["Liquidado", brl(v[1])], ["Pago", brl(v[2])], ["Anulado", brl(v[3])], ["Itens", e.itens.map(esc).join("<br>")]])) +
    cartao("Todas as liquidações deste empenho", tabela(["Liquidado em", "Nota fiscal", "Valor", "Retido", "Pago"], e.liqs.map((x, n) =>
      `<tr${n === i ? ' class="atual"' : ""}><td>${esc(x.data)}</td><td>${x.notas.map(t => esc(t[1])).join(", ") || "–"}</td><td>${brl(x.valor)}</td><td>${brl(x.retido)}</td><td>${brl(x.pago)}</td></tr>`)));
}

const ano = new URLSearchParams(location.search).get("ano");
if (/^\d{4}$/.test(ano)) document.getElementById("voltar").href = `./?ano=${ano}#notas`;

(async () => {
  const c = document.getElementById("conteudo");
  try {
    const r = await fetch("/api/notas" + location.search), j = await r.json();
    if (!r.ok) throw new Error(j.erro);
    c.innerHTML = montar(j);
  } catch (e) {
    c.textContent = "Não foi possível carregar o lançamento. " + e.message;
  }
})();
