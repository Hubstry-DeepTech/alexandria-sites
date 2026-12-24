"""Monta o PostgreSQL a partir de dados/ e gera os arquivos dos sites a partir do banco.

Uso (o endereço do banco vem das variáveis PGHOST, PGUSER, PGPASSWORD e PGDATABASE):
  banco.py criar              cria as tabelas num banco vazio
  banco.py importar           substitui todo o conteúdo, numa única transação
  banco.py exportar PASTA     gera os arquivos dos sites, a cópia do modelo e o manifesto
"""
import hashlib, json, os, pathlib, platform, sys
from importlib.metadata import version
import psycopg
from psycopg.types.json import Jsonb
import validar as v

LISTAS = {'paradigmas': 'item_paradigma', 'recursos': 'item_recurso', 'operadores_matematicos': 'item_operador_matematico',
          'operadores_logicos': 'item_operador_logico', 'ferramentas': 'item_ferramenta', 'bibliotecas': 'item_biblioteca', 'sistemas': 'item_sistema'}
TECNICOS, REFERENCIA = ('exemplo', 'condicional', 'repeticao', 'licenca', 'regime', 'nota_licenca'), ('versao_vigente', 'ambito', 'licenca', 'regime', 'nota_licenca')
TRADUZIDOS = ('proposito', 'autoria', 'organizacao', 'licenca', 'nota_licenca')
ROTULOS = ('memoria', 'memoria_grupo', 'alvo_compilacao', 'ambiente_execucao')
TABELAS = ('colecao', 'atlas_posicao', 'atlas_subarea', 'fonte', 'item', 'item_area', 'item_tecnico', 'item_referencia', *LISTAS.values(),
           'evento', 'item_traducao', 'evento_traducao', 'afirmacao', 'evidencia', 'relacao', 'publicacao', 'publicacao_plataforma')
CORTE = {'ano': 4, 'mes': 7, 'dia': 10}


def conectar():
    return psycopg.connect(options='-c search_path=alexandria -c timezone=UTC -c datestyle=ISO')


def linhas(b, versao_esquema):
    """Converte o modelo canônico em linhas de cada tabela."""
    t = {n: [] for n in TABELAS}
    atlas = json.loads(b['atlas_bruto'])
    t['colecao'].append({'versao_esquema': versao_esquema, 'atlas_versao': atlas['versao'], 'atlas_sha256': b['trava']['sha256']})
    t['atlas_posicao'] = [{'posicao_id': p['id'], 'ordem': n, 'nome': p['nome'], 'tipo': p['tipo']} for n, p in enumerate(atlas['posicoes'], 1)]
    t['atlas_subarea'] = [{'subarea_id': s['id'], 'ordem': n, 'nome': s['nome'], 'posicao_id': s['posicao']} for n, s in enumerate(atlas['subareas'], 1)]
    for f in b['fontes']:
        k = f['verificacao_automatica']
        t['fonte'].append({c: f.get(c) for c in ('fonte_id', 'endereco', 'titulo', 'organizacao', 'tipo_fonte', 'classificacao', 'data_acesso')}
                          | {'link_estado': k['estado'], 'link_data': k['data'], 'link_codigo': k.get('codigo')})
    for i, x in b['itens'].items():
        a = x['atributos']
        t['item'].append({c: x.get(c) for c in ('item_id', 'nome', 'natureza', 'subtipo', 'dominio', 'classificacao', 'autoria', 'organizacao', 'proposito', 'documentacao')})
        t['item_area'] += [{'item_id': i, 'ordem': n, 'subarea_id': s} for n, s in enumerate(x['areas_atlas'], 1)]
        tabela, campos = ('item_tecnico', TECNICOS) if x['natureza'] in ('linguagem', 'software', 'servico_nuvem') else ('item_referencia', REFERENCIA)
        t[tabela].append({'item_id': i, 'natureza': x['natureza']} | {c: a.get(c) for c in campos})
        for campo, tab in LISTAS.items():
            t[tab] += [{'item_id': i, 'ordem': n, 'valor': z} for n, z in enumerate(a.get(campo, []), 1)]
        for n, e in enumerate(x['eventos'], 1):
            t['evento'].append({'item_id': i, 'evento_id': e['evento_id'], 'ordem': n, 'tipo_evento': e['tipo_evento'], 'data': (e['data'] + '-01-01')[:10] if len(e['data']) == 4 else (e['data'] + '-01')[:10],
                                'precisao': e['precisao_temporal'], 'descricao': e.get('descricao')})
        for idioma, tr in x.get('traducoes', {}).items():
            t['item_traducao'].append({'item_id': i, 'idioma': idioma} | {c: tr.get(c) for c in TRADUZIDOS})
            t['evento_traducao'] += [{'item_id': i, 'evento_id': e, 'idioma': idioma, 'descricao': d} for e, d in tr['eventos'].items()]
        for n, f in enumerate(x['afirmacoes'], 1):
            t['afirmacao'].append({'item_id': i, 'ordem': n, 'alvo': f['alvo'], 'valor': Jsonb(f['valor']), 'estado': f['estado'], 'referencia_editorial': f['referencia_editorial'],
                                   'motivo': f.get('motivo'), 'data_conferencia': f.get('data_conferencia')})
            t['evidencia'] += [{'item_id': i, 'afirmacao': n, 'ordem': m, 'fonte_id': e['fonte_id'], 'localizacao': e.get('localizacao')} for m, e in enumerate(f.get('evidencias', []), 1)]
        t['relacao'] += [{'item_id': i, 'ordem': n, 'tipo': r['tipo'], 'destino': r['destino']} for n, r in enumerate(x.get('relacoes', []), 1)]
        for s, p in x['publicacao'].items():
            t['publicacao'].append({'item_id': i, 'site': s, 'posicao': p['posicao'], 'categoria': p.get('categoria'), 'subgrupo': p.get('subgrupo')} | {c: p['rotulos'].get(c) for c in ROTULOS})
            t['publicacao_plataforma'] += [{'item_id': i, 'site': s, 'ordem': n, 'valor': z} for n, z in enumerate(p['rotulos'].get('plataformas', []), 1)]
    return t


