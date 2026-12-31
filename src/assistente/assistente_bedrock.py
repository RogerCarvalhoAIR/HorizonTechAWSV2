

import io
import time

import boto3
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

BUCKET = "horizontech-aws-roger"
REGION = "us-east-1"
# Modelo liberado na conta (Bedrock > Model access). Haiku 4.5 e Sonnet 4.6
# pedem formulario de use case; o Amazon Nova Lite funciona direto.
MODELO = "us.amazon.nova-lite-v1:0"

CONST_THRESHOLD = 0.29
CONST_MSG_NAO = "Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura."

# Preco publico do Nova Lite em us-east-1 (USD por 1K tokens).
PRECO_ENTRADA = 0.00006 / 1000
PRECO_SAIDA = 0.00024 / 1000

s3 = boto3.client("s3", region_name=REGION)
bedrock = boto3.client("bedrock-runtime", region_name=REGION)


def baixar(chave: str) -> str:
    return s3.get_object(Bucket=BUCKET, Key=chave)["Body"].read().decode("utf-8")


def carregar_corpus():
    df_meta = pd.read_csv(io.BytesIO(baixar("raw/metadados.csv").encode("utf-8")))
    registros = []
    for _, linha in df_meta.iterrows():
        texto = baixar(f"raw/{linha['arquivo']}")
        for bloco in texto.split("## ")[1:]:
            partes = bloco.strip().split("\n", 1)
            secao = partes[0].strip()
            corpo = partes[1].strip() if len(partes) > 1 else ""
            registros.append(
                {
                    "doc_id": linha["doc_id"],
                    "titulo": linha["titulo"],
                    "nome_secao": secao,
                    "status": str(linha["status"]),
                    "texto_secao": corpo,
                }
            )
    return pd.DataFrame(registros)


df_chunks = carregar_corpus()
vetorizador = TfidfVectorizer(lowercase=True, strip_accents="unicode")
matriz_chunks = vetorizador.fit_transform(df_chunks["texto_secao"])


def buscar(pergunta, k=3, apenas_vigentes=True):
    """Mesma busca do Desafio Bootcamp: TF-IDF + regra de vigencia.
    Nao alterada (exigencia da Parte 4)."""
    vetor = vetorizador.transform([pergunta])
    df_temp = df_chunks.copy()
    df_temp["score"] = cosine_similarity(vetor, matriz_chunks).flatten()
    if apenas_vigentes:
        df_temp = df_temp[df_temp["status"] == "vigente"]
    top = df_temp.sort_values("score", ascending=False).head(k)
    return top[["doc_id", "titulo", "nome_secao", "status", "score", "texto_secao"]].to_dict("records")


def gerar_resposta(trecho: str, pergunta: str):
    """Pede ao Bedrock que reescreva a resposta com base no trecho.
    Devolve (texto_gerado, latencia_s, tokens_entrada, tokens_saida)."""
    prompt = (
        "Voce e um assistente de RH. Responda a pergunta do usuario usando SOMENTE "
        "a informacao contida no trecho do documento. Escreva uma frase direta que "
        "responda a pergunta. Nao repita a pergunta. Nao invente numeros nem regras "
        "que nao estejam no trecho. Se o trecho nao responder a pergunta, escreva "
        "exatamente: nao encontrei no trecho.\n\n"
        f"Trecho:\n{trecho}\n\n"
        f"Pergunta: {pergunta}"
    )
    t0 = time.time()
    resposta = bedrock.converse(
        modelId=MODELO,
        system=[{"text": "Cite sempre o trecho. Nao invente numeros nem regras."}],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 200, "temperature": 0},
    )
    latencia = time.time() - t0
    uso = resposta.get("usage", {})
    texto = resposta["output"]["message"]["content"][0]["text"].strip()
    return texto, latencia, uso.get("inputTokens", 0), uso.get("outputTokens", 0)


def responder(pergunta, threshold=CONST_THRESHOLD, gerar=True):
    """gerar=False: versao extrativa (texto do chunk).
    gerar=True: versao gerada no Bedrock (so o campo RESPOSTA muda)."""
    top = buscar(pergunta, k=1)[0]
    latencia, tokens_entrada, tokens_saida = 0.0, 0, 0
    if top["score"] >= threshold:
        fonte = f"{top['doc_id']} | {top['titulo']} | Seção: {top['nome_secao']}"
        status = "encontrado"
        if gerar:
            texto_resposta, latencia, tokens_entrada, tokens_saida = gerar_resposta(
                top["texto_secao"], pergunta
            )
        else:
            texto_resposta = top["texto_secao"]
    else:
        fonte = "nenhuma"
        texto_resposta = CONST_MSG_NAO
        status = "nao_encontrado"

    saida = (
        f"PERGUNTA: {pergunta}\n"
        f"RESPOSTA: {texto_resposta}\n"
        f"FONTE: {fonte}\n"
        f"SCORE: {top['score']:.2f}\n"
        f"STATUS: {status}"
    )
    print(saida)
    return saida, {
        "latencia_s": latencia,
        "tokens_entrada": tokens_entrada,
        "tokens_saida": tokens_saida,
        "custo_usd": tokens_entrada * PRECO_ENTRADA + tokens_saida * PRECO_SAIDA,
    }


if __name__ == "__main__":
    df_perguntas = pd.read_csv(io.BytesIO(baixar("raw/perguntas_gabarito.csv").encode("utf-8")))
    for _, linha in df_perguntas.iterrows():
        print(f"--- {linha['pergunta_id']} extrativa ---")
        responder(linha["pergunta"], gerar=False)
        print()
        print(f"--- {linha['pergunta_id']} gerada ---")
        responder(linha["pergunta"], gerar=True)
        print()
