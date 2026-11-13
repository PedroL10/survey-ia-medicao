"""Gera um CSV SIMULADO no mesmo formato do export do Google Forms.

Uso exclusivo para desenvolver e testar o dashboard antes da coleta real.
Não é dado de pesquisa: não deve ir para o repositório, para o dashboard final
nem para a apresentação. Na Parte 2, o dashboard deve ler apenas o export real.

    python dev/gerar_dados_simulados.py            -> dev/respostas_simuladas.csv
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(int(sys.argv[1]) if len(sys.argv) > 1 else 7)

Q = {
    "ts": "Carimbo de data/hora",
    "T0": "Termo de consentimento",
    "A1": "Você atua profissionalmente com desenvolvimento de software no Brasil (estágio, CLT, PJ ou autônomo)?",
    "A2": "Há quantos anos você trabalha com desenvolvimento de software (contando estágio)?",
    "A4": "Qual é o seu nível atual?",
    "A5": "Aproximadamente quantos funcionários tem a empresa em que você trabalha?",
    "A6": "Qual é o tipo da empresa em que você trabalha?",
    "A7": "Qual é a sua área principal de atuação?",
    "B5": "A empresa em que você trabalha tem alguma política sobre o uso de ferramentas de IA?",
    "A8": "Você está matriculado(a) na disciplina Medição e Experimentação em Engenharia de Software neste semestre?",
    "B1": "Nos últimos 3 meses, você usou algum assistente de IA para programar (ex.: GitHub Copilot, ChatGPT, Claude, Cursor, Gemini)?",
    "B2": "Com que frequência você usa assistentes de IA para programar?",
    "B3": "Quais ferramentas você usa? (marque todas que se aplicam)",
    "B4": "Em quais tarefas você usa assistentes de IA? (marque todas que se aplicam)",
}
GRADE = "O quanto você concorda com as afirmações abaixo?"
LINHAS = {
    "C1": "Com o assistente de IA, concluo minhas tarefas mais rápido.",
    "C2": "O assistente reduz o tempo que gasto com código repetitivo.",
    "C3": "Consigo entregar mais itens por sprint/ciclo usando IA.",
    "C4": "Perco tempo corrigindo sugestões erradas do assistente.",
    "C5": "O código gerado tem qualidade comparável ao que eu escreveria.",
    "C6": "O código gerado raramente introduz defeitos.",
    "C7": 'Para mostrar que está lendo, marque "Discordo totalmente".',
    "C8": "Com frequência preciso reescrever o código gerado.",
    "C9": "Confio nas respostas do assistente para problemas técnicos.",
    "C10": "Sinto-me seguro(a) em levar código gerado para produção.",
    "C12": "Raramente preciso conferir as respostas em outra fonte.",
}
Q_C11 = "Com que frequência você revisa linha a linha o código gerado pela IA antes de usá-lo?"
Q_D1 = "Na sua opinião, qual é o principal benefício dos assistentes de IA no seu trabalho?"
Q_D2 = "E qual é o principal problema ou risco que você percebe?"
LIK = ["Discordo totalmente", "Discordo", "Neutro", "Concordo", "Concordo totalmente"]

BEN = ["Agilidade para escrever código repetitivo", "Ajuda a entender código legado", "Acelera a escrita de testes",
       "Tirar dúvidas sem sair da IDE", "Aprender tecnologias novas mais rápido", "Gerar boilerplate", "", "", ""]
RIS = ["Às vezes inventa APIs que não existem", "Dependência excessiva, a gente para de pensar",
       "Código com falhas de segurança", "Vazamento de código da empresa", "Sugestões desatualizadas",
       "Juniores aceitam sem revisar", "", "", ""]


def likert(mu):
    return LIK[int(np.clip(np.rint(mu + rng.normal(0, 0.6)), 1, 5)) - 1]


def linha(t):
    r = {Q["ts"]: t.strftime("%d/%m/%Y %H:%M:%S")}
    if rng.random() < 0.03:
        r[Q["T0"]] = "Não concordo em participar"; return r
    r[Q["T0"]] = "Li e concordo em participar"
    if rng.random() < 0.04:
        r[Q["A1"]] = "Não"; return r
    r[Q["A1"]] = "Sim"
    anos = int(np.clip(rng.gamma(2.0, 3.0), 0, 30))
    r[Q["A2"]] = anos
    nivel = 0 if anos < 1 else 1 if anos < 3 else 2 if anos < 6 else 3 if anos < 11 else rng.choice([3, 4])
    r[Q["A4"]] = ["Estágio", "Júnior", "Pleno", "Sênior", "Especialista / Liderança técnica"][nivel]
    porte = rng.choice(4, p=[.18, .27, .25, .30])
    r[Q["A5"]] = ["1 a 49", "50 a 499", "500 a 4.999", "5.000 ou mais"][porte] if rng.random() > .04 else "Não sei"
    r[Q["A6"]] = rng.choice(["Consultoria / serviços de TI", "Empresa de produto de software", "Banco / instituição financeira",
                             "Governo / setor público", "Startup", "Varejo"], p=[.32, .2, .2, .08, .15, .05])
    r[Q["A7"]] = rng.choice(["Backend", "Frontend", "Full stack", "Mobile", "Dados / Engenharia de dados",
                             "QA / Testes", "DevOps / Infraestrutura"], p=[.32, .12, .28, .08, .08, .07, .05])
    pol = rng.choice(["Sim, permite o uso", "Sim, restringe ou proíbe o uso", "Não há política", "Não sei"],
                     p=[.42, .14, .3, .14])
    r[Q["B5"]] = pol
    r[Q["A8"]] = "Sim" if rng.random() < .02 else "Não"
    p_uso = 0.78 + 0.04 * porte - (0.25 if "restringe" in pol else 0)
    if rng.random() > p_uso:
        r[Q["B1"]] = "Não"; return r
    r[Q["B1"]] = "Sim"
    r[Q["B2"]] = rng.choice(["Menos de 1 vez por semana", "Algumas vezes por semana", "Diariamente", "Várias vezes ao dia"],
                            p=[.08, .22, .38, .32])
    ferr = [f for f, p in [("ChatGPT", .72), ("GitHub Copilot", .55), ("Claude", .38), ("Cursor", .18), ("Gemini", .22)]
            if rng.random() < p] or ["ChatGPT"]
    r[Q["B3"]] = ", ".join(ferr)
    tar = [f for f, p in [("Gerar código novo", .75), ("Escrever testes", .48), ("Depurar / corrigir erros", .62),
                          ("Escrever documentação", .3), ("Revisar código", .22), ("Aprender ou tirar dúvidas técnicas", .7)]
           if rng.random() < p] or ["Gerar código novo"]
    r[Q["B4"]] = ", ".join(tar)

    # traços latentes
    pp = 3.9 - 0.06 * min(anos, 15) + (0.3 if "permite" in pol else 0) + rng.normal(0, .65)
    ql = 3.1 + rng.normal(0, .75)
    cf = 0.55 * ql + 1.3 + rng.normal(0, .65)
    rev = int(np.clip(np.rint(5.6 - 0.65 * cf + rng.normal(0, .6)), 1, 5))
    mus = {"C1": pp, "C2": pp + .3, "C3": pp - .4, "C4": 6 - pp, "C5": ql, "C6": ql - .3, "C8": 6 - ql,
           "C9": cf, "C10": cf - .5, "C12": cf - .3}
    vals = {c: likert(m) for c, m in mus.items()}
    vals["C7"] = "Discordo totalmente" if rng.random() > .06 else rng.choice(LIK[1:])
    if rng.random() < .02:
        x = rng.choice(LIK); vals = {c: x for c in LINHAS}
    for c, txt in LINHAS.items():
        r[f"{GRADE} [{txt}]"] = vals[c]
    r[Q_C11] = ["Nunca", "Raramente", "Às vezes", "Frequentemente", "Sempre"][rev - 1]
    r[Q_D1] = rng.choice(BEN)
    r[Q_D2] = rng.choice(RIS)
    return r


inicio = datetime(2026, 11, 17, 9, 0)
linhas, t = [], inicio
for i in range(112):
    t = t + timedelta(minutes=float(rng.exponential(180)))
    linhas.append(linha(t))
linhas.append(dict(linhas[40], **{Q["ts"]: (datetime.strptime(linhas[40][Q["ts"]], "%d/%m/%Y %H:%M:%S")
                                             + timedelta(seconds=40)).strftime("%d/%m/%Y %H:%M:%S")}))
colunas = [Q[k] for k in Q] + [f"{GRADE} [{t}]" for t in LINHAS.values()] + [Q_C11, Q_D1, Q_D2]
df = pd.DataFrame(linhas).reindex(columns=colunas).sort_values(Q["ts"], key=lambda s: pd.to_datetime(s, dayfirst=True))
saida = Path(__file__).with_name("respostas_simuladas.csv")
df.to_csv(saida, index=False)
print(f"{len(df)} linhas -> {saida}")
