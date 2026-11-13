# Survey pré-registrado · Assistentes de IA e produtividade percebida

Trabalho da disciplina **Medição e Experimentação em Engenharia de Software** (PUC Minas, 2º/2026).

**Grupo:** Pedro Luis Gonçalves · Gabriel Lucas Tinoco · Gabriel Tavares de Souza · Yan Araujo Resende

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `protocolo/` | Parte 1 — protocolo do survey (PDF), registrado antes da primeira resposta da amostra |
| `dashboard/` | Parte 2 — dashboard em Streamlit que lê o export bruto do formulário |
| `dados/` | Export do Google Forms (`respostas.csv`) — versionado somente após conferir a anonimização |

## Como rodar o dashboard

```bash
pip install -r dashboard/requirements.txt
streamlit run dashboard/app.py
```

O dashboard lê os dados brutos, nesta ordem de prioridade:

1. CSV enviado pela barra lateral do próprio dashboard;
2. link CSV da planilha de respostas publicada (variável `SURVEY_CSV_URL` ou `.streamlit/secrets.toml`);
3. `dados/respostas.csv` (Planilha de respostas → Arquivo → Fazer download → CSV).

Para ler a planilha ao vivo: no Google Planilhas, **Arquivo → Compartilhar → Publicar na Web → aba de respostas → CSV**, e então:

```bash
SURVEY_CSV_URL="https://docs.google.com/spreadsheets/d/e/.../pub?output=csv" streamlit run dashboard/app.py
```

## Análise

- Limpeza conforme o protocolo: consentimento, população, alunos da disciplina, item de atenção, resposta em linha reta e duplicatas.
- Escores PP, QL e CF = mediana dos itens (itens invertidos recodificados como 6 − x); confiabilidade por alfa de Cronbach.
- Testes: Kruskal-Wallis + Dunn, Spearman, χ² (com Fisher quando necessário) e Mann-Whitney, com tamanhos de efeito, correção de Holm e margem de erro.
- Desvios em relação ao protocolo: `dashboard/metodologia_desvios.md` (exibido na aba *Metodologia e desvios*).
