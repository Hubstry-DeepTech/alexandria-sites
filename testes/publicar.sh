#!/usr/bin/env bash
# Testa a publicação e a volta à versão anterior com uma AWS de mentira, sem rede.
set -euo pipefail
cd "$(dirname "$0")/.."
T="$(mktemp -d)"; mkdir -p "$T/bin"
cat > "$T/bin/aws" <<'S'
#!/usr/bin/env bash
if [ "$1 $2" = "s3 cp" ]; then
  n=$(( $(cat "$T/n") + 1 )); echo $n > "$T/n"
  [ "$n" = "${FALHA_NO_ENVIO:-0}" ] && exit 1
  d="$T/s3/${4#s3://}"; mkdir -p "$(dirname "$d")"; cp "$3" "$d"
elif [ "$2" = create-invalidation ]; then echo ID; fi
S
cat > "$T/bin/curl" <<'S'
#!/usr/bin/env bash
for a in "$@"; do case "$a" in https://*) u="$a" ;; esac; o="$a"; done
while [ $# -gt 0 ]; do [ "$1" = -D ] && printf 'HTTP/2 200\r\nContent-Type: teste\r\nCache-Control: max-age=300\r\n' > "$2"; shift; done
case "$u" in https://alexandria.hubstry.dev/*) b=alexandria-landing-2025 ;; *) b=alexandria-hubstry ;; esac
[ "${SEM_COPIA:-}" = 1 ] && exit 22
cp "$T/s3/$b/${u##*/}" "$o"
[ -n "${ESTRAGA:-}" ] && [ "$(cat "$T/n")" = 6 ] && echo x >> "$o"
exit 0
S
chmod +x "$T/bin/"*; export T PATH="$T/bin:$PATH"
preparar() { rm -rf "$T/s3"; echo 0 > "$T/n"; for b in alexandria-landing-2025 alexandria-hubstry; do mkdir -p "$T/s3/$b"; for a in index.html app.js linguagens.json; do echo "antigo $b $a" > "$T/s3/$b/$a"; done; done; }
antigos() { [ "$(grep -l '^antigo ' "$T"/s3/*/* | wc -l)" = 6 ]; }
preparar; bash infra/aws/publicar.sh >/dev/null; cmp "$T/s3/alexandria-hubstry/app.js" sites/dev/app.js; cmp "$T/s3/alexandria-landing-2025/index.html" sites/geral/index.html
preparar; ! FALHA_NO_ENVIO=5 bash infra/aws/publicar.sh >/dev/null 2>&1; antigos
preparar; ! ESTRAGA=1 bash infra/aws/publicar.sh >/dev/null 2>&1; antigos
preparar; ! SEM_COPIA=1 bash infra/aws/publicar.sh >/dev/null 2>&1; antigos; [ "$(cat "$T/n")" = 0 ]
echo "OK: publica; e volta à versão anterior se o envio ou a conferência falhar"
# Ensaio do teste real de volta à versão anterior: aprova quando restaura e reprova quando não restaura
no_ar() { rm -rf "$T/s3" "$T/ev"; echo 0 > "$T/n"; mkdir -p "$T/s3"; cp -r sites/geral "$T/s3/alexandria-landing-2025"; cp -r sites/dev "$T/s3/alexandria-hubstry"; }
if [ -z "$(git status --porcelain -- sites)" ]; then
  export ALEXANDRIA_TESTE_ROLLBACK=sim
  no_ar; bash testes/rollback-real.sh "$T/ev" >/dev/null; grep -q ': APROVADO' "$T/ev/resultado.md"; grep -q teste-rollback "$T/ev/marcado-dev.html"; cmp "$T/s3/alexandria-hubstry/index.html" sites/dev/index.html
  no_ar; ! FALHA_NO_ENVIO=9 bash testes/rollback-real.sh "$T/ev" >/dev/null 2>&1; grep -q ': REPROVADO' "$T/ev/resultado.md"
  no_ar; echo x >> "$T/s3/alexandria-hubstry/app.js"; ! bash testes/rollback-real.sh "$T/ev" >/dev/null 2>&1; [ "$(cat "$T/n")" = 0 ]
  no_ar; ! ALEXANDRIA_TESTE_ROLLBACK= bash testes/rollback-real.sh "$T/ev" >/dev/null 2>&1; [ "$(cat "$T/n")" = 0 ]
  [ -z "$(git status --porcelain -- sites)" ]
  echo "OK: o teste real aprova a restauração, reprova a falha e não começa sem autorização ou com sites diferentes"
fi
