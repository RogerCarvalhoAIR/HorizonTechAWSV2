

import io
import json
import sys
import time

import pandas as pd

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

sys.path.insert(0, "src/assistente")
import assistente_bedrock as ass  # noqa: E402

df_perguntas = pd.read_csv(io.BytesIO(ass.baixar("raw/perguntas_gabarito.csv").encode("utf-8")))

linhas = []
for _, linha in df_perguntas.iterrows():
    pid = linha["pergunta_id"]
    pergunta = linha["pergunta"]

    saida_ext, _ = ass.responder(pergunta, gerar=False)
    t0 = time.time()
    saida_gen, metricas = ass.responder(pergunta, gerar=True)
    lat_total = time.time() - t0

    def campo(saida, nome):
        for l in saida.splitlines():
            if l.startswith(f"{nome}: "):
                return l[len(nome) + 2:]
        return ""

    linha_saida = {
        "id": pid,
        "pergunta": pergunta,
        "doc_esperado": linha["doc_esperado"],
        "secao_esperada": linha["secao_esperada"],
        "extrativa": campo(saida_ext, "RESPOSTA"),
        "gerada": campo(saida_gen, "RESPOSTA"),
        "fonte": campo(saida_gen, "FONTE"),
        "score": campo(saida_gen, "SCORE"),
        "status": campo(saida_gen, "STATUS"),
        "latencia_s": round(metricas["latencia_s"], 3),
        "tokens_entrada": metricas["tokens_entrada"],
        "tokens_saida": metricas["tokens_saida"],
        "custo_usd": metricas["custo_usd"],
        "latencia_total_s": round(lat_total, 3),
    }
    linhas.append(linha_saida)
    print("=" * 70)

with open("saida_parte4.json", "w", encoding="utf-8") as arq:
    json.dump(linhas, arq, ensure_ascii=False, indent=2)

print()
print("RESUMO")
print(f"{'ID':5} {'SCORE':>6} {'STATUS':>13} {'tok_in':>7} {'tok_out':>8} {'custo_usd':>10} {'lat_s':>7}")
for r in linhas:
    print(
        f"{r['id']:5} {r['score']:>6} {r['status']:>13} {r['tokens_entrada']:>7} "
        f"{r['tokens_saida']:>8} {r['custo_usd']:>10.8f} {r['latencia_s']:>7.3f}"
    )
print()
print(f"TOTAL custo usd: {sum(r['custo_usd'] for r in linhas):.8f}")
print(f"TOTAL tokens entrada: {sum(r['tokens_entrada'] for r in linhas)}")
print(f"TOTAL tokens saida: {sum(r['tokens_saida'] for r in linhas)}")
encontradas = [r for r in linhas if r["status"] == "encontrado"]
print(f"Chamadas ao modelo: {len(encontradas)}")
if encontradas:
    print(f"Latencia media (so com chamada): {sum(r['latencia_s'] for r in encontradas)/len(encontradas):.3f} s")
