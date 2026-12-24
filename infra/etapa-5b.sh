#!/usr/bin/env bash
# Provisionamento da etapa 5B, uma fase por vez, no Cloud Shell do Google (nada é instalado no notebook).
#   etapa-5b.sh levantar            só leitura: inventário das duas nuvens
#   etapa-5b.sh estado              cria o bucket que guarda o estado do OpenTofu
#   etapa-5b.sh planejar            gera os dois planos reais, passa pela trava e mostra o SHA-256 de cada um
#   etapa-5b.sh aplicar GCP AWS     aplica exatamente os planos aprovados, identificados pelo SHA-256
#   etapa-5b.sh conferir            novo inventário, comparação com o primeiro e prova de que nada ficou pendente
set -euo pipefail
cd "$(dirname "$0")/.."; umask 077
D="${HOME:?}/.alexandria-5b"; mkdir -p "$D"; export PATH="$PATH:/tmp/ferramentas"
CONTA_AWS=000185047928
preparar() {
  [ "$(gcloud projects describe hubstry-app --format='value(projectId)')" = hubstry-app ] || { echo "Entre no Google Cloud com a conta que administra o hubstry-app"; exit 1; }
  if ! CONTA="$(aws sts get-caller-identity --query Account --output text 2>/dev/null)"; then echo "Falta entrar na AWS: rode  aws login --remote"; exit 1; fi
  [ "$CONTA" = "$CONTA_AWS" ] || { echo "Conta AWS errada: $CONTA"; exit 1; }
  # Só credenciais temporárias, na memória deste processo
  CREDENCIAIS="$(aws configure export-credentials --format env)"; eval "$CREDENCIAIS"; unset CREDENCIAIS
  CONTA_DE_FATURAMENTO="$(gcloud billing projects describe hubstry-app --format='value(billingAccountName)')"; export CONTA_DE_FATURAMENTO="${CONTA_DE_FATURAMENTO#billingAccounts/}"
  [ -n "$CONTA_DE_FATURAMENTO" ] || { echo "Não achei a conta de faturamento do hubstry-app"; exit 1; }
  export TF_VAR_conta_de_faturamento="$CONTA_DE_FATURAMENTO" TF_VAR_email_do_alerta="${EMAIL_DO_ALERTA:-$(gcloud config get-value account 2>/dev/null)}"
  TF_VAR_numero_do_projeto="$(gcloud projects describe hubstry-app --format='value(projectNumber)')"; export TF_VAR_numero_do_projeto
  GOOGLE_OAUTH_ACCESS_TOKEN="$(gcloud auth print-access-token)"; export GOOGLE_OAUTH_ACCESS_TOKEN
}
tofu_pronto() { command -v tofu >/dev/null || bash testes/instalar.sh tofu; }
no_main() { git fetch -q origin main; [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] && [ -z "$(git status --porcelain)" ] || { echo "Use a main atual, sem mudanças locais"; exit 1; }; }
com_inventario() { [ -f "$D/antes/completo" ] || { echo "Faça antes o inventário (levantar)"; exit 1; }; }
iniciar() { tofu -chdir="infra/tofu/$1" init -input=false -lockfile=readonly > /dev/null; }
travar() { tofu -chdir="infra/tofu/$1" show -json "$2" | python3 infra/tofu/conferir_plano.py "$1"; }
case "${1:-}" in
  levantar) preparar; [ ! -e "$D/antes/completo" ] || { echo "O inventário inicial já foi feito e não será refeito"; exit 1; }
    # Tentativa incompleta fica guardada com a hora; o inventário exige pasta vazia
    [ ! -d "$D/antes" ] || mv "$D/antes" "$D/antes-incompleto-$(date +%s)"
    bash infra/inventario.sh "$D/antes"; bash infra/gcp/criar-estado.sh ;;
  estado) preparar; com_inventario; bash infra/gcp/criar-estado.sh --criar ;;
  planejar) preparar; no_main; tofu_pronto; com_inventario
    for n in gcp aws; do
      echo "== $n"; : > "$D/$n.tfplan"  # um plano anterior deixa de valer
      iniciar $n
      tofu -chdir=infra/tofu/$n plan -input=false -out="$D/$n.novo" > "$D/$n.txt" || { cat "$D/$n.txt"; exit 1; }
      travar $n "$D/$n.novo"
      mv "$D/$n.novo" "$D/$n.tfplan"; git rev-parse HEAD > "$D/$n.commit"
      grep '^  # ' "$D/$n.txt" || true; sha256sum "$D/$n.tfplan" | cut -d' ' -f1
    done ;;
  aplicar) preparar; no_main; tofu_pronto; [ $# = 3 ] || { echo "Informe os dois SHA-256 aprovados: aplicar GCP AWS"; exit 1; }
    for x in "gcp $2" "aws $3"; do read -r n h <<< "$x"
      echo "$h  $D/$n.tfplan" | sha256sum -c --status || { echo "O plano $n não é o aprovado; nada foi aplicado"; exit 1; }
      [ "$(cat "$D/$n.commit")" = "$(git rev-parse HEAD)" ] || { echo "O código mudou depois do plano $n; planeje de novo"; exit 1; }
      iniciar "$n"; travar "$n" "$D/$n.tfplan"
    done
    for n in gcp aws; do tofu -chdir=infra/tofu/$n apply -input=false "$D/$n.tfplan"; : > "$D/$n.tfplan"; done ;;
  conferir) preparar; tofu_pronto; com_inventario
    DEPOIS="$D/depois-$(date +%s)"; bash infra/inventario.sh "$DEPOIS"; bash infra/inventario.sh --comparar "$D/antes" "$DEPOIS"
    for n in gcp aws; do iniciar $n; tofu -chdir=infra/tofu/$n plan -input=false -detailed-exitcode > /dev/null || { echo "REPROVADO: $n ainda tem mudanças pendentes"; exit 1; }; done
    echo "OK: infraestrutura igual ao código e demais frentes inalteradas"
    echo "Valor da variável ALEXANDRIA_PROVEDOR_GCP: $(tofu -chdir=infra/tofu/gcp output -raw provedor_de_identidade)" ;;
  *) sed -n '2,7p' "$0"; exit 1 ;;
esac
