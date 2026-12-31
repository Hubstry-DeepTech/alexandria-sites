"""Leva as fichas e as bases externas a bancos que já existem. Cada banco é uma cópia: a fonte de verdade é o GitHub.

  carregar_bancos.py fichas   MOTOR                      camada alexandria, a partir de dados/
  carregar_bancos.py externas MOTOR PASTA [--recriar]    camada alexandria_importado, a partir do pacote de externas.py
  carregar_bancos.py recuperar MOTOR                     resolve uma recriação interrompida da camada importada
  carregar_bancos.py heatwave                            leva as duas camadas do MySQL ao HeatWave, o motor analítico dele

MOTOR: mysql, oracle (tabelas) ou oracle-json (documentos).
Conexão, por variáveis de ambiente. Senhas vêm de arquivos, nunca da linha de comando:
  mysql    BANCO_HOST, BANCO_PORTA, BANCO_USUARIO, BANCO_SENHA_ARQUIVO e, fora da máquina local, BANCO_CA (certificado)
  oracle   BANCO_DSN, BANCO_USUARIO, BANCO_SENHA_ARQUIVO e, com mTLS, BANCO_CARTEIRA (pasta) e BANCO_SENHA_CARTEIRA_ARQUIVO

O programa não cria servidores, não chama a nuvem e não muda rede nem listas de acesso. Se a conexão for recusada, ele para.
Dentro do banco, cria o que faltar para a camada: no MySQL, o esquema; no Oracle, um usuário sem senha, que não consegue entrar, dono das tabelas.
A carga troca o conteúdo numa transação e o relê antes de confirmar; se algo diferir, volta ao que estava. A primeira carga, se falhar, deixa tabelas vazias.
A recriação (--recriar) monta a camada nova ao lado e só então troca os nomes. Se falhar, a anterior volta; se o processo cair, use "recuperar".
O pacote das bases externas é conferido por inteiro antes de abrir a conexão.
"""
import collections, datetime, hashlib, json, os, pathlib, sys
import externas

CAMADA_FICHAS, CAMADA_EXTERNA = 'alexandria', 'alexandria_importado'
LOCAIS = ('localhost', '127.0.0.1', '::1')
Tabela = collections.namedtuple('Tabela', 'colunas chave estrangeiras linhas', defaults=([],))  # coluna: (nome, tipo, obrigatória); tipo inteiro = tamanho do texto


class Mysql:
    nome, textos = 'mysql', {'inteiro': 'INT', 'data': 'DATE', 'longo': 'TEXT', 'binario': 'LONGBLOB'}

    def __init__(self, con, heatwave=False):
        self.con, self.cur, self.heatwave = con, con.cursor(), heatwave
        con.autocommit(False)

    def tipo(self, t):
        # O HeatWave não recebe colunas binárias grandes
        return f'VARCHAR({t})' if isinstance(t, int) else self.textos[t] + (' NOT SECONDARY' if t == 'binario' and self.heatwave else '')

    def preparar(self, camada):
        self.cur.execute(f'CREATE DATABASE IF NOT EXISTS {camada} CHARACTER SET utf8mb4 COLLATE utf8mb4_bin')

    def colunas(self, camada):
        self.cur.execute('SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = %s ORDER BY table_name, ordinal_position', (camada,))
        return agrupar(self.cur.fetchall())

    def inserir(self, camada, nome, t):
        sql = f"INSERT INTO {camada}.{nome} ({', '.join(c for c, _, _ in t.colunas)}) VALUES ({', '.join(['%s'] * len(t.colunas))})"
        for lote in lotes(t):
            self.cur.executemany(sql, lote)

    def renomear(self, camada, de, para):
        ddl(self, f'RENAME TABLE {camada}.{de} TO {camada}.{para}')

    def versao(self):
        self.cur.execute('SELECT version()'); return self.cur.fetchone()[0]


