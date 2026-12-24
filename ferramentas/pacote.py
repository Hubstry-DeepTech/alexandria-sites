"""Gera o pacote de dados: um Parquet por tabela do banco e o manifesto.

  pacote.py esquema         reescreve dados/esquema/parquet.json a partir do banco (só quando o esquema mudar)
  pacote.py gerar PASTA     gera os arquivos; os mesmos dados produzem sempre os mesmos bytes
"""
import hashlib, json, pathlib, sys
import duckdb
import banco, validar as v

ESQUEMA = 'dados/esquema/parquet.json'
# Tudo o que define os bytes do arquivo fica fixo aqui; a versão do DuckDB está em requisitos.txt
ESCRITA = "FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 6, ROW_GROUP_SIZE 100000, PARQUET_VERSION v1"
TIPOS = {'boolean': 'BOOL', 'integer': 'INT64', 'date': 'DATE', 'jsonb': 'STRING'}
DUCKDB = {'STRING': 'VARCHAR', 'INT64': 'BIGINT', 'BOOL': 'BOOLEAN', 'DATE': 'DATE'}


def esquema_do_banco(con):
    """Tipos, campos obrigatórios e chave de cada tabela, lidos do catálogo do PostgreSQL."""
    saida = {}
    for t in banco.TABELAS:
        colunas = con.execute("""SELECT column_name, CASE WHEN data_type = 'USER-DEFINED' THEN 'text' ELSE data_type END, is_nullable = 'NO'
            FROM information_schema.columns WHERE table_schema = 'alexandria' AND table_name = %s ORDER BY ordinal_position""", (t,)).fetchall()
        chave = [r[0] for r in con.execute("""SELECT a.attname FROM pg_index i, unnest(i.indkey) WITH ORDINALITY k(n, o), pg_attribute a
            WHERE i.indrelid = %s::regclass AND i.indisprimary AND a.attrelid = i.indrelid AND a.attnum = k.n ORDER BY k.o""", (t,)).fetchall()]
        saida[t] = {'chave': chave, 'colunas': [{'nome': c, 'tipo': TIPOS.get(tipo, 'STRING'), 'obrigatorio': c in chave or bool(o)} for c, tipo, o in colunas]}
    return saida


def normalizar(valor, tipo):
    """Forma única de cada valor, igual para o PostgreSQL, o Parquet e o BigQuery. Nulo continua nulo."""
    if valor is None:
        return None
    if tipo == 'DATE':
        return valor if isinstance(valor, str) else valor.isoformat()[:10]
    if tipo in ('INT64', 'BOOL'):
        if type(valor) is not {'INT64': int, 'BOOL': bool}[tipo]:
            raise TypeError(f'esperado {tipo}, veio {type(valor).__name__}')
        return valor
    if not isinstance(valor, str):
        raise TypeError(f'esperado STRING, veio {type(valor).__name__}')
    return valor


def linhas_do_banco(con, tabela, e):
    """Linhas em ordem estável, pela chave e por bytes. O campo JSON vira texto em forma canônica."""
    nomes = [c['nome'] for c in e['colunas']]
    sql = banco.psycopg.sql
    regs = con.execute(sql.SQL('SELECT {} FROM {}').format(sql.SQL(', ').join(map(sql.Identifier, nomes)), sql.Identifier(tabela))).fetchall()
    json_ = {r[0] for r in con.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'alexandria' AND table_name = %s AND data_type = 'jsonb'", (tabela,)).fetchall()}
    saida = [tuple(json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':')) if c['nome'] in json_ else normalizar(x, c['tipo']) for x, c in zip(r, e['colunas'])) for r in regs]
    return ordenar(saida, e)


def ordenar(regs, e):
    pos = [[c['nome'] for c in e['colunas']].index(k) for k in e['chave']]
    return sorted(regs, key=lambda r: [r[p].encode() if isinstance(r[p], str) else r[p] for p in pos])


