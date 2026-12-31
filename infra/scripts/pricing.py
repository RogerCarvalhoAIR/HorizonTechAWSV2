

import json
import sys

import boto3

sys.stdout.reconfigure(encoding="utf-8")

cliente = boto3.client("pricing", region_name="us-east-1")
LOCAL = "US East (N. Virginia)"

PRECOS = {
    "s3_storage_gb_mes": 0.023,        
    "s3_put_1k": 0.005,                
    "s3_get_1k": 0.0004,               
    "s3_transfer_out_gb": 0.09,        
    "lambda_request": 0.0000002,       
    "lambda_gb_s": 0.0000166667,       
    "athena_tb": 5.00,                 
    "bedrock_in_1k": 0.00006,          
    "bedrock_out_1k": 0.00024,         
    "cw_logs_ingest_gb": 0.50,         
    "cw_logs_storage_gb_mes": 0.03,    
    "glue_crawler_dpu_h": 0.44,        
}

.
PREMISSAS = {
    "s3_gb_guardado": 0.05,           
    "s3_put_1k_mes": 1.0,             
    "s3_get_1k_mes": 5.0,             
    "s3_transfer_out_gb": 0.0,
    "lambda_invocacoes_mes": 10000,
    "lambda_duracao_s": 0.5,           
    "lambda_memoria_mb": 128,
    "athena_tb_mes": 0.0001,          
    "bedrock_chamadas_mes": 500,
    "bedrock_in_tokens": 170,
    "bedrock_out_tokens": 25,
    "cw_logs_gb_mes": 0.05,         
    "glue_crawler_vezes": 1,
}


def conferir_precos():
    """Reconsulta a Price List API e compara com os precos fixados."""
    por_usage = {}
    for svc in ("AmazonS3", "AWSLambda", "AmazonAthena", "AmazonBedrock",
                "AmazonCloudWatch", "AWSGlue"):
        for page in cliente.get_paginator("get_products").paginate(
            ServiceCode=svc,
            Filters=[{"Type": "TERM_MATCH", "Field": "location", "Value": LOCAL}],
            MaxResults=100,
        ):
            for item in page["PriceList"]:
                d = json.loads(item)
                a = d["product"]["attributes"]
                u = a.get("usagetype", "")
                for termo in d.get("terms", {}).get("OnDemand", {}).values():
                    for dim in termo.get("priceDimensions", {}).values():
                        preco = dim.get("pricePerUnit", {}).get("USD", "")
                        if preco:
                            por_usage.setdefault(u, set()).add(preco)

    esperado = {
        "s3_storage_gb_mes": ("TimedStorage-ByteHrs", "0.023"),
        "s3_put_1k": ("Requests-Tier1", "0.000005"),
        "s3_get_1k": ("Requests-Tier2", "0.0000004"),
        "lambda_request": ("Request", "0.0000002"),
        "lambda_gb_s": ("Lambda-GB-Second", "0.0000166667"),
        "athena_tb": ("USE1-DataScannedInTB", "5.00"),
        "bedrock_in_1k": ("USE1-NovaLite-input-tokens", "0.00006"),
        "bedrock_out_1k": ("USE1-NovaLite-output-tokens", "0.00024"),
        "cw_logs_ingest_gb": ("DataProcessing-Bytes", "0.50"),
        "cw_logs_storage_gb_mes": ("TimedStorage-ByteHrs", "0.03"),
        "glue_crawler_dpu_h": ("USE1-Crawler-DPU-Hour", "0.44"),
    }
    print("CONFERENCIA CONTRA A PRICE LIST API")
    for chave, (usage, alvo) in esperado.items():
        achou = any(
            abs(float(p) - float(alvo)) < 1e-12
            for u, ps in por_usage.items()
            if usage.lower() in u.lower()
            for p in ps
        )
        print(f"  {chave:24} esperado={alvo:<14} {'CONFIRMADO' if achou else 'revisar'}")


def estimar():
    p = PREMISSAS
    pr = PRECOS
    itens = []

    s3 = (p["s3_gb_guardado"] * pr["s3_storage_gb_mes"]
          + (p["s3_put_1k_mes"] / 1000) * pr["s3_put_1k"]
          + (p["s3_get_1k_mes"] / 1000) * pr["s3_get_1k"]
          + p["s3_transfer_out_gb"] * pr["s3_transfer_out_gb"])
    itens.append(("S3", s3))

    gb_s = p["lambda_invocacoes_mes"] * p["lambda_duracao_s"] * (p["lambda_memoria_mb"] / 1024)
    lam = p["lambda_invocacoes_mes"] * pr["lambda_request"] + gb_s * pr["lambda_gb_s"]
    itens.append(("Lambda", lam))

    itens.append(("Athena", p["athena_tb_mes"] * pr["athena_tb"]))

    tokens_in = p["bedrock_chamadas_mes"] * p["bedrock_in_tokens"] / 1000
    tokens_out = p["bedrock_chamadas_mes"] * p["bedrock_out_tokens"] / 1000
    bedrock = tokens_in * pr["bedrock_in_1k"] + tokens_out * pr["bedrock_out_1k"]
    itens.append(("Bedrock", bedrock))

    cw = p["cw_logs_gb_mes"] * pr["cw_logs_ingest_gb"] + p["cw_logs_gb_mes"] * pr["cw_logs_storage_gb_mes"]
    itens.append(("CloudWatch Logs", cw))

    itens.append(("Glue Crawler", p["glue_crawler_vezes"] * pr["glue_crawler_dpu_h"]))

    print("ESTIMATIVA MENSAL")
    total = 0.0
    for nome, custo in itens:
        total += custo
        print(f"  {nome:20} {custo:>12.6f} USD")
    print(f"  {'TOTAL':20} {total:>12.6f} USD")
    print(f"  Limite do programa: 5 USD/mes -> {'dentro' if total < 5 else 'estourou'}")
    return total


if __name__ == "__main__":
    if "--conferir" in sys.argv:
        conferir_precos()
    else:
        estimar()
