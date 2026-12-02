"""Copia a sua codificação (dados/codificar_aqui.csv, coluna minha_categoria) para
dados/codificacao_abertas.csv (coluna codificador1). A categoria final passa a ser a do
codificador humano. Executar a partir da raiz do repositório:

    .venv/bin/python dev/juntar_codificacao.py
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dashboard"))
import analise as an  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
aqui = pd.read_csv(RAIZ / "dados" / "codificar_aqui.csv")
cod = pd.read_csv(RAIZ / "dados" / "codificacao_abertas.csv")

vazias = aqui[aqui["minha_categoria"].isna() | (aqui["minha_categoria"].astype(str).str.strip() == "")]
if len(vazias):
    print(f"Ainda faltam {len(vazias)} linhas sem minha_categoria (ids: {vazias['id'].tolist()}). Nada foi alterado.")
    sys.exit(1)

humano = aqui.set_index(["id", "pergunta"])["minha_categoria"].str.strip()
cod["codificador1"] = [humano.get((i, p)) for i, p in zip(cod["id"], cod["pergunta"])]
cod["final"] = cod["codificador1"].fillna(cod["codificador2"])
cod.to_csv(RAIZ / "dados" / "codificacao_abertas.csv", index=False)

div = cod[cod["codificador1"] != cod["codificador2"]]
print(f"OK: {len(cod)} linhas. Kappa de Cohen = {an.cohen_kappa(cod['codificador1'], cod['codificador2']):.2f}")
print(f"Divergências ({len(div)}):")
print(div[["id", "pergunta", "codificador1", "codificador2"]].to_string(index=False))
