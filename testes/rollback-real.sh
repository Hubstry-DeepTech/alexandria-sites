#!/usr/bin/env bash
# Teste real de volta à versão anterior, nos dois sites no ar. Usa infra/aws/publicar.sh sem nenhuma alteração.
#   preparar     guarda os seis arquivos no ar e confere que são iguais ao repositório; não escreve nada na AWS
#   testar       publica uma marca invisível, faz a conferência falhar e compara o que ficou no ar
#   contingencia envia de novo os seis arquivos guardados, sem depender de publicar.sh, e comprova o resultado
# Roda só pelo fluxo .github/workflows/teste-rollback.yml. Uso: rollback-real.sh FASE PASTA_DE_EVIDENCIAS
set -euo pipefail
cd "$(dirname "$0")/.."
[ "${ALEXANDRIA_TESTE_ROLLBACK:-}" = sim ] || { echo "Falta ALEXANDRIA_TESTE_ROLLBACK=sim"; exit 2; }
FASE="$1"; EV="$(mkdir -p "$2" && cd "$2" && pwd)"; INICIO=$(date +%s); COMMIT=$(git rev-parse HEAD)
MARCA="teste-rollback-${GITHUB_RUN_ID:-local}-$INICIO"
CURL="$(command -v curl)"; AWS="$(command -v aws)"; W="$(mktemp -d)"
trap 'rm -rf "$W"; git checkout -q -- sites' EXIT
ARQUIVOS=(linguagens.json app.js index.html)
declare -A URL=([geral]=https://alexandria.hubstry.dev [dev]=https://alexandria-dev.hubstry.dev)
baixar() { # guarda arquivos, SHA-256 e cabeçalhos HTTP públicos, que não são todos os metadados do S3
  local s a
  for s in geral dev; do for a in linguagens.json app.js index.html; do
    mkdir -p "$1/$s"; "$CURL" -fsS --retry 3 -D "$W/h" "${URL[$s]}/$a" -o "$1/$s/$a"
    tr -d '\r' < "$W/h" | grep -iE '^(content-type|cache-control|etag|last-modified|x-amz-version-id):' > "$1/$s/$a.cabecalhos"
  done; done
  (cd "$1" && sha256sum geral/*.{json,js,html} dev/*.{json,js,html}) > "$1.sha256"
}
cabecalhos() { (cd "$1" && grep -ihE '^(content-type|cache-control):' geral/*.cabecalhos dev/*.cabecalhos | tr 'A-Z' 'a-z'); }
igual_ao_repo() { local s a; for s in geral dev; do for a in linguagens.json app.js index.html; do cmp "$1/$s/$a" "sites/$s/$a" || return 1; done; done; }

publicar_resultado() { cat "$1"; [ -z "${GITHUB_STEP_SUMMARY:-}" ] || cat "$1" >> "$GITHUB_STEP_SUMMARY"; }
# Registra cada chamada à AWS e se ela deu certo. Não grava credenciais: só o serviço, a operação e o destino
cat > "$W/aws" <<S
#!/usr/bin/env bash
"$AWS" "\$@"; r=\$?
d=""; for a in "\$@"; do case "\$a" in s3://*) d="\$a" ;; E?????????????|E????????????) d="\$a" ;; esac; done
echo "\$(date -u +%FT%TZ) $FASE saida=\$r \$1 \$2 \$d" >> "$EV/operacoes.log"
exit \$r
S
chmod +x "$W/aws"
contas() { # fase: operações efetivamente registradas e custo estimado
  local log="$EV/operacoes.log" ok falha inv
  ok=$(grep -c " $1 saida=0 s3 cp " "$log" 2>/dev/null || true); falha=$(grep -c " $1 saida=[1-9][0-9]* s3 cp " "$log" 2>/dev/null || true)
  inv=$(grep -c " $1 saida=0 cloudfront create-invalidation " "$log" 2>/dev/null || true)
  echo "- Efetivamente realizado na AWS: ${ok:-0} envios ao S3 concluídos, ${falha:-0} com erro e ${inv:-0} invalidações criadas (lista em \`operacoes.log\`)"
  awk -v n="$(( ${ok:-0} + ${falha:-0} ))" 'BEGIN {printf "- Custo estimado: até US$ %.5f pelos envios, com teto adotado de US$ 0,01 por mil. As invalidações não têm custo enquanto o mês não passar de mil caminhos. Não inclui a transferência de dados das conferências. Estimativa, não cobrança apurada.\n", n * 0.01 / 1000}'
}

if [ "$FASE" = preparar ]; then
  echo "== Antes: commit $COMMIT"; echo "$COMMIT" > "$EV/commit"
  baixar "$EV/antes"; cat "$EV/antes.sha256"
  [ -z "$(git status --porcelain -- sites)" ] && igual_ao_repo "$EV/antes" || { echo "Os sites não estão iguais ao repositório. Teste não iniciado."; exit 2; }
  exit 0
fi
[ -s "$EV/antes.sha256" ] && (cd "$EV/antes" && sha256sum -c --quiet ../antes.sha256) && [ "$(cat "$EV/commit")" = "$COMMIT" ] || { echo "Falta a cópia íntegra da fase preparar"; exit 2; }

if [ "$FASE" = contingencia ]; then
  [ -e "$EV/publicar.log" ] || { echo "Nada foi publicado no teste; não há o que recuperar."; exit 0; }
  echo "== Contingência: reenvio dos arquivos guardados antes do teste"
  export PATH="$W:$PATH"; ERRO=0
  eval "$(sed -n '/^SITES=(/,/^)/p' infra/aws/publicar.sh)"  # mesmos destinos da publicação
  for l in "${SITES[@]}"; do
    IFS='|' read -r s bucket regiao dist _ <<<"$l"
    for a in "${ARQUIVOS[@]}"; do
      case "$a" in *.html) t="text/html" ;; *.js) t="application/javascript" ;; *) t="application/json" ;; esac
      aws s3 cp "$EV/antes/$s/$a" "s3://$bucket/$a" --region "$regiao" --content-type "$t; charset=utf-8" --cache-control "max-age=300" --only-show-errors || ERRO=1
    done
    id="$(aws cloudfront create-invalidation --distribution-id "$dist" --paths '/*' --query Invalidation.Id --output text)" && aws cloudfront wait invalidation-completed --distribution-id "$dist" --id "$id" || ERRO=1
  done
  baixar "$EV/final" || ERRO=1
  cmp -s "$EV/antes.sha256" "$EV/final.sha256" && igual_ao_repo "$EV/final" && [ "$(cabecalhos "$EV/antes")" = "$(cabecalhos "$EV/final")" ] || ERRO=1
  { echo; echo "# Contingência: $([ $ERRO = 0 ] && echo RECUPERADO || echo 'NÃO RECUPERADO, verifique os sites')"; echo
    echo "O teste continua reprovado: a restauração automática não foi comprovada."; echo; echo "- Duração: $(($(date +%s) - INICIO)) s"; contas contingencia
    echo; echo "SHA-256 final:"; echo; echo '```'; cat "$EV/final.sha256" 2>/dev/null; echo '```'; } > "$EV/contingencia.md"
  publicar_resultado "$EV/contingencia.md"; exit $ERRO
fi
[ "$FASE" = testar ] || { echo "Fase desconhecida: $FASE"; exit 2; }

for s in geral dev; do printf '<!-- %s -->\n' "$MARCA" >> "sites/$s/index.html"; done
# Fora o comentário no fim das duas páginas, nada pode mudar
[ "$(git status --porcelain -- sites | wc -l)" = 2 ] || { echo "A marca mudou mais do que devia"; exit 2; }
for s in geral dev; do head -c "$(stat -c %s "$EV/antes/$s/index.html")" "sites/$s/index.html" | cmp - "$EV/antes/$s/index.html" || exit 2; done
# Falha controlada: quando a página marcada já está no ar, a cópia baixada para a conferência ganha um byte
cat > "$W/curl" <<S
#!/usr/bin/env bash
"$CURL" "\$@" || exit \$?
for a in "\$@"; do case "\$a" in https://*) u="\$a" ;; esac; o="\$a"; done
if [ ! -e "$W/feito" ] && grep -q "$MARCA" "\$o" 2>/dev/null; then
  : > "$W/feito"
  "$CURL" -fsS --retry 3 "${URL[geral]}/index.html" -o "$EV/marcado-geral.html"
  "$CURL" -fsS --retry 3 "${URL[dev]}/index.html" -o "$EV/marcado-dev.html"
  echo x >> "\$o"
fi
S
chmod +x "$W/curl"

echo "== Publicação com a marca e falha controlada"
T1=$(date +%s); set +e
PATH="$W:$PATH" bash infra/aws/publicar.sh > "$EV/publicar.log" 2>&1; SAIDA=$?
set -e; T2=$(date +%s); cat "$EV/publicar.log"
git checkout -q -- sites

echo "== Depois"
baixar "$EV/depois"; cat "$EV/depois.sha256"
FALHAS=()
[ "$SAIDA" = 1 ] || FALHAS+=("o script deveria terminar com erro 1 e terminou com $SAIDA")
grep -q "$MARCA" "$EV/marcado-geral.html" 2>/dev/null || FALHAS+=("a marca não foi vista no ar no site geral")
grep -q "$MARCA" "$EV/marcado-dev.html" 2>/dev/null || FALHAS+=("a marca não foi vista no ar no site dev")
grep -qx "Versão anterior restaurada." "$EV/publicar.log" || FALHAS+=("o script não registrou a restauração automática")
cmp -s "$EV/antes.sha256" "$EV/depois.sha256" || FALHAS+=("os arquivos no ar diferem da versão anterior")
[ "$(cabecalhos "$EV/antes")" = "$(cabecalhos "$EV/depois")" ] || FALHAS+=("tipo ou cache dos arquivos mudou")
igual_ao_repo "$EV/depois" || FALHAS+=("os sites diferem do repositório")
RESULTADO=APROVADO; [ ${#FALHAS[@]} -eq 0 ] || RESULTADO=REPROVADO
{
  echo "# Teste real de volta à versão anterior: $RESULTADO"; echo
  echo "- Commit: \`$COMMIT\`"; echo "- Marca: \`$MARCA\`"
  echo "- Início: $(date -u -d "@$INICIO" +%FT%TZ)"; echo "- Publicação, falha e restauração: $((T2 - T1)) s"; echo "- Duração total: $(($(date +%s) - INICIO)) s"
  echo "- Previsto: 12 envios ao S3 e 4 invalidações do CloudFront"; contas testar
  echo "- Limite da evidência: foram comparados o conteúdo e os cabeçalhos HTTP públicos (tipo e cache). Eles não mostram todos os metadados dos objetos no S3, que o papel de publicação não tem permissão para ler."
  for f in "${FALHAS[@]}"; do echo "- FALHA: $f"; done
  echo; echo "SHA-256 antes e depois:"; echo; echo '```'; diff --unchanged-line-format='= %L' --old-line-format='- %L' --new-line-format='+ %L' "$EV/antes.sha256" "$EV/depois.sha256" || true; echo '```'
} > "$EV/resultado.md"
publicar_resultado "$EV/resultado.md"
[ "$RESULTADO" = APROVADO ]
