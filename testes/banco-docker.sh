#!/usr/bin/env bash
# Duas montagens independentes, cada uma num banco novo, precisam gerar os mesmos arquivos do repositório.
set -euo pipefail
cd "$(dirname "$0")/.."
export ALEXANDRIA_SENHA ALEXANDRIA_COMMIT ALEXANDRIA_UID
ALEXANDRIA_SENHA=$(openssl rand -hex 24); ALEXANDRIA_COMMIT=$(git rev-parse HEAD); ALEXANDRIA_UID=$(id -u)
trap 'docker compose down -v --remove-orphans >/dev/null 2>&1' EXIT
rm -rf saida; mkdir saida
docker compose build -q banco ferramentas
rodar() { docker compose run --rm -T ferramentas "$@"; }
for n in 1 2; do
  docker compose down -v >/dev/null 2>&1
  docker compose up -d --wait banco
  [ -z "$(docker compose port banco 5432 2>/dev/null | grep -v ':0$')" ] || { echo 'O banco publicou uma porta'; exit 1; }
  if [ "$n" = 1 ]; then
    if rodar testes/test_banco.py >/dev/null 2>&1; then echo 'Os testes rodaram sem autorização'; exit 1; fi
    docker compose exec -T banco createdb -U alexandria alexandria_teste
    docker compose run --rm -T -e PGDATABASE=alexandria_teste -e ALEXANDRIA_TESTE_DESTRUTIVO=sim ferramentas testes/test_banco.py
  fi
  rodar ferramentas/banco.py criar
  rodar ferramentas/banco.py importar >/dev/null
  rodar ferramentas/banco.py importar
  rodar ferramentas/banco.py exportar "/saida/$n"
  rodar ferramentas/pacote.py gerar "/saida/pacote-$n"
  [ "$n" = 2 ] || rodar testes/test_pacote.py
done
diff -r saida/1 saida/2
diff -r saida/pacote-1 saida/pacote-2
echo "OK: dois pacotes Parquet iguais, byte a byte"
python3 -c 'import json; [print(t["sha256"], t["linhas"], t["arquivo"]) for t in json.load(open("saida/pacote-1/manifesto.json"))["parquet"]["tabelas"].values()]'
for p in dados/itens dados/fontes.json sites/geral/linguagens.json sites/dev/linguagens.json; do diff -r "$p" "saida/1/$p"; done
echo "OK: duas montagens iguais entre si e ao repositório"
for s in geral dev; do
  SITE=$s docker compose up -d --build --wait site >/dev/null
  for i in $(seq 20); do curl -fsS -o /dev/null http://127.0.0.1:8080/ 2>/dev/null && break; sleep 1; done
  (cd "sites/$s" && find . -type f -print0) | while IFS= read -r -d '' f; do curl -fsS "http://127.0.0.1:8080/${f#./}" | cmp - "sites/$s/$f"; done
  docker compose rm -sf site >/dev/null 2>&1
done
echo "OK: o contêiner do site entrega os mesmos arquivos do repositório"
