#!/usr/bin/env bash
# Teste real de volta à versão anterior, nos dois sites no ar. Usa infra/aws/publicar.sh sem nenhuma alteração.
# 1. guarda os seis arquivos no ar; 2. publica uma marca invisível; 3. faz a conferência falhar; 4. compara o que ficou no ar.
# Roda só pelo fluxo .github/workflows/teste-rollback.yml. Uso: rollback-real.sh PASTA_DE_EVIDENCIAS
set -euo pipefail
cd "$(dirname "$0")/.."
[ "${ALEXANDRIA_TESTE_ROLLBACK:-}" = sim ] || { echo "Falta ALEXANDRIA_TESTE_ROLLBACK=sim"; exit 2; }
EV="$(mkdir -p "$1" && cd "$1" && pwd)"; INICIO=$(date +%s); COMMIT=$(git rev-parse HEAD)
MARCA="teste-rollback-${GITHUB_RUN_ID:-local}-$INICIO"
CURL="$(command -v curl)"; W="$(mktemp -d)"
trap 'rm -rf "$W"; git checkout -q -- sites' EXIT
declare -A URL=([geral]=https://alexandria.hubstry.dev [dev]=https://alexandria-dev.hubstry.dev)
baixar() { # guarda arquivos, metadados (tipo e cache) e SHA-256
  local s a
  for s in geral dev; do for a in linguagens.json app.js index.html; do
    mkdir -p "$1/$s"; "$CURL" -fsS --retry 3 -D "$W/h" "${URL[$s]}/$a" -o "$1/$s/$a"
    tr -d '\r' < "$W/h" | grep -iE '^(content-type|cache-control|etag|last-modified|x-amz-version-id):' > "$1/$s/$a.cabecalhos"
  done; done
  (cd "$1" && sha256sum geral/*.{json,js,html} dev/*.{json,js,html}) > "$1.sha256"
}
metadados() { (cd "$1" && grep -ihE '^(content-type|cache-control):' geral/*.cabecalhos dev/*.cabecalhos | tr 'A-Z' 'a-z'); }
igual_ao_repo() { local s a; for s in geral dev; do for a in linguagens.json app.js index.html; do cmp "$1/$s/$a" "sites/$s/$a" || return 1; done; done; }

echo "== Antes: commit $COMMIT"
baixar "$EV/antes"; cat "$EV/antes.sha256"
[ -z "$(git status --porcelain -- sites)" ] && igual_ao_repo "$EV/antes" || { echo "Os sites não estão iguais ao repositório. Teste não iniciado."; exit 2; }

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
[ "$(metadados "$EV/antes")" = "$(metadados "$EV/depois")" ] || FALHAS+=("tipo ou cache dos arquivos mudou")
igual_ao_repo "$EV/depois" || FALHAS+=("os sites diferem do repositório")
RESULTADO=APROVADO; [ ${#FALHAS[@]} -eq 0 ] || RESULTADO=REPROVADO
{
  echo "# Teste real de volta à versão anterior: $RESULTADO"; echo
  echo "- Commit: \`$COMMIT\`"; echo "- Marca: \`$MARCA\`"
  echo "- Início: $(date -u -d "@$INICIO" +%FT%TZ)"; echo "- Publicação, falha e restauração: $((T2 - T1)) s"; echo "- Duração total: $(($(date +%s) - INICIO)) s"
  echo "- Operações na AWS: 12 envios ao S3 e 4 invalidações do CloudFront"
  for f in "${FALHAS[@]}"; do echo "- FALHA: $f"; done
  echo; echo "SHA-256 antes e depois:"; echo; echo '```'; diff --unchanged-line-format='= %L' --old-line-format='- %L' --new-line-format='+ %L' "$EV/antes.sha256" "$EV/depois.sha256" || true; echo '```'
} > "$EV/resultado.md"
cat "$EV/resultado.md"; [ -z "${GITHUB_STEP_SUMMARY:-}" ] || cat "$EV/resultado.md" >> "$GITHUB_STEP_SUMMARY"
[ "$RESULTADO" = APROVADO ]
