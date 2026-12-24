#!/usr/bin/env bash
# Restringe o acesso do GitHub à AWS ao fluxo publicar.yml, na main. Só troca a política de confiança do papel; as permissões não mudam.
# Rodar no AWS CloudShell. Uso: restringir-acesso-github.sh            guarda a política atual, valida a nova e aplica
#                              restringir-acesso-github.sh ARQUIVO    volta à política guardada em ARQUIVO
set -euo pipefail
CONTA=000185047928; PAPEL=github-alexandria-sites
NOVA="${1:-$(cd "$(dirname "$0")" && pwd)/confianca-github.json}"
[ "$(aws sts get-caller-identity --query Account --output text)" = "$CONTA" ] || { echo "Conta AWS errada. Nada foi alterado."; exit 1; }
igual() { python3 -c 'import json,sys; sys.exit(json.load(open(sys.argv[1])) != json.load(open(sys.argv[2])))' "$1" "$2"; }
atual() { aws iam get-role --role-name "$PAPEL" --query Role.AssumeRolePolicyDocument --output json; }
COPIA="$(mktemp "$HOME/confianca-$PAPEL-$(date -u +%Y%m%dT%H%M%SZ)-XXXX.json")"  # nome único: nunca sobrescreve uma cópia anterior
atual > "$COPIA"; [ -s "$COPIA" ]
echo "Política atual guardada em $COPIA:"; cat "$COPIA"
PROBLEMAS="$(aws accessanalyzer validate-policy --region us-east-1 --policy-type RESOURCE_POLICY --validate-policy-resource-type AWS::IAM::AssumeRolePolicyDocument --policy-document "file://$NOVA" --query 'findings[?findingType==`ERROR` || findingType==`SECURITY_WARNING`].[findingType,issueCode,findingDetails]' --output text)"
[ -z "$PROBLEMAS" ] || { echo "A AWS apontou problema na política nova. Nada foi alterado."; echo "$PROBLEMAS"; exit 1; }
if ! igual "$COPIA" "$NOVA"; then aws iam update-assume-role-policy --role-name "$PAPEL" --policy-document "file://$NOVA"; fi
atual > "$COPIA.depois"
igual "$COPIA.depois" "$NOVA" || { echo "A política gravada não é a esperada. Para voltar: bash $0 $COPIA"; exit 1; }
echo "PRONTO: política nova gravada e conferida:"; cat "$COPIA.depois"
echo "Para voltar: bash $0 $COPIA"
