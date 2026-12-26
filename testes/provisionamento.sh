#!/usr/bin/env bash
# Testa a criação do bucket de estado e o inventário com gcloud, bq e aws de mentira.
set -euo pipefail
unset BASH_ENV ENV
cd "$(dirname "$0")/.."
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; mkdir "$T/bin"; export T PATH="$T/bin:$PATH"
cat > "$T/bin/gcloud" <<'S'
#!/usr/bin/env bash
echo "$*" >> "$T/chamadas"
case "$*" in
  "projects describe innate-gizmo-464917-m6 --format=value(projectId)") echo innate-gizmo-464917-m6 ;;
  "projects describe innate-gizmo-464917-m6 --format=value(projectNumber)") echo 42 ;;
  "storage buckets describe"*) [ -z "${SEM_PERMISSAO:-}" ] || { echo "HTTPError 403" >&2; exit 1; }; [ -e "$T/bucket" ] || { echo "ERROR: gs://x not found: 404." >&2; exit 1; }; cat "$T/bucket" ;;
  "storage buckets create"*) echo '{"projectNumber":"42","iamConfiguration":{"uniformBucketLevelAccess":{"enabled":true},"publicAccessPrevention":"enforced"},"softDeletePolicy":{"retentionDurationSeconds":"2592000"}}' > "$T/bucket" ;;
  "storage buckets update"*--clear-soft-delete) [ "${CAIR:-}" != politica ] || exit 85 ;;
  "storage buckets update"*) python3 - "$T/bucket" <<'P'
