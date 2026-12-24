#!/usr/bin/env bash
# Testa a troca da política de confiança com AWS e GitHub de mentira.
set -euo pipefail
cd "$(dirname "$0")/.."
T="$(mktemp -d)"; mkdir "$T/bin"; export T HOME="$T" PATH="$T/bin:$PATH" PAUSA=0 ESPERA_PROVAS=2
cat > "$T/bin/aws" <<'S'
#!/usr/bin/env bash
case "$1 $2" in
  "sts get-caller-identity") echo "${CONTA_FALSA:-000185047928}" ;;
  "iam get-role") n=$(( $(cat "$T/leituras") + 1 )); echo $n > "$T/leituras"
    # IAM lento: as primeiras leituras depois da troca ainda mostram a política antiga
    if [ -e "$T/trocas" ] && [ $n -le "${ATRASO:-0}" ]; then cat "$T/velho"; else cat "$T/papel"; fi ;;
  "accessanalyzer validate-policy") printf '%s' "${PROBLEMA:-}" ;;
  "iam update-assume-role-policy") echo x >> "$T/trocas"; echo 0 > "$T/leituras"; cp "$T/papel" "$T/velho"; cp "${6#file://}" "$T/papel" ;;
  *) echo "chamada inesperada: $*" >&2; exit 9 ;;
esac
S
cat > "$T/bin/curl" <<'S'
#!/usr/bin/env bash
[ -z "${SEM_GITHUB:-}" ] || exit 22
if [ -n "${INTERROMPER:-}" ]; then kill -TERM $PPID; sleep 1; fi
while [ $# -gt 0 ]; do [ "$1" = -o ] && o="$2"; shift; done
r() { echo "{\"path\": \".github/workflows/$1\", \"event\": \"workflow_dispatch\", \"head_branch\": \"main\", \"created_at\": \"$2\", \"status\": \"completed\", \"conclusion\": \"$3\", \"html_url\": \"u\"}"; }
# Execuções antigas, com sucesso, não podem contar como prova
echo "{\"workflow_runs\": [$(r provar-restricao.yml 2020-01-01T00:00:00Z success), $(r publicar.yml 2020-01-01T00:00:00Z success)${NEG:+, $(r provar-restricao.yml 2999-01-01T00:00:00Z $NEG)}${POS:+, $(r publicar.yml 2999-01-01T00:00:00Z $POS)}]}" > "$o"
S
chmod +x "$T/bin/"*; S=infra/aws/restringir-acesso-github.sh; NOVA=infra/aws/confianca-github.json; ANT=infra/aws/confianca-github-anterior.json
novo() { rm -f "$T"/trocas "$T"/confianca-*; echo 0 > "$T/leituras"; cp "$ANT" "$T/papel"; }
roda() { bash "$S" "$@" > "$T/saida" 2>&1; }
intacta() { [ ! -e "$T/trocas" ]; cmp "$T/papel" "$ANT"; }
voltou() { python3 -c 'import json,sys; assert json.load(open(sys.argv[1])) == json.load(open(sys.argv[2]))' "$T/papel" "$ANT"; [ "$(wc -l < "$T/trocas")" = 2 ]; grep -q RESTAURADA "$T/saida"; }
novo; NEG=success POS=success ATRASO=4 roda; cmp "$T/papel" "$NOVA"; [ "$(wc -l < "$T/trocas")" = 1 ]
COPIA="$(ls "$T"/confianca-*.json)"; cmp "$COPIA" "$ANT"; roda; grep -q 'já está em vigor' "$T/saida"; roda "$COPIA"; cmp "$T/papel" "$ANT"
novo; ! CONTA_FALSA=1 roda; intacta
novo; ! PROBLEMA="ERROR x" roda; intacta
novo; echo '{"outra": 1}' > "$T/papel"; ! roda; [ ! -e "$T/trocas" ]; grep -q 'não é a esperada' "$T/saida"
for caso in "failure success" "success failure" "cancelled success" "success " " success" " "; do
  novo; ! NEG="${caso% *}" POS="${caso#* }" roda; voltou
done
novo; ! SEM_GITHUB=1 roda; voltou
novo; ! INTERROMPER=1 roda; voltou
novo; ! NEG=success POS=success ATRASO=99 roda; [ "$(wc -l < "$T/trocas")" = 2 ]; grep -q 'ATENÇÃO: não confirmei' "$T/saida"
python3 - <<'P'
import json
c = json.load(open('infra/aws/confianca-github.json'))['Statement']
assert len(c) == 1 and list(c[0]['Condition']) == ['StringEquals']
k = {n.split(':')[-1]: v for n, v in c[0]['Condition']['StringEquals'].items()}
assert set(k) == {'aud', 'sub', 'repository_id', 'job_workflow_ref'} and not any('*' in v for v in k.values())
assert k['job_workflow_ref'].endswith('/.github/workflows/publicar.yml@refs/heads/main') and k['sub'].endswith(':ref:refs/heads/main')
P
echo "OK: só troca a política esperada, espera o IAM e volta sozinho se uma prova falhar, faltar ou a execução for interrompida"
