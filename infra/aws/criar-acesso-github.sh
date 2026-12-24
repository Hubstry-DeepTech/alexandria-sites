#!/usr/bin/env bash
# Cria na AWS o acesso sem senha do GitHub, restrito aos arquivos dos dois sites Alexandria.
# Rodar uma vez no AWS CloudShell. Pode ser repetido sem duplicar nada.
set -euo pipefail
CONTA=000185047928; PAPEL=github-alexandria-sites
[[ "$(aws sts get-caller-identity --query Account --output text)" == "$CONTA" ]] || { echo "Conta AWS errada"; exit 1; }
PROV="arn:aws:iam::$CONTA:oidc-provider/token.actions.githubusercontent.com"
aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$PROV" >/dev/null 2>&1 \
  || aws iam create-open-id-connect-provider --url https://token.actions.githubusercontent.com --client-id-list sts.amazonaws.com >/dev/null
CONF="$(cat "$(dirname "$0")/confianca-github.json")"  # só o fluxo publicar.yml, na main
PERM="$(cat <<J
{"Version":"2012-10-17","Statement":[
{"Effect":"Allow","Action":"s3:PutObject","Resource":[
"arn:aws:s3:::alexandria-landing-2025/index.html","arn:aws:s3:::alexandria-landing-2025/app.js","arn:aws:s3:::alexandria-landing-2025/linguagens.json",
"arn:aws:s3:::alexandria-hubstry/index.html","arn:aws:s3:::alexandria-hubstry/app.js","arn:aws:s3:::alexandria-hubstry/linguagens.json"]},
{"Effect":"Allow","Action":["cloudfront:CreateInvalidation","cloudfront:GetInvalidation"],"Resource":[
"arn:aws:cloudfront::$CONTA:distribution/E12Q03MCTDT9LP","arn:aws:cloudfront::$CONTA:distribution/EUUGOY52GI04W"]}]}
J
)"
if aws iam get-role --role-name "$PAPEL" >/dev/null 2>&1; then
  aws iam update-assume-role-policy --role-name "$PAPEL" --policy-document "$CONF"
else
  aws iam create-role --role-name "$PAPEL" --assume-role-policy-document "$CONF" --max-session-duration 3600 --description "Publicacao dos sites Alexandria pelo GitHub Actions" >/dev/null
fi
aws iam put-role-policy --role-name "$PAPEL" --policy-name publicar-sites --policy-document "$PERM"
echo "PRONTO: papel $PAPEL"
