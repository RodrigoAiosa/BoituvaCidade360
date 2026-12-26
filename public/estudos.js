// Prazo de pagamento e alertas (aba Fornecedores), a partir das notas coletadas.
(() => {
  let atual = "";
  const dias = v => v == null ? "–" : `${v.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} ${Math.abs(v) === 1 ? "dia" : "dias"}`;

  function dezembro() {
    const dez = D.serie.find(s => +s.mes === 12), outros = D.serie.filter(s => +s.mes < 12 && !s.parcial);
    if (!dez || !outros.length) return "";
    const media = outros.reduce((a, s) => a + s.pago, 0) / outros.length;
    return ` Em dezembro${dez.parcial ? " (parcial)" : ""} a Prefeitura pagou ${curto(dez.pago)} no total, contra média de ${curto(media)} nos outros meses.`;
  }

  function prazo(p, extra) {
    $("prResumo").textContent = p.pagamentos
      ? `Metade dos ${p.pagamentos.toLocaleString("pt-BR")} pagamentos saiu em até ${dias(p.mediana)}; ${pct(p.acima_30, p.pagamentos)} levaram mais de 30 dias. Em aberto: ${brl(p.aberto)}.${extra}`
      : "Sem pagamentos coletados.";
    $("tPrazo").innerHTML = "<thead><tr><th>Fornecedor</th><th>Mediana</th><th>Maior</th><th>Pagamentos</th><th>Em aberto</th><th>Mais antigo em aberto</th></tr></thead><tbody>" +
      p.fornecedores.map(f => `<tr><td>${esc(f.fornecedor)}</td><td>${dias(f.mediana)}</td><td>${dias(f.maior)}</td><td>${f.pagamentos}</td>
        <td>${f.aberto ? brl(f.aberto) : "–"}</td><td>${f.aberto ? dias(f.idade) : "–"}</td></tr>`).join("") + "</tbody>";
  }

  function alertas(blocos, ano) {
    $("alertas").innerHTML = blocos.map(b => `<details class="ler"><summary>${esc(b.titulo)}: ${b.total.toLocaleString("pt-BR")}</summary>
      <p>${esc(b.explica)}</p>${b.total ? `<div class="rol"><table><thead><tr><th>Fornecedor</th><th>O que foi visto</th><th>Valor</th></tr></thead><tbody>${b.itens.map(x =>
        `<tr><td><a href="nota.html?${new URLSearchParams({ ano, chave: x.chave, i: x.i })}">${esc(x.fornecedor)}</a><br><small>${esc(x.secretaria)}</small></td><td>${esc(x.texto)}</td><td>${brl(x.valor)}</td></tr>`).join("")}</tbody></table></div>` : ""}
      ${b.total > b.itens.length ? `<p class="nota">Mostrando os ${b.itens.length} de maior valor.</p>` : ""}</details>`).join("");
  }

  window.renderEstudos = async ano => {
    atual = ano;
    try {
      const r = await fetch("/api/notas?" + new URLSearchParams({ ano, estudo: 1 }));
      const j = await r.json();
      if (ano !== atual) return;
      if (!r.ok) throw new Error(j.erro);
      prazo(j.prazos, dezembro());
      alertas(j.alertas, ano);
      $("alNota").textContent = j.completo ? "" : `A coleta de ${ano} ainda está incompleta: os números vão mudar.`;
    } catch (e) {
      if (ano !== atual) return;
      $("prResumo").textContent = e.message;
      $("tPrazo").innerHTML = $("alertas").innerHTML = $("alNota").textContent = "";
    }
  };
})();
