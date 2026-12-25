# Contas Públicas de Boituva — Dashboard

Painel das receitas e despesas da Prefeitura de Boituva/SP desde 2024, no mesmo modelo do
[ReclamacaoAnatel](https://github.com/RodrigoAiosa/ReclamacaoAnatel): coletor em Python no GitHub Actions,
dados versionados no repositório, API e front-end na Vercel.

## Notas fiscais

`scripts/notas.py` cruza nota fiscal, liquidação, retenções e pagamento dos maiores fornecedores (workflow `notas.yml`, diário). Só relê empenhos novos ou alterados e continua em nova execução quando não termina a tempo.

## Como funciona

1. `scripts/etl.py` lê as telas de consulta do [portal de transparência](https://webapp1-boituva.cidade360.cloud/pronimtb/)
   (só biblioteca padrão, sem baixar arquivos) e grava `data/dados.json`.
2. O workflow **Atualizar dados** faz commit dos dados e do log (`logs/atualizacoes.csv`); o push publica na Vercel.
3. `api/dados.py` filtra por ano e mês; `public/` desenha o painel (computador e celular).

O portal guarda ano e período na sessão e ignora esses parâmetros na URL. O coletor confere o ano e o período
de cada página e confere se os totais de despesa fecham entre si; se algo divergir, nada é publicado.

## Publicar

1. Vercel: **Add New → Project**, importe este repositório (sem build command).
2. GitHub: **Settings → Actions → General → Workflow permissions → Read and write**.
3. Atualização diária: o workflow roda sozinho todos os dias às **05:33 (Brasília)** pelo agendador do GitHub Actions
   (o início pode atrasar). Cada execução grava uma linha em `logs/atualizacoes.csv` (`atualizado`, `sem_novidades` ou
   `erro`); `data/dados.json` só muda quando há valores novos.
   Para horário exato, como no ReclamacaoAnatel, use o [cron-job.org](https://cron-job.org) chamando
   `POST https://api.github.com/repos/RodrigoAiosa/BoituvaCidade360/actions/workflows/atualizar-dados.yml/dispatches`
   com `{"ref":"main"}` e um token fine-grained (**Actions: Read and write**), e retire o `schedule` do workflow para não
   rodar duas vezes.

## Rodar localmente

```bash
python scripts/etl.py            # coleta (alguns minutos)
python scripts/servir_local.py   # http://localhost:8765
python -m unittest discover -s tests
```

Painel independente, sem vínculo com a Prefeitura.