class Oracle:
    nome, textos = 'oracle', {'inteiro': 'INTEGER', 'data': 'DATE', 'longo': 'CLOB', 'json': 'BLOB'}

    def __init__(self, con):
        import oracledb
        oracledb.defaults.fetch_lobs = False
        self.con, self.cur, self.o = con, con.cursor(), oracledb
        self.cur.arraysize = 200

    def tipo(self, t):
        return f'VARCHAR2({t} CHAR)' if isinstance(t, int) else self.textos[t]

    def preparar(self, camada):
        """O esquema é um usuário sem senha, que não consegue entrar."""
        self.cur.execute('SELECT count(*) FROM all_users WHERE username = :1', [camada.upper()])
        if not self.cur.fetchone()[0]:
            self.cur.execute("SELECT property_value FROM database_properties WHERE property_name = 'DEFAULT_PERMANENT_TABLESPACE'")
            self.cur.execute(f'CREATE USER {camada} NO AUTHENTICATION QUOTA UNLIMITED ON {self.cur.fetchone()[0]}')

    def colunas(self, camada):
        self.cur.execute("SELECT lower(c.table_name), lower(c.column_name) FROM all_tab_columns c JOIN all_tables t ON t.owner = c.owner AND t.table_name = c.table_name WHERE c.owner = :1 AND t.dropped = 'NO' ORDER BY c.table_name, c.column_id", [camada.upper()])
        return agrupar(self.cur.fetchall())

    def inserir(self, camada, nome, t):
        o = self.o
        tipos = [{'inteiro': o.DB_TYPE_NUMBER, 'data': o.DB_TYPE_DATE, 'longo': o.DB_TYPE_CLOB, 'json': o.DB_TYPE_BLOB}.get(k, o.DB_TYPE_VARCHAR) for _, k, _ in t.colunas]
        sql = f"INSERT INTO {camada}.{nome} ({', '.join(c for c, _, _ in t.colunas)}) VALUES ({', '.join(f':{n}' for n in range(1, len(tipos) + 1))})"
        for lote in lotes(t):
            self.cur.setinputsizes(*tipos); self.cur.executemany(sql, lote)

    def renomear(self, camada, de, para):
        ddl(self, f'ALTER TABLE {camada}.{de} RENAME TO {para}')

    def versao(self):
        return self.con.version


def agrupar(pares):
    d = {}
    for t, c in pares:
        d.setdefault(t, []).append(c)
    return d


def lotes(t):
    n = 50 if any(k in ('binario', 'json') for _, k, _ in t.colunas) else 1000
    return (t.linhas[i:i + n] for i in range(0, len(t.linhas), n))


# O que vai para cada camada

def tabelas_das_fichas():
    """As mesmas tabelas do PostgreSQL. As regras de banco/esquema.sql que cruzam tabelas são conferidas por validar.py, antes."""
    import banco, validar as v
    b = v.carregar()
    if erros := v.validar(b):
        sys.exit('\n'.join(erros))
    chave = {'colecao': ['versao_esquema'], 'atlas_posicao': ['posicao_id'], 'atlas_subarea': ['subarea_id'], 'fonte': ['fonte_id'], 'item': ['item_id'], 'item_tecnico': ['item_id'], 'item_referencia': ['item_id'],
             'evento': ['item_id', 'evento_id'], 'item_traducao': ['item_id', 'idioma'], 'evento_traducao': ['item_id', 'evento_id', 'idioma'], 'evidencia': ['item_id', 'afirmacao', 'ordem'],
             'publicacao': ['item_id', 'site'], 'publicacao_plataforma': ['item_id', 'site', 'ordem']}
    fk = {t: [(['item_id'], 'item')] for t in ('item_area', 'item_tecnico', 'item_referencia', 'evento', 'item_traducao', 'afirmacao', 'relacao', 'publicacao')}
    fk |= {t: [(['item_id'], 'item_tecnico')] for t in banco.LISTAS.values()}
    fk['item_area'] += [(['subarea_id'], 'atlas_subarea')]; fk['relacao'] += [(['destino'], 'item')]
    fk |= {'atlas_subarea': [(['posicao_id'], 'atlas_posicao')], 'item': [(['documentacao'], 'fonte')], 'publicacao_plataforma': [(['item_id', 'site'], 'publicacao')],
           'evento_traducao': [(['item_id', 'evento_id'], 'evento'), (['item_id', 'idioma'], 'item_traducao')], 'evidencia': [(['item_id', 'afirmacao'], 'afirmacao'), (['fonte_id'], 'fonte')]}
    datas, inteiros = {'data', 'data_acesso', 'link_data', 'data_conferencia'}, {'ordem', 'posicao', 'link_codigo', 'afirmacao', 'referencia_editorial'}

    def valor(c, x):
        if hasattr(x, 'obj'):
            return json.dumps(x.obj, ensure_ascii=False, sort_keys=True)
        return x if x is None else datetime.date.fromisoformat(x) if c in datas else int(x) if c in inteiros else x

    saida = {}
    for t, regs in banco.linhas(b, v.ler('dados/colecao.json')['versao_esquema']).items():
        pk, ligadas = chave.get(t, ['item_id', 'ordem']), {c for cs, _ in fk.get(t, []) for c in cs}
        colunas = [(c, 'data' if c in datas else 'inteiro' if c in inteiros else 100 if c in ligadas or c in pk else 1000, c in pk) for c in regs[0]]
        saida[t] = Tabela(colunas, pk, fk.get(t, []), [tuple(valor(c, r[c]) for c, _, _ in colunas) for r in regs])
    return saida


