
import io
import sys

import pandas as pd

sys.path.insert(0, "src/assistente")
from assistente_bedrock import (  # noqa: E402
    CONST_THRESHOLD,
    PRECO_ENTRADA,
    PRECO_SAIDA,
    baixar,
    buscar,
    gerar_resposta,
)

df_perguntas = pd.read_csv(io.BytesIO(baixar("raw/perguntas_gabarito.csv").encode("utf-8")))

linhas = []
for _, p in df_perguntas.iterrows():
    top = buscar(p["pergunta"], k=1)[0]
    status = "encontrado" if top["score"] >= CONST_THRESHOLD else "nao_encontrado"
    registro = {
        "pergunta_id": p["pergunta_id"],
        "doc_esperado": str(p["doc_esperado"]),
        "doc_retornado": top["doc_id"],
        "secao_retornada": top["nome_secao"],
        "score": round(top["score"], 2),
        "status": status,
        "latencia_s": 0.0,
        "tokens_entrada": 0,
        "tokens_saida": 0,
        "custo_usd": 0.0,
        "resposta_gerada": "",
    }
    if status == "encontrado":
        texto, latencia, tok_in, tok_out = gerar_resposta(top["texto_secao"], p["pergunta"])
        registro.update(
            {
                "latencia_s": round(latencia, 2),
                "tokens_entrada": tok_in,
                "tokens_saida": tok_out,
                "custo_usd": round(tok_in * PRECO_ENTRADA + tok_out * PRECO_SAIDA, 6),
                "resposta_gerada": texto,
            }
        )
    linhas.append(registro)
    print(
        registro["pergunta_id"], registro["status"], registro["doc_retornado"],
        registro["score"], f"{registro['latencia_s']}s",
        f"{registro['tokens_entrada']}/{registro['tokens_saida']}",
        f"US$ {registro['custo_usd']:.6f}",
    )

df = pd.DataFrame(linhas)
df.to_csv("comparativo_bedrock.csv", index=False, encoding="utf-8")
print(f"\nlinhas: {len(df)} | latencia media (encontrados): "
      f"{df.loc[df['status']=='encontrado','latencia_s'].mean():.2f} s | "
      f"custo total: US$ {df['custo_usd'].sum():.6f}")
