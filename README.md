# Desafio 1 — do dado ao assistente na nuvem

Fellowship AWS AI FDE Foundations · Turma SEP26 · Fase 2 · Sprints 1 e 2

Leva para a AWS o corpus de políticas da Horizonte Tech (12 documentos, 46 seções) e o
assistente do Desafio Bootcamp, agora com resposta gerada por um modelo do Amazon Bedrock
e citação da fonte.

- Conta AWS: 359115136300 (us-east-1)
- Bucket: `horizontech-aws-roger` — zonas `raw/`, `trusted/`, `refined/`
- Database Glue: `horizontech` — tabelas `documentos` e `chunks`
- Modelo: `us.amazon.nova-lite-v1:0`

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `saidas.md` | Evidência de cada Parte, com os números medidos na conta. |
| `reflexao.md` | Reflexão por escrito. |
| `infra/iam/` | Política da Role da Lambda e trust policies. |
| `infra/s3-notification-raw.json` | Notificação S3 → Lambda no prefixo `raw/`. |
| `infra/scripts/` | Deploy, teste, limpeza, execução da Parte 4 e cálculo de custo. |
| `src/lambda/` | Função Lambda de ingestão. |
| `src/etl/` | ETL raw → trusted (Parquet particionado). |
| `src/assistente/` | Assistente com `buscar()` e `responder()` no Bedrock. |
| `sql/` | Consultas do Athena. |
| `docs/bootcamp/` | Material do Desafio Bootcamp, mantido como referência. |

## Decisões

- **Permissões da Role da Lambda em 4 blocos** (`logs`, `s3:GetObject` em `raw/*`,
  `s3:ListBucket` com condição no prefixo dos marcadores, `s3:PutObject` em
  `raw/_processed/*`). A função só faz o que precisa, e testar listagem fora do prefixo
  dá `AccessDenied` (ver saidas 0.4). O custo é manter a política à mão: qualquer ação
  nova exige editar o JSON. Descartei usar `AmazonS3FullAccess`, que resolveria em um
  clique mas não passa na rubrica de menor privilégio.

- **`s3:ListBucket` voltou depois de ter sido tirado.** A primeira versão da política não
  tinha `ListBucket`, e a função quebrava: sem essa permissão o S3 devolve 403 em vez de
  404 para marcador inexistente, e a função não distingue "não existe" de "sem
  permissão". A saída foi colocar `s3:ListBucket` com condição
  `s3:prefix = raw/_processed/*`. É uma condição a mais para explicar, mas evita dar
  listagem do bucket inteiro.

- **Idempotência por marcador + sha256.** A função lê o arquivo com `GetObject` (que ela
  já precisava para gravar metadados), calcula o sha256 e compara com o do marcador.
  Reenviar o mesmo arquivo não grava nada; e um conteúdo diferente com o mesmo nome é
  detectado pelo hash. O custo é baixar o objeto inteiro em vez de só ler o cabeçalho,
  o que não pesa em arquivos de centenas de bytes.

- **Marcadores em `raw/_processed/`.** Os 13 arquivos originais ficam intactos; o marcador
  mora num subprefixo que também recebe evento do S3. O handler ignora `raw/_processed/`
  logo no início, então não há laço. O efeito colateral é que quem listar `raw/`
  recursivamente vê os marcadores e precisa filtrar.

- **Partição de `chunks` por `status`.** O padrão de consulta do projeto filtra por
  vigência — o assistente só ranqueia documento vigente — então a consulta mais comum lê
  uma partição só. Medido: 4.057 bytes com filtro contra 4.652 sem filtro, lendo a coluna
  `texto` (saidas 2.3). A partição `revogada` existe para a reconciliação.

- **`athena-results/` fora das três zonas.** Resultado de consulta é CSV temporário, não
  dado de negócio. Ficou num prefixo próprio na raiz do bucket. O bucket ganhou um quarto
  prefixo além das três zonas pedidas.

- **`buscar()` intacta, `responder()` gerando.** A busca continua TF-IDF com regra de
  vigência e threshold 0.29. O `responder()` só chama o Bedrock quando o score passa do
  threshold; abaixo dele devolve `STATUS nao_encontrado` sem chamar o modelo.

- **Nova Lite em vez de Claude.** A conta da turma não tem o formulário de use case do
  Anthropic liberado — Haiku 4.5 dá `ResourceNotFoundException`. O Nova Lite funciona sem
  formulário. O assistente roda de fato, mas a comparação com o Claude ficou de fora.

- **Prompt guarda contra repetir a pergunta.** Na primeira rodada a P06 devolveu a pergunta
  em vez da resposta. O prompt passou a dizer "frase direta que responda a pergunta, não
  repita a pergunta". As 10 respostas ficaram certas, mas o prompt ficou maior e o custo
  das 10 subiu de 0,00012180 para 0,00013548 USD.

## Custo estimado

Preços tirados da AWS Price List API (us-east-1), conferidos com
`infra/scripts/pricing.py --conferir`. Precisas de uso e cálculo completo em
`saidas.md` §5.1.