def documentos_das_fichas():
    import validar as v
    return {'fichas': Tabela([('item_id', 100, True), ('doc', 'json', True)], ['item_id'], [], [(i, em_json(x)) for i, x in v.carregar()['itens'].items()])}


def tabelas_externas(p, com_codigo):
    dia = datetime.date.fromisoformat(p['coletado_em'])
    arquivo = [('fonte', 20, True), ('caminho', 300, True), ('linguagem', 100, True), ('bytes', 'inteiro', True), ('linhas', 'inteiro', True), ('licenca_arquivo', 100, False), ('licenca_repositorio', 100, True),
               ('licenca_estado', 20, True), ('motivo_exclusao', 100, False), ('sha256', 64, True)]
    return {
        'fonte': Tabela([('fonte', 20, True), ('endereco', 200, True), ('commit_id', 40, True), ('licenca_repositorio', 100, True), ('coletado_em', 'data', True)], ['fonte'], [],
                        [(n, f['endereco'], f['commit'], f['licenca_repositorio'], dia) for n, f in externas.FONTES.items()]),
        'arquivo': Tabela(arquivo + ([('conteudo', 'binario', False)] if com_codigo else []), ['fonte', 'caminho'], [(['fonte'], 'fonte')],
                          [(*a[:10], *([None if a[10] is None else bytes.fromhex(a[10])] if com_codigo else [])) for a in p['arquivo']]),
        'conceito': Tabela([('conceito_id', 100, True), ('nome', 300, True), ('tipos', 300, False), ('ano', 'inteiro', False), ('caminho', 300, True), ('sha256', 64, True)], ['conceito_id'], [], [tuple(c) for c in p['conceito']]),
        'fato': Tabela([('conceito_id', 100, True), ('ordem', 'inteiro', True), ('chave', 100, True), ('valor', 'longo', True)], ['conceito_id', 'ordem'], [(['conceito_id'], 'conceito')], [tuple(f) for f in p['fato']]),
        # Ligações por nome igual. Nenhuma vale como homologada: isso é decisão editorial
        'vinculo_candidato': Tabela([('item_id', 100, True), ('fonte', 20, True), ('alvo', 100, True), ('criterio', 50, True), ('situacao', 20, True)], ['item_id', 'fonte', 'alvo'], [(['fonte'], 'fonte')], [tuple(x) for x in p['vinculo_candidato']]),
    }


def documentos_externos(p):
    linhas = []
    for a in p['arquivo']:
        f = externas.FONTES[a[0]]
        d = dict(zip(('fonte', 'caminho', 'linguagem', 'bytes', 'linhas', 'licenca_arquivo', 'licenca_repositorio', 'licenca_estado', 'motivo_exclusao', 'sha256'), a)) | {'endereco': f['endereco'], 'commit': f['commit'], 'coletado_em': p['coletado_em']}
        if a[10] is not None:
            b = bytes.fromhex(a[10])
            try:
                d |= {'conteudo': b.decode('utf-8'), 'codificacao': 'utf-8'}
            except UnicodeDecodeError:
                d |= {'conteudo': b.decode('latin-1'), 'codificacao': 'latin-1'}
        linhas.append((a[0], a[1], em_json(d)))
    return {'codigo': Tabela([('fonte', 20, True), ('caminho', 300, True), ('doc', 'json', True)], ['fonte', 'caminho'], [], linhas)}


