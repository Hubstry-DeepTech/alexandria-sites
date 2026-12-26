#!/usr/bin/env bash
# Testa a criação do bucket de estado e o inventário com gcloud, bq e aws de mentira.
set -euo pipefail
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
  "storage buckets update"*) python3 - "$T/bucket" <<'P'
import json, sys
b = json.load(open(sys.argv[1])); b |= {"versioning": {"enabled": True}, "labels": {"projeto": "alexandria"}}; json.dump(b, open(sys.argv[1], "w"))
P
  ;;
  "run jobs list"*) [ -z "${CAI:-}" ] || exit 1; echo cf-analytics; [ -z "${EXTRA:-}" ] || echo "$EXTRA" ;;
  *) echo "recurso existente" ;;
esac
S
printf '#!/usr/bin/env bash\necho "recurso existente"\n' > "$T/bin/aws"; cp "$T/bin/aws" "$T/bin/bq"; chmod +x "$T/bin/"*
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
cp infra/etapa-5b.sh infra/desligar.sh infra/comum.sh infra/inventario.sh "$R/infra/"; cp infra/gcp/criar-estado.sh "$R/infra/gcp/"; printf 'print("trava")\n' > "$R/infra/tofu/conferir_plano.py"
printf '#!/usr/bin/env bash\ncase "$*" in *"get-caller-identity"*) echo "${CONTA_FALSA:-000185047928}" ;; *export-credentials*) echo ":" ;; *) echo "recurso existente" ;; esac\n' > "$T/bin/aws"
cat > "$T/bin/tofu" <<'S'
#!/usr/bin/env bash
echo "$*" >> "$T/tofu"
case "$*" in *" plan "*) for a in "$@"; do case "$a" in -out=*) date +%N > "${a#-out=}" ;; esac; done ;; *" show "*) echo '{}' ;; esac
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
bash "$E5" conferir | grep 'OK: infraestrutura' > /dev/null
echo "OK: o procedimento da 5B só aplica o plano aprovado, no mesmo commit e uma única vez"

# Desligamento: pede confirmação, só alcança os nomes da Alexandria e só remove o plano aprovado
DS="$R/infra/desligar.sh"; : > "$T/chamadas"; : > "$T/tofu"; printf 'lifecycle { prevent_destroy = true }\n' | tee "$R/infra/tofu/gcp/main.tf" > "$R/infra/tofu/aws/main.tf"; touch "$R/infra/tofu/gcp/.terraform.lock.hcl" "$R/infra/tofu/aws/.terraform.lock.hcl"
cat > "$T/bin/aws" <<'S'
#!/usr/bin/env bash
echo "aws $*" >> "$T/chamadas"
case "$*" in *get-caller-identity*) echo 000185047928 ;; *export-credentials*) echo ":" ;;
  *list-object-versions*) if [ -e "$T/esvaziado" ]; then echo '{}'; else echo '{"Versions":[{"Key":"a","VersionId":"1"}],"DeleteMarkers":[{"Key":"b","VersionId":"2"}]}'; fi ;;
  *delete-objects*) cp "$HOME/.alexandria-5b/lote.json" "$T/lote"; touch "$T/esvaziado"; echo '{}' ;;
  *get-tables*) echo '["item","dados_item"]' ;; esac
S
cat > "$T/bin/bq" <<'S'
#!/usr/bin/env bash
echo "bq $*" >> "$T/chamadas"
case "$*" in *" ls "*) echo '[{"tableReference":{"tableId":"item"}}]' ;; esac
S
recusa bash "$DS"; recusa bash "$DS" esvaziar gcp; recusa bash "$DS" esvaziar aws sim; recusa bash "$DS" esvaziar tudo APAGAR-DADOS-ALEXANDRIA
if grep -E ' (rm|delete|--clear)' "$T/chamadas"; then echo "Apagou sem confirmação"; exit 1; fi
bash "$DS" mostrar aws | grep 'ainda tem' > /dev/null
bash "$DS" esvaziar gcp APAGAR-DADOS-ALEXANDRIA > /dev/null; bash "$DS" esvaziar aws APAGAR-DADOS-ALEXANDRIA > /dev/null
[ "$(python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["Objects"]))' "$T/lote")" = 2 ]
if grep -E '(^| )(rm|delete|update)' "$T/chamadas" | grep -v alexandria; then echo "Alcançou algo fora da Alexandria"; exit 1; fi
grep -q 'clear-soft-delete' "$T/chamadas"; [ "$(grep -c 'delete-table' "$T/chamadas")" = 2 ]
for n in gcp aws; do
  H="$(bash "$DS" planejar $n | grep -E '^[0-9a-f]{64}$')"; grep -q 'prevent_destroy = false' "$HOME/.alexandria-5b/fim-$n/main.tf"; grep -q 'prevent_destroy = true' "$R/infra/tofu/$n/main.tf"
  recusa bash "$DS" destruir $n "$(printf 0%.0s $(seq 64))"; if grep -q ' apply ' "$T/tofu"; then echo "Removeu um plano não aprovado"; exit 1; fi
  bash "$DS" destruir $n "$H" > /dev/null; grep -q ' apply ' "$T/tofu"; : > "$T/tofu"; recusa bash "$DS" destruir $n "$H"
done
recusa bash "$DS" estado; bash "$DS" estado APAGAR-ESTADO-ALEXANDRIA > /dev/null
echo "OK: o desligamento pede confirmação, só alcança a Alexandria e só remove o plano aprovado"
