#!/usr/bin/env bash
# Testa a troca da política de confiança com uma AWS de mentira.
set -euo pipefail
cd "$(dirname "$0")/.."
T="$(mktemp -d)"; mkdir "$T/bin"; export T HOME="$T" PATH="$T/bin:$PATH"
cat > "$T/bin/aws" <<'S'
#!/usr/bin/env bash
case "$1 $2" in
  "sts get-caller-identity") echo "${CONTA_FALSA:-000185047928}" ;;
  "iam get-role") cat "$T/papel" ;;
  "accessanalyzer validate-policy") printf '%s' "${PROBLEMA:-}" ;;
  "iam update-assume-role-policy") echo x >> "$T/trocas"; cp "${6#file://}" "$T/papel" ;;
  *) echo "chamada inesperada: $*" >&2; exit 9 ;;
esac
S
chmod +x "$T/bin/aws"; S=infra/aws/restringir-acesso-github.sh; NOVA=infra/aws/confianca-github.json
novo() { rm -f "$T"/trocas "$T"/confianca-*; echo '{"antiga": 1}' > "$T/papel"; }
novo; bash "$S" >/dev/null; cmp "$T/papel" "$NOVA"; COPIA="$(ls "$T"/confianca-*.json)"; grep -q antiga "$COPIA"
bash "$S" "$COPIA" >/dev/null; grep -q antiga "$T/papel"
novo; ! CONTA_FALSA=1 bash "$S" >/dev/null; [ ! -e "$T/trocas" ]
novo; ! PROBLEMA="ERROR x" bash "$S" >/dev/null; [ ! -e "$T/trocas" ]
python3 - <<'P'
import json
c = json.load(open('infra/aws/confianca-github.json'))['Statement']
assert len(c) == 1 and list(c[0]['Condition']) == ['StringEquals']
k = {n.split(':')[-1]: v for n, v in c[0]['Condition']['StringEquals'].items()}
assert set(k) == {'aud', 'sub', 'repository_id', 'job_workflow_ref'} and not any('*' in v for v in k.values())
assert k['job_workflow_ref'].endswith('/.github/workflows/publicar.yml@refs/heads/main') and k['sub'].endswith(':ref:refs/heads/main')
P
echo "OK: guarda, valida, troca e desfaz a política; não mexe em conta errada nem com política recusada"