def em_json(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True).encode()


# Carga

def ler(m, camada, nome, colunas):
    """Linhas do banco na mesma forma das linhas de origem."""
    def valor(x):
        if isinstance(x, datetime.datetime):
            return x.date()
        return em_json(x) if isinstance(x, dict) else x
    m.cur.execute(f"SELECT {', '.join(colunas)} FROM {camada}.{nome}")
    return [tuple(valor(x) for x in l) for l in m.cur.fetchall()]


def retrato(m, camada):
    return {t: externas.resumo(ler(m, camada, t, cs)) for t, cs in m.colunas(camada).items()}


def conferir_codigo(m, camada, tabelas, sufixo=''):
    """Recalcula o SHA-256 de cada código guardado."""
    if 'codigo' in tabelas:
        docs = [json.loads(l[2]) for l in ler(m, camada, 'codigo' + sufixo, ['fonte', 'caminho', 'doc'])]
        pares = [(d['conteudo'].encode(d['codificacao']), d['sha256']) for d in docs if 'conteudo' in d]
    elif 'arquivo' in tabelas and any(c == 'conteudo' for c, _, _ in tabelas['arquivo'].colunas):
        pares = [l for l in ler(m, camada, 'arquivo' + sufixo, ['conteudo', 'sha256']) if l[0] is not None]
    else:
        return None
    if any(hashlib.sha256(b).hexdigest() != s for b, s in pares):
        raise RuntimeError('há código com SHA-256 diferente do registrado')
    return len(pares)


def carregar(m, camada, tabelas, recriar=False):
    """Troca o conteúdo da camada e devolve o relatório. Repetir dá o mesmo resultado."""
    if recriar and camada != CAMADA_EXTERNA:
        raise ValueError('só a camada importada pode ser recriada')
    recuperar(m, camada)
    vizinha = CAMADA_FICHAS if camada == CAMADA_EXTERNA else CAMADA_EXTERNA
    antes = retrato(m, vizinha)
    m.preparar(camada)
    atuais, esperadas = m.colunas(camada), {t: [c for c, _, _ in x.colunas] for t, x in tabelas.items()}
    if recriar and atuais:
        relatorio, codigos = trocar(m, camada, tabelas, atuais, vizinha, antes)
    else:
        if atuais and atuais != esperadas:
            raise RuntimeError(f'{camada}: as tabelas do banco têm outro formato. Nada foi alterado. Para a camada importada, use --recriar.')
        if not atuais:
            criar_tabelas(m, camada, tabelas)
        relatorio, codigos = preencher(m, camada, tabelas, vizinha, antes)
    return {'motor': m.nome, 'versao': m.versao(), 'camada': camada, 'tabelas': relatorio, 'codigos_com_sha256_conferido': codigos, 'outra_camada_intacta': vizinha if antes else None}


def ddl(m, sql):
    """Comando que cria, renomeia ou apaga tabela. MySQL e Oracle o confirmam na hora: rollback não o desfaz."""
    m.cur.execute(sql)


def criar_tabelas(m, camada, tabelas, sufixo=''):
    for nome, t in tabelas.items():
        partes = [f"{c} {m.tipo(k)}{' NOT NULL' if obrigatoria else ''}{f' CHECK ({c} IS JSON)' if k == 'json' else ''}" for c, k, obrigatoria in t.colunas]
        partes += [f"PRIMARY KEY ({', '.join(t.chave)})"] + [f"FOREIGN KEY ({', '.join(cs)}) REFERENCES {camada}.{d}{sufixo} ({', '.join(tabelas[d].chave)})" for cs, d in t.estrangeiras]
        ddl(m, f"CREATE TABLE {camada}.{nome}{sufixo} ({', '.join(partes)})")


