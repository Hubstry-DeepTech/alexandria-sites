#!/usr/bin/env bash
# Roda num Trino de verdade o que a Alexandria envia ao Athena: tabelas em Parquet, visões, conferência e consultas.
# Não prova o Athena inteiro (permissões, catálogo e cobrança), só o SQL e a leitura dos arquivos. Uso: trino.sh PACOTE PYTHON
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d); trap 'docker rm -f alexandria-trino >/dev/null 2>&1; rm -rf "$T" 2>/dev/null || sudo rm -rf "$T"' EXIT
mkdir -p "$T/dados"; chmod -R 777 "$T"
cat > "$T/hive.properties" <<'P'
connector.name=hive
hive.metastore=file
hive.metastore.catalog.dir=local:///metastore
fs.native-local.enabled=true
local.location=/dados
P
chmod 644 "$T/hive.properties"
docker run -d --name alexandria-trino --network none -v "$T/dados:/dados" -v "$T/hive.properties:/etc/trino/catalog/hive.properties:ro" trinodb/trino:476 > /dev/null
docker inspect --format 'Imagem: {{.Image}}' alexandria-trino
for i in $(seq 60); do docker exec alexandria-trino trino --execute 'SELECT 1' > /dev/null 2>&1 && break; sleep 2; done
docker exec alexandria-trino trino --execute 'SELECT 1' > /dev/null || { docker logs alexandria-trino | tail -30; exit 1; }
"$2" testes/test_trino.py "$1" "$T/dados"
