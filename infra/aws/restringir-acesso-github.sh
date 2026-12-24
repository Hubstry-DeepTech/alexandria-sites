#!/usr/bin/env bash
# Restringe o acesso do GitHub à AWS ao fluxo publicar.yml, na main. Só troca a política de confiança do papel; as permissões não mudam.
# Rodar no AWS CloudShell. Uso:
#   restringir-acesso-github.sh            confere, guarda e troca a política; espera as duas provas; sem as duas, volta à anterior sozinho
#   restringir-acesso-github.sh ARQUIVO    volta à política guardada em ARQUIVO
set -euo pipefail
CONTA=000185047928; PAPEL=github-alexandria-sites; REPO=Hubstry-DeepTech/alexandria-sites
AQUI="$(cd "$(dirname "$0")" && pwd)"; NOVA="$AQUI/confianca-github.json"; ANTERIOR="$AQUI/confianca-github-anterior.json"
PAUSA="${PAUSA:-5}"; ESPERA_PROVAS="${ESPERA_PROVAS:-1200}"  # segundos; menores só nos testes
[ "$(aws sts get-caller-identity --query Account --output text)" = "$CONTA" ] || { echo "Conta AWS errada. Nada foi alterado."; exit 1; }
igual() { python3 -c 'import json,sys; sys.exit(json.load(open(sys.argv[1])) != json.load(open(sys.argv[2])))' "$1" "$2"; }
atual() { aws iam get-role --role-name "$PAPEL" --query Role.AssumeRolePolicyDocument --output json; }
L="$(mktemp)"
gravar() { # troca a política e lê de volta até três leituras seguidas iguais, no máximo 20: o IAM demora a se propagar
  local seguidas=0
  aws iam update-assume-role-policy --role-name "$PAPEL" --policy-document "file://$1" || return 1
  for _ in $(seq 20); do
    if atual > "$L" && igual "$L" "$1"; then seguidas=$((seguidas + 1)); else seguidas=0; fi
    [ $seguidas -lt 3 ] || return 0
    sleep "$PAUSA"
  done
  return 1
}
if [ $# -gt 0 ]; then
  gravar "$1" && { echo "PRONTO: voltou à política de $1"; exit 0; }
  echo "ATENÇÃO: não confirmei a volta. Rode de novo: bash $0 $1"; exit 1
fi

COPIA="$(mktemp "$HOME/confianca-$PAPEL-$(date -u +%Y%m%dT%H%M%SZ)-XXXX.json")"  # nome único: nunca sobrescreve uma cópia anterior
atual > "$COPIA"
echo "Política atual guardada em $COPIA:"; cat "$COPIA"
igual "$COPIA" "$NOVA" && { echo "A política nova já está em vigor. Nada foi alterado."; exit 0; }
igual "$COPIA" "$ANTERIOR" || { echo "A política atual não é a esperada (confianca-github-anterior.json). Alguém a mudou. Nada foi alterado."; exit 1; }
PROBLEMAS="$(aws accessanalyzer validate-policy --region us-east-1 --policy-type RESOURCE_POLICY --validate-policy-resource-type AWS::IAM::AssumeRolePolicyDocument --policy-document "file://$NOVA" --query 'findings[?findingType==`ERROR` || findingType==`SECURITY_WARNING`].[findingType,issueCode,findingDetails]' --output text)"
[ -z "$PROBLEMAS" ] || { echo "A AWS apontou problema na política nova. Nada foi alterado."; echo "$PROBLEMAS"; exit 1; }

voltar() { # também roda se o CloudShell for interrompido
  trap - EXIT; trap '' INT TERM HUP
  echo "Voltando à política anterior: $1"
  if gravar "$COPIA"; then echo "RESTAURADA a política anterior."; else echo "ATENÇÃO: não confirmei a volta. Rode: bash $0 $COPIA"; fi
  exit 1
}
trap 'voltar "execução interrompida"' INT TERM HUP; trap 'voltar "erro inesperado"' EXIT
gravar "$NOVA" || voltar "a política nova não foi confirmada na leitura"
INICIO="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "APLICADA às $INICIO. Esperando as provas, por até $((ESPERA_PROVAS / 60)) minutos: provar-restricao.yml (negativa) e publicar.yml (positiva), acionados à mão na main."
prova() { # primeira execução manual do fluxo depois da troca: espera, success ou outro resultado
  python3 -c '
import json, sys
try: runs = json.load(open(sys.argv[1]))["workflow_runs"]
except Exception: runs = []
r = sorted((x for x in runs if x["path"].split("@")[0].endswith("/" + sys.argv[2]) and x["event"] == "workflow_dispatch" and x["head_branch"] == "main" and x["created_at"] >= sys.argv[3]), key=lambda x: x["created_at"])
print("espera" if not r or r[0]["status"] != "completed" else r[0]["conclusion"], r[0]["html_url"] if r else "")' "$L" "$1" "$INICIO"
}
FIM=$((SECONDS + ESPERA_PROVAS))
while :; do
  curl -fsS "https://api.github.com/repos/$REPO/actions/runs?event=workflow_dispatch&branch=main&per_page=20" -o "$L" 2>/dev/null || : > "$L"
  read -r NEG NEG_URL <<< "$(prova provar-restricao.yml)"; read -r POS POS_URL <<< "$(prova publicar.yml)"
  [ "$NEG" = espera ] || [ "$NEG" = success ] || voltar "a prova negativa terminou como $NEG: $NEG_URL"
  [ "$POS" = espera ] || [ "$POS" = success ] || voltar "a prova positiva terminou como $POS: $POS_URL"
  if [ "$NEG" = success ] && [ "$POS" = success ]; then break; fi
  [ $SECONDS -lt $FIM ] || voltar "as provas não terminaram no prazo (negativa: $NEG, positiva: $POS)"
  sleep $((PAUSA * 6))
done
atual > "$L" && igual "$L" "$NOVA" || voltar "a política mudou durante as provas"
trap - EXIT INT TERM HUP
echo "PRONTO: política nova em vigor e provada."; cat "$L"
echo "Negativa: $NEG_URL"; echo "Positiva: $POS_URL"; echo "Para voltar: bash $0 $COPIA"
