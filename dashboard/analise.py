"""Leitura, limpeza e análise estatística das respostas do survey.

Todas as funções recebem/retornam DataFrames do pandas e não dependem do Streamlit,
para que possam ser testadas e reutilizadas fora do dashboard.
"""
from __future__ import annotations

import itertools
import math
import re
import unicodedata

import numpy as np
import pandas as pd
from scipy import stats

# ---------------------------------------------------------------------------
# 1. Mapeamento das colunas do Google Forms para os códigos do protocolo
# ---------------------------------------------------------------------------

def norm(txt: str) -> str:
    """minúsculas, sem acento e sem espaços duplicados."""
    txt = unicodedata.normalize("NFKD", str(txt)).encode("ascii", "ignore").decode()
    return " ".join(txt.lower().split())


# Ordem importa: o primeiro padrão que casar define o código.
COLUNAS = [
    ("ts", ["carimbo de data", "timestamp"]),
    ("T0", ["termo de consentimento", "concorda em participar"]),
    ("A1", ["atua profissionalmente"]),
    ("A2", ["quantos anos"]),
    ("A4", ["nivel atual"]),
    ("A5", ["quantos funcionarios"]),
    ("A6", ["tipo da empresa"]),
    ("A7", ["area principal"]),
    ("B5", ["politica sobre"]),
    ("A8", ["matriculad"]),
    ("B1", ["ultimos 3 meses"]),
    ("C11", ["revisa linha a linha"]),
    ("B2", ["com que frequencia voce usa"]),
    ("B3", ["quais ferramentas"]),
    ("B4", ["quais tarefas"]),
    ("D1", ["principal beneficio"]),
    ("D2", ["principal problema", "principal risco"]),
]

# Linhas da grade Likert: o Google Forms exporta como "Pergunta [texto da linha]".
GRADE = [
    ("C1", "concluo minhas tarefas"),
    ("C2", "codigo repetitivo"),
    ("C3", "por sprint"),
    ("C4", "corrigindo sugestoes"),
    ("C5", "qualidade comparavel"),
    ("C6", "introduz defeitos"),
    ("C7", "mostrar que esta lendo"),
    ("C8", "reescrever o codigo"),
    ("C9", "confio nas respostas"),
    ("C10", "para producao"),
    ("C12", "conferir as respostas"),
]

ITENS = {
    "C1": "Com o assistente de IA, concluo minhas tarefas mais rápido.",
    "C2": "O assistente reduz o tempo que gasto com código repetitivo.",
    "C3": "Consigo entregar mais itens por sprint/ciclo usando IA.",
    "C4": "Perco tempo corrigindo sugestões erradas do assistente.",
    "C5": "O código gerado tem qualidade comparável ao que eu escreveria.",
    "C6": "O código gerado raramente introduz defeitos.",
    "C8": "Com frequência preciso reescrever o código gerado.",
    "C9": "Confio nas respostas do assistente para problemas técnicos.",
    "C10": "Sinto-me seguro(a) em levar código gerado para produção.",
    "C12": "Raramente preciso conferir as respostas em outra fonte.",
}

CONSTRUTOS = {
    "PP": {"nome": "Produtividade percebida", "itens": ["C1", "C2", "C3", "C4"], "invertidos": ["C4"]},
    "QL": {"nome": "Qualidade percebida", "itens": ["C5", "C6", "C8"], "invertidos": ["C8"]},
    "CF": {"nome": "Confiança no assistente", "itens": ["C9", "C10", "C12"], "invertidos": []},
}
LIKERT_COLS = [c for c, _ in GRADE]

LIKERT = ["Discordo totalmente", "Discordo", "Neutro", "Concordo", "Concordo totalmente"]
ESCALA_B2 = ["Menos de 1 vez por semana", "Algumas vezes por semana", "Diariamente", "Várias vezes ao dia"]
ESCALA_C11 = ["Nunca", "Raramente", "Às vezes", "Frequentemente", "Sempre"]
ESCALA_A4 = ["Estágio", "Júnior", "Pleno", "Sênior", "Especialista / Liderança técnica"]
ESCALA_A5 = ["1 a 49", "50 a 499", "500 a 4.999", "5.000 ou mais"]
FAIXAS = ["Menos de 2 anos", "2 a 4 anos", "5 a 9 anos", "10 anos ou mais"]


