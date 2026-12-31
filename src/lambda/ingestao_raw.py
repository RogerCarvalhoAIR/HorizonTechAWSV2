

import hashlib
import json
import os
import urllib.parse

import boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3")

BUCKET = os.environ.get("BUCKET", "horizontech-aws-roger")
PROCESSED = "raw/_processed/"


def _sha256(corpo: bytes) -> str:
    return hashlib.sha256(corpo).hexdigest()


def _chave_marcador(chave: str) -> str:
    return PROCESSED + chave.replace("/", "__") + ".json"


def _marcador_existe(chave_marcador: str) -> bool:
    """head_object devolve 404 quando o objeto nao existe. Nao precisa de
    s3:ListBucket (que o get_object exigiria para distinguir 403 de 404)."""
    try:
        s3.head_object(Bucket=BUCKET, Key=chave_marcador)
        return True
    except ClientError as erro:
        if erro.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
            return False
        raise


def lambda_handler(event, context):
    for registro in event["Records"]:
        chave = urllib.parse.unquote_plus(registro["s3"]["object"]["key"])

        if chave.startswith(PROCESSED):
            continue

        objeto = s3.get_object(Bucket=BUCKET, Key=chave)
        corpo = objeto["Body"].read()
        sha256 = _sha256(corpo)
        chave_marcador = _chave_marcador(chave)

        if _marcador_existe(chave_marcador):
            anterior = json.loads(
                s3.get_object(Bucket=BUCKET, Key=chave_marcador)["Body"].read().decode("utf-8")
            )
            if anterior.get("sha256") == sha256:
                print(
                    "INFO ja processado (idempotencia preservada): "
                    f"chave={chave} sha256={sha256}"
                )
                continue

        marcador = {
            "chave": chave,
            "tamanho": len(corpo),
            "modificado": str(objeto["LastModified"]),
            "sha256": sha256,
            "evento_em": registro.get("eventTime"),
        }
        s3.put_object(
            Bucket=BUCKET,
            Key=chave_marcador,
            Body=json.dumps(marcador, ensure_ascii=False, indent=2).encode("utf-8"),
        )

        print(
            "INFO arquivo processado no evento S3: "
            f"chave={chave} tamanho_bytes={len(corpo)} "
            f"ultima_modificacao={objeto['LastModified']} sha256={sha256}"
        )
        print(f"INFO marcador gravado em {chave_marcador}")

    return {"ok": True}
