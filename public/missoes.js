// Jogo "Explorador das Contas": cada item do painel é uma conquista.
// A lista é montada a partir dos próprios cartões, então um cartão novo entra sozinho no jogo.
(() => {
  const PONTOS = 10, CHAVE = "boituva-missoes";
  const NOMES = { geral: "Visão Geral", receitas: "Receitas", despesas: "Despesas", analises: "Análises", fornecedores: "Fornecedores", limites: "Limites legais", metodologia: "Como ler" };
  const NIVEIS = [[0, "Visitante"], [.25, "Curioso"], [.5, "Observador"], [.75, "Fiscalizador"], [1, "Fiscal cidadão 🏆"]];
  const novo = (tag, props) => Object.assign(document.createElement(tag), props);
  const texto = e => e ? e.textContent.trim() : "";

  const itens = ABAS.flatMap(aba => {
    const cartoes = [...document.querySelectorAll(`#p-${aba} .card h2`)].map(h => ({
      aba, titulo: texto(h), el: () => h.closest(".card"), dica: () => texto(h.closest(".card").querySelector(".sub")) }));
    if (aba === "geral") cartoes.unshift({ aba, titulo: "Cartões de resumo", el: () => $("kpis"),
      dica: () => "Arrecadado, empenhado, liquidado, pago e saldo. Toque em um cartão para abrir o detalhe." });
    if (aba === "limites") cartoes.unshift({ aba, titulo: "Semáforo dos limites", el: () => $("limCartoes"),
      dica: () => "Educação, saúde, FUNDEB e pessoal comparados com o que a lei exige." });
    return cartoes;
  }).map(i => ({ ...i, id: i.aba + "|" + i.titulo }));

  let feitos = new Set();
  try { feitos = new Set(JSON.parse(localStorage.getItem(CHAVE) || "[]")); } catch { /* sem armazenamento: vale só nesta visita */ }
  const salvar = () => { try { localStorage.setItem(CHAVE, JSON.stringify([...feitos])); } catch { /* idem */ } };
  const total = () => itens.filter(i => feitos.has(i.id)).length;
  const nivel = () => NIVEIS.filter(([f]) => total() / itens.length >= f).at(-1)[1];

  const botao = document.body.appendChild(novo("button", { type: "button", id: "jogoBtn" }));
  const painel = document.body.appendChild(novo("aside", { id: "jogo", hidden: true }));
  const guia = document.body.appendChild(novo("div", { id: "guia", hidden: true }));
  const aviso = document.body.appendChild(novo("div", { id: "conquista", hidden: true }));
  painel.setAttribute("aria-label", "Explorador das Contas");
  aviso.setAttribute("role", "status");
  let destaque, relogio;

  function desenhar() {
    botao.innerHTML = `🎯 Explorar <b>${total()}/${itens.length}</b><i style="width:${100 * total() / itens.length}%"></i>`;
    if (painel.hidden) return;
    painel.innerHTML = `<div class="rolagem"><header><h2>Explorador das Contas</h2><button type="button" data-a="fechar" aria-label="Fechar">✕</button></header>
      <p><b>${nivel()}</b> · ${total() * PONTOS} de ${itens.length * PONTOS} pontos</p>
      <div class="trilha"><i style="width:${100 * total() / itens.length}%"></i></div>
      <button type="button" class="principal" data-a="guiar">${total() === itens.length ? "Refazer o passeio" : total() ? "Continuar o passeio" : "Começar o passeio"}</button>
      ${ABAS.map(aba => {
        const doAba = itens.filter(i => i.aba === aba), n = doAba.filter(i => feitos.has(i.id)).length;
        return doAba.length ? `<h3>${n === doAba.length ? "🏅 " : ""}${NOMES[aba]} <small>${n}/${doAba.length}</small></h3><ul>${doAba.map(i =>
          `<li><button type="button" data-i="${itens.indexOf(i)}" class="${feitos.has(i.id) ? "ok" : ""}">${feitos.has(i.id) ? "✓" : "○"} ${i.titulo}</button></li>`).join("")}</ul>` : "";
      }).join("")}
      <button type="button" data-a="zerar">Zerar progresso</button></div>`;
  }

  function celebrar(msg) {
    aviso.textContent = msg; aviso.hidden = false;
    clearTimeout(relogio); relogio = setTimeout(() => { aviso.hidden = true; }, 3500);
  }
  function conquistar(i) {
    if (feitos.has(i.id)) return;
    feitos.add(i.id); salvar(); desenhar();
    const resta = itens.some(x => x.aba === i.aba && !feitos.has(x.id));
    if (total() === itens.length) celebrar("🏆 Você viu o painel inteiro: Fiscal cidadão!");
    else if (!resta) celebrar(`🏅 Medalha: ${NOMES[i.aba]} completa`);
    else if (guia.hidden) celebrar(`+${PONTOS} pontos: ${i.titulo}`);
  }

  function limpar() { destaque?.classList.remove("alvo"); destaque = null; guia.hidden = true; document.body.classList.remove("guiando"); }
  function mostrar(n) {
    const i = itens[n];
    if (i.el().hidden) { if (n + 1 < itens.length) return mostrar(n + 1); limpar(); painel.hidden = false; return desenhar(); }
    limpar(); painel.hidden = true; aviso.hidden = true;
    irPara(i.aba);
    setTimeout(() => {   // espera a troca de aba desenhar os gráficos
      destaque = i.el(); destaque.classList.add("alvo");
      document.body.classList.add("guiando");
      destaque.scrollIntoView({ behavior: "smooth", block: "start" });
      guia.hidden = false;
      guia.innerHTML = `<small>${NOMES[i.aba]} · item ${n + 1} de ${itens.length}</small><h3>${i.titulo}</h3><p>${i.dica()}</p>
        <div><button type="button" data-a="sair">Sair</button>${n ? `<button type="button" data-i="${n - 1}">‹ Anterior</button>` : ""}
        <button type="button" class="principal" data-a="proximo" data-n="${n}">${n + 1 < itens.length ? "Próximo ›" : "Concluir"}</button></div>`;
      conquistar(i);
    }, 120);
  }

  botao.onclick = () => { limpar(); painel.hidden = !painel.hidden; desenhar(); };
  document.addEventListener("click", e => {
    const b = e.target.closest("#jogo button, #guia button");
    if (!b) return;
    const a = b.dataset.a;
    if (b.dataset.i != null) mostrar(+b.dataset.i);
    else if (a === "fechar") painel.hidden = true;
    else if (a === "sair") limpar();
    else if (a === "guiar") { const n = itens.findIndex(i => !feitos.has(i.id)); mostrar(n < 0 ? 0 : n); }
    else if (a === "proximo") { const n = +b.dataset.n + 1; if (n < itens.length) mostrar(n); else { limpar(); painel.hidden = false; desenhar(); } }
    else if (a === "zerar") { feitos.clear(); salvar(); desenhar(); }
  });
  addEventListener("keydown", e => { if (e.key === "Escape") { painel.hidden = true; limpar(); } });

  // quem navega por conta própria também pontua: item parado na tela por 2 segundos
  const tempo = new Map();
  setInterval(() => {
    const noPainel = $("painel").style.display !== "none" && !document.hidden;
    botao.hidden = !noPainel;
    if (!noPainel) { painel.hidden = true; limpar(); return; }
    if (!painel.hidden || !D) return;
    for (const i of itens) {
      const r = i.el().getBoundingClientRect();
      const visivel = Math.min(r.bottom, innerHeight) - Math.max(r.top, 0);
      const conta = r.height > 0 && visivel >= Math.min(r.height * .7, innerHeight * .5);
      tempo.set(i.id, conta ? (tempo.get(i.id) || 0) + 500 : 0);
      if (tempo.get(i.id) === 2000) conquistar(i);
    }
  }, 500);
  botao.hidden = $("painel").style.display === "none";
  desenhar();
})();
