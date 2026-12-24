#!/usr/bin/env bash
# Publica os dois sites. Se o envio ou a conferência falhar, devolve os dois à versão anterior.
# Uso no GitHub Actions: bash infra/aws/publicar.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
ARQUIVOS=(linguagens.json app.js index.html)
# site|bucket|região|distribuição|endereço
SITES=(
  "geral|alexandria-landing-2025|sa-east-1|E12Q03MCTDT9LP|https://alexandria.hubstry.dev"
  "dev|alexandria-hubstry|us-east-2|EUUGOY52GI04W|https://alexandria-dev.hubstry.dev"
)
COPIA="$(mktemp -d)"

copiar_atual() { # guarda o que está no ar; sem cópia completa, nada é enviado
  local s site url a
  for s in "${SITES[@]}"; do
    IFS='|' read -r site _ _ _ url <<<"$s"
    mkdir -p "$COPIA/$site"
    for a in "${ARQUIVOS[@]}"; do
      curl -fsS --retry 3 "$url/$a" -o "$COPIA/$site/$a" || return 1
      [ -s "$COPIA/$site/$a" ] || return 1
    done
  done
}
enviar() { # pasta de origem: envia os arquivos e limpa o cache
  local s site bucket regiao dist a t id
  for s in "${SITES[@]}"; do
    IFS='|' read -r site bucket regiao dist _ <<<"$s"
    for a in "${ARQUIVOS[@]}"; do
      case "$a" in *.html) t="text/html" ;; *.js) t="application/javascript" ;; *) t="application/json" ;; esac
      aws s3 cp "$1/$site/$a" "s3://$bucket/$a" --region "$regiao" --content-type "$t; charset=utf-8" --cache-control "max-age=300" --only-show-errors || return 1
    done
  done
  for s in "${SITES[@]}"; do
    IFS='|' read -r _ _ _ dist _ <<<"$s"
    id="$(aws cloudfront create-invalidation --distribution-id "$dist" --paths '/*' --query Invalidation.Id --output text)" || return 1
    aws cloudfront wait invalidation-completed --distribution-id "$dist" --id "$id" || return 1
  done
}
conferir() { # pasta de origem: compara com o que está no ar
  local s site url a
  for s in "${SITES[@]}"; do
    IFS='|' read -r site _ _ _ url <<<"$s"
    for a in "${ARQUIVOS[@]}"; do
      curl -fsS --retry 3 "$url/$a" -o "$COPIA/no-ar" || return 1
      cmp "$COPIA/no-ar" "$1/$site/$a" || return 1
    done
  done
}

copiar_atual || { echo "Não consegui copiar a versão atual. Nada foi enviado."; exit 1; }
if enviar sites && conferir sites; then
  echo "Os dois sites no ar são iguais ao repositório."
  exit 0
fi
echo "A publicação falhou. Voltando os dois sites à versão anterior."
if enviar "$COPIA" && conferir "$COPIA"; then echo "Versão anterior restaurada."; else echo "ATENÇÃO: a restauração também falhou. Verifique os sites."; fi
exit 1
