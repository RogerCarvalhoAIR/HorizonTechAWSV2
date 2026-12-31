

import io
import os
import tempfile

import boto3
import pandas as pd

BUCKET = "horizontech-aws-roger"
REGION = "us-east-1"
s3 = boto3.client("s3", region_name=REGION)


def baixar(chave: str) -> bytes:
    return s3.get_object(Bucket=BUCKET, Key=chave)["Body"].read()


def upload_local(df: pd.DataFrame, caminho_s3: str):
    caminho_local = os.path.join(tempfile.gettempdir(), "etl-upload.parquet")
    df.to_parquet(caminho_local, index=False)
    s3.upload_file(caminho_local, BUCKET, caminho_s3)
    os.remove(caminho_local)
    print(f"gravado: {caminho_s3} ({len(df)} linhas)")


def main():
    metadados = pd.read_csv(
        io.BytesIO(baixar("raw/metadados.csv")),
        dtype={"doc_id": str, "versao": str, "arquivo": str, "status": str},
    )
    metadados["vigencia_inicio"] = pd.to_datetime(metadados["vigencia_inicio"]).dt.date

    upload_local(metadados, "trusted/documentos/documentos.parquet")

    registros_chunks = []
    for _, linha in metadados.iterrows():
        doc_id = linha["doc_id"]
        status = str(linha["status"])
        texto = baixar(f"raw/{linha['arquivo']}").decode("utf-8")
        for bloco in texto.split("## ")[1:]:
            linhas = bloco.strip().split("\n")
            secao = linhas[0].strip()
            corpo = "\n".join(linhas[1:]).strip()
            registros_chunks.append(
                {"doc_id": doc_id, "secao": secao, "texto": corpo, "status": status}
            )

    df_chunks = pd.DataFrame(registros_chunks)
    print(f"total de chunks: {len(df_chunks)}")

    for st in sorted(df_chunks["status"].unique()):
        df_parcial = df_chunks[df_chunks["status"] == st]
        upload_local(df_parcial, f"trusted/chunks/status={st}/chunks.parquet")


if __name__ == "__main__":
    main()
