# Instruções para o segundo codificador

Arquivo a preencher: `codificar_integrante2.csv` (58 linhas: respostas abertas D1 e D2).

## Regras

1. Codifique **sozinho(a)** e **antes** de ver qualquer outra codificação. Não abra `codificacao_abertas.csv`
   nem `codificar_aqui.csv`: eles têm as categorias dos outros codificadores, e vê-las invalida o kappa.
2. Em cada linha, leia a coluna `resposta`, veja em `pergunta` se é D1 ou D2 e escreva **uma única categoria**
   na coluna `categoria` (a última), **exatamente** como está na lista abaixo (acentos, barras e espaços).
3. Escolha a categoria que representa a ideia **principal**. Se a resposta citar duas coisas, escolha a que
   aparece com mais ênfase ou a que vem primeiro.
4. Se nenhuma categoria servir, escolha a mais próxima e anote o `id` para comentar depois.
5. Salve em UTF-8 e devolva o arquivo.

Exemplo: `36,D1,Agilidade nas tarefas,Velocidade / ganho de tempo`

Se a resposta tiver vírgulas, ela aparece entre aspas; escreva a categoria depois da última vírgula da linha,
fora das aspas.

## Categorias de D1 (principal benefício)

| Categoria (copie exatamente) | Quando usar |
|---|---|
| `Velocidade / ganho de tempo` | Fazer mais rápido: agilidade, rapidez, economizar tempo, acelerar entregas. |
| `Tarefas repetitivas / automação` | Delegar trabalho repetitivo, braçal, código-modelo (boilerplate, templates) ou tarefas simples. |
| `Qualidade do código` | Código melhor, mais limpo, boas práticas, segurança ou desempenho do código. |
| `Aprendizado / ampliar conhecimento` | Aprender, tirar dúvidas, atuar em áreas que ainda não domina, "ir além do meu nível". |
| `Apoio a planejamento e ideias` | Organizar o trabalho, quebrar histórias em passos, dar ideias, apoiar decisões. |

## Categorias de D2 (principal problema ou risco)

| Categoria (copie exatamente) | Quando usar |
|---|---|
| `Segurança / vazamento de dados` | Vulnerabilidades, exposição de chaves, dados sensíveis ou segredos da empresa. |
| `Código incorreto / alucinação` | A IA erra, alucina, gera código ruim, sem sentido ou em excesso. |
| `Falta de contexto / requisito mal entendido` | A IA não entende a regra de negócio, o prompt foi mal escrito ou a solução não atende ao pedido. |
| `Confiança excessiva / aceitar sem revisar` | O risco é a pessoa confiar demais e não conferir o que a IA fez. |
| `Dependência / perda de aprendizado` | Ficar dependente, perder habilidade, deixar de entender o próprio código. |
| `Impacto no emprego` | Redução de vagas ou de pessoas nos times. |
| `Custo` | Preço das ferramentas. |
| `Nenhum problema percebido` | A pessoa diz que não vê problemas. |
