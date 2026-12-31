
set -u

REGION="us-east-1"
BUCKET="horizontech-aws-roger"
FUNCAO="horizontech-raw-ingestion"
LOG_GROUP="/aws/lambda/${FUNCAO}"

echo "== O que vou remover =="
echo "- Funcao Lambda ${FUNCAO}"
echo "- Evento S3 do bucket (notification)"
echo "- Log group ${LOG_GROUP} (opcional: comente a linha abaixo se quiser manter a evidencia)"
echo
echo "(Role, politica IAM, tabelas do Glue e bucket permanecem)"
echo

echo "== Remover funcao Lambda =="
aws lambda delete-function --function-name "$FUNCAO" --region "$REGION"
echo "funcao removida"

echo
echo "== Remover evento S3 =="
aws s3api delete-bucket-notification-configuration --bucket "$BUCKET" --region "$REGION"
echo "evento removido"

echo
echo "== Remover log group =="
aws logs delete-log-group --log-group-name "$LOG_GROUP" --region "$REGION"
echo "log group removido"

echo
echo "== Verificacao =="
aws lambda list-functions --region "$REGION" \
  --query 'Functions[?FunctionName==`horizontech-raw-ingestion`].FunctionName'
aws s3api get-bucket-notification-configuration --bucket "$BUCKET" --region "$REGION"
aws logs describe-log-groups --region "$REGION" \
  --log-group-name-prefix "$LOG_GROUP" \
  --query 'logGroups[].logGroupName'
