// Aba "Limites legais": lê limites.json (demonstrativos oficiais do Siconfi)
(() => {
  const el = id => document.getElementById(id);
  const pc = v => v == null ? "–" : v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + "%";
  const mi = v => v == null ? "–" : "R$ " + (v / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + " mi";
  const MINIMOS = [["educacao", "Educação", "da receita de impostos", 25],
    ["saude", "Saúde", "da receita de impostos", 15],
    ["fundeb", "FUNDEB em salários da educação", "do FUNDEB", 70]];
  const BIM = n => `${n}º bimestre`, QUAD = n => `${n}º quadrimestre`;
  let dados, ano;

  const ultimo = o => Math.max(0, ...Object.keys(o).map(Number));
  const statusMin = (x, padrao, fechado) => x.pct >= (x.min ?? padrao)
    ? ["ok", fechado ? "✓ Cumprido" : "✓ Acima do mínimo"]
    : fechado ? ["ruim", "✕ Não cumprido"] : ["atencao", "Abaixo do mínimo até agora"];
  function statusPessoal(p) {
    if (p.pct > (p.max ?? 54)) return ["ruim", "✕ Acima do máximo"];
    if (p.pct > (p.prudencial ?? 51.3)) return ["ruim", "Limite prudencial ultrapassado"];
    if (p.pct > (p.alerta ?? 48.6)) return ["atencao", "⚠ Em alerta"];
    return ["ok", "✓ Dentro do limite"];
  }
  const selo = ([classe, texto]) => `<span class="selo ${classe}">${texto}</span>`;
  // régua de 0 ao teto, com a marca do limite
  const regua = (pct, limite, teto, classe) => `<div class="regua" role="img" aria-label="${pc(pct)}, limite de ${limite}%">
    <i class="${classe}" style="width:${Math.min(100 * pct / teto, 100)}%"></i><b style="left:${100 * limite / teto}%"></b></div>`;
  const cartao = (titulo, pct, limite, teto, st, detalhe) => `<div class="card lim"><div class="t">${titulo}</div>
    <div class="v">${pc(pct)}</div>${regua(pct, limite, teto, st[0])}${selo(st)}<div class="s">${detalhe}</div></div>`;

  function desenhar() {
    if (!dados || !ano) return;
    const a = dados.anos[ano] ?? { rreo: {}, rgf: {} };
    const b = ultimo(a.rreo), q = ultimo(a.rgf), fechado = b === 6;
    const cartoes = [];
    if (b) for (const [k, nome, base, padrao] of MINIMOS) {
      const x = a.rreo[b][k];
      if (x) cartoes.push(cartao(nome, x.pct, x.min ?? padrao, padrao === 70 ? 100 : 50, statusMin(x, padrao, fechado),
        `Mínimo de ${x.min ?? padrao}% ${base} · ${mi(x.valor)} aplicados`));
    }
    if (q) {
      const p = a.rgf[q];
      cartoes.push(cartao("Pessoal do Executivo", p.pct, p.max ?? 54, 70, statusPessoal(p),
        `Máximo de ${p.max ?? 54}% da receita corrente líquida (alerta ${(p.alerta ?? 48.6).toLocaleString("pt-BR")}%, prudencial ${(p.prudencial ?? 51.3).toLocaleString("pt-BR")}%) · ${mi(p.valor)} em 12 meses`));
    }
    el("limSit").textContent = cartoes.length
      ? `${ano}: ${b ? `educação e saúde até o ${BIM(b)}` : "sem demonstrativo de educação e saúde"}; ${q ? `pessoal até o ${QUAD(q)}` : "sem demonstrativo de pessoal"}.`
        + (b && !fechado ? " Os mínimos são cobrados no ano fechado: o valor parcial só indica o ritmo." : "")
      : `O Tesouro ainda não tem demonstrativos de ${ano} para Boituva.`;
    el("limCartoes").innerHTML = cartoes.join("");

    // resumo na Visão Geral
    const itens = [];
    if (b) for (const [k, nome, , padrao] of MINIMOS) {
      const x = a.rreo[b][k];
      if (x) itens.push([nome, x.pct, statusMin(x, padrao, fechado)]);
    }
    if (q) itens.push(["Pessoal", a.rgf[q].pct, statusPessoal(a.rgf[q])]);
    el("limResumo").innerHTML = itens.map(([nome, v, st]) => `<li><span>${nome}</span><b>${pc(v)}</b>${selo(st)}</li>`).join("");
    el("resSub").textContent = itens.length ? `${ano}${b && !fechado ? `, parcial até o ${BIM(b)}` : ""}` : `Sem demonstrativos de ${ano}`;

    const anos = Object.keys(dados.anos).filter(y => y >= "2025").sort();
    const linhas = [...MINIMOS.map(([k, nome, , padrao]) => [`${nome} (mín. ${padrao}%)`, x => {
      const n = ultimo(x.rreo); return n && x.rreo[n][k] ? [x.rreo[n][k].pct, n === 6 ? "" : BIM(n)] : null;
    }]), ["Pessoal do Executivo (máx. 54%)", x => {
      const n = ultimo(x.rgf); return n ? [x.rgf[n].pct, n === 3 ? "" : QUAD(n)] : null;
    }]];
    el("tLim").innerHTML = `<thead><tr><th>Indicador</th>${anos.map(y => `<th>${y}</th>`).join("")}</tr></thead><tbody>${linhas.map(([nome, ler]) =>
      `<tr><td>${nome}</td>${anos.map(y => { const v = ler(dados.anos[y]); return `<td>${v ? pc(v[0]) + (v[1] ? `<small>até o ${v[1]}</small>` : "") : "–"}</td>`; }).join("")}</tr>`).join("")}</tbody>`;
    el("limFonte").textContent = `Fonte: Siconfi/Tesouro Nacional, demonstrativos enviados pela Prefeitura (RREO e RGF). Conferido com novidades em ${dados.atualizado_em}.`;
  }

  window.renderLimites = y => { ano = y; desenhar(); };
  fetch("limites.json").then(r => { if (!r.ok) throw 0; return r.json(); })
    .then(j => { dados = j; desenhar(); })
    .catch(() => { el("resSub").textContent = "Ainda não coletados"; el("limSit").textContent = "Os demonstrativos ainda não foram coletados."; });
})();
