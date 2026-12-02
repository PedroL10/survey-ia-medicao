"""Junta a codificação do segundo codificador HUMANO (dados/codificar_integrante2.csv) em
dados/codificacao_abertas.csv e calcula o kappa de Cohen entre os dois humanos.

Efeitos em dados/codificacao_abertas.csv:
  - codificador2  <- categoria do segundo integrante (substitui a coluna que era da IA);
  - codificador_ia <- a codificação anterior da IA, preservada como verificação complementar
                      (criada só na primeira execução; nunca é sobrescrita);
  - consenso      <- preencha à mão, nas linhas divergentes, a categoria acordada com o terceiro
                      integrante (é preservada nas próximas execuções);
  - final         <- consenso, quando preenchido; senão a categoria do codificador 1 (provisória
                      nas divergências ainda sem consenso).

Executar a partir da raiz do repositório:

    .venv\\Scripts\\python.exe dev\\juntar_codificacao_humana.py

Opção --desempate-ia: nas divergências humano x humano ainda sem consenso, a categoria da IA
(codificador_ia) é usada como desempate (preenche a coluna consenso).

Para testar com cópias dos arquivos em outra pasta: passe a pasta como argumento (ela deve ter dados/).
"""
import sys
from pathlib import Path

import pandas as pd

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
DESEMPATE_IA = "--desempate-ia" in sys.argv
RAIZ = Path(ARGS[0]) if ARGS else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dashboard"))
import analise as an  # noqa: E402

CATEGORIAS = {
    "D1": ["Velocidade / ganho de tempo", "Tarefas repetitivas / automação", "Qualidade do código",
           "Aprendizado / ampliar conhecimento", "Apoio a planejamento e ideias"],
    "D2": ["Segurança / vazamento de dados", "Código incorreto / alucinação",
           "Falta de contexto / requisito mal entendido", "Confiança excessiva / aceitar sem revisar",
           "Dependência / perda de aprendizado", "Impacto no emprego", "Custo", "Nenhum problema percebido"],
}

arq_int2 = RAIZ / "dados" / "codificar_integrante2.csv"
arq_cod = RAIZ / "dados" / "codificacao_abertas.csv"

int2 = pd.read_csv(arq_int2, dtype=str, encoding="utf-8")
cod = pd.read_csv(arq_cod, encoding="utf-8")
int2["categoria"] = int2["categoria"].fillna("").str.strip()
int2["id"] = int2["id"].astype(int)

vazias = int2[int2["categoria"] == ""]
if len(vazias):
    print(f"Ainda faltam {len(vazias)} linhas sem categoria em {arq_int2.name} "
          f"(ids: {sorted(set(vazias['id']))}). Nada foi alterado.")
    sys.exit(1)

invalidas = int2[[c not in CATEGORIAS[p] for p, c in zip(int2["pergunta"], int2["categoria"])]]
if len(invalidas):
    print("Categorias fora da lista (confira acentos, barras e espaços). Nada foi alterado:")
    print(invalidas[["id", "pergunta", "categoria"]].to_string(index=False))
    sys.exit(1)

humano2 = int2.set_index(["id", "pergunta"])["categoria"]
chaves = list(zip(cod["id"], cod["pergunta"]))
faltando = [k for k in chaves if k not in humano2.index]
if faltando:
    print(f"{len(faltando)} trechos de codificacao_abertas.csv não estão em {arq_int2.name}: {faltando}. "
          "Nada foi alterado.")
    sys.exit(1)

if "codificador_ia" not in cod.columns:  # preserva a codificação da IA uma única vez
    cod["codificador_ia"] = cod["codificador2"]
if "consenso" not in cod.columns:
    cod["consenso"] = pd.NA

cod["codificador2"] = [humano2[k] for k in chaves]
cod["consenso"] = cod["consenso"].astype("object")  # coluna vazia é lida como número
if DESEMPATE_IA:  # critério de desempate adotado: nas divergências humano x humano, vale a categoria da IA
    sem = cod["consenso"].isna() & (cod["codificador1"] != cod["codificador2"])
    cod.loc[sem, "consenso"] = cod.loc[sem, "codificador_ia"]
cod["final"] = cod["consenso"].fillna(cod["codificador1"])
cod = cod[["id", "pergunta", "codificador1", "codificador2", "consenso", "final", "codificador_ia"]]
cod.to_csv(arq_cod, index=False, encoding="utf-8")

div = cod[cod["codificador1"] != cod["codificador2"]]
sem_consenso = div[div["consenso"].isna()]
print(f"OK: {len(cod)} linhas. Kappa de Cohen (humano 1 x humano 2) = "
      f"{an.cohen_kappa(cod['codificador1'], cod['codificador2']):.2f}")
print(f"Kappa auxiliar (humano 1 x IA) = {an.cohen_kappa(cod['codificador1'], cod['codificador_ia']):.2f}")
print(f"Divergências humano x humano ({len(div)}); sem consenso ainda: {len(sem_consenso)}")
print(div[["id", "pergunta", "codificador1", "codificador2", "consenso"]].to_string(index=False))
if len(sem_consenso):
    print("\nPróximo passo: com o terceiro integrante, preencha a coluna 'consenso' dessas linhas em "
          "dados/codificacao_abertas.csv e rode o script de novo.")
