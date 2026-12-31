
set -euo pipefail

ACCOUNT_ID="359115136300"
REGION="us-east-1"
BUCKET="horizontech-aws-roger"
FUNCAO="horizontech-raw-ingestion"
ROLE="horizontech-raw-ingestion-role"

TIMEOUT=10

cd src/lambda
rm -f /tmp/ingestao_raw.zip
zip -j /tmp/ingestao_raw.zip ingestao_raw.py
cd ../..

if aws lambda get-function --function-name "$FUNCAO" >/dev/null 2>&1; then
  aws lambda update-function-code \
    --function-name "$FUNCAO" \
    --zip-file fileb:///tmp/ingestao_raw.zip \
    --region "$REGION" >/dev/null
  echo "funcao atualizada"
else
  aws lambda create-function \
    --function-name "$FUNCAO" \
    --runtime python3.12 \
    --role "arn:aws:iam::${ACCOUNT_ID}:role/${ROLE}" \
    --handler ingestao_raw.lambda_handler \
    --zip-file fileb:///tmp/ingestao_raw.zip \
    --timeout "$TIMEOUT" \
    --memory-size 128 \
    --environment "Variables={BUCKET=$BUCKET}" \
    --region "$REGION" >/dev/null
  echo "funcao criada"
fi

aws lambda add-permission \
  --function-name "$FUNCAO" \
  --statement-id "s3-invoke" \
  --action "lambda:InvokeFunction" \
  --principal s3.amazonaws.com \
  --source-arn "arn:aws:s3:::${BUCKET}" \
  --region "$REGION" >/dev/null 2>&1 || echo "permissao de invocacao ja existe"

aws s3api put-bucket-notification-configuration \
  --bucket "$BUCKET" \
  --notification-configuration "{
    \"LambdaFunctionConfigurations\": [{
      \"Id\": \"ingestao-raw\",
      \"LambdaFunctionArn\": \"arn:aws:lambda:${REGION}:${ACCOUNT_ID}:function:${FUNCAO}\",
      \"Events\": [\"s3:ObjectCreated:*\"],
      \"Filter\": {\"Key\": {\"FilterRules\": [{\"Name\": \"prefix\", \"Value\": \"raw/\"}]}}
    }]
  }" \
  --region "$REGION"

echo "evento configurado:"
aws s3api get-bucket-notification-configuration --bucket "$BUCKET" --region "$REGION"

echo
echo "enviando arquivos para raw/"
for f in corpus/*.md; do
  aws s3 cp "$f" "s3://${BUCKET}/raw/$(basename "$f")" --region "$REGION" --quiet
done
aws s3 cp metadados.csv "s3://${BUCKET}/raw/metadados.csv" --region "$REGION" --quiet

echo "enviados 13 arquivos"
echo
echo "verificar:"
echo "  aws s3 ls s3://${BUCKET}/raw/"
echo "  aws s3 ls s3://${BUCKET}/raw/_processed/"
echo "  aws logs tail /aws/lambda/${FUNCAO} --since 5m"
