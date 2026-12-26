#!/usr/bin/env bash
# Elimina o armazenamento e os recursos da Alexandria nas nuvens, uma fase por vez, no Cloud Shell. Ver infra/desligar.md.
#   desligar.sh mostrar  gcp|aws                        só leitura: o que ainda ocupa espaço
#   desligar.sh esvaziar gcp|aws APAGAR-DADOS-ALEXANDRIA  apaga objetos, versões e tabelas (sem volta)
#   desligar.sh planejar gcp|aws                        plano de remoção, conferido pela trava, com o SHA-256
#   desligar.sh destruir gcp|aws SHA                    aplica exatamente o plano aprovado
#   desligar.sh estado   APAGAR-ESTADO-ALEXANDRIA       por último: apaga o bucket de estado, se nada restou nas duas
set -euo pipefail
cd "$(dirname "$0")/.."; umask 077
D="${HOME:?}/.alexandria-5b"; mkdir -p "$D"; export PATH="$PATH:/tmp/ferramentas"
. infra/comum.sh
PROJETO=innate-gizmo-464917-m6; GCS="$PROJETO-alexandria-dados"; ESTADO="$PROJETO-alexandria-estado"; S3=hubstry-alexandria-dados
F="${1:-}"; N="${2:-}"
tabelas_bq() { bq --project_id="$PROJETO" --format=json ls --max_results=1000 "$PROJETO:alexandria" | python3 -c 'import json,sys; [print(t["tableReference"]["tableId"]) for t in json.loads(sys.stdin.read() or "[]")]'; }
tabelas_glue() { aws glue get-tables --region us-east-1 --database-name alexandria --query 'TableList[].Name' --output json | python3 -c 'import json,sys; [print(t) for t in json.load(sys.stdin) or []]'; }
# Um lote de até 1.000 versões e marcas de exclusão, no formato que a remoção pede; vazio quando acabou
lote_s3() { aws s3api list-object-versions --bucket "$S3" --max-items 1000 --output json | python3 -c '
import json, sys
r = json.loads(sys.stdin.read() or "{}"); o = [{"Key": x["Key"], "VersionId": x["VersionId"]} for c in ("Versions", "DeleteMarkers") for x in r.get(c) or []]
print(json.dumps({"Objects": o[:1000], "Quiet": True}) if o else "", end="")'; }
nuvem_valida() { case "$N" in gcp|aws) ;; *) echo "Informe gcp ou aws"; exit 1 ;; esac; }
case "$F" in
  mostrar) nuvem_valida; preparar
    if [ "$N" = gcp ]; then gcloud storage du --summarize --all-versions "gs://$GCS"; tabelas_bq
    else L="$(lote_s3)"; [ -n "$L" ] && echo "O bucket $S3 ainda tem objetos ou versões" || echo "O bucket $S3 está vazio"; tabelas_glue; fi ;;
  esvaziar) nuvem_valida; [ "${3:-}" = APAGAR-DADOS-ALEXANDRIA ] || { echo "Isto apaga sem volta os dados da Alexandria em $N. O GitHub continua com tudo. Para seguir: esvaziar $N APAGAR-DADOS-ALEXANDRIA"; exit 1; }
    preparar
    if [ "$N" = gcp ]; then
      gcloud storage buckets update "gs://$GCS" --project="$PROJETO" --clear-soft-delete  # senão o que for apagado ainda é cobrado por dias
      if [ -n "$(gcloud storage ls --all-versions --recursive "gs://$GCS")" ]; then gcloud storage rm --recursive --all-versions "gs://$GCS/**"; fi
      tabelas_bq | while read -r t; do bq --project_id="$PROJETO" rm -f -t "$PROJETO:alexandria.$t"; done
    else
      while L="$(lote_s3)"; [ -n "$L" ]; do printf %s "$L" > "$D/lote.json"; aws s3api delete-objects --bucket "$S3" --delete "file://$D/lote.json" > "$D/resposta"
        if grep -q '"Errors"' "$D/resposta"; then cat "$D/resposta"; exit 1; fi; done
      tabelas_glue | while read -r t; do aws glue delete-table --region us-east-1 --database-name alexandria --name "$t"; done
      # O histórico de consultas impede a remoção comum do grupo de trabalho
      aws athena delete-work-group --region us-east-1 --work-group alexandria --recursive-delete-option
    fi
    echo "OK: dados da Alexandria removidos em $N" ;;
  planejar) nuvem_valida; preparar; no_main; tofu_pronto
    rm -rf "$D/fim-$N"; mkdir -p "$D/fim-$N"; cp infra/tofu/"$N"/*.tf infra/tofu/"$N"/.terraform.lock.hcl "$D/fim-$N/"
    sed -i 's/prevent_destroy = true/prevent_destroy = false/' "$D/fim-$N/main.tf"  # só nesta cópia
    tofu -chdir="$D/fim-$N" init -input=false -lockfile=readonly > /dev/null
    tofu -chdir="$D/fim-$N" plan -destroy -input=false -out="$D/fim-$N/fim.tfplan" > "$D/fim-$N/saida.txt" || { cat "$D/fim-$N/saida.txt"; exit 1; }
    tofu -chdir="$D/fim-$N" show -json "$D/fim-$N/fim.tfplan" | python3 infra/tofu/conferir_plano.py "$N" --destruir
    grep '^  # ' "$D/fim-$N/saida.txt" || true; sha256sum "$D/fim-$N/fim.tfplan" | cut -d' ' -f1 ;;
  destruir) nuvem_valida; preparar; tofu_pronto
    echo "${3:?informe o SHA-256 aprovado}  $D/fim-$N/fim.tfplan" | sha256sum -c --status || { echo "O plano não é o aprovado; nada foi removido"; exit 1; }
    tofu -chdir="$D/fim-$N" show -json "$D/fim-$N/fim.tfplan" | python3 infra/tofu/conferir_plano.py "$N" --destruir
    tofu -chdir="$D/fim-$N" apply -input=false "$D/fim-$N/fim.tfplan"; rm -rf "$D/fim-$N"; echo "OK: recursos da Alexandria removidos em $N" ;;
  estado) [ "$N" = APAGAR-ESTADO-ALEXANDRIA ] || { echo "Para seguir: estado APAGAR-ESTADO-ALEXANDRIA"; exit 1; }
    preparar; tofu_pronto
    for n in gcp aws; do iniciar $n; R="$(tofu -chdir=infra/tofu/$n state list)"; [ -z "$(grep -v '^data\.' <<< "$R" || true)" ] || { echo "Ainda há recursos em $n:"; echo "$R"; exit 1; }; done
    gcloud storage buckets update "gs://$ESTADO" --project="$PROJETO" --clear-soft-delete
    gcloud storage rm --recursive --all-versions "gs://$ESTADO"; echo "OK: nada da Alexandria restou no armazenamento" ;;
  *) sed -n '3,7p' "$0"; exit 1 ;;
esac
