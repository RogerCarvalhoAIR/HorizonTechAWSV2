# Saídas — Desafio 1: do dado ao assistente na nuvem

Fellowship AWS AI FDE Foundations · Turma SEP26 · Fase 2 · Sprints 1 e 2 (Semanas 4 e 5)

Evidência em texto de cada Parte, na ordem das Partes.

- Conta AWS: 359115136300
- Região: us-east-1
- Bucket: `horizontech-aws-roger`
- Zonas: `raw/`, `trusted/`, `refined/`

---

## Parte 0: setup

### 0.1 Acesso à conta da AWS confirmado

```
$ aws sts get-caller-identity
{
    "UserId": "AROAVHHHODUWLOVQDVASD:roger.silva@fellowship.aircompany.ai",
    "Account": "359115136300",
    "Arn": "arn:aws:sts::359115136300:assumed-role/AWSReservedSSO_AlunoAdmin_ce4c901e1edcad68/roger.silva@fellowship.aircompany.ai"
}
```

O acesso é por SSO (`AWSReservedSSO_AlunoAdmin`), a conta-matriz da turma. Nenhuma chave de
acesso foi colocada no repositório; a execução local usa um usuário temporário
(`horizontech-cli`) com credenciais fora do git (`.env.aws`, ignorado).

### 0.2 Bucket e prefixos

| Item | Valor |
|---|---|
| Bucket | `horizontech-aws-roger` |
| Prefixo zona raw | `raw/` |
| Prefixo zona trusted | `trusted/` |
| Prefixo zona refined | `refined/` |

```
$ aws s3api head-bucket --bucket horizontech-aws-roger --region us-east-1
{
    "BucketArn": "arn:aws:s3:::horizontech-aws-roger",
    "BucketRegion": "us-east-1",
    "AccessPointAlias": false
}
```

### 0.3 Política IAM mínima da Role

Política: `horizontech-raw-ingestion-policy`
Role: `horizontech-raw-ingestion-role`