def _ordinal(serie: pd.Series, escala: list[str]) -> pd.Series:
    mapa = {norm(v): i + 1 for i, v in enumerate(escala)}
    return serie.map(lambda v: mapa.get(norm(v), np.nan) if pd.notna(v) else np.nan)


def mapear_colunas(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Renomeia as colunas do export para os códigos (T0, A1, ..., C12, D2).

    Retorna o DataFrame renomeado e a lista de colunas que não foram reconhecidas.
    """
    renomear, nao_mapeadas = {}, []
    for col in df.columns:
        n = norm(col)
        codigo = None
        if "[" in col and "]" in col:
            linha = norm(col[col.index("[") + 1: col.rindex("]")])
            codigo = next((c for c, chave in GRADE if chave in linha), None)
        if codigo is None:
            codigo = next((c for c, chaves in COLUNAS if any(k in n for k in chaves)), None)
        if codigo and codigo not in renomear.values():
            renomear[col] = codigo
        else:
            nao_mapeadas.append(col)
    return df.rename(columns=renomear), nao_mapeadas


# Data/hora do commit do protocolo (Parte 1) no GitHub. Duas respostas são anteriores a ele e foram
# mantidas (ver desvio 3 em metodologia_desvios.md).
PRE_REGISTRO = pd.Timestamp("2026-11-13 18:55:23")


def ler_carimbo(serie: pd.Series) -> pd.Series:
    """Lê "2026/11/13 3:41:45 PM GMT-3" (Forms em inglês) ou "13/11/2026 15:41:45" (pt-BR), em horário de Brasília."""
    s = serie.astype(str).str.replace(r"\s*GMT[-+]\d+$", "", regex=True)
    t = pd.to_datetime(s, format="%Y/%m/%d %I:%M:%S %p", errors="coerce")
    t = t.fillna(pd.to_datetime(s, format="%d/%m/%Y %H:%M:%S", errors="coerce"))
    return t.fillna(pd.to_datetime(s, format="ISO8601", errors="coerce"))


NUMEROS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6,
           "sete": 7, "oito": 8, "nove": 9, "dez": 10}


def ler_anos(v) -> float:
    """A2 veio como texto livre ("2 anos e 8 mêses", "dois anos", "Menos de 1 ano", "4 anos e meio")."""
    if pd.isna(v):
        return np.nan
    t = norm(v).replace(",", ".")
    if t.startswith("menos de 1"):
        return 0.5
    for palavra, n in NUMEROS.items():
        t = re.sub(rf"\b{palavra}\b", str(n), t)
    nums = re.findall(r"\d+(?:\.\d+)?", t)
    if not nums:
        return np.nan
    anos = float(nums[0])
    if "mes" in t and len(nums) > 1:
        anos += float(nums[1]) / 12
    elif "meio" in t:
        anos += 0.5
    return anos


def canonico(serie: pd.Series, escala: list[str], extra: dict | None = None) -> pd.Series:
    """Troca variações de grafia do formulário (sem acento, sem ponto) pelo rótulo do protocolo."""
    chave = lambda x: norm(x).replace(".", "")
    mapa = {chave(o): o for o in escala}
    mapa.update(extra or {})
    return serie.map(lambda v: mapa.get(chave(v), str(v).strip()) if pd.notna(v) else np.nan)


def faixa_experiencia(anos: pd.Series) -> pd.Series:
    return pd.cut(anos, bins=[-0.01, 1.999, 4.999, 9.999, np.inf], labels=FAIXAS)


# ---------------------------------------------------------------------------
# 2. Preparação e limpeza
# ---------------------------------------------------------------------------

def preparar(bruto: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Mapeia colunas, cria variáveis numéricas e os escores dos construtos."""
    df, nao_mapeadas = mapear_colunas(bruto.copy())
    df.insert(0, "id", np.arange(1, len(df) + 1))
    for col in ["T0", "A1", "A2", "A4", "A5", "A6", "A7", "B5", "A8", "B1", "B2", "B3", "B4",
                "C11", "D1", "D2", *LIKERT_COLS]:
        if col not in df.columns:
            df[col] = np.nan
    df["ts"] = ler_carimbo(df["ts"])

    # O export não traz a pergunta T0: o termo foi exibido no formulário, mas sem aceite obrigatório
    # registrado. Sem a coluna, o envio voluntário é tratado como consentimento (ver desvio 4).
    if df["T0"].notna().any():
        df["consentiu"] = df["T0"].map(lambda v: norm(v).startswith("li e concordo") if pd.notna(v) else False)
    else:
        df["consentiu"] = True
    df["profissional"] = df["A1"].map(lambda v: norm(v) == "sim" if pd.notna(v) else False)
    df["aluno_turma"] = df["A8"].map(lambda v: norm(v) == "sim" if pd.notna(v) else False)
    df["usa_ia"] = df["B1"].map(lambda v: norm(v) == "sim" if pd.notna(v) else False)

    df["A4"] = canonico(df["A4"], ESCALA_A4)
    df["A5"] = canonico(df["A5"], ESCALA_A5 + ["Não sei"])
    df["B5"] = canonico(df["B5"], ["Sim, permite o uso", "Sim, restringe ou proíbe o uso", "Não há política", "Não sei"],
                        {"nao tem politica": "Não há política"})
    df["B2"] = canonico(df["B2"], ESCALA_B2)
    df["C11"] = canonico(df["C11"], ESCALA_C11)
    df["A6"] = canonico(df["A6"], ["Empresa de produto de software", "Consultoria/ serviços de TI", "Startup",
                                   "Setor público", "Empresa de outro setor (TI interna)"])
    df["A7"] = canonico(df["A7"], ["Back-end", "Front-end", "Full stack", "QA / Testes", "Dados / Engenharia de dados"],
                        {"backend": "Back-end", "frontend": "Front-end", "fullstack": "Full stack"})
    df["anos"] = df["A2"].map(ler_anos)
    df["faixa"] = faixa_experiencia(df["anos"])
    df["nivel_n"] = _ordinal(df["A4"], ESCALA_A4)
    df["porte_n"] = _ordinal(df["A5"], ESCALA_A5)
    df["freq_n"] = _ordinal(df["B2"], ESCALA_B2)
    df["revisao_n"] = _ordinal(df["C11"], ESCALA_C11)

    for c in LIKERT_COLS:
        df[c + "_n"] = _ordinal(df[c], LIKERT)
    for cod, info in CONSTRUTOS.items():
        cols = []
        for item in info["itens"]:
            v = df[item + "_n"]
            df[item + "_r"] = 6 - v if item in info["invertidos"] else v
            cols.append(item + "_r")
        df[cod] = df[cols].median(axis=1, skipna=False)
    return df, nao_mapeadas


MOTIVOS = [
    ("Sem consentimento", "Não concordou com o termo (T0)"),
    ("Fora da população", "Não atua profissionalmente com desenvolvimento no Brasil (A1)"),
    ("Aluno da disciplina", "Matriculado na disciplina — excluído pelo protocolo (A8)"),
    ("Falhou na atenção", "Não marcou “Discordo totalmente” no item de atenção (C7)"),
    ("Resposta em linha reta", "Mesma opção em todas as linhas da grade Likert"),
    ("Duplicata", "Respostas idênticas a outra enviada menos de 5 minutos antes"),
]


def limpar(df: pd.DataFrame) -> pd.DataFrame:
    """Aplica os critérios de descarte do protocolo, na ordem, e registra o 1º motivo."""
    df = df.copy()
    df["motivo_descarte"] = None

    def marcar(mask, motivo):
        alvo = mask & df["motivo_descarte"].isna()
        df.loc[alvo, "motivo_descarte"] = motivo

    marcar(~df["consentiu"], MOTIVOS[0][0])
    marcar(~df["profissional"], MOTIVOS[1][0])
    marcar(df["aluno_turma"], MOTIVOS[2][0])
    usuario = df["usa_ia"]
    marcar(usuario & (df["C7_n"] != 1), MOTIVOS[3][0])
    grade = df[[c + "_n" for c in LIKERT_COLS]]
    marcar(usuario & grade.notna().all(axis=1) & (grade.nunique(axis=1) == 1), MOTIVOS[4][0])

    conteudo = [c for c in df.columns if c in ["T0", "A1", "A2", "A4", "A5", "A6", "A7", "B5", "A8",
                                               "B1", "B2", "B3", "B4", "C11", "D1", "D2", *LIKERT_COLS]]
    chave = df[conteudo].astype(object).where(df[conteudo].notna(), "").astype(str).agg("|".join, axis=1)
    dup = pd.Series(False, index=df.index)
    for _, grupo in df.assign(_k=chave).sort_values("ts").groupby("_k"):
        if len(grupo) > 1:
            dif = grupo["ts"].diff().dt.total_seconds()
            dup.loc[grupo.index[(dif < 300).fillna(False).to_numpy()]] = True
    marcar(dup, MOTIVOS[5][0])

    df["valida"] = df["motivo_descarte"].isna()
    return df


# ---------------------------------------------------------------------------
# 3. Estatística
# ---------------------------------------------------------------------------

def margem_erro(n: int, p: float = 0.5, z: float = 1.96) -> float:
    """e = z * sqrt(p(1-p)/n), em proporção (0–1)."""
    return z * math.sqrt(p * (1 - p) / n) if n > 0 else float("nan")


def proporcoes(serie_bool_ou_cat: pd.Series, n: int | None = None) -> pd.DataFrame:
    s = serie_bool_ou_cat.dropna()
    n = n or len(s)
    cont = s.value_counts()
    out = pd.DataFrame({"n": cont, "%": cont / n})
    out["margem (±)"] = [margem_erro(n, p) for p in out["%"]]
    return out


def explodir_multipla(serie: pd.Series) -> pd.DataFrame:
    """Conta opções de perguntas de caixa de seleção (separadas por vírgula)."""
    s = serie.dropna()
    n = len(s)
    itens = s.str.split(r";|,\s*(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ])", regex=True).explode().str.strip()
    cont = itens.value_counts()
    out = pd.DataFrame({"n": cont, "%": cont / n})
    out["margem (±)"] = [margem_erro(n, p) for p in out["%"]]
    return out


def holm(pvals: list[float]) -> list[float]:
    m = len(pvals)
    ordem = np.argsort(pvals)
    ajust = np.empty(m)
    acumulado = 0.0
    for rank, i in enumerate(ordem):
        acumulado = max(acumulado, min(1.0, (m - rank) * pvals[i]))
        ajust[i] = acumulado
    return list(ajust)


def cronbach(itens: pd.DataFrame) -> dict:
    x = itens.dropna()
    k = x.shape[1]
    if len(x) < 3 or k < 2:
        return {"alfa": float("nan"), "n": len(x), "itens": pd.DataFrame()}
    var_itens = x.var(ddof=1)
    var_total = x.sum(axis=1).var(ddof=1)
    alfa = k / (k - 1) * (1 - var_itens.sum() / var_total) if var_total > 0 else float("nan")
    linhas = []
    for c in x.columns:
        resto = x.drop(columns=c)
        r_it = x[c].corr(resto.sum(axis=1))
        if resto.shape[1] >= 2:
            vt = resto.sum(axis=1).var(ddof=1)
            a_sem = (resto.shape[1] / (resto.shape[1] - 1)) * (1 - resto.var(ddof=1).sum() / vt) if vt > 0 else np.nan
        else:
            a_sem = np.nan
        linhas.append({"item": c.replace("_r", ""), "correlação item-total": r_it, "alfa se removido": a_sem})
    return {"alfa": alfa, "n": len(x), "itens": pd.DataFrame(linhas)}


def kruskal(df: pd.DataFrame, valor: str, grupo: str) -> dict:
    d = df[[valor, grupo]].dropna()
    grupos = [g[valor].to_numpy() for _, g in d.groupby(grupo, observed=True) if len(g) > 0]
    if len(grupos) < 2:
        return {"ok": False}
    h, p = stats.kruskal(*grupos)
    n = len(d)
    return {"ok": True, "H": h, "gl": len(grupos) - 1, "p": p, "n": n,
            "epsilon2": h / (n - 1), "dunn": dunn(d, valor, grupo)}


def dunn(d: pd.DataFrame, valor: str, grupo: str) -> pd.DataFrame:
    n = len(d)
    postos = d[valor].rank()
    _, cont = np.unique(d[valor], return_counts=True)
    empate = (cont ** 3 - cont).sum() / (12 * (n - 1))
    medias = postos.groupby(d[grupo], observed=True).mean()
    tam = d.groupby(grupo, observed=True).size()
    linhas = []
    for a, b in itertools.combinations(medias.index, 2):
        se = math.sqrt((n * (n + 1) / 12 - empate) * (1 / tam[a] + 1 / tam[b]))
        z = (medias[a] - medias[b]) / se if se > 0 else 0.0
        linhas.append({"comparação": f"{a} × {b}", "z": z, "p": 2 * stats.norm.sf(abs(z))})
    out = pd.DataFrame(linhas)
    if len(out):
        out["p (Holm)"] = holm(out["p"].tolist())
    return out


def spearman(df: pd.DataFrame, x: str, y: str) -> dict:
    d = df[[x, y]].dropna()
    if len(d) < 3:
        return {"ok": False}
    rho, p = stats.spearmanr(d[x], d[y])
    return {"ok": True, "rho": rho, "p": p, "n": len(d)}


def qui_quadrado(df: pd.DataFrame, linha: str, coluna: str) -> dict:
    tab = pd.crosstab(df[linha], df[coluna])
    if tab.shape[0] < 2 or tab.shape[1] < 2:
        return {"ok": False, "tabela": tab}
    chi2, p, gl, esperado = stats.chi2_contingency(tab, correction=False)
    n = tab.to_numpy().sum()
    v = math.sqrt(chi2 / (n * (min(tab.shape) - 1)))
    return {"ok": True, "chi2": chi2, "gl": gl, "p": p, "n": int(n), "V": v, "tabela": tab,
            "esperado_min": float(esperado.min()), "pct_esperado_baixo": float((esperado < 5).mean())}


def fisher_2x2(tab: pd.DataFrame) -> dict:
    if tab.shape != (2, 2):
        return {"ok": False}
    odds, p = stats.fisher_exact(tab.to_numpy())
    return {"ok": True, "odds": odds, "p": p}


def mann_whitney(df: pd.DataFrame, valor: str, grupo_bool: str) -> dict:
    d = df[[valor, grupo_bool]].dropna()
    a = d.loc[d[grupo_bool].astype(bool), valor].to_numpy()
    b = d.loc[~d[grupo_bool].astype(bool), valor].to_numpy()
    if len(a) < 2 or len(b) < 2:
        return {"ok": False}
    u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
    n1, n2 = len(a), len(b)
    n = n1 + n2
    _, cont = np.unique(np.concatenate([a, b]), return_counts=True)
    sigma = math.sqrt(n1 * n2 / 12 * ((n + 1) - (cont ** 3 - cont).sum() / (n * (n - 1))))
    z = (u - n1 * n2 / 2) / sigma if sigma > 0 else 0.0
    return {"ok": True, "U": u, "p": p, "n1": n1, "n2": n2, "z": z,
            "r": abs(z) / math.sqrt(n), "cliff": 2 * u / (n1 * n2) - 1,
            "med1": float(np.median(a)), "med2": float(np.median(b))}


def cohen_kappa(a: pd.Series, b: pd.Series) -> float:
    d = pd.DataFrame({"a": a, "b": b}).dropna()
    if d.empty:
        return float("nan")
    cats = sorted(set(d["a"]) | set(d["b"]))
    po = (d["a"] == d["b"]).mean()
    pe = sum((d["a"] == c).mean() * (d["b"] == c).mean() for c in cats)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def fundir_faixas(df: pd.DataFrame, minimo: int = 10) -> tuple[pd.Series, list[str]]:
    """Funde faixas de experiência adjacentes com menos de `minimo` respondentes."""
    grupos = [[f] for f in FAIXAS]
    cont = df["faixa"].value_counts()
    tam = lambda g: int(sum(cont.get(f, 0) for f in g))
    notas = []
    while len(grupos) > 2 and min(tam(g) for g in grupos) < minimo:
        i = min(range(len(grupos)), key=lambda k: tam(grupos[k]))
        if i == 0:
            j = 1
        elif i == len(grupos) - 1:
            j = i - 1
        else:
            j = i - 1 if tam(grupos[i - 1]) <= tam(grupos[i + 1]) else i + 1
        a, b = sorted([i, j])
        notas.append(f"“{' / '.join(grupos[a])}” fundida com “{' / '.join(grupos[b])}” (n < {minimo})")
        grupos[a] = grupos[a] + grupos[b]
        del grupos[b]
    rotulo = {}
    for g in grupos:
        nome = " + ".join(g)
        for f in g:
            rotulo[f] = nome
    ordem = list(dict.fromkeys(rotulo[f] for f in FAIXAS))
    nova = df["faixa"].astype(str).map(rotulo)
    return pd.Categorical(nova, categories=ordem, ordered=True), notas
