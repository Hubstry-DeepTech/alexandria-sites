#!/usr/bin/env bash
# Sobe um MySQL e um Oracle descartáveis e testa a carga em cada um. Uso: bancos-externos.sh PASTA_DO_PACOTE PYTHON
# O HeatWave só existe na nuvem da Oracle: aqui se confere apenas que o MySQL aceita a definição das tabelas para ele.
set -euo pipefail
cd "$(dirname "$0")/.."
PACOTE=$1; PY=$2
MYSQL=mysql:8.4@sha256:40cbe63f35f4ebcf8261d4bf3eceabce8a7d0043fef38b36315206a0c91a60ea
ORACLE=gvenzl/oracle-free:slim-faststart@sha256:cebd977833411a42170777d8e9ccf616a028a2bb137ae96498354ab6c7510268
T=$(mktemp -d); chmod 700 "$T"; openssl rand -hex 16 | sed 's/^/Aa1/' > "$T/senha"
trap 'docker rm -f alx-mysql alx-oracle >/dev/null 2>&1; rm -rf "$T"' EXIT
export ALEXANDRIA_TESTE_DESTRUTIVO=sim BANCO_SENHA_ARQUIVO="$T/senha"
esperar() { for _ in $(seq 90); do "$@" >/dev/null 2>&1 && return 0; sleep 4; done; echo "não ficou pronto: $*"; return 1; }

if ALEXANDRIA_TESTE_DESTRUTIVO=nao BANCO_HOST=127.0.0.1 "$PY" testes/test_carregar.py mysql "$PACOTE" >/dev/null 2>&1; then echo 'Os testes rodaram sem autorização'; exit 1; fi
if BANCO_HOST=banco.exemplo.com "$PY" testes/test_carregar.py mysql "$PACOTE" >/dev/null 2>&1; then echo 'Os testes aceitaram um servidor remoto'; exit 1; fi

echo "== MySQL"
docker run -d --name alx-mysql -p 127.0.0.1:3306:3306 -e MYSQL_ROOT_HOST=% -e MYSQL_ROOT_PASSWORD="$(cat "$T/senha")" "$MYSQL" >/dev/null
esperar docker exec alx-mysql sh -c 'mysqladmin ping -h127.0.0.1 -uroot -p"$MYSQL_ROOT_PASSWORD"'
BANCO_HOST=127.0.0.1 BANCO_USUARIO=root BANCO_HEATWAVE=sim "$PY" testes/test_carregar.py mysql "$PACOTE"
docker rm -f alx-mysql >/dev/null

echo "== Oracle"
docker run -d --name alx-oracle -p 127.0.0.1:1521:1521 -e ORACLE_PASSWORD="$(cat "$T/senha")" "$ORACLE" >/dev/null
esperar docker exec alx-oracle healthcheck.sh
export BANCO_DSN=127.0.0.1:1521/FREEPDB1 BANCO_USUARIO=system
"$PY" testes/test_carregar.py oracle "$PACOTE"
docker rm -f alx-oracle >/dev/null
docker run -d --name alx-oracle -p 127.0.0.1:1521:1521 -e ORACLE_PASSWORD="$(cat "$T/senha")" "$ORACLE" >/dev/null
esperar docker exec alx-oracle healthcheck.sh
echo "== Oracle, documentos"
"$PY" testes/test_carregar.py oracle-json "$PACOTE"
echo "OK: as três cargas se repetem sem diferença"