def importar(con, b, versao_esquema):
    """Troca todo o conteúdo numa transação: ou entra tudo, ou o banco fica como estava."""
    sql = psycopg.sql
    with con.transaction(), con.cursor() as cur:
        cur.execute(sql.SQL('TRUNCATE {}').format(sql.SQL(', ').join(map(sql.Identifier, TABELAS))))
        for tabela, regs in linhas(b, versao_esquema).items():
            if regs:
                cols = list(regs[0])
                cur.executemany(sql.SQL('INSERT INTO {} ({}) VALUES ({})').format(sql.Identifier(tabela), sql.SQL(', ').join(map(sql.Identifier, cols)),
                                                                                 sql.SQL(', ').join(map(sql.Placeholder, cols))), regs)


def contar(con):
    sql = psycopg.sql
    return {t: con.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(t))).fetchone()[0] for t in TABELAS}


def reconstruir(con):
    """Lê o banco e devolve o modelo canônico completo, sem consultar a pasta dados/."""
    def ler(tabela, ordem):
        sql = psycopg.sql
        with con.cursor(row_factory=psycopg.rows.dict_row) as cur:
            return cur.execute(sql.SQL('SELECT * FROM {} ORDER BY {}').format(sql.Identifier(tabela), sql.SQL(', ').join(sql.SQL('{} COLLATE "C"').format(sql.Identifier(o)) if o not in ('ordem', 'site', 'afirmacao', 'idioma') else sql.Identifier(o) for o in ordem))).fetchall()
    limpo = lambda d: {k: z for k, z in d.items() if z is not None}
    filhos = {}
    for tab in ('item_area', *LISTAS.values(), 'evento', 'afirmacao', 'relacao'):
        for r in ler(tab, ('item_id', 'ordem')):
            filhos.setdefault((tab, r['item_id']), []).append(r)
    for r in ler('evidencia', ('item_id', 'afirmacao', 'ordem')):
        filhos.setdefault(('evidencia', r['item_id'], r['afirmacao']), []).append(limpo({'fonte_id': r['fonte_id'], 'localizacao': r['localizacao']}))
    for r in ler('publicacao_plataforma', ('item_id', 'site', 'ordem')):
        filhos.setdefault(('plataforma', r['item_id'], r['site']), []).append(r['valor'])
    for r in ler('publicacao', ('item_id', 'site')):
        rot = limpo({c: r[c] for c in ROTULOS})
        if ('plataforma', r['item_id'], r['site']) in filhos:
            rot['plataformas'] = filhos['plataforma', r['item_id'], r['site']]
        filhos.setdefault(('publicacao', r['item_id']), {})[r['site']] = limpo({c: r[c] for c in ('posicao', 'categoria', 'subgrupo')}) | {'rotulos': rot}
    for r in ler('evento_traducao', ('item_id', 'idioma', 'evento_id')):
        filhos.setdefault(('evento_traducao', r['item_id'], r['idioma']), {})[r['evento_id']] = r['descricao']
    for r in ler('item_traducao', ('item_id', 'idioma')):
        filhos.setdefault(('traducoes', r['item_id']), {})[r['idioma']] = limpo({c: r[c] for c in TRADUZIDOS}) | {'eventos': filhos.get(('evento_traducao', r['item_id'], r['idioma']), {})}
    proprios = {r['item_id']: r for t in ('item_tecnico', 'item_referencia') for r in ler(t, ('item_id',))}
    itens = {}
    for r in ler('item', ('item_id',)):
        i = r['item_id']
        f = lambda t: filhos.get((t, i), [])
        x = limpo({c: r[c] for c in ('item_id', 'nome', 'natureza', 'subtipo', 'dominio')})
        x['areas_atlas'] = [a['subarea_id'] for a in f('item_area')]
        x |= {c: r[c] for c in ('classificacao', 'autoria', 'organizacao', 'proposito', 'documentacao')}
        x['eventos'] = [limpo({'evento_id': e['evento_id'], 'tipo_evento': e['tipo_evento'], 'data': e['data'].isoformat()[:CORTE[e['precisao']]], 'precisao_temporal': e['precisao'], 'descricao': e['descricao']}) for e in f('evento')]
        x['afirmacoes'] = []
        for a in f('afirmacao'):
            d = limpo({'alvo': a['alvo'], 'valor': a['valor'], 'estado': a['estado'], 'referencia_editorial': a['referencia_editorial'], 'motivo': a['motivo'],
                       'data_conferencia': a['data_conferencia'] and a['data_conferencia'].isoformat(), 'evidencias': filhos.get(('evidencia', i, a['ordem']))})
            x['afirmacoes'].append(d)
        p = proprios[i]
        soltos = {c: p[c] for c in (*TECNICOS, *REFERENCIA) if p.get(c) is not None}
        em_lista = {c: [z['valor'] for z in f(t)] for c, t in LISTAS.items() if f(t)}
        juntos = soltos | em_lista
        x['atributos'] = {c: juntos[c] for c in (*v.ATRIBUTOS, *REFERENCIA) if c in juntos}
        if f('relacao'):
            x['relacoes'] = [{'tipo': z['tipo'], 'destino': z['destino']} for z in f('relacao')]
        if ('traducoes', i) in filhos:
            x['traducoes'] = {l: d | {'eventos': {e['evento_id']: d['eventos'][e['evento_id']] for e in f('evento') if e['evento_id'] in d['eventos']}} for l, d in filhos['traducoes', i].items()}
        x['publicacao'] = filhos.get(('publicacao', i), {})
        itens[i] = x
    fontes = []
    for r in ler('fonte', ('endereco',)):
        d = limpo({c: r[c] for c in ('fonte_id', 'endereco', 'titulo', 'organizacao', 'tipo_fonte', 'classificacao')})
        if r['data_acesso']:
            d['data_acesso'] = r['data_acesso'].isoformat()
        d['verificacao_automatica'] = limpo({'estado': r['link_estado'], 'data': r['link_data'].isoformat(), 'codigo': r['link_codigo']})
        fontes.append(d)
    return {'itens': itens, 'fontes': fontes}