def preencher(m, camada, tabelas, vizinha, antes, sufixo=''):
    """Numa transação: esvazia, insere, relê e só então confirma."""
    try:
        for nome in reversed(tabelas):
            m.cur.execute(f'DELETE FROM {camada}.{nome}{sufixo}')
        for nome, t in tabelas.items():
            m.inserir(camada, nome + sufixo, t)
        relatorio = {}
        for nome, t in tabelas.items():
            relatorio[nome] = externas.resumo(ler(m, camada, nome + sufixo, [c for c, _, _ in t.colunas]))
            if relatorio[nome] != externas.resumo(t.linhas):
                raise RuntimeError(f'{camada}.{nome}: o que foi lido difere do que foi enviado')
        codigos = conferir_codigo(m, camada, tabelas, sufixo)
        if retrato(m, vizinha) != antes:
            raise RuntimeError(f'a camada {vizinha} mudou durante a carga')
        m.con.commit()
    except BaseException:
        m.con.rollback()
        raise
    return relatorio, codigos


# Recriação. Como rollback não desfaz a troca de tabelas, ela segue uma ordem que se pode desfazer de qualquer ponto:
#   1. monta e confere as tabelas novas ao lado, com o sufixo _nova; as atuais não são tocadas
#   2. atuais -> _antes    3. cria a marca    4. _nova -> nome definitivo, e relê
#   5. apaga a marca: é aqui que a troca passa a valer    6. apaga as _antes
NOVA, ANTES, MARCA = '_nova', '_antes', 'troca_em_curso'


def trocar(m, camada, tabelas, atuais, vizinha, antes):
    try:
        criar_tabelas(m, camada, tabelas, NOVA)
        relatorio, codigos = preencher(m, camada, tabelas, vizinha, antes, NOVA)
        for t in atuais:
            m.renomear(camada, t, t + ANTES)
        ddl(m, f'CREATE TABLE {camada}.{MARCA} (x INTEGER)')
        for t in tabelas:
            m.renomear(camada, t + NOVA, t)
        if {t: externas.resumo(ler(m, camada, t, [c for c, _, _ in x.colunas])) for t, x in tabelas.items()} != relatorio:
            raise RuntimeError('as tabelas mudaram durante a troca')
        ddl(m, f'DROP TABLE {camada}.{MARCA}')
    except BaseException as e:
        try:
            recuperar(m, camada)
        except Exception as outro:
            raise RuntimeError(f'A recriação falhou e a volta não terminou ({outro}). Os dados anteriores estão no banco: rode "recuperar".') from e
        raise
    try:
        apagar_tabelas(m, camada, [t + ANTES for t in atuais])
    except Exception as e:
        raise RuntimeError('A camada nova foi conferida e já vale, mas sobraram tabelas antigas: rode "recuperar" para retirá-las.') from e
    return relatorio, codigos


def recuperar(m, camada):
    """Resolve uma recriação interrompida, mesmo que o processo tenha morrido. Sem marca e sem tabelas _nova, a troca já valia; senão, volta a anterior."""
    def situacao():
        nomes = set(m.colunas(camada))
        novas, antigas = ({n for n in nomes if n.endswith(s)} for s in (NOVA, ANTES))
        return sorted(nomes - novas - antigas - {MARCA}), sorted(novas), sorted(antigas), MARCA in nomes

    m.con.rollback()
    definitivas, novas, antigas, marca = situacao()
    if not (novas or antigas or marca):
        return 'nada a recuperar'
    if marca:  # com a marca, toda tabela de nome definitivo é nova
        for t in definitivas:
            m.renomear(camada, t, t + NOVA)
        ddl(m, f'DROP TABLE {camada}.{MARCA}')
        _, novas, antigas, _ = situacao()
    if antigas and not novas:
        apagar_tabelas(m, camada, antigas)
        return 'a troca já valia; tabelas antigas retiradas'
    for t in antigas:
        m.renomear(camada, t, t.removesuffix(ANTES))
    apagar_tabelas(m, camada, novas)
    return 'camada anterior restaurada'


