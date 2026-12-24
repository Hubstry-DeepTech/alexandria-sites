#!/usr/bin/env bash
# Corrige e publica os dois sites Alexandria. Rodar no AWS CloudShell.
#   bash scripts/publicar.sh testar     baixa, corrige e verifica; não publica
#   bash scripts/publicar.sh publicar   faz o mesmo e publica, com backup antes
#   bash scripts/publicar.sh desfazer PASTA_DO_BACKUP   restaura um backup
set -euo pipefail
MODO="${1:-testar}"
AQUI="$(cd "$(dirname "$0")/.." && pwd)"
declare -A DOMINIO=([geral]=alexandria.hubstry.dev [dev]=alexandria-dev.hubstry.dev)
declare -A TIPO=([index.html]="text/html; charset=utf-8" [app.js]="application/javascript; charset=utf-8" [linguagens.json]="application/json; charset=utf-8")
ARQUIVOS=(index.html app.js linguagens.json)
declare -A DIST BUCKET PREFIXO

localizar() {
  local site="$1" linha origem
  linha="$(aws cloudfront list-distributions --output text --query \
    "DistributionList.Items[?Aliases.Items && contains(Aliases.Items, '${DOMINIO[$site]}')].[Id, Origins.Items[0].DomainName, Origins.Items[0].OriginPath]")"
  [[ -n "$linha" && "$(wc -l <<<"$linha")" == 1 ]] || { echo "ERRO: distribuição de ${DOMINIO[$site]} não localizada"; exit 1; }
  DIST[$site]="$(cut -f1 <<<"$linha")"; origem="$(cut -f2 <<<"$linha")"
  PREFIXO[$site]="$(cut -f3 <<<"$linha" | sed 's/^None$//')"
  [[ "$origem" == *.s3[.-]*amazonaws.com ]] || { echo "ERRO: origem inesperada: $origem"; exit 1; }
  BUCKET[$site]="$(sed -E 's/\.s3[.-].*$//' <<<"$origem")"
  echo "$site: bucket ${BUCKET[$site]}${PREFIXO[$site]}, distribuição ${DIST[$site]}"
}
enviar() { # pasta
  local site arq
  for site in geral dev; do
    for arq in "${ARQUIVOS[@]}"; do
      aws s3 cp "$1/$site/$arq" "s3://${BUCKET[$site]}${PREFIXO[$site]}/$arq" --content-type "${TIPO[$arq]}" --cache-control "max-age=300" --only-show-errors
    done
    aws cloudfront create-invalidation --distribution-id "${DIST[$site]}" --paths '/*' --query 'Invalidation.Status' --output text
  done
}

for s in geral dev; do localizar "$s"; done

if [[ "$MODO" == desfazer ]]; then
  [[ -f "${2:-}/geral/index.html" && -f "${2:-}/dev/index.html" ]] || { echo "Informe a pasta do backup"; exit 1; }
  enviar "$2"; echo "Backup restaurado."; exit 0
fi

BASE="$HOME/alexandria-backup/$(date +%Y%m%d-%H%M%S)"; NOVO="$(mktemp -d)"
for s in geral dev; do
  mkdir -p "$BASE/$s"
  for a in "${ARQUIVOS[@]}"; do aws s3 cp "s3://${BUCKET[$s]}${PREFIXO[$s]}/$a" "$BASE/$s/$a" --only-show-errors; done
done
echo "Backup salvo em $BASE"
node "$AQUI/scripts/corrigir.js" "$BASE" "$NOVO"
for s in geral dev; do node --check "$NOVO/$s/app.js"; done
echo "Verificação concluída sem erros."
[[ "$MODO" == publicar ]] || { echo "Modo teste: nada foi publicado."; exit 0; }
enviar "$NOVO"
echo "PUBLICADO. Para desfazer: bash scripts/publicar.sh desfazer $BASE"