def arquivos(con):
    """Conteúdo de cada arquivo gerado, sempre na mesma ordem e sem data de execução."""
    b = reconstruir(con)
    saida = {f'sites/{s}/linguagens.json': v.texto(v.gerar(b, s)) for s in ('geral', 'dev')}
    saida['dados/fontes.json'] = v.texto(b['fontes'])
    saida |= {f'dados/itens/{i}.json': v.texto(x) for i, x in b['itens'].items()}
    return saida


def manifesto(con, saida):
    col = con.execute('SELECT versao_esquema, atlas_versao, atlas_sha256 FROM colecao').fetchone()
    return {'commit': os.environ.get('ALEXANDRIA_COMMIT') or None, 'versao_esquema': col[0], 'atlas': {'versao': col[1], 'sha256': col[2]},
            'ferramentas': {'python': platform.python_version(), 'postgresql': con.execute('SHOW server_version').fetchone()[0], 'psycopg': version('psycopg')},
            'registros': contar(con), 'arquivos': {k: hashlib.sha256(saida[k].encode()).hexdigest() for k in sorted(saida)}}


def main(acao, *resto):
    with conectar() as con:
        if acao == 'criar':
            con.execute((v.RAIZ / 'banco/esquema.sql').read_text(encoding='utf-8'))
        elif acao == 'importar':
            b = v.carregar()
            if erros := v.validar(b):
                sys.exit('\n'.join(erros))
            importar(con, b, v.ler('dados/colecao.json')['versao_esquema'])
            print('Importado:', contar(con))
        elif acao == 'exportar':
            destino, saida = pathlib.Path(resto[0]), arquivos(con)
            for nome, conteudo in (saida | {'manifesto.json': v.texto(manifesto(con, saida))}).items():
                (destino / nome).parent.mkdir(parents=True, exist_ok=True)
                (destino / nome).write_text(conteudo, encoding='utf-8')
            print(f'Gerados {len(saida)} arquivos e o manifesto em {destino}')
        else:
            sys.exit(__doc__)


if __name__ == '__main__':
    main(*sys.argv[1:] or ['ajuda'])
