# Usado por etapa-5b.sh e desligar.sh: entrada nas duas nuvens e ferramentas. Não é para rodar sozinho.
CONTA_AWS=000185047928
preparar() {
  [ "$(gcloud projects describe innate-gizmo-464917-m6 --format='value(projectId)')" = innate-gizmo-464917-m6 ] || { echo "Entre no Google Cloud com a conta que administra o innate-gizmo-464917-m6"; exit 1; }
  if ! CONTA="$(aws sts get-caller-identity --query Account --output text 2>/dev/null)"; then echo "Falta entrar na AWS: rode  aws login --remote"; exit 1; fi
  [ "$CONTA" = "$CONTA_AWS" ] || { echo "Conta AWS errada: $CONTA"; exit 1; }
  # Só credenciais temporárias, na memória deste processo
  CREDENCIAIS="$(aws configure export-credentials --format env)"; eval "$CREDENCIAIS"; unset CREDENCIAIS
  CONTA_DE_FATURAMENTO="$(gcloud billing projects describe innate-gizmo-464917-m6 --format='value(billingAccountName)')"; export CONTA_DE_FATURAMENTO="${CONTA_DE_FATURAMENTO#billingAccounts/}"
  [ -n "$CONTA_DE_FATURAMENTO" ] || { echo "Não achei a conta de faturamento do innate-gizmo-464917-m6"; exit 1; }
  # O nome não pode ser outro: só esta conta recebe os créditos de startup. O repositório guarda um resumo, não o identificador
  [ "$(printf %s "$CONTA_DE_FATURAMENTO" | sha256sum | cut -c1-16)" = "${RESUMO_DA_CONTA:-42564c441cf91105}" ] || { echo "O projeto não está na conta de faturamento que recebe os créditos de startup"; exit 1; }
  export TF_VAR_conta_de_faturamento="$CONTA_DE_FATURAMENTO" TF_VAR_email_do_alerta="${EMAIL_DO_ALERTA:-$(gcloud config get-value account 2>/dev/null)}"
  TF_VAR_numero_do_projeto="$(gcloud projects describe innate-gizmo-464917-m6 --format='value(projectNumber)')"; export TF_VAR_numero_do_projeto
  GOOGLE_OAUTH_ACCESS_TOKEN="$(gcloud auth print-access-token)"; export GOOGLE_OAUTH_ACCESS_TOKEN
}
tofu_pronto() { command -v tofu >/dev/null || bash testes/instalar.sh tofu; }
no_main() { git fetch -q origin main; [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] && [ -z "$(git status --porcelain)" ] || { echo "Use a main atual, sem mudanças locais"; exit 1; }; }
iniciar() { tofu -chdir="infra/tofu/$1" init -input=false -lockfile=readonly > /dev/null; }
