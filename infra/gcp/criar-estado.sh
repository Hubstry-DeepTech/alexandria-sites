#!/usr/bin/env bash
# Cria o bucket que guarda o estado do OpenTofu. Vem antes dele: o OpenTofu não pode guardar o estado num lugar que ainda não existe.
#   criar-estado.sh           só mostra o que faria
#   criar-estado.sh --criar   cria, se não existir, e confere as proteções
set -euo pipefail
PROJETO=innate-gizmo-464917-m6; BUCKET=innate-gizmo-464917-m6-alexandria-estado
ler() { gcloud storage buckets describe "gs://$BUCKET" --project="$PROJETO" --raw --format=json; }
[ "$(gcloud projects describe "$PROJETO" --format='value(projectId)')" = "$PROJETO" ] || { echo "Sem acesso ao projeto $PROJETO"; exit 1; }
if ERRO="$(ler 2>&1 >/dev/null)"; then
  echo "O bucket $BUCKET já existe; nada a criar."
elif ! grep -qiE '404|not found' <<< "$ERRO"; then
  echo "Não consegui saber se o bucket existe: $ERRO"; exit 1
elif [ "${1:-}" != --criar ]; then
  echo "Criaria gs://$BUCKET em us-central1, privado, com versões e 30 dias para recuperar o que for apagado."; exit 0
else
  gcloud storage buckets create "gs://$BUCKET" --project="$PROJETO" --location=us-central1 --uniform-bucket-level-access --public-access-prevention --soft-delete-duration=30d
  gcloud storage buckets update "gs://$BUCKET" --versioning --update-labels=projeto=alexandria
fi
ler | NUMERO="$(gcloud projects describe "$PROJETO" --format='value(projectNumber)')" python3 -c '
import json, os, sys
b = json.load(sys.stdin); iam = b.get("iamConfiguration", {})
faltas = [n for n, ok in {
    "pertence ao projeto certo": str(b.get("projectNumber")) == os.environ["NUMERO"],
    "guarda versões": b.get("versioning", {}).get("enabled") is True,
    "acesso só por IAM": iam.get("uniformBucketLevelAccess", {}).get("enabled") is True,
    "acesso público bloqueado": iam.get("publicAccessPrevention") == "enforced",
    "30 dias de recuperação": int(b.get("softDeletePolicy", {}).get("retentionDurationSeconds", 0)) >= 2592000,
    "etiqueta projeto=alexandria": b.get("labels", {}).get("projeto") == "alexandria"}.items() if not ok]
sys.exit("REPROVADO, falta: " + "; ".join(faltas) if faltas else print("OK: bucket de estado protegido"))'