def apagar_tabelas(m, camada, nomes):
    pendentes = list(nomes)
    while pendentes:  # primeiro as que ninguém referencia
        restantes = [t for t in pendentes if not apagar_tabela(m, camada, t)]
        if len(restantes) == len(pendentes):
            raise RuntimeError(f'não consegui retirar: {restantes}')
        pendentes = restantes


def apagar_tabela(m, camada, nome):
    try:
        ddl(m, f'DROP TABLE {camada}.{nome}')
        return True
    except Exception as e:
        if any(x in str(e) for x in ('ORA-02449', '3730', '1451', '1217')):  # ainda referenciada por outra tabela
            return False
        raise


def carregar_heatwave(m):
    m.cur.execute('CALL sys.heatwave_load(JSON_ARRAY(%s, %s), NULL)', (CAMADA_FICHAS, CAMADA_EXTERNA))
    while m.cur.nextset():
        pass
    m.cur.execute("SELECT count(*), coalesce(sum(load_status = 'AVAIL_RPDGSTABSTATE'), 0) FROM performance_schema.rpd_tables")
    total, prontas = map(int, m.cur.fetchone())
    esperadas = len(m.colunas(CAMADA_FICHAS)) + len(m.colunas(CAMADA_EXTERNA))
    if not total == prontas == esperadas:
        raise RuntimeError(f'HeatWave: {prontas} de {esperadas} tabelas prontas')
    return {'motor': 'heatwave', 'tabelas_prontas': prontas}


# Conexão

def conectar(motor):
    env = os.environ
    segredo = lambda nome: pathlib.Path(env[nome]).read_text(encoding='utf-8').rstrip('\n')
    if motor == 'mysql':
        import pymysql
        host, extra = env['BANCO_HOST'], {}
        if host not in LOCAIS:
            if not env.get('BANCO_CA'):
                sys.exit('Fora da máquina local, informe BANCO_CA: a conexão precisa ser cifrada e o servidor, conferido.')
            extra = {'ssl_ca': env['BANCO_CA'], 'ssl_verify_cert': True, 'ssl_verify_identity': env.get('BANCO_CONFERIR_NOME', 'sim') == 'sim'}
        con = pymysql.connect(host=host, port=int(env.get('BANCO_PORTA', 3306)), user=env['BANCO_USUARIO'], password=segredo('BANCO_SENHA_ARQUIVO'), charset='utf8mb4', **extra)
        return Mysql(con, heatwave=env.get('BANCO_HEATWAVE') == 'sim')
    import oracledb
    pasta = env.get('BANCO_CARTEIRA')
    extra = {'config_dir': pasta, 'wallet_location': pasta, 'wallet_password': segredo('BANCO_SENHA_CARTEIRA_ARQUIVO')} if pasta else {}
    return Oracle(oracledb.connect(user=env['BANCO_USUARIO'], password=segredo('BANCO_SENHA_ARQUIVO'), dsn=env['BANCO_DSN'], **extra))


def main(*args):
    recriar, args = '--recriar' in args, [a for a in args if a != '--recriar']
    if args == ['heatwave']:
        r = carregar_heatwave(conectar('mysql'))
    elif len(args) == 2 and args[0] == 'recuperar' and args[1] in ('mysql', 'oracle', 'oracle-json') and not recriar:
        r = {'camada': CAMADA_EXTERNA, 'resultado': recuperar(conectar(args[1]), CAMADA_EXTERNA)}
    elif len(args) == 2 and args[0] == 'fichas' and args[1] in ('mysql', 'oracle', 'oracle-json') and not recriar:
        r = carregar(conectar(args[1]), CAMADA_FICHAS, documentos_das_fichas() if args[1] == 'oracle-json' else tabelas_das_fichas())
    elif len(args) == 3 and args[0] == 'externas' and args[1] in ('mysql', 'oracle', 'oracle-json'):
        p = externas.ler_pacote(args[2])
        r = carregar(conectar(args[1]), CAMADA_EXTERNA, documentos_externos(p) if args[1] == 'oracle-json' else tabelas_externas(p, com_codigo=args[1] == 'mysql'), recriar)
    else:
        sys.exit(__doc__)
    print(json.dumps(r, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main(*sys.argv[1:])