| Componente | Custo mensal estimado |
|---|---|
| S3 | 0,0012 USD |
| Lambda | 0,0124 USD |
| Athena | 0,0005 USD |
| Bedrock | 0,0081 USD |
| CloudWatch Logs | 0,0265 USD |
| Glue Crawler (1 execução) | 0,4400 USD |
| **Total** | **0,4887 USD/mês** |

Dentro do limite de 5 USD/mês do programa. O Glue Crawler é quase 90% do total porque é
cobrado por DPU-hora mesmo quando acaba em segundos — daí a premissa de uma execução por
mês, só quando a estrutura muda.

O Cost Explorer do mês mostrou 0,4198 USD, abaixo da estimativa, mas a composição é
outra: 0,369 USD são de AWS Config e 0,05 USD de Tax, que são da conta-matriz
compartilhada, não do projeto. Do projeto aparece só 0,000617 USD de S3. Está detalhado
em `saidas.md` §5.1.1.

## Como usei IA

Usei o Claude (Claude Code) como copiloto ao longo das Sprints: para rascunhar a
política da Role, escrever a função Lambda, montar as consultas SQL e calibrar o prompt
do Bedrock. Em cada Parte eu conferia o resultado contra a AWS — rodando o comando,
olhando o log ou executando a consulta — e corrigia o que não batia.

- **Parte 0**: pedi as permissões da Role com justificativa. Aceitei a separação em
  blocos (log, leitura em `raw/*`, escrita em `raw/_processed/*`). Rejeitei usar
  `head_object` só para checar o marcador: ele não diz se o conteúdo mudou, então troquei
  por `GetObject` + sha256.

- **Parte 1**: pedi a função Lambda. Aceitei o tratamento de `ClientError` para 404.
  Rejeitei colocar `s3:ListBucket` logo na primeira versão "por garantia" — só aceitei
  depois que a conta mostrou que sem ele o S3 devolve 403 e a função quebra.

- **Parte 2**: pedi as consultas do Athena. Aceitei o JOIN entre `documentos` e `chunks`
  e a comparação com/sem filtro de partição. Rejeitei gravar os resultados em
  `refined/athena-results/`, porque `refined/` é zona de dado para consumo.

- **Parte 3**: pedi a bateria de verificações. Aceitei as quatro consultas (contagem,
  nulos, duplicidade, schema) e a reconciliação por documento. Rejeitei tratar o
  `vigencia_inicio` como "não bloqueante": o tipo `date` importa para comparação de data,
  e validei com uma consulta de data depois da conversão.

- **Parte 4**: pedi para calibrar o prompt. Rejeitei "uma frase curta" na primeira
  versão, porque foi justamente isso que fez a P06 devolver a pergunta. Aceitei a
  instrução de escrever "nao encontrei no trecho" quando o trecho não responder — que o
  modelo nunca precisou usar porque a P10 é barrada pelo threshold antes da chamada.

- **Parte 5**: pedi a estimativa de custo. Rejeitei os números "de cabeça" e procurei os
  preços na AWS Price List API (11 itens conferidos). Também rejeitei usar o total do
  Cost Explorer como custo do projeto, porque ele inclui AWS Config da conta-matriz.

- **Parte 6**: Utilizei para organizar os arquivos de evidências na linguagem de markdown
  e para me auxiliar no push e pool request no GitHub.
  

## Como reproduzir

1. Subir o bucket com zonas `raw/`, `trusted/`, `refined/`.
2. Criar a Role `horizontech-raw-ingestion-role` com a trust policy do `infra/iam/`.
3. Criar a política `horizontech-raw-ingestion-policy` (4 statements, ver
   `infra/iam/horizontech-raw-ingestion-policy.json`) e anexar à Role.
4. Criar a função Lambda `horizontech-raw-ingestion` com o código de `src/lambda/`,
   handler `ingestao_raw.lambda_handler`, timeout 10 s, 128 MB, variável
   `BUCKET=horizontech-aws-roger`.
5. Configurar o evento S3 no prefixo `raw/` (`infra/s3-notification-raw.json`) e a
   permissão `lambda:InvokeFunction` para o S3.
6. Rodar `bash infra/scripts/deploy-parte1.sh` no CloudShell para enviar os 13 arquivos.
   Conferir os 13 marcadores em `raw/_processed/` e o log em
   `/aws/lambda/horizontech-raw-ingestion`. Reenviar um arquivo e ver `ja processado`.
7. Rodar `python3 src/etl/etl_trusted.py` no CloudShell para gerar os Parquet em
   `trusted/`.
8. Criar as tabelas `documentos` e `chunks` no database `horizontech` do Glue Catalog
   apontando para `trusted/` (a tabela `chunks` com partição `status`).
9. Configurar o output location do Athena e rodar `sql/consultas_athena.sql`.
10. Rodar o assistente: `python infra/scripts/rodar-parte4.py` (lê o bucket e chama o
    Bedrock; precisa de credenciais AWS no ambiente).
11. Rodar `python infra/scripts/pricing.py` para o custo estimado.