import json, sys
b = json.load(open(sys.argv[1])); b |= {"versioning": {"enabled": True}, "labels": {"projeto": "alexandria"}}; json.dump(b, open(sys.argv[1], "w"))
P
  ;;
  "storage ls"*estado) [ -e "$T/sem-estado" ] || echo "${*: -1}/aws/default.tfstate#123" ;;
  "storage du"*)
    case "$*" in *estado) [ ! -e "$T/sem-estado" ] || exit 0 ;; *) [ ! -e "$T/sem-gcs" ] || exit 0 ;; esac
    echo "30  ${*: -1}" ;;
  "storage ls"*) [ -z "${FALHA_LS:-}" ] || exit 77
    [ -e "$T/sem-gcs" ] || echo "${*: -1}/versoes/a#123" ;;
  "storage rm "*'#123') case "$*" in *estado/*) k=estado ;; *) k=gcs ;; esac
    [ ! -e "$T/sem-$k" ] || exit 86; touch "$T/sem-$k"; [ "${CAIR:-}" != "$k" ] || exit 85 ;;
  "storage rm "*) exit 87 ;;
  "storage buckets delete gs://innate-gizmo-464917-m6-alexandria-estado"*)
    [ -e "$T/sem-estado" ] || exit 88; [ "${CAIR:-}" != bucket ] || exit 85; touch "$T/bucket-final" ;;
  "run jobs list"*) [ -z "${CAI:-}" ] || exit 1; echo cf-analytics; [ -z "${EXTRA:-}" ] || echo "$EXTRA" ;;
  *) echo "recurso existente" ;;
esac
S
printf '#!/usr/bin/env bash\necho "recurso existente"\n' > "$T/bin/aws"; cp "$T/bin/aws" "$T/bin/bq"; chmod +x "$T/bin/"*
for cli in aws gcloud bq; do [ "$(command -v "$cli")" = "$T/bin/$cli" ] || exit 1; done
S=infra/gcp/criar-estado.sh
recusa() { if "$@" > "$T/saida" 2>&1; then echo "Deveria recusar: $*"; cat "$T/saida"; exit 1; fi; }
bash $S > "$T/saida"; grep -q Criaria "$T/saida"; [ ! -e "$T/bucket" ]
SEM_PERMISSAO=1 recusa bash $S --criar; [ ! -e "$T/bucket" ]
bash $S --criar > "$T/saida"; grep -q 'OK: bucket de estado protegido' "$T/saida"
bash $S --criar > "$T/saida"; grep -q 'já existe' "$T/saida"; [ "$(grep -c 'buckets create' "$T/chamadas")" = 1 ]
sed -i 's/"42"/"99"/' "$T/bucket"; recusa bash $S --criar; grep -q 'projeto certo' "$T/saida"
echo "OK: o bucket de estado só é criado a pedido, uma vez, e reprova sem as proteções"
export CONTA_DE_FATURAMENTO=x; I=infra/inventario.sh
bash $I "$T/a" > /dev/null; bash $I "$T/b" > /dev/null; bash $I --comparar "$T/a" "$T/b" > /dev/null
EXTRA=alexandria-dados bash $I "$T/c" > /dev/null; bash $I --comparar "$T/a" "$T/c" > /dev/null
EXTRA=intruso bash $I "$T/d" > /dev/null; recusa bash $I --comparar "$T/a" "$T/d"
recusa bash $I --comparar "$T/c" "$T/a"  # algo sumiu
CAI=1 recusa bash $I "$T/e"; recusa bash $I --comparar "$T/a" "$T/e"
if grep -E ' (create|update|delete|enable|set|add)[ -]' "$T/chamadas" | grep -v 'storage buckets'; then echo "O inventário tentou alterar algo"; exit 1; fi
echo "OK: o inventário só lê, percebe mudança alheia e reprova lista sem resposta"
# Procedimento da 5B: só aplica o plano aprovado, no commit em que ele foi feito
R="$T/repo"; mkdir -p "$R/infra/gcp" "$R/infra/tofu/gcp" "$R/infra/tofu/aws" "$R/testes" "$T/casa"; export HOME="$T/casa"
cp infra/etapa-5b.sh infra/desligar.sh infra/comum.sh infra/inventario.sh "$R/infra/"; cp infra/gcp/criar-estado.sh "$R/infra/gcp/"; printf 'import sys; sys.stdin.read(); print("trava")\n' > "$R/infra/tofu/conferir_plano.py"
printf '#!/usr/bin/env bash\ncase "$*" in *"get-caller-identity"*) echo "${CONTA_FALSA:-000185047928}" ;; *export-credentials*) echo ":" ;; *) echo "recurso existente" ;; esac\n' > "$T/bin/aws"
cat > "$T/bin/tofu" <<'S'
#!/usr/bin/env bash
echo "$*" >> "$T/tofu"
case "$*" in
  *" plan "*) for a in "$@"; do case "$a" in -out=*) date +%N > "${a#-out=}"; [ -e "$T/sem-grupo" ] || echo grupo >> "${a#-out=}" ;; esac; done ;;
  *" show "*fim.tfplan)
    echo '{"resource_changes":['
    case "$*" in *fim-aws*) nuvem=aws ;; *) nuvem=gcp ;; esac
    while read -r extra; do
      [ ! -e "$T/sem-$extra" ] || continue
      printf '{"address":"%s","change":{"actions":["delete"]}},' "$extra"
    done < "$T/extras-$nuvem"
    for r in aws_athena_workgroup.alexandria aws_glue_catalog_database.alexandria aws_s3_bucket.dados google_storage_bucket.dados google_bigquery_dataset.alexandria; do
      case "$r" in
        aws_*) if [[ "$*" != *fim-aws* ]]; then continue; fi ;;
        google_*) if [[ "$*" != *fim-gcp* ]]; then continue; fi ;;
      esac
      case "$r" in
        aws_athena*) grep -q grupo "${*: -1}" || continue ;;
        aws_glue*) [ ! -e "$T/sem-glue" ] || continue ;;
        aws_s3*) [ ! -e "$T/sem-s3" ] || continue ;;
        google_storage*) [ ! -e "$T/sem-bucket-gcs" ] || continue ;;
        google_bigquery*) [ ! -e "$T/sem-dataset" ] || continue ;;
      esac
      printf '{"address":"%s","change":{"actions":["delete"]}},' "$r"
    done
    echo '{"address":"outro","change":{"actions":["no-op"]}}]}' ;;
  *" apply "*fim.tfplan)
    if [[ "$*" = *fim-aws* ]] && grep -q grupo "${*: -1}" && [ -e "$T/sem-grupo" ]; then echo "workgroup já removido" >&2; exit 89; fi
    case "$*" in *fim-aws*) ordem="$(cat "$T/extras-aws") glue s3" ;; *) ordem="$(cat "$T/extras-gcp") dataset bucket-gcs" ;; esac
    for k in $ordem; do
      [ ! -e "$T/sem-$k" ] || continue
      touch "$T/sem-$k"; [ "${CAIR:-}" != "$k" ] || exit 85
    done ;;
  *" show "*) echo '{}' ;;
esac
S
cat > "$T/bin/git" <<'S'
#!/usr/bin/env bash
case "$*" in "rev-parse HEAD") cat "$T/head" ;; "rev-parse origin/main") cat "$T/head" ;; *) : ;; esac
S
chmod +x "$T/bin/"*; echo c1 > "$T/head"; sed -i 's/"99"/"42"/' "$T/bucket"; E5="$R/infra/etapa-5b.sh"
recusa bash "$E5" levantar; grep -q 'créditos de startup' "$T/saida"  # projeto ligado a outra conta de faturamento
RESUMO_DA_CONTA="$(printf %s 'recurso existente' | sha256sum | cut -c1-16)"; export RESUMO_DA_CONTA
recusa bash "$E5" planejar; grep -q inventário "$T/saida"
CONTA_FALSA=111 recusa bash "$E5" levantar; grep -q 'Conta AWS errada' "$T/saida"
bash "$E5" levantar > /dev/null; recusa bash "$E5" levantar
bash "$E5" planejar > "$T/saida"; read -r G A <<< "$(grep -E '^[0-9a-f]{64}$' "$T/saida" | tr '\n' ' ')"
aplicou() { grep -q ' apply ' "$T/tofu"; }
recusa bash "$E5" aplicar; recusa bash "$E5" aplicar "$A" "$G"; recusa bash "$E5" aplicar "$G" "$G"
echo c2 > "$T/head"; recusa bash "$E5" aplicar "$G" "$A"; if aplicou; then echo "Aplicou um plano não aprovado"; exit 1; fi
echo c1 > "$T/head"; bash "$E5" aplicar "$G" "$A" > /dev/null; [ "$(grep -c ' apply ' "$T/tofu")" = 2 ]
recusa bash "$E5" aplicar "$G" "$A"  # um plano só vale uma vez
bash "$E5" conferir > "$T/conferencia"; grep -q 'OK: infraestrutura' "$T/conferencia"
echo "OK: o procedimento da 5B só aplica o plano aprovado, no mesmo commit e uma única vez"

# Desligamento: pede confirmação, só alcança os nomes da Alexandria e só remove o plano aprovado
DS="$R/infra/desligar.sh"; : > "$T/chamadas"; : > "$T/tofu"; printf 'lifecycle { prevent_destroy = true }\n' | tee "$R/infra/tofu/gcp/main.tf" > "$R/infra/tofu/aws/main.tf"; touch "$R/infra/tofu/gcp/.terraform.lock.hcl" "$R/infra/tofu/aws/.terraform.lock.hcl"
mkdir -p "$R/dados/esquema"; cp dados/esquema/parquet.json "$R/dados/esquema/"
# Cada endereço da infraestrutura entra na simulação uma vez. Os cinco
# pais com inventário têm dublês próprios; os demais só existem no plano.
for n in gcp aws; do
  python3 -c 'import sys; from infra.tofu.conferir_plano import PERMITIDOS
for r in PERMITIDOS[sys.argv[1]]:
    if r not in ("aws_glue_catalog_database.alexandria", "aws_s3_bucket.dados", "aws_athena_workgroup.alexandria",
                 "google_storage_bucket.dados", "google_bigquery_dataset.alexandria"): print(r)' "$n" > "$T/extras-$n"
done
[ ! -f infra/lista_fim.py ] || cp infra/lista_fim.py "$R/infra/"
printf '#!/bin/sh\nexit 0\n' > "$T/bin/sleep"; chmod +x "$T/bin/sleep"
cat > "$T/bin/aws" <<'S'
#!/usr/bin/env bash
echo "aws $*" >> "$T/chamadas"
case "$*" in *get-caller-identity*) echo 000185047928 ;; *export-credentials*) echo ":" ;;
  *head-bucket*) [ -z "${DONO_ERRADO:-}" ] && [ ! -e "$T/sem-s3" ] ;;
  *get-database*) [ ! -e "$T/sem-glue" ] || exit 86; echo "${CATALOGO_FALSO:-alexandria}" ;;
  *get-work-group*) [ ! -e "$T/sem-grupo" ] || exit 86; echo "${DESTINO_FALSO:-s3://hubstry-alexandria-dados/athena/resultados/}" ;;
  *delete-work-group*) [ ! -e "$T/sem-grupo" ] || exit 86; touch "$T/sem-grupo"; [ "${CAIR:-}" != grupo ] || exit 85 ;;
  *list-query-executions*|*list-named-queries*|*list-prepared-statements*|*list-notebook-metadata*) echo '[]' ;;
  *list-object-versions*) if [ -e "$T/esvaziado" ]; then echo '{}'; else echo '{"Versions":[{"Key":"athena/resultados/a","VersionId":"1","Size":25,"IsLatest":false}],"DeleteMarkers":[{"Key":"controle/b","VersionId":"2"}]}'; fi ;;
  *delete-objects*) [ ! -e "$T/esvaziado" ] || exit 86; cp "$HOME/.alexandria-5b/lote.json" "$T/lote"; touch "$T/esvaziado"; [ "${CAIR:-}" != lote ] || exit 85; echo '{}' ;;
  *get-tables*) if [ -n "${TABELAS:-}" ]; then echo "$TABELAS"
    elif [ -e "$T/sem-item" ]; then echo '[]'
    elif [ -e "$T/sem-dados_item" ]; then echo '["item"]'
    else echo '["item","dados_item"]'; fi ;;
  *delete-table*) k="${*: -1}"; [ ! -e "$T/sem-$k" ] || exit 86; touch "$T/sem-$k"; [ "${CAIR:-}" != "$k" ] || exit 85 ;; esac
S
cat > "$T/bin/bq" <<'S'
#!/usr/bin/env bash
echo "bq $*" >> "$T/chamadas"
case "$*" in *" ls "*) [ ! -e "$T/sem-dataset" ] || exit 86
  if [ -e "$T/sem-bq" ]; then echo '[]'; else echo '[{"tableReference":{"tableId":"item","projectId":"innate-gizmo-464917-m6","datasetId":"alexandria"}}]'; fi ;;
  *" rm "*) [ ! -e "$T/sem-bq" ] || exit 86; touch "$T/sem-bq"; [ "${CAIR:-}" != bq ] || exit 85 ;; esac
S
recusa bash "$DS"; recusa bash "$DS" esvaziar gcp; recusa bash "$DS" esvaziar aws sim; recusa bash "$DS" esvaziar tudo APAGAR-DADOS-ALEXANDRIA
if grep -E ' (rm|delete|--clear)' "$T/chamadas"; then echo "Apagou sem confirmação"; exit 1; fi
recusa bash "$DS" esvaziar aws APAGAR-DADOS-ALEXANDRIA
bash "$DS" mostrar aws > "$T/mostra"; grep -q 'athena/resultados/a' "$T/mostra"
grep -q 'bytes-total/anteriores/resultados.*25/25/25' "$T/mostra"
bash "$DS" mostrar gcp | grep 'bytes-todas-geracoes.*30' > /dev/null
touch "$T/sem-gcs"; bash "$DS" mostrar gcp | grep 'bytes-todas-geracoes.*0' > /dev/null
FALHA_LS=1 recusa bash "$DS" mostrar gcp; rm "$T/sem-gcs"
for n in gcp aws; do
  H="$(bash "$DS" planejar $n | grep -E '^[0-9a-f]{64}$')"; grep -q 'prevent_destroy = false' "$HOME/.alexandria-5b/fim-$n/main.tf"; grep -q 'prevent_destroy = true' "$R/infra/tofu/$n/main.tf"
  recusa bash "$DS" destruir $n "$(printf 0%.0s $(seq 64))"; if grep -q ' apply ' "$T/tofu"; then echo "Removeu um plano não aprovado"; exit 1; fi
  if [ "$n" = aws ]; then
    DONO_ERRADO=1 recusa bash "$DS" destruir aws "$H"
    DESTINO_FALSO=s3://outro recusa bash "$DS" destruir aws "$H"
    CATALOGO_FALSO=outra recusa bash "$DS" destruir aws "$H"
    TABELAS='["item"]' recusa bash "$DS" destruir aws "$H"
    TABELAS='["outra_frente"]' recusa bash "$DS" planejar aws
    ! grep -q 'delete-objects' "$T/chamadas" || exit 1
    H="$(bash "$DS" planejar aws | grep -E '^[0-9a-f]{64}$')"
    bash "$DS" destruir aws "$H" > /dev/null
    [ -e "$T/sem-grupo" ] && ! grep -q ' apply ' "$T/tofu" || exit 1
    recusa bash "$DS" destruir aws "$H"
    H="$(bash "$DS" planejar aws | grep -E '^[0-9a-f]{64}$')"
  else
    sed -i 's/"42"/"99"/' "$T/bucket"; recusa bash "$DS" destruir gcp "$H"
    sed -i 's/"99"/"42"/' "$T/bucket"
    ! grep -q 'clear-soft-delete' "$T/chamadas" || exit 1
  fi
  bash "$DS" destruir $n "$H" > /dev/null; grep -q ' apply ' "$T/tofu"; : > "$T/tofu"; recusa bash "$DS" destruir $n "$H"
done
[ "$(python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["Objects"]))' "$T/lote")" = 2 ]
if grep -E '(^| )(rm|delete|update)' "$T/chamadas" | grep -v alexandria; then echo "Alcançou algo fora da Alexandria"; exit 1; fi
grep -q 'clear-soft-delete' "$T/chamadas"; [ "$(grep -c 'delete-table' "$T/chamadas")" = 2 ]
recusa bash "$DS" estado; recusa bash "$DS" estado APAGAR-ESTADO-ALEXANDRIA
H="$(bash "$DS" planejar-estado | grep -E '^[0-9a-f]{64}$')"
recusa bash "$DS" estado 000; bash "$DS" estado "$H" > /dev/null
[ -e "$T/bucket-final" ]
echo "OK: o desligamento pede confirmação, só alcança a Alexandria e só remove o plano aprovado"

# Cada rodada começa com uma cópia lógica independente. Os dublês persistem
# o efeito antes de devolver 85 (perda da resposta), salvo no último bucket.
for corte in grupo lote dados_item item glue s3 politica gcs bq dataset bucket-gcs estado bucket $(cat "$T/extras-aws" "$T/extras-gcp"); do
  rm -f "$T"/sem-* "$T/esvaziado" "$T/bucket-final"
  case "$corte" in
    grupo|lote|dados_item|item|glue|s3|aws_*) n=aws; [ "$corte" = grupo ] || touch "$T/sem-grupo" ;;
    estado|bucket) n=estado ;;
    *) n=gcp ;;
  esac
  plano() { if [ "$n" = estado ]; then bash "$DS" planejar-estado; else bash "$DS" planejar "$n"; fi | grep -E '^[0-9a-f]{64}$'; }
  aplicar_fim() { if [ "$n" = estado ]; then bash "$DS" estado "$1"; else bash "$DS" destruir "$n" "$1"; fi; }
  h="$(plano)"; rc=0; CAIR="$corte" aplicar_fim "$h" > "$T/saida" 2>&1 || rc=$?
  [ "$rc" = 85 ] || { echo "Corte $corte não atingido ($rc)"; cat "$T/saida"; exit 1; }
  recusa aplicar_fim "$h"; novo="$(plano)"; [ "$h" != "$novo" ]; recusa aplicar_fim "$h"
  aplicar_fim "$novo" > /dev/null
  if [ "$n" != estado ]; then
    while read -r extra; do [ -e "$T/sem-$extra" ] || exit 1; done < "$T/extras-$n"
  fi
  case "$n" in
    aws) [ -e "$T/sem-s3" ] && [ -e "$T/sem-glue" ] && [ -e "$T/sem-item" ] && [ -e "$T/esvaziado" ] || exit 1 ;;
    gcp) [ -e "$T/sem-bucket-gcs" ] && [ -e "$T/sem-dataset" ] && [ -e "$T/sem-bq" ] && [ -e "$T/sem-gcs" ] || exit 1 ;;
    estado) [ -e "$T/bucket-final" ] ;;
  esac
  echo "OK: retomada $corte com novo SHA"
done