Texto da política (arquivo `infra/iam/horizontech-raw-ingestion-policy.json`, 4 statements):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "WriteLambdaLogs",
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:us-east-1:359115136300:log-group:/aws/lambda/horizontech-raw-ingestion:*"
    },
    {
      "Sid": "ReadRawObjects",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject"
      ],
      "Resource": "arn:aws:s3:::horizontech-aws-roger/raw/*"
    },
    {
      "Sid": "ListProcessedMarkers",
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::horizontech-aws-roger",
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "raw/_processed/*"
          ]
        }
      }
    },
    {
      "Sid": "WriteProcessedMarker",
      "Effect": "Allow",
      "Action": [
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::horizontech-aws-roger/raw/_processed/*"
    }
  ]
}
```

Trust policy da Role (estado final, mínimo):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

Durante o teste de acesso negado (0.4), a trust policy foi temporariamente ampliada
para liberar o `sts:AssumeRole` à conta (ver `infra/iam/trust-policy-com-teste-cloudshell.json`).
Depois do teste, voltei para o estado final acima.

#### Justificativa de cada permissão

| Permissão | Recurso | Por que é necessária |
|---|---|---|
| `logs:CreateLogStream` + `logs:PutLogEvents` | log group `/aws/lambda/horizontech-raw-ingestion:*` | A função Lambda registra em CloudWatch os metadados de cada arquivo recebido. Sem essas duas ações a função não consegue escrever o log. O ARN está preso ao log group da própria função. |
| `s3:GetObject` | `arn:aws:s3:::horizontech-aws-roger/raw/*` | A função lê o arquivo que chegou à zona raw: precisa do conteúdo para calcular o `sha256` e do cabeçalho para registrar nome, tamanho e data/hora. |
| `s3:ListBucket` | bucket `horizontech-aws-roger`, com condição `s3:prefix = raw/_processed/*` | A função precisa saber se o marcador de idempotência já existe. Sem essa permissão o S3 devolve 403 em vez de 404 para um objeto que não existe, e a função não distingue "não existe" de "sem permissão" — foi o que quebrou a primeira execução (ver 1.4). A condição limita a listagem ao prefixo dos marcadores. |
| `s3:PutObject` | `arn:aws:s3:::horizontech-aws-roger/raw/_processed/*` | A função grava um marcador por arquivo já processado em `raw/_processed/`. Quando o evento dispara de novo, ela testa o marcador: se já existe e o hash bate, não reprocessa. |

O que ficou de fora, de propósito:

- `s3:DeleteObject`: a função nunca apaga.
- `s3:PutObject` em `trusted/` ou `refined/`: essas zonas são de outro componente (ETL, ver Parte 2).
- `s3:ListBucket` sem a condição: a listagem fica presa ao prefixo `raw/_processed/`. Listar `raw/` ou `trusted/` é negado — conferido no teste 0.4.
- `AWSLambdaBasicExecutionRole` ou `AmazonS3FullAccess`: políticas gerenciadas dariam permissão demais e quebrariam a rubrica de menor privilégio.

### 0.4 Teste de acesso negado

Para assumir a Role eu apliquei temporariamente a trust policy de teste
(`infra/iam/trust-policy-com-teste-cloudshell.json`), que permite `sts:AssumeRole` a
partir da conta. Depois do teste, a trust policy original
(`infra/iam/trust-policy-lambda.json`) foi restaurada — conferido no fim desta seção.

```
$ aws iam update-assume-role-policy --role-name horizontech-raw-ingestion-role \
    --policy-document file://infra/iam/trust-policy-com-teste-cloudshell.json

$ aws sts assume-role \
    --role-arn arn:aws:iam::359115136300:role/horizontech-raw-ingestion-role \
    --role-session-name teste-parte0

$ aws sts get-caller-identity
{
    "UserId": "AROAVHHHODUWCUX37TQK:teste-parte0",
    "Account": "359115136300",
    "Arn": "arn:aws:sts::359115136300:assumed-role/horizontech-raw-ingestion-role/teste-parte0"
}
```

**Ações permitidas** (a Role tem estas permissões):

```
$ aws s3api put-object --bucket horizontech-aws-roger --key raw/_processed/teste-acesso.txt \
    --body teste.txt
{
    "ETag": "\"8b54dfc93a9f99fa6f0530512997c610\"",
    "ChecksumCRC64NVME": "UCXNkvWpsAQ=",
    ...
}
exit=0

$ aws s3api list-objects-v2 --bucket horizontech-aws-roger --prefix raw/_processed/
{
    "Contents": [
        { "Key": "raw/_processed/raw__FAQ-001_perguntas_frequentes.md.json", ... },
        ...
    ]
}
exit=0
```

**Ações fora da política** — todas deram `AccessDenied`:

```
$ aws s3api put-object --bucket horizontech-aws-roger --key raw/teste-acesso.txt --body teste.txt
An error occurred (AccessDenied) when calling the PutObject operation: User:
arn:aws:sts::359115136300:assumed-role/horizontech-raw-ingestion-role/teste-parte0
is not authorized to perform: s3:PutObject on resource:
"arn:aws:s3:::horizontech-aws-roger/raw/teste-acesso.txt" because no identity-based
policy allows the s3:PutObject action

$ aws s3api put-object --bucket horizontech-aws-roger --key trusted/teste-acesso.txt --body teste.txt
An error occurred (AccessDenied) when calling the PutObject operation: ...
is not authorized to perform: s3:PutObject on resource:
"arn:aws:s3:::horizontech-aws-roger/trusted/teste-acesso.txt" ...

$ aws s3api put-object --bucket horizontech-aws-roger --key refined/teste-acesso.txt --body teste.txt
An error occurred (AccessDenied) when calling the PutObject operation: ...
is not authorized to perform: s3:PutObject on resource:
"arn:aws:s3:::horizontech-aws-roger/refined/teste-acesso.txt" ...

$ aws s3api list-objects-v2 --bucket horizontech-aws-roger
An error occurred (AccessDenied) when calling the ListObjectsV2 operation: ...
is not authorized to perform: s3:ListBucket on resource:
"arn:aws:s3:::horizontech-aws-roger" because no identity-based policy allows the
s3:ListBucket action

$ aws s3api list-objects-v2 --bucket horizontech-aws-roger --prefix raw/
An error occurred (AccessDenied) when calling the ListObjectsV2 operation: ...
is not authorized to perform: s3:ListBucket ...

$ aws s3api get-object --bucket horizontech-aws-roger \
    --key trusted/documentos/documentos.parquet /tmp/x.bin
An error occurred (AccessDenied) when calling the GetObject operation: ...
is not authorized to perform: s3:GetObject on resource:
"arn:aws:s3:::horizontech-aws-roger/trusted/documentos/documentos.parquet" ...

$ aws s3api delete-object --bucket horizontech-aws-roger --key raw/_processed/teste-acesso.txt
An error occurred (AccessDenied) when calling the DeleteObject operation: ...
is not authorized to perform: s3:DeleteObject on resource:
"arn:aws:s3:::horizontech-aws-roger/raw/_processed/teste-acesso.txt" ...

$ aws iam list-roles
An error occurred (AccessDenied) when calling the ListRoles operation: ...
is not authorized to perform: iam:ListRoles on resource:
arn:aws:iam::359115136300:role/ because no identity-based policy allows the
iam:ListRoles action
```

Resumo do teste:

| Ação | Resultado |
|---|---|
| `put` em `raw/_processed/` | **permitido** (exit 0) |
| `list` com prefixo `raw/_processed/` | **permitido** (exit 0) |
| `put` em `raw/` (raiz) | AccessDenied |
| `put` em `trusted/` | AccessDenied |
| `put` em `refined/` | AccessDenied |
| `list` do bucket sem prefixo | AccessDenied |
| `list` com prefixo `raw/` | AccessDenied |
| `get` em `trusted/` | AccessDenied |
| `delete` em `raw/_processed/` | AccessDenied |
| `iam:ListRoles` (escalar privilégio) | AccessDenied |

O ponto mais importante deste teste é a diferença entre as duas listagens: com o prefixo
`raw/_processed/` a listagem é **permitida** (é o que a condição `s3:prefix` do statement
`ListProcessedMarkers` permite), e sem prefixo, ou com o prefixo `raw/`, é **negada**. A
condição funciona: a Role não ganhou listagem do bucket inteiro.

**Restauração da trust policy original:**

```
$ aws iam update-assume-role-policy --role-name horizontech-raw-ingestion-role \
    --policy-document file://infra/iam/trust-policy-lambda.json

$ aws iam get-role --role-name horizontech-raw-ingestion-role
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Principal": { "Service": "lambda.amazonaws.com" },
            "Action": "sts:AssumeRole"
        }
    ]
}

$ aws sts assume-role --role-arn arn:aws:iam::359115136300:role/horizontech-raw-ingestion-role
An error occurred (AccessDenied) when calling the AssumeRole operation: User:
arn:aws:sts::359115136300:assumed-role/AWSReservedSSO_AlunoAdmin_ce4c901e1edcad68/roger.silva@fellowship.aircompany.ai
is not authorized to perform: sts:AssumeRole on resource:
arn:aws:iam::359115136300:role/horizontech-raw-ingestion-role
```

O último comando confirma que a Role voltou a ser usável apenas pela Lambda. O arquivo de
teste `raw/_processed/teste-acesso.txt` foi apagado, e os marcadores voltaram a 13.

---

## Parte 1: ingestão por evento

### 1.1 Configuração do evento

O evento é uma notificação do S3 para a zona `raw/` que dispara a função Lambda
`horizontech-raw-ingestion` em us-east-1 quando um objeto é criado (`s3:ObjectCreated:*`).
Arquivo: `infra/s3-notification-raw.json`.

```json
{
  "LambdaFunctionConfigurations": [
    {
      "Id": "IngestarRawParaLambda",
      "LambdaFunctionArn": "arn:aws:lambda:us-east-1:359115136300:function/horizontech-raw-ingestion",
      "Events": ["s3:ObjectCreated:*"],
      "Filter": {
        "Key": {
          "FilterRules": [
            { "Name": "prefix", "Value": "raw/" }
          ]
        }
      }
    }
  ]
}
```

Configuração conferida com `aws s3api get-bucket-notification-configuration`:

```
$ aws s3api get-bucket-notification-configuration --bucket horizontech-aws-roger
{
    "LambdaFunctionConfigurations": [
        {
            "Id": "IngestarRawParaLambda",
            "LambdaFunctionArn": "arn:aws:lambda:us-east-1:359115136300:function/horizontech-raw-ingestion",
            "Events": ["s3:ObjectCreated:*"],
            "Filter": {
                "Key": {
                    "FilterRules": [ { "Name": "Prefix", "Value": "raw/" } ]
                }
            }
        }
    ]
}
```

Para o S3 poder chamar a função, a Lambda tem uma permissão de recurso:

```
$ aws lambda get-policy --function-name horizontech-raw-ingestion
Sid: s3-invoke-raw
Principal: s3.amazonaws.com
Action: lambda:InvokeFunction
Condition: AWS:SourceAccount = 359115136300 / AWS:SourceArn Like arn:aws:s3:::horizontech-aws-roger
```

A função está com handler `ingestao_raw.lambda_handler`, runtime `python3.12`, 128 MB de
memória, timeout de 10 s e a variável de ambiente `BUCKET=horizontech-aws-roger`.

A função registra em CloudWatch (log group `/aws/lambda/horizontech-raw-ingestion`, com
retenção de 7 dias) os metadados de cada arquivo: chave, tamanho em bytes, data e hora de
modificação e `sha256`. Além disso grava um marcador em `raw/_processed/` com os mesmos
dados (ver 1.3).

### 1.2 Envio dos arquivos e registro

Arquivos enviados à zona raw: `metadados.csv` + os 12 documentos do corpus
(`POL-001` a `POL-011` e `FAQ-001`), 13 no total. Cada um gerou uma execução da Lambda e um
marcador em `raw/_processed/`.

Trecho do log (execução para um dos arquivos):

```
2026-12-31T12:18:12.135Z INFO arquivo processado no evento S3: chave=raw/POL-002_ferias.md tamanho_bytes=806 ultima_modificacao=2026-12-31 12:18:11+00:00 sha256=afde6e576fdeb7e4ddc8383c9ce22f335dfafcf1343ab52b68cc1e7b8df43b05
2026-12-31T12:18:12.135Z INFO marcador gravado em raw/_processed/raw__POL-002_ferias.md.json
```

Varredura dos logs depois do envio: 13 linhas `arquivo processado no evento S3` — uma por
arquivo enviado. Os 13 marcadores em `raw/_processed/`:

```
$ aws s3 ls s3://horizontech-aws-roger/raw/_processed/
raw__FAQ-001_perguntas_frequentes.md.json    (218 B)
raw__POL-001_onboarding.md.json              (208 B)
raw__POL-002_ferias.md.json                  (204 B)
raw__POL-003_beneficios.md.json              (208 B)
raw__POL-004_home_office_v1_REVOGADA.md.json (221 B)
raw__POL-005_trabalho_hibrido_v2.md.json     (217 B)
raw__POL-006_reembolso.md.json               (207 B)
raw__POL-007_avaliacao_desempenho.md.json    (218 B)
raw__POL-008_desligamento.md.json            (210 B)
raw__POL-009_seguranca_informacao.md.json    (218 B)
raw__POL-010_treinamento.md.json             (209 B)
raw__POL-011_codigo_conduta.md.json          (212 B)
raw__metadados.csv.json                      (201 B)
```

Conteúdo de um marcador (`raw/_processed/raw__POL-002_ferias.md.json`), lido da conta:

```json
{
  "chave": "raw/POL-002_ferias.md",
  "tamanho": 806,
  "modificado": "2026-12-31 12:18:11+00:00",
  "sha256": "afde6e576fdeb7e4ddc8383c9ce22f335dfafcf1343ab52b68cc1e7b8df43b05",
  "recebido_em": null
}
```

O campo `recebido_em` ficou `null` neste marcador porque o primeiro deploy lia
`registro.get("timeStamp")`, e o evento do S3 usa `eventTime`. O código foi corrigido para
`evento_em = registro.get("eventTime")`; como esse marcador já estava gravado, o valor só
aparece nos marcadores gerados depois da correção. Confirmado apagando e regerando o
marcador de POL-004:

```json
{
  "chave": "raw/POL-004_home_office_v1_REVOGADA.md",
  "tamanho": 607,
  "modificado": "2026-12-31 12:59:46+00:00",
  "sha256": "10a21db169d15ebd9438dad783e96727fb6f596e8fab4a029cda862c09f085df",
  "evento_em": "2026-12-31T12:59:45.048Z"
}
```

### 1.3 Reprocessamento idempotente

Os mesmos arquivos foram enviados uma segunda vez. Resultado: a função leu o marcador, viu
que o `sha256` do arquivo é igual ao guardado e **não reprocessou** — não gravou marcador
novo nem linha de ingestão. O log mostra a decisão:

```
2026-12-31T12:19:52.518Z INFO ja processado (idempotencia preservada): chave=raw/POL-002_ferias.md sha256=afde6e576fdeb7e4ddc8383c9ce22f335dfafcf1343ab52b68cc1e7b8df43b05
```

Varredura dos logs depois do segundo envio: **14** linhas `ja processado (idempotencia
preservada)` e o total de linhas `arquivo processado no evento S3` continuou **13**. As 14
linhas são as 13 do segundo envio mais 1 reenvio manual de POL-003, feito depois de trocar
o código para conferir se a função atualizada continuava idempotente. Nenhum marcador foi
regravado: os 13 marcadores em `raw/_processed/` mantiveram as datas originais (12:18–12:19),
exceto o POL-004, que foi apagado de propósito e regenerado às 12:59 para testar o campo
`evento_em` (ver 1.2). O segundo envio não gerou nenhuma gravação nova.

### 1.4 Falha encontrada e tratamento

Na primeira tentativa o envio falhou com `AccessDenied` no log da função:

```
[ERROR] AccessDenied: An error occurred (AccessDenied) when calling the GetObject operation:
User: arn:aws:sts::359115136300:assumed-role/horizontech-raw-ingestion-role/horizontech-raw-ingestion
is not authorized to perform: s3:ListBucket on resource: "arn:aws:s3:::horizontech-aws-roger"
because no identity-based policy allows the s3:ListBucket action
```

Causa: sem `s3:ListBucket`, o S3 devolve **403** (e não **404**) quando o objeto não
existe, então a função não conseguia distinguir "marcador ainda não existe" de "sem
permissão" e quebrava no `get_object` do marcador.

Tratamento: foi incluído o statement `ListProcessedMarkers`, com `s3:ListBucket` no bucket
e condição `StringLike` em `s3:prefix = raw/_processed/*`. A permissão fica restrita ao
prefixo dos marcadores; listar `raw/`, `trusted/` ou `refined/` continua negado. Depois da
mudança (versão `v5` da política, hoje default na `v6` com o mesmo conteúdo), o envio
funcionou como descrito em 1.2.

### 1.5 Observação sobre o estado encontrado na conta

Ao começar a Parte 1, a função `horizontech-raw-ingestion` existia, mas ainda era o
template "Hello from Lambda" (handler `lambda_function.lambda_handler`, sem código de
ingestão), a Role da Lambda era a role criada pelo console (`AWSLambdaBasicExecutionRole`,
sem acesso ao bucket), não havia notificação do S3 configurada, nem log group, nem
marcadores em `raw/_processed/`. Ou seja: o que está registrado em 1.1 a 1.4 é o que foi
de fato executado agora; o texto anterior de `saidas.md` nesta Parte não correspondia ao
estado da conta.

Ajustes feitos para deixar a função conforme o projeto:

- código de `src/lambda/ingestao_raw.py` publicado na função;
- handler trocado para `ingestao_raw.lambda_handler`;
- Role trocada para `horizontech-raw-ingestion-role` (a role com a política mínima);
- timeout de 3 s para 10 s e variável `BUCKET=horizontech-aws-roger`;
- log group `/aws/lambda/horizontech-raw-ingestion` criado com retenção de 7 dias;
- permissão `lambda:InvokeFunction` para o S3 e notificação do bucket configurada.

### 1.6 Teste de acesso negado

O teste de acesso negado com a Role `horizontech-raw-ingestion-role` **foi executado** e
está registrado em 0.4, com as duas ações permitidas e as oito negativas, todas com
`AccessDenied`. A trust policy temporária de teste foi restaurada ao final, e o
`assume-role` voltou a ser negado para o profile SSO — conferido no fim de 0.4.

---

## Parte 2: catálogo e consultas

### 2.1 Tabelas e esquema

Duas tabelas na zona `trusted/`, formato Parquet, registradas no Glue Data Catalog
(database `horizontech`, conferido com `aws glue get-tables`):

| Tabela | Origem | Colunas |
|---|---|---|
| `documentos` | `metadados.csv` | `doc_id`, `titulo`, `area_responsavel`, `vigencia_inicio`, `versao`, `status`, `arquivo` |
| `chunks` | seções dos documentos da zona raw | `doc_id`, `secao`, `texto`, `status` |

A tabela `chunks` está particionada por `status` (valor `vigente` / `revogada`), em
`trusted/chunks/{status}/`.

Conferido na conta:

```
$ aws glue get-databases
["horizontech"]

$ aws glue get-tables --database-name horizontech
documentos  s3://horizontech-aws-roger/trusted/documentos/  (sem partição)
chunks      s3://horizontech-aws-roger/trusted/chunks/      (partition key status)
SerDe: org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe

$ aws glue get-partitions --database-name horizontech --table-name chunks
status=vigente  -> s3://horizontech-aws-roger/trusted/chunks/status=vigente/
status=revogada -> s3://horizontech-aws-roger/trusted/chunks/status=revogada/

$ aws glue get-crawlers
[]   (nenhum crawler — as tabelas foram registradas sem crawler)
```

Objetos em `trusted/`:

```
trusted/documentos/documentos.parquet                        5.373 B
trusted/chunks/status=vigente/chunks.parquet                 7.861 B
trusted/chunks/status=revogada/chunks.parquet                3.461 B
```

Antes de rodar o Athena, duas coisas precisaram ser acertadas: o workgroup `primary` não
tinha `ResultConfiguration.OutputLocation`, então toda consulta falhava com
`No output location provided`; e as tabelas estão no database `horizontech`, não em
`default`. O output location foi configurado no próprio workgroup:

```
$ aws athena update-work-group --work-group primary \
    --configuration-updates "ResultConfigurationUpdates={OutputLocation=s3://horizontech-aws-roger/athena-results/}"

$ aws athena get-work-group --work-group primary
s3://horizontech-aws-roger/athena-results/
```

Depois disso, as consultas rodam com apenas `--query-execution-context Database=horizontech
--work-group primary`. O prefixo `athena-results/` na raiz do bucket guarda só os
resultados das consultas (CSV + metadados), que não pertencem a nenhuma das três zonas de
dado e por isso ficaram fora delas.

### 2.2 Três consultas no Athena

Todas rodaram no workgroup `primary`, com `Database=horizontech` e output location
` s3://horizontech-aws-roger/athena-results/ ` (ver 2.1). Os bytes varridos vêm de
`Statistics.DataScannedInBytes` de cada execução.

Consulta 1 (lista os documentos vigentes):

```sql
SELECT doc_id, titulo, status
FROM horizontech.documentos
WHERE status = 'vigente'
ORDER BY doc_id;
```

Resultado (11 linhas) — dados varridos: **730 bytes**:

```
FAQ-001 | Perguntas Frequentes de Novos Colaboradores | vigente
POL-001 | Política de Onboarding | vigente
POL-002 | Política de Férias | vigente
POL-003 | Política de Benefícios | vigente
POL-005 | Política de Trabalho Híbrido (versão 2) | vigente
POL-006 | Política de Reembolso de Despesas | vigente
POL-007 | Política de Avaliação de Desempenho | vigente
POL-008 | Política de Desligamento | vigente
POL-009 | Política de Segurança da Informação | vigente
POL-010 | Política de Treinamento e Desenvolvimento | vigente
POL-011 | Código de Conduta e Canal de Denúncias | vigente
```

Consulta 2 (junta as duas tabelas — quantas seções cada documento vigente tem):

```sql
SELECT d.doc_id, d.titulo, COUNT(c.doc_id) AS total_secoes
FROM horizontech.documentos d
JOIN horizontech.chunks c ON d.doc_id = c.doc_id
WHERE d.status = 'vigente'
GROUP BY d.doc_id, d.titulo
ORDER BY total_secoes DESC;
```

Resultado — dados varridos: **958 bytes**:

```
FAQ-001 | Perguntas Frequentes de Novos Colaboradores | 6
POL-002 | Política de Férias | 4
POL-003 | Política de Benefícios | 4
POL-006 | Política de Reembolso de Despesas | 4
POL-007 | Política de Avaliação de Desempenho | 4
POL-008 | Política de Desligamento | 4
POL-009 | Política de Segurança da Informação | 4
POL-011 | Código de Conduta e Canal de Denúncias | 4
POL-001 | Política de Onboarding | 3
POL-005 | Política de Trabalho Híbrido (versão 2) | 3
POL-010 | Política de Treinamento e Desenvolvimento | 3
```

Consulta 3 (contagem de chunks por status — reconciliação com a origem):

```sql
SELECT status, COUNT(*) AS total_chunks
FROM horizontech.chunks
GROUP BY status
ORDER BY status;
```

Resultado — dados varridos: **0 bytes**:

```
revogada | 3
vigente | 43
```

O total de 46 chunks (43 vigentes + 3 revogadas) bate com as 46 seções do corpus.

### 2.3 Mesma consulta com e sem o filtro de partição

A partição só aparece como economia quando a consulta lê uma coluna de dados. Por isso a
comparação usa `COUNT(texto)`, que obriga o Athena a abrir os arquivos Parquet:

```sql
-- com filtro de partição
SELECT COUNT(texto) FROM horizontech.chunks WHERE status = 'vigente';

-- sem filtro de partição
SELECT COUNT(texto) FROM horizontech.chunks;
```

| Consulta | Filtro de partição | Dados varridos |
|---|---|---|
| `SELECT COUNT(texto) FROM chunks WHERE status = 'vigente'` | `WHERE status = 'vigente'` | **4.057 bytes** |
| `SELECT COUNT(texto) FROM chunks` | sem filtro | **4.652 bytes** |

O filtro economiza 595 bytes (12,8%) porque o Athena lê apenas o arquivo da partição
`status=vigente` e ignora `status=revogada`.

A consulta 3 (`COUNT(*)`, sem ler a coluna `texto`) reporta 0 bytes nos dois casos: o
Athena resolve a contagem pelo metadado das partições, sem tocar nos Parquet. Isso mostra
que a economia da partição não é um número absoluto — ela aparece quando a consulta
precisa ler o conteúdo.

**Justificativa da coluna de partição pelo padrão de consulta:** a partição é `status`,
porque o padrão real de consulta do projeto filtra por vigência. O assistente (Parte 4)
só pode responder por documentos vigentes, e a regra do enunciado é que POL-004 (revogado)
fica fora do ranqueamento — logo, a esmagadora maioria das consultas de produção carrega
`WHERE status = 'vigente'`. Particionar por `status` faz com que essa consulta leia só a
partição vigente e nunca a revogada. A partição `revogada` continua existindo porque a
reconciliação (Parte 3) precisa conseguir contar e conferir as seções revogadas.

---

## Parte 3: qualidade e reconciliação

### 3.1 Quatro verificações de qualidade

Verificação 1 — contagem de registros:

```sql
SELECT COUNT(*) FROM horizontech.documentos;
-- 12 (esperado: 12 documentos)

SELECT COUNT(*) FROM horizontech.chunks;
-- 46 (esperado: 46 seções na origem)
```

Resultado medido:

```
documentos: 12
chunks:     46
```

Verificação 2 — valores nulos:

```sql
SELECT COUNT(*) FROM horizontech.documentos
WHERE doc_id IS NULL OR titulo IS NULL OR area_responsavel IS NULL
   OR vigencia_inicio IS NULL OR versao IS NULL OR status IS NULL
   OR arquivo IS NULL;
-- 0

SELECT COUNT(*) FROM horizontech.chunks
WHERE doc_id IS NULL OR secao IS NULL OR texto IS NULL OR status IS NULL;
-- 0
```

Resultado medido: **0** em `documentos` e **0** em `chunks`.

Verificação 3 — duplicidade:

```sql
SELECT COUNT(*) FROM (SELECT doc_id FROM horizontech.documentos
GROUP BY doc_id HAVING COUNT(*) > 1);
-- 0

SELECT COUNT(*) FROM (SELECT doc_id, secao FROM horizontech.chunks
GROUP BY doc_id, secao HAVING COUNT(*) > 1);
-- 0
```

Resultado medido: **0** documentos duplicados e **0** chunks duplicados.

Verificação 4 — schema (colunas e tipos):

```
$ aws glue get-table --database-name horizontech --name documentos
doc_id(string), titulo(string), area_responsavel(string),
vigencia_inicio(date), versao(string), status(string), arquivo(string)

$ aws glue get-table --database-name horizontech --name chunks
doc_id(string), secao(string), texto(string)   + partition key status(string)
```

Conferência no próprio Athena:

```
$ DESCRIBE horizontech.chunks
col_name | data_type | comment
doc_id   | string    |
secao    | string    |
texto    | string    |
status   | string    |
# Partition Information
# col_name | data_type | comment
status    | string    |
```

O tipo `date` em `vigencia_inicio` é funcional, não só decorativo — a comparação de data
roda sem erro:

```sql
SELECT COUNT(*) FROM horizontech.documentos
WHERE vigencia_inicio >= DATE '2026-01-01';
-- 11
```

### 3.2 Reconciliação raw × trusted

Contagem da origem (12 documentos do corpus + `metadados.csv`; seções contadas nos
arquivos Markdown da zona raw):

```
FAQ-001_perguntas_frequentes.md: 6        POL-006_reembolso.md: 4
POL-001_onboarding.md: 3                  POL-007_avaliacao_desempenho.md: 4
POL-002_ferias.md: 4                      POL-008_desligamento.md: 4
POL-003_beneficios.md: 4                  POL-009_seguranca_informacao.md: 4
POL-004_home_office_v1_REVOGADA.md: 3     POL-010_treinamento.md: 3
POL-005_trabalho_hibrido_v2.md: 3         POL-011_codigo_conduta.md: 4
TOTAL de seções na origem: 46
```

Conferência documento a documento no Athena:

```sql
SELECT c.doc_id, d.status, COUNT(*) AS secoes
FROM horizontech.chunks c
JOIN horizontech.documentos d ON c.doc_id = d.doc_id
GROUP BY c.doc_id, d.status
ORDER BY c.doc_id;
```

| Origem (raw) | Zona trusted | Diferença | Explicação |
|---|---|---|---|
| 12 documentos | 12 linhas em `documentos` | 0 | Cada documento vira uma linha em `documentos`. |
| 46 seções | 46 linhas em `chunks` | 0 | Cada seção de um documento vira uma linha em `chunks`. |
| 46 seções (contadas nos .md) | 46 chunks por documento | 0 | A contagem por `doc_id` confere um a um: 6, 3, 4, 4, 3, 3, 4, 4, 4, 4, 3, 4. |

Resultado da conferência por documento:

```
FAQ-001 | vigente  | 6      POL-006 | vigente  | 4
POL-001  | vigente  | 3      POL-007 | vigente  | 4
POL-002  | vigente  | 4      POL-008 | vigente  | 4
POL-003  | vigente  | 4      POL-009 | vigente  | 4
POL-004  | revogada | 3      POL-010 | vigente  | 3
POL-005  | vigente  | 3      POL-011 | vigente  | 4
```

A origem tem 12 documentos e 46 seções; a zona trusted tem exatamente 12 e 46 linhas
respectivamente, e a conferência por documento não muestra nenhuma diferença de
contagem — a carga foi completa, sem seções perdidas ou duplicadas. A única diferença
entre as zonas é a organização: em raw os dados estão em arquivos Markdown; em trusted
estão em tabelas Parquet particionadas por `status`.

As 3 seções do POL-004 continuam presentes em `chunks` (partição `status=revogada`).
Elas foram carregadas de propósito: a reconciliação precisa poder conferir as seções
revogadas, e o filtro de vigência do assistente (Parte 4) é aplicado no ranqueamento, não
na carga.

### 3.3 Falha de qualidade detectada e tratamento

A única divergência entre a origem e o destino apareceu no **tipo** de uma coluna, não na
contagem: em `metadados.csv` a coluna `vigencia_inicio` vem como texto (`2026-01-01`),
enquanto no catálogo Glue ela é `date`. Sem tratamento, uma comparação de data no Athena
(`WHERE vigencia_inicio >= DATE '2026-01-01'`) compararia string com date e falharia.

Tratamento aplicado: o ETL converte a coluna para `date` ao gravar o Parquet (ver
`src/etl/etl_trusted.py`, `pd.to_datetime`). Depois do tratamento, a comparação roda e
devolve o resultado esperado (11 documentos com vigência a partir de 2026-01-01), como
mostrado na verificação 4.

Registro da falha, no formato do enunciado:

| Verificação | Falha detectada | Tratamento |
|---|---|---|
| Schema (colunas e tipos) | `vigencia_inicio` era texto na origem (`2026-01-01`) e é `date` no catálogo | Conversão para `date` no ETL antes de gravar o Parquet; consulta de data validada no Athena |

---

## Parte 4: assistente no Bedrock

### 4.1 Configuração

O assistente lê `metadados.csv` e os 12 documentos diretamente do bucket S3
(`horizontech-aws-roger`), não do disco local — confirmado por `baixar()`, que faz
`get_object` no bucket para `raw/metadados.csv` e para cada `raw/<arquivo>` apontado pelo
metadados. O código está em `src/assistente/assistente_bedrock.py`.

A função `buscar()` é a mesma do Desafio Bootcamp (TF-IDF + regra de vigência +
threshold 0.29) e **não foi alterada**. A regra de vigência foi conferida em execução:
o POL-004 (revogado) está no corpus carregado, mas fica fora do ranqueamento.

```
busca sem o filtro de vigência (apenas_vigentes=False):
  POL-004 | revogada | 0.300
  POL-002 | vigente  | 0.263
  POL-002 | vigente  | 0.258

busca usada pelo responder() (com a regra de vigência):
  POL-002 | vigente  | 0.263
  POL-002 | vigente  | 0.258
  POL-008 | vigente  | 0.255
```

A função `responder()` foi alterada para gerar a resposta com um modelo do Amazon
Bedrock a partir do chunk recuperado. O modelo usado é `us.amazon.nova-lite-v1:0`.

**Por que Nova Lite e não Claude:** a conta da turma não tem o formulário de use case
do Anthropic liberado. A tentativa com Haiku 4.5 retorna:

```
ResourceNotFoundException: Model use case details have not been submitted for this
account. Fill out the Anthropic use case details form before using the model.
```

O Nova Lite responde sem formulário. Testados na conta: `us.amazon.nova-lite-v1:0` e
`us.amazon.nova-2-lite-v1:0` respondem; `us.anthropic.claude-haiku-4-5-20251001-v1:0` é
bloqueado pelo formulário.

O threshold (0.29) foi mantido: abaixo dele o modelo **não é chamado** e a resposta sai
com `STATUS nao_encontrado` e a mensagem padrão.

O modelo de saída acessível continua com os cinco campos, na ordem e com os rótulos em
maiúsculas: `PERGUNTA`, `RESPOSTA`, `FONTE`, `SCORE`, `STATUS`. Na versão gerada só o
campo `RESPOSTA` muda — `FONTE` e `SCORE` continuam vindo de `buscar()`, não do texto
gerado.

### 4.2 Saída das 10 perguntas nas duas versões

Exemplo completo (P01), versão extrativa:

```
PERGUNTA: Com quantos dias de antecedência devo solicitar minhas férias?
RESPOSTA: A solicitação é feita no portal de Pessoas e Cultura com antecedência mínima de 30 dias em relação ao início das férias. O gestor direto aprova ou recusa em até 5 dias úteis.
FONTE: POL-002 | Política de Férias | Seção: Como solicitar
SCORE: 0.41
STATUS: encontrado
```

Exemplo completo (P01), versão gerada:

```
PERGUNTA: Com quantos dias de antecedência devo solicitar minhas férias?
RESPOSTA: "A solicitação é feita no portal de Pessoas e Cultura com antecedência mínima de 30 dias em relação ao início das férias."
FONTE: POL-002 | Política de Férias | Seção: Como solicitar
SCORE: 0.41
STATUS: encontrado
```

As 10 perguntas nas duas versões (`infra/scripts/rodar-parte4.py` roda e grava
`saida_parte4.json`):

**P01** — Com quantos dias de antecedência devo solicitar minhas férias?
- Extrativa: A solicitação é feita no portal de Pessoas e Cultura com antecedência mínima de 30 dias em relação ao início das férias. O gestor direto aprova ou recusa em até 5 dias úteis.
- Gerada: "A solicitação é feita no portal de Pessoas e Cultura com antecedência mínima de 30 dias em relação ao início das férias."

**P02** — Quantos dias por semana posso trabalhar de forma remota?
- Extrativa: O colaborador pode trabalhar de forma remota em até 3 dias por semana. Os dias presenciais obrigatórios são terça-feira e quinta-feira.
- Gerada: "O colaborador pode trabalhar de forma remota em até 3 dias por semana."

**P03** — Qual é o valor do vale-refeição por dia?
- Extrativa: O valor do vale-refeição é de 40 reais por dia útil trabalhado. O crédito é feito no primeiro dia útil de cada mês.
- Gerada: "O valor do vale-refeição é de 40 reais por dia útil trabalhado."

**P04** — Qual é o prazo para enviar uma nota fiscal de reembolso?
- Extrativa: A nota fiscal deve ser enviada no portal Financeiro em até 15 dias corridos após a data da despesa. Notas enviadas fora do prazo não são reembolsadas.
- Gerada: "A nota fiscal deve ser enviada no portal Financeiro em até 15 dias corridos após a data da despesa."

**P05** — Qual é o tamanho mínimo da senha corporativa?
- Extrativa: As senhas devem ter no mínimo 12 caracteres, com letras, números e símbolos. A troca de senha é obrigatória a cada 180 dias.
- Gerada: "As senhas devem ter no mínimo 12 caracteres"

**P06** — Em quais meses acontece a avaliação de desempenho?
- Extrativa: A avaliação de desempenho ocorre duas vezes por ano, nos meses de junho e dezembro.
- Gerada: A avaliação de desempenho ocorre nos meses de junho e dezembro.

**P07** — Em quantos dias devo devolver o notebook após o desligamento?
- Extrativa: O colaborador deve devolver notebook, monitor, cadeira e crachá em até 5 dias úteis após o último dia de trabalho. A devolução é agendada com o time de TI.
- Gerada: "O colaborador deve devolver notebook... em até 5 dias úteis após o último dia de trabalho."

**P08** — Posso colocar dados de clientes em uma ferramenta de inteligência artificial externa?
- Extrativa: É proibido inserir dados de clientes, dados pessoais ou código-fonte proprietário em ferramentas de inteligência artificial externas sem aprovação prévia da área de Segurança da Informação. O pedido de aprovação é feito por chamado no portal de TI.
- Gerada: "É proibido inserir dados de clientes, dados pessoais ou código-fonte proprietário em ferramentas de inteligência artificial externas sem aprovação prévia da área de Segurança da Informação."

**P09** — Qual é o orçamento anual de treinamento por colaborador?
- Extrativa: Cada colaborador tem um orçamento anual de 2000 reais para treinamentos. O saldo não utilizado não é transferido para o ano seguinte.
- Gerada: "Cada colaborador tem um orçamento anual de 2000 reais para treinamentos."

**P10** — Qual é a política de estacionamento da empresa?
- Extrativa: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.
- Gerada: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.

### 4.3 Tabela comparativa

| ID | Pergunta | Score | FONTE | Status | Fidelidade (gerada) |
|---|---|---|---|---|---|
| P01 | Antecedência para férias | 0.41 | POL-002 · Como solicitar | encontrado | alta |
| P02 | Dias remotos por semana | 0.53 | POL-005 · Regra de trabalho remoto | encontrado | alta |
| P03 | Valor do vale-refeição | 0.56 | POL-003 · Vale-refeição | encontrado | alta |
| P04 | Prazo da nota fiscal | 0.31 | POL-006 · Prazo para envio | encontrado | alta |
| P05 | Tamanho mínimo da senha | 0.33 | POL-009 · Senhas | encontrado | alta |
| P06 | Meses da avaliação | 0.50 | POL-007 · Ciclo | encontrado | alta |
| P07 | Devolução do notebook | 0.39 | POL-008 · Devolução de equipamentos | encontrado | média |
| P08 | Dados de clientes em IA externa | 0.47 | POL-009 · Uso de ferramentas de inteligência artificial externas | encontrado | alta |
| P09 | Orçamento anual de treinamento | 0.32 | POL-010 · Orçamento | encontrado | alta |
| P10 | Política de estacionamento | 0.27 | nenhuma | nao_encontrado | nao_encontrado (correto) |

Todas as 9 perguntas respondidas trouxeram a `FONTE` esperada e a seção esperada do
gabarito. A fidelidade é **alta** em 8 casos e **média** em 1 (P07).

### 4.4 Custo e latência

Medido na execução real (`saida_parte4.json`):

| ID | Tokens entrada | Tokens saída | Custo (USD) | Latência (s) |
|---|---|---|---|---|
| P01 | 169 | 32 | 0.00001782 | 1,715 |
| P02 | 151 | 17 | 0.00001314 | 0,564 |
| P03 | 152 | 21 | 0.00001416 | 0,608 |
| P04 | 162 | 29 | 0.00001668 | 0,647 |
| P05 | 156 | 15 | 0.00001296 | 0,575 |
| P06 | 136 | 13 | 0.00001128 | 0,598 |
| P07 | 162 | 21 | 0.00001476 | 0,672 |
| P08 | 179 | 42 | 0.00002082 | 0,756 |
| P09 | 151 | 20 | 0.00001386 | 1,100 |
| P10 | 0 | 0 | 0,00000000 | 0,000 |
| **Total (10 perguntas)** | **1.418** | **210** | **0,00013548** | — |

- **Custo total das 10 perguntas: 0,00013548 USD** (cerca de 0,014 centavo).
- **Latência média por chamada ao modelo: 0,804 s** (9 chamadas).
- P10 não chamou o modelo: score 0,27 abaixo do threshold 0,29. Custo e latência zerados.

Preço aplicado (Amazon Nova Lite em us-east-1, preço público de on-demand): entrada
0,00006 USD por 1.000 tokens, saída 0,00024 USD por 1.000 tokens.

### 4.5 Ajuste do prompt durante a execução

Na primeira execução o modelo **devolveu a pergunta em vez da resposta** na P06:

```
RESPOSTA: "Em quais meses acontece a avaliação de desempenho?"
Resposta: "A avaliação de desempenho ocorre duas vezes por ano, nos meses de junho e dezembro."
```

O trecho recuperado estava correto (POL-007, seção Ciclo), então o problema era o prompt:
ele pedia "uma frase curta" sem dizer que a resposta não deveria repetir a pergunta, e o
Nova Lite ecoou a pergunta. Ajustei o prompt para "Escreva uma frase direta que responda
a pergunta. Nao repita a pergunta." e reexecutei as 10 perguntas. Depois do ajuste, a P06
respondeu "A avaliação de desempenho ocorre nos meses de junho e dezembro." e as outras 9
perguntas continuaram com o mesmo resultado. Custo subiu de 0,00012180 para 0,00013548 USD
(o prompt ficou mais longo), e a latência média ficou em 0,804 s.

### 4.6 P10 continua como nao_encontrado

```
PERGUNTA: Qual é a política de estacionamento da empresa?
RESPOSTA: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.
FONTE: nenhuma
SCORE: 0.27
STATUS: nao_encontrado
```

O assistente não inventou uma resposta: o score (0.27) ficou abaixo do threshold (0.29), o
modelo não foi chamado e o status continuou `nao_encontrado`. Na versão gerada, o campo
`RESPOSTA` é idêntico ao da extrativa, porque abaixo do threshold os dois caminhos usam a
mensagem padrão.

### 4.7 Onde a versão gerada foi pior que a extrativa

P07 (devolução do notebook). A extrativa entrega a frase inteira do documento:

> O colaborador deve devolver notebook, monitor, cadeira e crachá em até 5 dias úteis após
> o último dia de trabalho. A devolução é agendada com o time de TI.

A gerada entrega:

> "O colaborador deve devolver notebook... em até 5 dias úteis após o último dia de trabalho."

O modelo resume (aqui, com reticências) e deixa de fora dois fatos que a extrativa traz:
o conjunto de itens a devolver (monitor, cadeira, crachá) e o agendamento com o time de
TI. O número que a pergunta pede — 5 dias úteis — está correto em ambas.

A explicação é o formato do trecho e o objetivo do prompt: o trecho da seção "Devolução de
equipamentos" traz uma lista de itens seguida de duas informações, e o prompt pede
"uma frase direta". O modelo cumpre a instrução cortando a informação. Não é alucinação
(nenhum número ou regra inventado), é perda de cobertura. Nenhuma das 10 respostas
geradas introduziu um número, prazo ou regra que não estivesse no trecho.

---

## Parte 5: custo e operação

### 5.1 Estimativa de custo mensal

**Preços unitários** extraídos da AWS Price List API em us-east-1 (não de memória).
O script `infra/scripts/pricing.py --conferir` reconsulta a API e compara com os valores
fixados; o resultado da conferência foi **CONFIRMADO nos 11 itens**:

```
$ python infra/scripts/pricing.py --conferir
CONFERENCIA CONTRA A PRICE LIST API
  s3_storage_gb_mes        esperado=0.023          CONFIRMADO
  s3_put_1k               esperado=0.000005       CONFIRMADO
  s3_get_1k               esperado=0.0000004      CONFIRMADO
  lambda_request          esperado=0.0000002      CONFIRMADO
  lambda_gb_s             esperado=0.0000166667   CONFIRMADO
  athena_tb               esperado=5.00           CONFIRMADO
  bedrock_in_1k           esperado=0.00006        CONFIRMADO
  bedrock_out_1k          esperado=0.00024        CONFIRMADO
  cw_logs_ingest_gb       esperado=0.50           CONFIRMADO
  cw_logs_storage_gb_mes  esperado=0.03           CONFIRMADO
  glue_crawler_dpu_h      esperado=0.44           CONFIRMADO
```

| Item | Preço unitário (us-east-1) |
|---|---|
| S3 armazenamento Standard | 0,023 USD por GB-mês (primeiros 50 TB) |
| S3 PUT/COPY/POST/LIST | 0,005 USD por 1.000 requisições |
| S3 GET e outras | 0,0004 USD por 1.000 requisições |
| Lambda invocações | 0,0000002 USD por requisição |
| Lambda duração | 0,0000166667 USD por GB-segundo |
| Athena | 5,00 USD por TB varrido |
| Bedrock Nova Lite entrada | 0,00006 USD por 1.000 tokens |
| Bedrock Nova Lite saída | 0,00024 USD por 1.000 tokens |
| CloudWatch Logs ingestão | 0,50 USD por GB |
| CloudWatch Logs armazenamento | 0,03 USD por GB-mês |
| Glue Crawler | 0,44 USD por DPU-hora |

**Premissas de uso adotadas** (conservadoras, para um ambiente de demonstração com uso
diário):

| Componente | Premissa |
|---|---|
| S3 | 0,05 GB guardados; 1.000 PUT e 5.000 GET por mês |
| Lambda | 10.000 invocações/mês, 0,5 s cada, 128 MB |
| Athena | 0,0001 TB (100 MB) varridos/mês |
| Bedrock | 500 chamadas/mês, 170 tokens de entrada e 25 de saída por chamada |
| CloudWatch Logs | 0,05 GB ingeridos e guardados/mês |
| Glue Crawler | 1 execução/mês, quando a estrutura dos dados muda |

**Estimativa calculada:**

```
$ python infra/scripts/pricing.py
ESTIMATIVA MENSAL
  S3                       0.001157 USD
  Lambda                   0.012417 USD
  Athena                   0.000500 USD
  Bedrock                  0.008100 USD
  CloudWatch Logs          0.026500 USD
  Glue Crawler             0.440000 USD
  TOTAL                    0.488674 USD
  Limite do programa: 5 USD/mes -> dentro
```

**Total estimado: 0,4887 USD/mês**, dentro do limite de 5 USD/mês do programa. O Glue
Crawler sozinho responde por 90% do total, porque é cobrado por DPU-hora mesmo quando
termina em segundos — por isso a premissa é 1 execução por mês, e só quando a estrutura
muda.

### 5.1.1 Custo real medido no Cost Explorer

O custo real do mês (1 a 31/12/2026), lido do Cost Explorer:

```
$ aws ce get-cost-and-usage --time-period Start=2026-12-01,End=2026-12-31 \
    --granularity MONTHLY --metrics UnblendedCost
Total: 0.4198100755 USD

por serviço:
  AWS Config                        0,369
  Tax                               0,050
  Amazon Simple Storage Service     0,000617
  AWS Key Management Service        0,000183
  Amazon Simple Queue Service       0,00001
  AmazonCloudWatch                  0,0000000755
  AWS Lambda                        0,000
  AWS Glue                          0,000
```

O total real (0,4198 USD) está **abaixo** da estimativa (0,4887 USD), mas a composição
é diferente: os 0,419 USD de AWS Config e os 0,05 USD de Tax **não são do projeto** —
são da infraestrutura da conta-matriz (AWS Control Tower: AWS Config, CloudTrail,
CloudFormation, KMS, SNS e SQS aparecem no mesmo extrato). O custo do projeto em si é
**0,00062 USD de S3** e o resto é ruído da conta compartilhada.

Isso é a razão de a estimativa não usar o extrato do Cost Explorer como número final: o
desafio é executado na conta-matriz da turma, e a conta não consegue separar o gasto do
projeto do gasto da plataforma.

### 5.2 Localização dos logs

| Componente | Onde ficam os logs |
|---|---|
| Lambda (ingestão) | CloudWatch Logs, log group `/aws/lambda/horizontech-raw-ingestion`, retenção de 7 dias. Stream único `2026/12/31/[$LATEST]<hash>`. |
| S3 (eventos) | Sem log próprio. A trilha de chamadas é o AWS CloudTrail da conta; os resultados das notificações aparecem no log da Lambda. |
| Glue Data Catalog | Sem log de aplicação. As operações do crawler apareceriam no CloudTrail; a tabela registrada e as partições podem ser lidas com `aws glue get-table` e `aws glue get-partitions`. |
| Athena | O histórico de consultas fica no próprio serviço (workgroup `primary`), visível em `aws athena list-query-executions`. Os resultados em CSV e os metadados de cada consulta são gravados no S3 em `s3://horizontech-aws-roger/athena-results/`. |
| Bedrock | O histórico de chamadas aparece no CloudWatch se o modelo estiver instrumentado; por padrão o serviço não grava log de aplicação. As métricas de uso (tokens, latência) podem ser lidas com `aws bedrock get-model-invocation-logging-configuration`. |
| Assistente (Python) | Executa localmente; imprime as 10 respostas no terminal. Nada é persistido fora do bucket. |

### 5.3 Recursos removidos ao final

**Removidos durante a execução** — lixo de teste e recursos órfãos:

| Recurso | Motivo | Como foi removido |
|---|---|---|
| `raw/nota-teste-ingestao.md` e o marcador `raw/_processed/raw__nota-teste-ingestao.md.json` | Arquivo de teste, fora do escopo do desafio | `aws s3 rm` |
| `athena-results/` na raiz do bucket (primeiro) | Prefixo criado antes de definir o output location do Athena | `aws s3 rm --recursive` |
| `raw/_processed/teste-acesso.txt` | Arquivo criado pelo teste de acesso negado (0.4) | `aws s3 rm` |
| Role `horizontech-raw-ingestion-role-hra26swg` | Role criada pelo console quando a Lambda foi criada por lá; ficou órfã depois que a função passou a usar `horizontech-raw-ingestion-role`. Nenhuma função a usava. | `aws iam detach-role-policy` + `aws iam delete-role` |
| Policy `AWSLambdaBasicExecutionRole-5c55450b-…` | Policy criada pelo console junto com a role órfã; ficou sem uso depois da remoção | `aws iam delete-policy` |

Depois das remoções, o IAM do projeto tem exatamente o que o projeto criou:

```
$ aws iam list-roles --query 'Roles[?contains(RoleName,`horizontech`)].RoleName'
horizontech-raw-ingestion-role

$ aws iam list-policies --scope Local --query 'Policies[].PolicyName'
horizontech-raw-ingestion-policy
```

**Recursos que permanecem ativos** (e por quê):

| Recurso | Estado | Motivo |
|---|---|---|
| Bucket `horizontech-aws-roger` com as zonas `raw/`, `trusted/`, `refined/` e o prefixo `athena-results/` | ativo | É o data lake do projeto; a Parte 2 e a Parte 4 dependem dele. Custo de 0,0006 USD/mês, medido no Cost Explorer. |
| Tabelas `horizontech.documentos` e `horizontech.chunks` | ativas | São o resultado da Parte 2; remover o catálogo apagaria a evidência das consultas. |
| Partições `status=vigente` e `status=revogada` | ativas | São o que permite medir os dados varridos com e sem filtro de partição. |
| Lambda `horizontech-raw-ingestion` | ativa, timeout 10 s | É a evidência da Parte 1 (ingestão por evento). Se for preciso zerar custo, o caminho é `infra/scripts/limpeza-parte5.sh`, que remove a função e a notificação — mas isso torna a Parte 1 não reproduzível, então não rode antes da avaliação. |
| Notificação S3 → Lambda | ativa | Mesma razão da Lambda. |
| Workgroup `primary` com output `s3://horizontech-aws-roger/athena-results/` | ativo | Sem ele, nenhuma consulta no Athena roda (falha `No output location provided`). |
| Role `horizontech-raw-ingestion-role` e a política `horizontech-raw-ingestion-policy` | ativas | A Role é o menor privilégio demonstrado na Parte 0. |
| Log group `/aws/lambda/horizontech-raw-ingestion` | ativo, retenção 7 dias | Retenção curta limita o custo; guarda a evidência da Parte 1 durante a avaliação. |

**O que é da conta-matriz e não do projeto** (aparece no Cost Explorer, mas não foi
criado por este desafio e não pode ser removido daqui):

| Recurso | Origem |
|---|---|
| AWS Config (0,369 USD/mês medidos) | AWS Control Tower da conta-matriz |
| Tax (0,05 USD) | conta compartilhada |
| AWS CloudFormation, CloudTrail, KMS, SNS, SQS | Control Tower e infraestrutura da conta-matriz |
| Lambdas `aws-controltower-NotificationForwarder` e `StackSet-account-password-policy-…` com suas roles e log groups | Control Tower |
| Log group de VPC Flow Logs (retenção 90 dias) | Control Tower |
| Role `AWSReservedSSO_AlunoAdmin_*` | AWS IAM Identity Center, acesso SSO do aluno |
| Role `horizontech-raw-ingestion-role-hra26swg` (removida) | criada pelo console do aluno — era a única do extrato que ainda podia ser removida, e foi |

Do extrato do Cost Explorer, os únicos centavos atribuíveis ao projeto são 0,000617 USD
de S3. O restante (0,42 USD) é infraestrutura da conta compartilhada que existiria com ou
sem o desafio. É por isso que a estimativa da Parte 5 usa preços da Price List API
aplicados às premissas (§5.1) e não o total do Cost Explorer: o total da conta não
separa o gasto do projeto do gasto da plataforma.

**Nada foi removido que seja necessário para reexecutar ou verificar qualquer Parte.**
O que foi removido era lixo de teste ou órfão.

---

## Stretch (opcional): guardrail

> Stretch não executado nesta entrega.
