#!/usr/bin/env bash
# Fotografa, só com leitura, o que já existe nas duas nuvens. Serve para provar que as outras frentes não mudaram.
#   inventario.sh PASTA                  grava uma lista por assunto
#   inventario.sh --comparar ANTES DEPOIS  aceita só linhas novas da Alexandria
# As listas ficam fora do repositório: trazem nomes de recursos e de contas.
set -uo pipefail
if [ "${1:-}" = --comparar ]; then
  [ -d "${2:-}" ] && [ -d "${3:-}" ] && [ -f "$2/completo" ] && [ -f "$3/completo" ] || { echo "Faltam dois inventários completos"; exit 1; }
  [ "$(ls "$2")" = "$(ls "$3")" ] || { echo "REPROVADO: os inventários não têm as mesmas listas"; exit 1; }
  FORA="$(diff -r "$2" "$3" | grep '^[<>]' | grep -viE '^> .*(alexandria)' || true)"
  [ -z "$FORA" ] || { echo "REPROVADO, mudanças fora da Alexandria:"; echo "$FORA"; exit 1; }
  echo "OK: só há acréscimos da Alexandria"; diff -r "$2" "$3" | grep -c '^>' | sed 's/^/Linhas novas: /'; exit 0
fi
D="${1:?informe a pasta}"; mkdir -p "$D"; [ -z "$(ls -A "$D")" ] || { echo "A pasta precisa estar vazia"; exit 1; }
P=innate-gizmo-464917-m6; FALHAS=0
lista() { # nome, comando...
  local n="$1"; shift
  if "$@" 2>"$D/.erro" | LC_ALL=C sort > "$D/$n"; then echo "$n: $(wc -l < "$D/$n")"; else FALHAS=$((FALHAS + 1)); echo "$n: SEM ACESSO ($(head -c 200 "$D/.erro" | tr '\n' ' '))"; fi
}
set -o pipefail
g() { gcloud "$@" --project="$P" --quiet; }
lista gcp-servicos g services list --enabled --format='value(config.name)'
lista gcp-buckets g storage buckets list --format='value(name,location)'
lista gcp-bigquery bq --project_id="$P" --format=json ls --max_results=1000
lista gcp-contas-de-servico g iam service-accounts list --format='value(email)'
lista gcp-papeis g iam roles list --format='value(name)'
lista gcp-federacao g iam workload-identity-pools list --location=global --format='value(name)'
lista gcp-permissoes gcloud projects get-iam-policy "$P" --flatten='bindings[].members' --format='value(bindings.role,bindings.members)'
lista gcp-run g run services list --format='value(metadata.name)'
lista gcp-run-jobs g run jobs list --format='value(metadata.name)'
lista gcp-disponibilidade g monitoring uptime list-configs --format='value(name,displayName)'
if [ -n "${CONTA_DE_FATURAMENTO:-}" ]; then
  lista gcp-orcamentos gcloud billing budgets list --billing-account="$CONTA_DE_FATURAMENTO" --format='value(displayName,amount.specifiedAmount.units)'
else FALHAS=$((FALHAS + 1)); echo "gcp-orcamentos: defina CONTA_DE_FATURAMENTO"; fi
lista aws-conta aws sts get-caller-identity --query Account --output text
lista aws-buckets aws s3api list-buckets --query 'Buckets[].[Name]' --output text
lista aws-papeis aws iam list-roles --query 'Roles[].[RoleName]' --output text
lista aws-papel-dos-sites aws iam get-role --role-name github-alexandria-sites --query Role.AssumeRolePolicyDocument --output json
lista aws-provedores aws iam list-open-id-connect-providers --query 'OpenIDConnectProviderList[].[Arn]' --output text
lista aws-cloudfront aws cloudfront list-distributions --query 'DistributionList.Items[].[Id,DomainName]' --output text
lista aws-athena aws athena list-work-groups --region us-east-1 --query 'WorkGroups[].[Name,State]' --output text
lista aws-glue aws glue get-databases --region us-east-1 --query 'DatabaseList[].[Name]' --output text
lista aws-orcamentos aws budgets describe-budgets --account-id 000185047928 --query 'Budgets[].[BudgetName,BudgetLimit.Amount]' --output text
lista aws-etiquetas-de-custo aws ce list-cost-allocation-tags --query 'CostAllocationTags[].[TagKey,Status]' --output text
rm -f "$D/.erro"
[ $FALHAS = 0 ] || { echo "INCOMPLETO: $FALHAS listas sem resposta. Não prossiga."; exit 1; }
touch "$D/completo"; echo "OK: inventário completo em $D"
