#!/usr/bin/env bash
# Elimina o armazenamento e os recursos da Alexandria nas nuvens, uma fase por vez, no Cloud Shell. Ver infra/desligar.md.
# mostrar e planejar são de leitura; destruir NUVEM SHA exige plano e inventário.
# planejar-estado e estado SHA tratam o último bucket separadamente.
set -euo pipefail
cd "$(dirname "$0")/.."; umask 077
D="${HOME:?}/.alexandria-5b"; mkdir -p "$D"; export PATH="$PATH:/tmp/ferramentas"
. infra/comum.sh
PROJETO=innate-gizmo-464917-m6; GCS="$PROJETO-alexandria-dados"; ESTADO="$PROJETO-alexandria-estado"; S3=hubstry-alexandria-dados
F="${1:-}"; N="${2:-}"
# O hash inclui o plano binário e a lista completa, não só o nome do bucket.
resumo() { (cd "$P"; sha256sum lista commit "$@" | sha256sum | cut -d' ' -f1); }
aprovar() {
  local h="$1"; shift
  [[ "$h" =~ ^[a-f0-9]{64}$ ]] && [ "$h" = "$(resumo "$@")" ] && [ "$(git rev-parse HEAD)" = "$(cat "$P/commit")" ] || { echo "Aprovação inválida"; exit 1; }
  python3 infra/lista_fim.py "$N" > "$P/agora"
  cmp "$P/lista" "$P/agora" || { echo "Inventário mudou; refaça o plano"; exit 1; }
}
esvaziar() {
  local tipo valor
  while IFS=$'\t' read -r tipo valor; do
    case "$tipo" in
      desativar-soft-delete)
        gcloud storage buckets update "$valor" --project="$PROJETO" --clear-soft-delete
        sleep 31 ;;
      geracao) gcloud storage rm --if-generation-match="${valor##*#}" "$valor" ;;
      lote)
        printf %s "$valor" > "$D/lote.json"
        aws s3api delete-objects --region us-east-1 --bucket "$S3" --expected-bucket-owner "$CONTA_AWS" --delete "file://$D/lote.json" --output json > "$D/resposta"
        if grep -q '"Errors"' "$D/resposta"; then cat "$D/resposta"; exit 1; fi ;;
      tabela)
        if [ "$N" = gcp ]; then bq --project_id="$PROJETO" rm -f -t "$PROJETO:alexandria.$valor"
        else aws glue delete-table --region us-east-1 --catalog-id "$CONTA_AWS" --database-name alexandria --name "$valor"; fi ;;
      workgroup) aws athena delete-work-group --region us-east-1 --work-group alexandria --recursive-delete-option ;;
      bytes-*|historico|bucket) : ;; # informativos ou removidos com o recurso pai
      *) exit 1 ;;
    esac
  done < "$P/agora"
}
case "$F" in
  estado|planejar-estado) N=estado ;;
  mostrar|planejar|destruir) [[ "$N" = gcp || "$N" = aws ]] || exit 1 ;;
  *) echo "Use mostrar, planejar, destruir, planejar-estado ou estado"; exit 1 ;;
esac
P="$D/fim-$N"
case "$F" in
  mostrar) preparar; python3 infra/lista_fim.py "$N" ;;
  planejar) preparar; no_main; tofu_pronto
    rm -rf "$D/fim-$N"; mkdir -p "$D/fim-$N"; cp infra/tofu/"$N"/*.tf infra/tofu/"$N"/.terraform.lock.hcl "$D/fim-$N/"
    sed -i 's/prevent_destroy = true/prevent_destroy = false/' "$D/fim-$N/main.tf"  # só nesta cópia
    tofu -chdir="$D/fim-$N" init -input=false -lockfile=readonly > /dev/null
    tofu -chdir="$D/fim-$N" plan -destroy -no-color -input=false -out="$D/fim-$N/fim.tfplan" > "$D/fim-$N/saida.txt" || { cat "$D/fim-$N/saida.txt"; exit 1; }
    tofu -chdir="$D/fim-$N" show -json "$D/fim-$N/fim.tfplan" | python3 infra/tofu/conferir_plano.py "$N" --destruir
    grep '^  # ' "$P/saida.txt" || true
    python3 infra/lista_fim.py "$N" > "$P/lista"
    git rev-parse HEAD > "$P/commit"; cat "$P/lista"; resumo fim.tfplan ;;
  destruir) preparar; no_main; tofu_pronto
    aprovar "${3:-}" fim.tfplan
    tofu -chdir="$P" show -json "$P/fim.tfplan" | python3 infra/tofu/conferir_plano.py "$N" --destruir
    esvaziar
    tofu -chdir="$P" apply -input=false "$P/fim.tfplan"; rm -rf "$P"; echo "OK: recursos da Alexandria removidos em $N" ;;
  planejar-estado|estado)
    preparar; no_main; tofu_pronto
    for n in gcp aws; do iniciar "$n"; R="$(tofu -chdir=infra/tofu/$n state list)"; [ -z "$(grep -v '^data\.' <<< "$R" || true)" ] || { echo "Ainda há recursos em $n:"; echo "$R"; exit 1; }; done
    if [ "$F" = planejar-estado ]; then
      mkdir -p "$P"; python3 infra/lista_fim.py estado > "$P/lista"
      git rev-parse HEAD > "$P/commit"; cat "$P/lista"; resumo
    else
      aprovar "${2:-}"; esvaziar
      gcloud storage rm "gs://$ESTADO"; rm -rf "$P"
    fi ;;
esac
