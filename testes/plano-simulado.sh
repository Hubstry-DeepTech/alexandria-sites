#!/usr/bin/env bash
# Gera um plano de criação com credenciais falsas e estado local, numa cópia descartável. Não fala com a sua conta.
set -euo pipefail
cd "$(dirname "$0")/.."
SAIDA=$(mkdir -p "$1" && cd "$1" && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
for d in gcp aws; do
  cp -r infra/tofu/$d "$T/$d"; rm -rf "$T/$d/.terraform"
  if [ $d = gcp ]; then
    PROVEDOR='provider "google" {
  access_token = "falso"
}'
  else
    PROVEDOR='provider "aws" {
  access_key                  = "falso"
  secret_key                  = "falso"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
  allowed_account_ids         = null
}'
  fi
  printf 'terraform {\n  backend "local" {}\n}\n%s\n' "$PROVEDOR" > "$T/$d/simulacao_override.tf"
  (cd "$T/$d"
   tofu init -input=false -lockfile=readonly > /dev/null
   tofu validate
   TF_VAR_numero_do_projeto=123456 TF_VAR_conta_de_faturamento=000000-000000-000000 TF_VAR_email_do_alerta=teste@example.com tofu plan -input=false -refresh=false -lock=false -out=p.tfplan > saida.txt 2>&1 || { cat saida.txt; exit 1; }
   tofu show -json p.tfplan > "$SAIDA/$d.json")
  python3 infra/tofu/conferir_plano.py $d < "$SAIDA/$d.json"
done
