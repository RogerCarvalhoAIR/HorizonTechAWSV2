
set -u

ACCOUNT_ID="359115136300"
REGION="us-east-1"
BUCKET="horizontech-aws-roger"
ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/horizontech-raw-ingestion-role"

CREDS=$(aws sts assume-role \
  --role-arn "$ROLE_ARN" \
  --role-session-name teste-acesso \
  --query 'Credentials.[AccessKeyId,SecretAccessKey,SessionToken]' \
  --output text) || { echo "nao consegui assumir a Role"; exit 1; }

export AWS_ACCESS_KEY_ID=$(echo "$CREDS" | awk '{print $1}')
export AWS_SECRET_ACCESS_KEY=$(echo "$CREDS" | awk '{print $2}')
export AWS_SESSION_TOKEN=$(echo "$CREDS" | awk '{print $3}')

echo "identidade assumida:"
aws sts get-caller-identity --region "$REGION"

printf 'teste de acesso negado\n' > /tmp/teste.txt

echo
echo "== 1. PERMITIDO: put em raw/_processed/ =="
aws s3api put-object --bucket "$BUCKET" --key raw/_processed/teste-acesso.txt \
  --body /tmp/teste.txt --region "$REGION"; echo "exit=$?"

echo
echo "== 2. NEGADO: put em raw/ raiz =="
aws s3api put-object --bucket "$BUCKET" --key raw/teste-acesso.txt \
  --body /tmp/teste.txt --region "$REGION"; echo "exit=$?"

echo
echo "== 3. NEGADO: put em trusted/ =="
aws s3api put-object --bucket "$BUCKET" --key trusted/teste-acesso.txt \
  --body /tmp/teste.txt --region "$REGION"; echo "exit=$?"

echo
echo "== 4. NEGADO: listar o bucket (sem s3:ListBucket) =="
aws s3api list-objects-v2 --bucket "$BUCKET" --region "$REGION"; echo "exit=$?"

echo
echo "== 5. NEGADO: get em trusted/ =="
aws s3api get-object --bucket "$BUCKET" --key trusted/teste-acesso.txt \
  /tmp/baixado.txt --region "$REGION"; echo "exit=$?"

echo
echo "== 6. NEGADO: apagar (sem s3:DeleteObject) =="
aws s3api delete-object --bucket "$BUCKET" --key raw/_processed/teste-acesso.txt \
  --region "$REGION"; echo "exit=$?"

# Limpeza: a Role nao pode apagar. Desfaz a sessao assumida e apaga com a
# identidade original do CloudShell.
unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN
aws s3 rm "s3://${BUCKET}/raw/_processed/teste-acesso.txt" --region "$REGION" >/dev/null 2>&1
rm -f /tmp/teste.txt /tmp/baixado.txt

echo
echo "Esperado: exit=0 no item 1 e AccessDenied nos itens 2 a 6."
