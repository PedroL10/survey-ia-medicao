"""Dashboard do survey — Uso de assistentes de IA e produtividade percebida.

Executar:  streamlit run dashboard/app.py
Fonte de dados (em ordem de prioridade):
  1. arquivo enviado pela barra lateral;
  2. URL CSV da planilha publicada (variável de ambiente SURVEY_CSV_URL ou st.secrets["SURVEY_CSV_URL"]);
  3. dados/respostas.csv (export bruto do Google Forms/Planilhas).
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import analise as an

RAIZ = Path(__file__).resolve().parent.parent
ARQ_PADRAO = RAIZ / "dados" / "respostas.csv"
ARQ_CODIFICACAO = RAIZ / "dados" / "codificacao_abertas.csv"
ARQ_DESVIOS = Path(__file__).resolve().parent / "metodologia_desvios.md"

AZUL, LARANJA, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
DIVERGENTE = ["#c23a39", "#f0a19f", "#cfcdc6", "#86b6ef", "#1c5cab"]  # DT, D, N, C, CT
ALFA = 0.05

st.set_page_config(page_title="Survey · Assistentes de IA", page_icon="📊", layout="wide")


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------
@st.cache_data(ttl=300, show_spinner="Lendo respostas…")
def ler_csv(origem) -> pd.DataFrame:
    return pd.read_csv(origem, dtype=str, keep_default_na=True)


def url_configurada() -> str | None:
    if os.environ.get("SURVEY_CSV_URL"):
        return os.environ["SURVEY_CSV_URL"]
    try:
        return st.secrets.get("SURVEY_CSV_URL")
    except Exception:
        return None


st.sidebar.title("📊 Survey · IA no desenvolvimento")
enviado = st.sidebar.file_uploader("Export do formulário (CSV)", type="csv")
url = url_configurada()
if enviado is not None:
    bruto, fonte = ler_csv(enviado), f"arquivo enviado ({enviado.name})"
elif url:
    bruto, fonte = ler_csv(url), "planilha de respostas (link CSV publicado)"
elif ARQ_PADRAO.exists():
    bruto, fonte = ler_csv(ARQ_PADRAO), f"{ARQ_PADRAO.relative_to(RAIZ)}"
else:
    st.title("Survey · Assistentes de IA no desenvolvimento de software")
    st.info("Nenhum dado encontrado. Envie o CSV exportado do formulário pela barra lateral, "
            "configure `SURVEY_CSV_URL` ou coloque o export em `dados/respostas.csv`.")
    st.stop()

dados, nao_mapeadas = an.preparar(bruto)
dados = an.limpar(dados)
validos_todos = dados[dados["valida"]]

# ---------------------------------------------------------------------------
# Filtros por segmento
# ---------------------------------------------------------------------------
st.sidebar.caption(f"Fonte: {fonte} · {len(bruto)} linhas · atualizado em cache a cada 5 min")
if st.sidebar.button("🔄 Recarregar dados"):
    st.cache_data.clear()
    st.rerun()

st.sidebar.header("Filtros")


def filtro(rotulo, coluna, ordem=None):
    opcoes = [o for o in (ordem or sorted(validos_todos[coluna].dropna().astype(str).unique()))
              if o in set(validos_todos[coluna].dropna().astype(str))]
    escolha = st.sidebar.multiselect(rotulo, opcoes, placeholder="Todos")
    return (coluna, escolha)


filtros = [
    filtro("Tempo de experiência", "faixa", an.FAIXAS),
    filtro("Nível", "A4", an.ESCALA_A4),
    filtro("Porte da empresa", "A5", an.ESCALA_A5 + ["Não sei"]),
    filtro("Tipo de empresa", "A6"),
    filtro("Área de atuação", "A7"),
    filtro("Política de IA da empresa", "B5"),
]
validos = validos_todos.copy()
for col, escolha in filtros:
    if escolha:
        validos = validos[validos[col].astype(str).isin(escolha)]
filtrado = len(validos) < len(validos_todos)
usuarios = validos[validos["usa_ia"]]
if filtrado:
    st.sidebar.warning(f"Filtro ativo: {len(validos)} de {len(validos_todos)} respostas válidas. "
                       "Testes e margens de erro são recalculados para o subconjunto.")

# ---------------------------------------------------------------------------
# Helpers de exibição
# ---------------------------------------------------------------------------
pct = lambda x: f"{100 * x:.1f}%".replace(".", ",")
pp_ = lambda x: "± " + f"{100 * x:.1f}".replace(".", ",") + " p.p."


def fmt_p(p):
    return "< 0,001" if p < 0.001 else f"{p:.3f}".replace(".", ",")


def num(x, d=2):
    return f"{x:.{d}f}".replace(".", ",")


def mag_r(r):
    r = abs(r)
    return "desprezível" if r < .1 else "pequeno" if r < .3 else "médio" if r < .5 else "grande"


def mag_eps(e):
    return "desprezível" if e < .01 else "pequeno" if e < .08 else "médio" if e < .26 else "grande"


def mag_v(v, gl):
    lim = {1: (.1, .3, .5), 2: (.07, .21, .35), 3: (.06, .17, .29)}.get(min(gl, 3))
    return "desprezível" if v < lim[0] else "pequeno" if v < lim[1] else "médio" if v < lim[2] else "grande"


def tabela_pct(df: pd.DataFrame, titulo_idx: str):
    out = df.copy()
    out.index.name = titulo_idx
    out["%"] = out["%"].map(pct)
    out["margem (±)"] = out["margem (±)"].map(pp_)
    st.dataframe(out, width="stretch")


def barras_h(df: pd.DataFrame, titulo: str, cor=AZUL):
    d = df.reset_index()
    d.columns = ["categoria", *d.columns[1:]]
    d["rotulo"] = [f"{pct(p)} (n={n})" for p, n in zip(d["%"], d["n"])]
    fig = go.Figure(go.Bar(
        y=d["categoria"], x=d["%"] * 100, orientation="h", marker_color=cor,
        error_x=dict(type="data", array=d["margem (±)"] * 100, color="#7b8794", thickness=1.2, width=3),
        hovertemplate="%{y}<br>%{x:.1f}% ± %{error_x.array:.1f} p.p.<extra></extra>"))
    fig.add_trace(go.Scatter(y=d["categoria"], x=(d["%"] + d["margem (±)"]) * 100 + 2, mode="text",
                             text=d["rotulo"], textposition="middle right", hoverinfo="skip",
                             textfont=dict(size=11, color="#3e4c59"), cliponaxis=False, showlegend=False))
    fig.update_layout(title=titulo, height=70 + 34 * len(d), margin=dict(l=10, r=60, t=40, b=10), showlegend=False,
                      xaxis=dict(title="% (traço = margem de erro 95%)", range=[0, 135], gridcolor="#eee", tickvals=[0, 25, 50, 75, 100]),
                      yaxis=dict(autorange="reversed"), plot_bgcolor="white", bargap=.35)
    st.plotly_chart(fig, width="stretch")


def cartao_teste(titulo, teste, estat, p, p_holm, efeito, interp, n, decisao_extra=""):
    sig = p_holm < ALFA
    with st.container(border=True):
        st.markdown(f"**{titulo}**")
        celulas = [("Teste", teste), ("Estatística", estat), ("p-valor", fmt_p(p)),
                   ("p-valor (Holm)", fmt_p(p_holm)), ("Tamanho de efeito", efeito),
                   ("n", str(n)), ("Margem de erro", pp_(an.margem_erro(n)))]
        st.markdown(
            '<div style="display:grid;grid-template-columns:repeat(7,auto);gap:4px 22px;margin:4px 0 8px">'
            + "".join(f'<div><div style="font-size:.78rem;opacity:.7">{r}</div>'
                      f'<div style="font-size:1.15rem;font-weight:600">{v}</div></div>'
                      for r, v in celulas) + "</div>", unsafe_allow_html=True)
        st.markdown(("✅ **Rejeita H0** " if sig else "⬜ **Não rejeita H0** ")
                    + f"(α = 0,05 após correção de Holm). Efeito {interp}. {decisao_extra}")


# ---------------------------------------------------------------------------
# Testes de hipótese (calculados uma vez; família corrigida por Holm)
# ---------------------------------------------------------------------------
faixa_teste, notas_fusao = an.fundir_faixas(usuarios)
usuarios = usuarios.assign(faixa_teste=faixa_teste,
                           permite=usuarios["B5"].astype(str).str.startswith("Sim, permite"))
validos_porte = validos[validos["A5"].isin(an.ESCALA_A5)].copy()
validos_porte["A5"] = pd.Categorical(validos_porte["A5"], an.ESCALA_A5, ordered=True)
validos_porte["Adoção de IA"] = validos_porte["usa_ia"].map({True: "Usa IA", False: "Não usa"})

R = {
    "H2": an.kruskal(usuarios, "PP", "faixa_teste"),
    "H3a": an.spearman(usuarios, "CF", "QL"),
    "H3b": an.spearman(usuarios, "CF", "revisao_n"),
    "H4a": an.qui_quadrado(validos_porte, "Adoção de IA", "A5"),
    "H4b": an.mann_whitney(usuarios, "PP", "permite"),
}
validas_h = [k for k, r in R.items() if r.get("ok")]
for k, ph in zip(validas_h, an.holm([R[k]["p"] for k in validas_h])):
    R[k]["p_holm"] = ph

# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
st.title("Uso de assistentes de IA e produtividade percebida")
st.caption("Survey com desenvolvedores de software que atuam no Brasil · Medição e Experimentação em ES · 2º/2026 · "
           "Pedro Luis Gonçalves, Gabriel Lucas Tinoco, Gabriel Tavares de Souza, Yan Araujo Resende")

abas = st.tabs(["👥 Perfil da amostra", "📶 Escalas Likert", "🔬 Questões de pesquisa",
                "🧪 Confiabilidade", "💬 Respostas abertas", "📝 Metodologia e desvios"])

# ---- 1. Perfil ---------------------------------------------------------------
with abas[0]:
    rec, desc = len(dados), int((~dados["valida"]).sum())
    c = st.columns(5)
    c[0].metric("Respostas recebidas", rec)
    c[1].metric("Descartadas", desc, help="Critérios definidos no protocolo (Parte 1)")
    c[2].metric("Válidas", len(validos_todos))
    c[3].metric("Válidas que usam IA", int(validos_todos["usa_ia"].sum()))
    c[4].metric("Margem de erro (n válido)", pp_(an.margem_erro(len(validos_todos))))
    if len(validos_todos) < 50:
        st.warning(f"Amostra válida abaixo do mínimo de 50 respostas exigido ({len(validos_todos)}).")

    col1, col2 = st.columns([1.05, 1])
    with col1:
        st.subheader("Respostas descartadas e motivo")
        cont = dados["motivo_descarte"].value_counts()
        tab = pd.DataFrame([{"Motivo": m, "Respostas": int(cont.get(m, 0)), "Critério": crit}
                            for m, crit in an.MOTIVOS])
        st.dataframe(tab, hide_index=True, width="stretch")
        st.caption("Cada resposta é contada uma única vez, pelo primeiro critério que a exclui, na ordem da tabela.")
        with st.expander("Ver respostas descartadas (sem dados pessoais)"):
            st.dataframe(dados.loc[~dados["valida"], ["id", "ts", "motivo_descarte"]]
                         .rename(columns={"ts": "data/hora", "motivo_descarte": "motivo"}),
                         hide_index=True, width="stretch")
    with col2:
        st.subheader("Funil de respostas")
        etapas = [("Recebidas", rec), ("Consentiram", int(dados["consentiu"].sum())),
                  ("Na população", int((dados["consentiu"] & dados["profissional"]).sum())),
                  ("Válidas", len(validos_todos)), ("Válidas e usam IA", int(validos_todos["usa_ia"].sum()))]
        fig = go.Figure(go.Funnel(y=[e for e, _ in etapas], x=[v for _, v in etapas], marker_color=AZUL,
                                  textinfo="value+percent initial"))
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, width="stretch")

    st.subheader("Coleta ao longo do tempo")
    por_dia = dados.dropna(subset=["ts"]).assign(dia=lambda d: d["ts"].dt.date).groupby("dia").size()
    fig = go.Figure(go.Bar(x=por_dia.index, y=por_dia.values, marker_color=AZUL,
                           hovertemplate="%{x}<br>%{y} respostas<extra></extra>"))
    fig.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white", showlegend=False,
                      yaxis=dict(title="respostas no dia", gridcolor="#eee"))
    st.plotly_chart(fig, width="stretch")
    if dados["ts"].notna().any():
        st.caption(f"Primeira resposta: {dados['ts'].min():%d/%m/%Y %H:%M} · última: {dados['ts'].max():%d/%m/%Y %H:%M}")

    st.subheader("Perfil das respostas válidas" + (" (filtradas)" if filtrado else ""))
    g1, g2 = st.columns(2)
    with g1:
        barras_h(an.proporcoes(validos["faixa"].astype(str).replace("nan", np.nan))
                 .reindex([f for f in an.FAIXAS if f in set(validos["faixa"].astype(str))]), "Tempo de experiência")
        barras_h(an.proporcoes(validos["A5"]).reindex(
            [o for o in an.ESCALA_A5 + ["Não sei"] if o in set(validos["A5"])]), "Porte da empresa")
        barras_h(an.proporcoes(validos["B5"]), "Política de IA da empresa")
    with g2:
        barras_h(an.proporcoes(validos["A4"]).reindex([o for o in an.ESCALA_A4 if o in set(validos["A4"])]), "Nível")
        barras_h(an.proporcoes(validos["A6"]), "Tipo de empresa")
        barras_h(an.proporcoes(validos["A7"]), "Área de atuação")
    if validos["anos"].notna().any():
        a = validos["anos"]
        st.caption(f"Anos de experiência (A2, escala de razão): média {num(a.mean(), 1)} · desvio padrão "
                   f"{num(a.std(), 1)} · mediana {num(a.median(), 1)} · mín. {a.min():.0f} · máx. {a.max():.0f}")

# ---- 2. Likert -----------------------------------------------------------------
with abas[1]:
    st.subheader("Itens em escala Likert — barras divergentes")
    st.caption(f"Respondentes que usam IA: n = {len(usuarios)}. À esquerda, discordância; à direita, concordância; "
               "o neutro fica dividido ao meio sobre o eixo. Itens marcados com (R) são invertidos: aparecem aqui "
               "como foram respondidos e são recodificados (6 − x) apenas no cálculo dos escores.")
    agrupar = st.radio("Agrupar por", ["Construto", "Ordem do protocolo"], horizontal=True)
    ordem = [i for c in an.CONSTRUTOS.values() for i in c["itens"]] if agrupar == "Construto" else list(an.ITENS)
    linhas = []
    for item in ordem:
        v = usuarios[item + "_n"].dropna()
        n = len(v)
        if n == 0:
            continue
        p = [(v == k).mean() * 100 for k in range(1, 6)]
        constr = next(k for k, c in an.CONSTRUTOS.items() if item in c["itens"])
        inv = " (R)" if item in an.CONSTRUTOS[constr]["invertidos"] else ""
        linhas.append({"rotulo": f"[{constr}] {item}{inv} · {an.ITENS[item]}", "p": p, "n": n,
                       "mediana": v.median()})
    nomes = an.LIKERT
    ys = [l["rotulo"] for l in linhas]
    fig = go.Figure()
    # barmode "relative": negativos empilham para a esquerda, positivos para a direita, na ordem dos traces
    for k, sinal, metade, mostrar in [(2, -1, True, True), (1, -1, False, True), (0, -1, False, True),
                                      (2, 1, True, False), (3, 1, False, True), (4, 1, False, True)]:
        reais = [l["p"][k] for l in linhas]
        xs = [sinal * (v / 2 if metade else v) for v in reais]
        fig.add_trace(go.Bar(
            y=ys, x=xs, orientation="h", marker_color=DIVERGENTE[k], name=nomes[k], legendgroup=nomes[k],
            showlegend=mostrar, legendrank=k, customdata=reais,
            text=[f"{v:.0f}%" if v >= 8 and not metade else "" for v in reais], textposition="inside",
            insidetextanchor="middle", textfont=dict(color="white" if k in (0, 4) else "#1f2933", size=11),
            hovertemplate="%{y}<br>" + nomes[k] + ": %{customdata:.1f}%<extra></extra>"))
    fig.update_layout(barmode="relative", height=110 + 44 * len(linhas), plot_bgcolor="white",
                      margin=dict(l=10, r=10, t=10, b=10), showlegend=False,
                      xaxis=dict(title="% dos respondentes", range=[-100, 100], zeroline=True, zerolinecolor="#555",
                                 tickvals=[-100, -75, -50, -25, 0, 25, 50, 75, 100],
                                 ticktext=["100", "75", "50", "25", "0", "25", "50", "75", "100"], gridcolor="#eee"),
                      yaxis=dict(autorange="reversed"), bargap=.3)
    st.markdown(" &nbsp;&nbsp; ".join(
        f'<span style="display:inline-block;width:12px;height:12px;border-radius:2px;background:{c};'
        f'vertical-align:-1px"></span> {n}' for n, c in zip(nomes, DIVERGENTE)), unsafe_allow_html=True)
    st.plotly_chart(fig, width="stretch")
    with st.expander("Tabela de frequências"):
        t = pd.DataFrame([{"item": l["rotulo"], "n": l["n"], **{nm: f"{p:.1f}%" for nm, p in zip(nomes, l["p"])},
                           "mediana": l["mediana"]} for l in linhas])
        st.dataframe(t, hide_index=True, width="stretch")
    c11 = an.proporcoes(usuarios["C11"]).reindex([o for o in an.ESCALA_C11 if o in set(usuarios["C11"])])
    barras_h(c11, "C11 · Frequência com que revisa linha a linha o código gerado")

# ---- 3. Questões de pesquisa ------------------------------------------------------
with abas[2]:
    st.subheader("Resumo dos testes (família corrigida por Holm-Bonferroni)")
    resumo = []
    desc_h = {"H2": ("QP2", "PP difere entre faixas de experiência", "Kruskal-Wallis", "ε²", "epsilon2"),
              "H3a": ("QP3", "Confiança × Qualidade percebida", "Spearman", "ρ", "rho"),
              "H3b": ("QP3", "Confiança × Frequência de revisão", "Spearman", "ρ", "rho"),
              "H4a": ("QP4", "Adoção × Porte da empresa", "χ² de independência", "V de Cramér", "V"),
              "H4b": ("QP4", "PP: política que permite × demais", "Mann-Whitney U", "r", "r")}
    for k, (qp, desc, teste, ef_nome, ef_chave) in desc_h.items():
        r = R[k]
        if not r.get("ok"):
            resumo.append({"QP": qp, "Hipótese": k, "Descrição": desc, "Teste": teste, "n": "—",
                           "p": "—", "p (Holm)": "—", "Efeito": "não testável (ver desvios)", "Decisão": "—"})
            continue
        n = r.get("n", r.get("n1", 0) + r.get("n2", 0))
        resumo.append({"QP": qp, "Hipótese": k, "Descrição": desc, "Teste": teste, "n": str(n),
                       "p": fmt_p(r["p"]), "p (Holm)": fmt_p(r["p_holm"]),
                       "Efeito": f"{ef_nome} = {num(r[ef_chave])}",
                       "Decisão": "Rejeita H0" if r["p_holm"] < ALFA else "Não rejeita H0"})
    st.dataframe(pd.DataFrame(resumo), hide_index=True, width="stretch")
    st.caption("Testes não paramétricos, porque as variáveis de percepção são ordinais. Escores de construto = mediana "
               "dos itens (com invertidos recodificados). Margem de erro: e = 1,96·√(p(1−p)/n), pior caso p = 0,5.")

    # QP1
    st.divider()
    st.header("QP1 · Como os desenvolvedores usam assistentes de IA?")
    st.caption("Questão descritiva: proporções com intervalo de confiança de 95%.")
    adocao = validos["usa_ia"].mean() if len(validos) else np.nan
    m = st.columns(3)
    m[0].metric("Usaram IA nos últimos 3 meses", pct(adocao) if len(validos) else "—",
                help="Base: todas as respostas válidas")
    m[1].metric("Margem de erro da adoção", pp_(an.margem_erro(len(validos), adocao)) if len(validos) else "—")
    m[2].metric("Uso diário ou mais frequente",
                pct((usuarios["freq_n"] >= 3).mean()) if len(usuarios) else "—", help="Base: usuários de IA")
    q1a, q1b = st.columns(2)
    with q1a:
        barras_h(an.proporcoes(usuarios["B2"]).reindex([o for o in an.ESCALA_B2 if o in set(usuarios["B2"])]),
                 "Frequência de uso (B2)")
        barras_h(an.explodir_multipla(usuarios["B3"]), "Ferramentas usadas (B3, múltipla escolha)")
    with q1b:
        barras_h(an.explodir_multipla(usuarios["B4"]), "Tarefas (B4, múltipla escolha)", cor=AQUA)
    st.caption("Em múltipla escolha, as porcentagens somam mais de 100% porque cada pessoa pode marcar várias opções.")

    # QP2
    st.divider()
    st.header("QP2 · A produtividade percebida varia com o tempo de experiência?")
    r = R["H2"]
    if notas_fusao:
        st.info("Faixas fundidas conforme o protocolo (mínimo de 10 por grupo): " + "; ".join(notas_fusao) + ".")
    if r.get("ok"):
        cartao_teste("H2 · Kruskal-Wallis: escore PP entre faixas de experiência", "Kruskal-Wallis",
                     f"H({r['gl']}) = {num(r['H'])}", r["p"], r["p_holm"], f"ε² = {num(r['epsilon2'], 3)}",
                     mag_eps(r["epsilon2"]), r["n"])
        g = usuarios.dropna(subset=["PP", "faixa_teste"])
        fig = px.box(g, x="faixa_teste", y="PP", points="all", color_discrete_sequence=[AZUL],
                     category_orders={"faixa_teste": list(usuarios["faixa_teste"].cat.categories)},
                     labels={"faixa_teste": "Tempo de experiência", "PP": "Escore de produtividade percebida (1–5)"})
        fig.update_traces(jitter=.35, pointpos=0, marker=dict(size=8, opacity=.55))
        med = g.groupby("faixa_teste", observed=True)["PP"].agg(["count", "median"])
        fig.update_layout(height=380, plot_bgcolor="white", margin=dict(l=10, r=10, t=10, b=10),
                          yaxis=dict(range=[0.8, 5.2], gridcolor="#eee"))
        c1, c2 = st.columns([1.6, 1])
        c1.plotly_chart(fig, width="stretch")
        with c2:
            st.markdown("**Mediana do escore PP por faixa**")
            st.dataframe(med.rename(columns={"count": "n", "median": "mediana"}).rename_axis("Faixa"), width="stretch")
            st.markdown("**Pós-teste de Dunn (Holm)**")
            d = r["dunn"].copy()
            d["z"] = d["z"].map(lambda x: num(x))
            d["p"] = d["p"].map(fmt_p)
            d["p (Holm)"] = d["p (Holm)"].map(fmt_p)
            st.dataframe(d, hide_index=True, width="stretch")
        s = an.spearman(usuarios, "anos", "PP")
        if s.get("ok"):
            st.markdown(f"**Complementar — Spearman entre anos de experiência (A2) e PP:** ρ = {num(s['rho'])}, "
                        f"p = {fmt_p(s['p'])}, n = {s['n']} (efeito {mag_r(s['rho'])}; análise exploratória, "
                        "fora da família corrigida).")
    else:
        st.warning("Dados insuficientes para o teste.")

    # QP3
    st.divider()
    st.header("QP3 · A confiança se associa à qualidade percebida e ao hábito de revisar?")
    for k, (x, y, rx, ry) in {"H3a": ("QL", "CF", "Qualidade percebida (QL)", "Confiança (CF)"),
                              "H3b": ("revisao_n", "CF", "Frequência de revisão (C11: 1 = nunca … 5 = sempre)",
                                      "Confiança (CF)")}.items():
        r = R[k]
        if not r.get("ok"):
            st.warning(f"{k}: dados insuficientes.")
            continue
        sentido = "positiva" if r["rho"] > 0 else "negativa"
        cartao_teste(f"{k} · Spearman: {ry} × {rx}", "Spearman", f"ρ = {num(r['rho'])}", r["p"], r["p_holm"],
                     f"ρ = {num(r['rho'])}", mag_r(r["rho"]), r["n"], f"Associação {sentido}.")
        g = usuarios.dropna(subset=[x, y])
        cont = g.groupby([x, y]).size().reset_index(name="n")
        fig = px.scatter(cont, x=x, y=y, size="n", size_max=34, color_discrete_sequence=[AZUL],
                         labels={x: rx, y: ry, "n": "respondentes"})
        fig.update_layout(height=320, plot_bgcolor="white", margin=dict(l=10, r=10, t=10, b=10),
                          xaxis=dict(range=[0.5, 5.5], dtick=1 if x == "revisao_n" else .5, gridcolor="#eee"),
                          yaxis=dict(range=[0.5, 5.5], dtick=.5, gridcolor="#eee"))
        st.plotly_chart(fig, width="stretch")
    st.caption("Escala ordinal: o tamanho da bolha indica quantas pessoas deram cada combinação de respostas.")

    # QP4
    st.divider()
    st.header("QP4 · Porte da empresa e política de IA se relacionam com adoção e produtividade?")
    r = R["H4a"]
    if r.get("ok"):
        extra = ""
        if r["pct_esperado_baixo"] > .2:
            col = validos_porte.assign(porte2=np.where(validos_porte["A5"].isin(["1 a 49", "50 a 499"]),
                                                        "Até 499", "500 ou mais"))
            f = an.fisher_2x2(pd.crosstab(col["Adoção de IA"], col["porte2"]))
            if f.get("ok"):
                extra = (f"⚠️ {pct(r['pct_esperado_baixo'])} das células têm frequência esperada < 5. "
                         f"Conforme o protocolo, também se aplicou o teste exato de Fisher com porte em 2 grupos "
                         f"(até 499 × 500 ou mais): p = {fmt_p(f['p'])}, razão de chances = {num(f['odds'])}.")
        cartao_teste("H4a · χ²: adoção de IA × porte da empresa", "χ²", f"χ²({r['gl']}) = {num(r['chi2'])}", r["p"],
                     r["p_holm"], f"V = {num(r['V'])}", mag_v(r["V"], r["gl"]), r["n"], extra)
        tab = r["tabela"]
        perc = (tab / tab.sum(axis=0) * 100)
        fig = go.Figure()
        for nome, cor in [("Usa IA", AZUL), ("Não usa", "#cfcdc6")]:
            if nome in perc.index:
                fig.add_trace(go.Bar(x=[str(c) for c in perc.columns], y=perc.loc[nome], name=nome, marker_color=cor,
                                     customdata=tab.loc[nome], text=[f"{v:.0f}%" for v in perc.loc[nome]],
                                     hovertemplate="%{x}<br>" + nome + ": %{y:.1f}% (n=%{customdata})<extra></extra>"))
        fig.update_layout(barmode="stack", height=320, plot_bgcolor="white", margin=dict(l=10, r=10, t=10, b=10),
                          yaxis=dict(title="% dentro do porte", gridcolor="#eee", range=[0, 108]), xaxis_title="Porte da empresa",
                          legend=dict(orientation="h", y=1.1), bargap=.4)
        c1, c2 = st.columns([1.6, 1])
        c1.plotly_chart(fig, width="stretch")
        c2.markdown("**Tabela de contingência (contagens)**")
        c2.dataframe(tab, width="stretch")
        c2.caption("Respostas “Não sei” no porte ficam fora deste teste.")
    else:
        st.warning("H4a não testável: todas as respostas válidas usam IA (a variável “adoção” não varia), "
                   "então a tabela de contingência tem uma única linha. Ver desvio na aba Metodologia.")
        st.dataframe(pd.crosstab(validos["usa_ia"].map({True: "Usa IA", False: "Não usa"}), validos["A5"]),
                     width="stretch")

    r = R["H4b"]
    if r.get("ok"):
        cartao_teste("H4b · Mann-Whitney: escore PP — empresa permite IA × demais situações", "Mann-Whitney",
                     f"U = {num(r['U'], 1)}", r["p"], r["p_holm"], f"r = {num(r['r'])} · δ = {num(r['cliff'])}",
                     mag_r(r["r"]), r["n1"] + r["n2"],
                     f"Medianas: permite = {num(r['med1'], 1)} (n={r['n1']}) · demais = {num(r['med2'], 1)} (n={r['n2']}).")
        g = usuarios.assign(grupo=np.where(usuarios["permite"], "Política permite IA", "Restringe / não há / não sabe"))
        fig = px.box(g.dropna(subset=["PP"]), x="grupo", y="PP", points="all", color="grupo",
                     color_discrete_sequence=[AZUL, LARANJA],
                     labels={"grupo": "", "PP": "Escore de produtividade percebida (1–5)"})
        fig.update_traces(jitter=.35, pointpos=0, marker=dict(size=8, opacity=.55), )
        fig.update_layout(height=340, plot_bgcolor="white", showlegend=False, margin=dict(l=10, r=10, t=10, b=10),
                          yaxis=dict(range=[0.8, 5.2], gridcolor="#eee"))
        st.plotly_chart(fig, width="stretch")
    else:
        st.warning("H4b não testável: menos de 2 respondentes no grupo “restringe / não há / não sabe”. "
                   "Ver desvio na aba Metodologia.")
        barras_h(an.proporcoes(usuarios["B5"]), "Política de IA da empresa (usuários)")

# ---- 4. Confiabilidade --------------------------------------------------------------
with abas[3]:
    st.subheader("Confiabilidade dos construtos (alfa de Cronbach)")
    st.caption("Referência: α ≥ 0,70 aceitável; 0,60–0,70 questionável; < 0,60 baixo. "
               "Itens invertidos já recodificados (6 − x).")
    cols = st.columns(3)
    for col, (cod, info) in zip(cols, an.CONSTRUTOS.items()):
        res = an.cronbach(usuarios[[i + "_r" for i in info["itens"]]])
        a = res["alfa"]
        selo = "✅ aceitável" if a >= .7 else "⚠️ questionável" if a >= .6 else "❌ baixo"
        with col.container(border=True):
            st.metric(f"{info['nome']} ({cod})", num(a) if not np.isnan(a) else "—",
                      help=f"{len(info['itens'])} itens · n = {res['n']}")
            st.markdown(f"{selo} · {len(info['itens'])} itens · n = {res['n']}")
            if not res["itens"].empty:
                t = res["itens"].copy()
                for c in ["correlação item-total", "alfa se removido"]:
                    t[c] = t[c].map(lambda x: num(x) if pd.notna(x) else "—")
                st.dataframe(t[["item", "correlação item-total", "alfa se removido"]],
                             hide_index=True, width="stretch")
    st.caption("“Alfa se removido” maior que o alfa do construto indica um item que reduz a consistência interna.")

# ---- 5. Abertas -------------------------------------------------------------------------
with abas[4]:
    st.subheader("Respostas abertas (D1 e D2)")
    if ARQ_CODIFICACAO.exists():
        cod = pd.read_csv(ARQ_CODIFICACAO)
        cod = cod[cod["id"].isin(validos["id"])]
        k = an.cohen_kappa(cod["codificador1"], cod["codificador2"])
        st.metric("Concordância entre codificadores (kappa de Cohen)", num(k) if not np.isnan(k) else "—",
                  help="Meta do protocolo: ≥ 0,60")
        st.warning("ALERTA: os codificadores 1 e 2 são integrantes do grupo e codificaram de forma independente. "
                   "As divergências entre eles (8 de 58 trechos) foram desempatadas por uma IA (Claude), e não por um "
                   "terceiro integrante, como previa o protocolo. A IA também codificou todos os trechos; o kappa "
                   "entre o codificador 1 e a IA é 0,84, igual ao kappa entre os dois humanos.")
        faltam = int(cod["codificador1"].isna().sum())
        if faltam:
            st.error(f"{faltam} trechos ainda sem codificador 1 (humano): o kappa acima usa só os trechos com os dois "
                     "codificadores. Preencha dados/codificar_aqui.csv e rode dev/juntar_codificacao.py.")
        for perg, titulo in [("D1", "Principal benefício"), ("D2", "Principal problema ou risco")]:
            s = cod.loc[cod["pergunta"] == perg, "final"]
            if len(s):
                barras_h(an.proporcoes(s), f"{perg} · {titulo} — categorias", cor=AQUA)
    else:
        st.info("Codificação temática ainda não carregada. Crie `dados/codificacao_abertas.csv` com as colunas "
                "`id, pergunta, codificador1, codificador2, final` (o `id` é o da tabela abaixo).")
    for perg, titulo in [("D1", "Principal benefício"), ("D2", "Principal problema ou risco")]:
        s = usuarios[["id", perg]].dropna()
        s = s[s[perg].astype(str).str.strip() != ""]
        with st.expander(f"{perg} · {titulo} — {len(s)} respostas ({pct(len(s) / max(len(usuarios), 1))} dos usuários)"):
            st.dataframe(s.rename(columns={perg: "resposta"}), hide_index=True, width="stretch")

# ---- 6. Metodologia e desvios ----------------------------------------------------------
with abas[5]:
    if ARQ_DESVIOS.exists():
        st.markdown(ARQ_DESVIOS.read_text(encoding="utf-8"))
    if nao_mapeadas:
        st.warning("Colunas do export não reconhecidas (verifique se o texto da pergunta mudou): "
                   + "; ".join(nao_mapeadas))