def resumo_logico(regs, e):
    """SHA-256 do conteúdo, com nomes e tipos das colunas. Não depende de compressão nem de quem guardou os dados."""
    h = hashlib.sha256(json.dumps([[c['nome'], c['tipo']] for c in e['colunas']], ensure_ascii=False).encode())
    for r in ordenar(regs, e):
        h.update(b'\n' + json.dumps(r, ensure_ascii=False, separators=(',', ':')).encode())
    return h.hexdigest()


def conferir_linhas(regs, e, tabela):
    for r in regs:
        for x, c in zip(r, e['colunas'], strict=True):
            if x is None and c['obrigatorio']:
                raise ValueError(f'{tabela}.{c["nome"]}: nulo em campo obrigatório')
    pos = [[c['nome'] for c in e['colunas']].index(k) for k in e['chave']]
    if len({tuple(r[p] for p in pos) for r in regs}) != len(regs):
        raise ValueError(f'{tabela}: chave repetida')


def gravar_parquet(regs, e, destino):
    with duckdb.connect(config={'threads': 1}) as d:
        d.execute('CREATE TABLE t ({})'.format(', '.join(f'"{c["nome"]}" {DUCKDB[c["tipo"]]}' for c in e['colunas'])))
        if regs:
            d.executemany('INSERT INTO t VALUES ({})'.format(', '.join('?' * len(e['colunas']))), regs)
        d.execute(f"COPY t TO '{destino}' ({ESCRITA})")


def ler_parquet(caminho, e):
    with duckdb.connect(config={'threads': 1}) as d:
        q = d.execute('SELECT * FROM read_parquet(?)', [str(caminho)])
        if [(c[0], str(c[1])) for c in q.description] != [(c['nome'], DUCKDB[c['tipo']]) for c in e['colunas']]:
            raise ValueError(f'{caminho}: colunas ou tipos diferentes do esquema')
        return [tuple(normalizar(x, c['tipo']) for x, c in zip(r, e['colunas'])) for r in q.fetchall()]


def sha256(caminho):
    return hashlib.sha256(pathlib.Path(caminho).read_bytes()).hexdigest()


def gerar(con, destino):
    destino = pathlib.Path(destino); destino.mkdir(parents=True, exist_ok=True)
    esquema = v.ler(ESQUEMA)
    if esquema != esquema_do_banco(con):
        sys.exit(f'{ESQUEMA} não corresponde ao banco; rode "pacote.py esquema" e revise a mudança')
    tabelas = {}
    for t, e in esquema.items():
        regs = linhas_do_banco(con, t, e)
        conferir_linhas(regs, e, t)
        arq = destino / f'{t}.parquet'
        gravar_parquet(regs, e, arq)
        logico = resumo_logico(regs, e)
        if resumo_logico(ler_parquet(arq, e), e) != logico:
            sys.exit(f'{t}: o Parquet lido de volta difere do banco')
        tabelas[t] = {'arquivo': arq.name, 'linhas': len(regs), 'sha256': sha256(arq), 'sha256_logico': logico}
    m = banco.manifesto(con, banco.arquivos(con))
    m['ferramentas']['duckdb'] = duckdb.__version__
    m['parquet'] = {'escrita': ESCRITA, 'esquema_sha256': sha256(v.RAIZ / ESQUEMA), 'tabelas': tabelas}
    (destino / 'manifesto.json').write_text(v.texto(m), encoding='utf-8')
    return m


if __name__ == '__main__':
    with banco.conectar() as con:
        if sys.argv[1:] == ['esquema']:
            (v.RAIZ / ESQUEMA).write_text(v.texto(esquema_do_banco(con)), encoding='utf-8')
        elif sys.argv[1:2] == ['gerar'] and len(sys.argv) == 3:
            m = gerar(con, sys.argv[2])
            print(f'Pacote: {len(m["parquet"]["tabelas"])} tabelas, {sum(t["linhas"] for t in m["parquet"]["tabelas"].values())} linhas')
        else:
            sys.exit(__doc__)
