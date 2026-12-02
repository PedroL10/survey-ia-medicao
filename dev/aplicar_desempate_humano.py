"""Aplica o desempate feito por um terceiro integrante (dados/desempate_integrante3.csv) em
dados/codificacao_abertas.csv: preenche a coluna `consenso` das divergências humano x humano
(substituindo qualquer valor anterior, inclusive o desempate provisório pela IA) e recalcula `final`.

A coluna `codificador_ia` não é alterada (verificação complementar).

    .venv\\Scripts\\python.exe dev\\aplicar_desempate_humano.py

Para testar com cópias dos arquivos em outra pasta: passe a pasta como argumento (ela deve ter dados/).
"""
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dashboard"))
import analise as an  # noqa: E402

CATEGORIAS = {
    "D1": ["Velocidade / ganho de tempo", "Tarefas repetitivas / automação", "Qualidade do código",
           "Aprendizado / ampliar conhecimento", "Apoio a planejamento e ideias"],
    "D2": ["Segurança / vazamento de dados", "Código incorreto / alucinação",
           "Falta de contexto / requisito mal entendido", "Confiança excessiva / aceitar sem revisar",
           "Dependência / perda de aprendizado", "Impacto no emprego", "Custo", "Nenhum problema percebido"],
}

arq_des = RAIZ / "dados" / "desempate_integrante3.csv"
arq_cod = RAIZ / "dados" / "codificacao_abertas.csv"
des = pd.read_csv(arq_des, dtype=str, encoding="utf-8")
cod = pd.read_csv(arq_cod, encoding="utf-8")
des["categoria_final"] = des["categoria_final"].fillna("").str.strip()
des["id"] = des["id"].astype(int)

div = cod[cod["codificador1"] != cod["codificador2"]]
esperadas = set(zip(div["id"], div["pergunta"]))
recebidas = set(zip(des["id"], des["pergunta"]))
if esperadas != recebidas:
    print(f"O arquivo de desempate deve ter exatamente as {len(esperadas)} divergências. "
          f"Faltando: {sorted(esperadas - recebidas)}; sobrando: {sorted(recebidas - esperadas)}. Nada foi alterado.")
    sys.exit(1)
vazias = des[des["categoria_final"] == ""]
if len(vazias):
    print(f"Ainda faltam {len(vazias)} linhas sem categoria_final (ids: {sorted(vazias['id'])}). Nada foi alterado.")
    sys.exit(1)
inval = des[[c not in CATEGORIAS[p] for p, c in zip(des["pergunta"], des["categoria_final"])]]
if len(inval):
    print("Categorias fora da lista (confira acentos, barras e espaços). Nada foi alterado:")
    print(inval[["id", "pergunta", "categoria_final"]].to_string(index=False))
    sys.exit(1)

escolha = des.set_index(["id", "pergunta"])["categoria_final"]
cod["consenso"] = cod["consenso"].astype("object")
cod["consenso"] = [escolha.get((i, p)) for i, p in zip(cod["id"], cod["pergunta"])]
cod["final"] = cod["consenso"].fillna(cod["codificador1"])
cod.to_csv(arq_cod, index=False, encoding="utf-8")

d = cod[cod["consenso"].notna()]
print(f"OK: desempate aplicado em {len(d)} divergências. "
      f"Kappa humano 1 x humano 2 = {an.cohen_kappa(cod['codificador1'], cod['codificador2']):.2f}")
print(f"Desempate = categoria do codificador 1 em {(d['consenso'] == d['codificador1']).sum()}, "
      f"do codificador 2 em {(d['consenso'] == d['codificador2']).sum()}, "
      f"outra em {((d['consenso'] != d['codificador1']) & (d['consenso'] != d['codificador2'])).sum()}.")
print(f"Coincidência do desempate com a IA: {(d['consenso'] == d['codificador_ia']).sum()} de {len(d)} (informativo).")
