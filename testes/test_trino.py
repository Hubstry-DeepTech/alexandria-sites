"""O mesmo código que fala com o Athena, com um Trino no lugar dele. Uso: test_trino.py PACOTE PASTA_DOS_DADOS (chamado por trino.sh)"""
import json, os, pathlib, sys, time, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / 'ferramentas'))
import nuvem, pacote, validar as v

PACOTE, PASTA = map(pathlib.Path, sys.argv[1:3])
C1, C2 = 'a' * 40, 'b' * 40


class BaldePasta:
    nome = 'pasta'

    def _p(self, n): return PASTA / n
    def ler(self, n): return (self._p(n).read_bytes(), 1) if self._p(n).exists() else (None, 0)
    def trocar(self, n, d):
        self._p(n).parent.mkdir(parents=True, exist_ok=True); self._p(n).write_bytes(d); os.chmod(self._p(n), 0o644)
    criar = trocar
    def apagar(self, n): self._p(n).unlink()


class MotorTrino:
    def __init__(self): self.locais = {}

    def sql(self, texto):
        """Devolve as linhas como listas de valores, pela interface HTTP do Trino."""
        pedido, linhas = urllib.request.Request('http://127.0.0.1:8080/v1/statement', texto.encode(), {'X-Trino-User': 'teste', 'X-Trino-Catalog': 'hive', 'X-Trino-Schema': 'alexandria'}), []
        while True:
            r = json.load(urllib.request.urlopen(pedido, timeout=60))
            if 'error' in r: raise RuntimeError(f'{r["error"]["message"]}\n{texto[:300]}')
            linhas += r.get('data', [])
            if 'nextUri' not in r: return linhas
            pedido = r['nextUri']; time.sleep(0.02)

    def colunas(self, t):
        tipos = {'varchar': 'STRING', 'bigint': 'INT64', 'boolean': 'BOOL', 'date': 'DATE'}
        return [(n, tipos.get(x, x)) for n, x in
                self.sql(f"SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = 'alexandria' AND table_name = '{t}' ORDER BY ordinal_position")] or None

    def local(self, t): return self.locais.get(t)

    def criar_tabela(self, t, colunas, pasta, parquet=True):
        tipos = {'STRING': 'varchar', 'INT64': 'bigint', 'BOOL': 'boolean', 'DATE': 'date', 'TIMESTAMP': 'varchar'}
        (PASTA / pasta).mkdir(parents=True, exist_ok=True); self.locais[t] = f's3://{BaldePasta.nome}/{pasta}'
        self.sql(f'CREATE TABLE {t} ({", ".join(f"{chr(34)}{n}{chr(34)} {tipos[x]}" for n, x in colunas)}) WITH (external_location = \'local:///{pasta}\', format = \'{"PARQUET" if parquet else "OPENX_JSON"}\')')

    def definir_visao(self, nome, sql): self.sql(f'CREATE OR REPLACE VIEW "{nome}" AS {sql}')

    def consultar(self, sql, parametros=None):
        return [tuple(r) for r in self.sql(f'/* alexandria-{"0" * 32} */ {sql}')]


m = MotorTrino(); m.sql("CREATE SCHEMA IF NOT EXISTS hive.alexandria WITH (location = 'local:///athena')")
a = nuvem.ArmazemAthena(m, m, v.ler(pacote.ESQUEMA), BaldePasta())
manifesto, gabarito = json.loads((PACOTE / 'manifesto.json').read_text()), nuvem.consultar_local(PACOTE, a.esquema)
for versao in (C1, C2):
    a.carregar(versao, manifesto, PACOTE); a.aprontar(versao, manifesto); a.trocar(versao); a.conferir_consultas(gabarito)
assert a.ativa() == (C2, C1)
total = m.sql('SELECT count(*) FROM dados_item')[0][0]; visivel = m.sql('SELECT count(*) FROM item')[0][0]
assert total == 2 * visivel, (total, visivel)
print(f'OK: no Trino, {len(a.esquema)} tabelas iguais ao PostgreSQL, {len(gabarito)} consultas conferidas e só a versão ativa visível')
