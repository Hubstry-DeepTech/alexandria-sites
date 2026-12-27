"""Testa o banco com um PostgreSQL de verdade, descartável e vazio.

Só roda com ALEXANDRIA_TESTE_DESTRUTIVO=sim, num servidor local ou no contêiner "banco", num banco cujo nome
termine em "_teste" e que ainda não tenha o esquema alexandria. Assim, só apaga o que ele mesmo criou.
"""
import copy, os, pathlib, random, sys, unittest
import psycopg
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'ferramentas'))
import banco, validar as v

BASE, VERSAO = v.carregar(), v.ler('dados/colecao.json')['versao_esquema']


def recusa_do_destino(autorizacao, servidor, nome, esquema_existe):
    """Motivo para não rodar os testes neste banco, ou None se ele for descartável."""
    if autorizacao != 'sim':
        return 'falta ALEXANDRIA_TESTE_DESTRUTIVO=sim'
    if servidor not in ('banco', 'localhost', '127.0.0.1', '::1') and not servidor.startswith('/'):
        return f'servidor não é local: {servidor}'
    if not nome.endswith('_teste'):
        return f'o nome do banco não termina em _teste: {nome}'
    return 'o esquema alexandria já existe neste banco' if esquema_existe else None


def retrato(con):
    return {t: sorted(map(repr, con.execute(f'SELECT * FROM {t}').fetchall())) for t in banco.TABELAS}


class Banco(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        aut = os.environ.get('ALEXANDRIA_TESTE_DESTRUTIVO')
        if aut != 'sim':
            raise RuntimeError(recusa_do_destino(aut, '', '', False))  # nem chega a conectar
        cls.con = banco.conectar(); cls.con.autocommit = True
        existe = cls.con.execute("SELECT to_regnamespace('alexandria') IS NOT NULL").fetchone()[0]
        if motivo := recusa_do_destino(aut, cls.con.info.host, cls.con.info.dbname, existe):
            cls.con.close()
            raise RuntimeError(motivo)
        cls.con.execute((v.RAIZ / 'banco/esquema.sql').read_text(encoding='utf-8'))

    @classmethod
    def tearDownClass(cls):
        cls.con.execute('DROP SCHEMA alexandria CASCADE'); cls.con.close()

    def setUp(self):
        self.b = copy.deepcopy(BASE); self.x = self.b['itens']['python']
        banco.importar(self.con, BASE, VERSAO)

    def recusa(self, erro):
        """A importação falha, e o conteúdo anterior fica intacto."""
        antes = retrato(self.con)
        with self.assertRaises(erro):
            banco.importar(self.con, self.b, VERSAO)
        self.assertEqual(retrato(self.con), antes)

    def test_reconstrucao_integral(self):
        r = banco.reconstruir(self.con)
        self.assertEqual(r['itens'], BASE['itens']); self.assertEqual(r['fontes'], BASE['fontes'])
        for nome, conteudo in banco.arquivos(self.con).items():
            self.assertEqual(conteudo, (v.RAIZ / nome).read_text(encoding='utf-8'), nome)

    def test_idempotencia(self):
        antes = retrato(self.con); banco.importar(self.con, BASE, VERSAO); self.assertEqual(retrato(self.con), antes)

    def test_ordem_de_entrada_nao_muda_o_resultado(self):
        antes = banco.arquivos(self.con)
        ids = list(self.b['itens']); random.Random(7).shuffle(ids)
        self.b['itens'] = {i: self.b['itens'][i] for i in ids}; self.b['fontes'].reverse()
        banco.importar(self.con, self.b, VERSAO); self.assertEqual(banco.arquivos(self.con), antes)

    def test_item_retirado_sai_do_banco(self):
        del self.b['itens']['labview']; banco.importar(self.con, self.b, VERSAO)
        self.assertEqual(banco.contar(self.con)['item'], len(BASE['itens']) - 1)

    def test_falha_em_banco_vazio_nao_deixa_nada(self):
        self.con.execute('TRUNCATE item, fonte, colecao, atlas_posicao CASCADE')
        self.b['itens']['zig']['documentacao'] = 'f-0000000000'; self.recusa(psycopg.errors.ForeignKeyViolation)
        self.assertEqual(set(banco.contar(self.con).values()), {0})

    def test_falha_so_no_fim_da_transacao(self):
        del self.b['itens']['zig']['afirmacoes'][0]['evidencias']; self.recusa(psycopg.errors.CheckViolation)

    def test_valor_publicado_diferente_da_referencia(self):
        self.x['autoria'] = 'Outra pessoa'; self.recusa(psycopg.errors.CheckViolation)
        for campo in ('tipo_evento', 'descricao'):  # o fato que a data marca também precisa bater com a afirmação
            self.b = copy.deepcopy(BASE); self.b['itens']['pytorch']['eventos'][0][campo] = 'primeira_versao'; self.recusa(psycopg.errors.CheckViolation)

    def test_referencias_inexistentes(self):
        for mudar in (lambda x: x.update(areas_atlas=['nao-existe']), lambda x: x.update(relacoes=[{'tipo': 'relacionado_a_linguagem', 'destino': 'nada'}]),
                      lambda x: x['afirmacoes'][0]['evidencias'][0].update(fonte_id='f-0000000000'), lambda x: x['afirmacoes'][0].update(alvo='eventos/nada/data')):
            self.b = copy.deepcopy(BASE); mudar(self.b['itens']['python']); self.recusa(psycopg.errors.ForeignKeyViolation)

    def test_duplicidades(self):
        self.x['nome'] = 'Java'; self.recusa(psycopg.errors.UniqueViolation)
        self.b = copy.deepcopy(BASE); a = self.b['itens']['python']['afirmacoes']; a.append(copy.deepcopy(a[0])); self.recusa(psycopg.errors.UniqueViolation)

    def test_atributo_de_outra_natureza(self):
        with self.assertRaises(psycopg.errors.ForeignKeyViolation):
            self.con.execute("INSERT INTO item_referencia (item_id, natureza, ambito) VALUES ('python', 'norma_metodo', 'x')")

    def test_ida_e_volta_dos_campos_ainda_nao_usados(self):
        a = self.x['afirmacoes'][0]
        self.x['eventos'][0] |= {'data': '1991-02', 'precisao_temporal': 'mes'}
        a |= {'valor': '1991-02', 'estado': 'divergente', 'motivo': 'Data do código'}; a['evidencias'][0]['localizacao'] = 'seção 2'
        self.x['afirmacoes'].append(copy.deepcopy(a) | {'valor': '1990-12-31', 'referencia_editorial': False}); del self.x['afirmacoes'][-1]['motivo']
        self.b['fontes'][0] |= {'titulo': 'T', 'organizacao': 'O'}
        self.x['proposito'] = "'); DROP TABLE item; -- \\ \"aspas\" \n ç 日本"
        n = {c: self.x[c] for c in ('dominio', 'classificacao', 'autoria', 'organizacao', 'proposito', 'documentacao')}
        self.b['itens']['norma-teste'] = {'item_id': 'norma-teste', 'nome': 'Norma', 'natureza': 'norma_metodo', 'subtipo': 'legislacao', **n, 'areas_atlas': ['nuvem', 'analise'],
            'eventos': [{'evento_id': 'vigencia', 'tipo_evento': 'outro', 'data': '2020-02-29', 'precisao_temporal': 'dia'}],
            'afirmacoes': [{'alvo': 'eventos/vigencia/data', 'valor': '2020-02-29', 'estado': 'a_confirmar', 'referencia_editorial': True}, {'alvo': 'autoria', 'valor': n['autoria'], 'estado': 'a_confirmar', 'referencia_editorial': True}],
            'atributos': {'versao_vigente': '1', 'ambito': 'Brasil'}, 'publicacao': {'dev': {'posicao': 999, 'rotulos': {'plataformas': ['a', 'b']}}}}
        self.assertEqual(v.validar(self.b), [])
        banco.importar(self.con, self.b, VERSAO); r = banco.reconstruir(self.con)
        self.assertEqual(r['itens'], self.b['itens']); self.assertEqual(r['fontes'], self.b['fontes'])


    def test_campos_ausentes_nulos_e_vazios(self):
        """Em cada campo do modelo: o que a validação aceita volta igual do banco; o resto ela recusa antes."""
        base = self.amostra_completa()
        self.assertEqual(v.validar(base), [])
        aceitos, recusados = {}, 0

        def campos(o, caminho=()):
            for k in (list(o) if isinstance(o, dict) else range(len(o)) if isinstance(o, list) else ()):
                yield (*caminho, k)
                yield from campos(o[k], (*caminho, k))

        alvos = [('itens', i, *c) for i, x in base['itens'].items() for c in campos(x)] + [('fontes', *c) for c in campos(base['fontes'])]
        for c in alvos:
            for nome, novo in (('ausente', v.AUSENTE), ('nulo', None), ('lista vazia', []), ('texto vazio', ''), ('objeto vazio', {})):
                b = copy.deepcopy(base); dono = b
                for k in c[:-1]:
                    dono = dono[k]
                if novo is v.AUSENTE:
                    del dono[c[-1]]
                else:
                    dono[c[-1]] = novo
                if v.validar(b):
                    recusados += 1
                    continue
                banco.importar(self.con, b, VERSAO); r = banco.reconstruir(self.con)
                self.assertTrue(v.iguais(r['itens'], b['itens']) and v.iguais(r['fontes'], b['fontes']), (c, nome))
                aceitos.setdefault(nome, set()).add(c[-1])
        self.assertNotIn('nulo', aceitos); self.assertNotIn('texto vazio', aceitos)
        self.assertLessEqual({'exemplo', 'licenca', 'recursos', 'plataformas', 'memoria', 'descricao', 'relacoes', 'localizacao', 'motivo', 'titulo', 'codigo', 'data_acesso', 'versao_vigente'}, aceitos['ausente'])
        self.assertLessEqual({'atributos', 'rotulos'}, aceitos['objeto vazio'])
        print(f'\nCampos: {len(alvos)} posições, {recusados} variações recusadas na validação; aceitas, por tipo:', {k: len(z) for k, z in aceitos.items()})

    def test_valor_em_lista_inclusive_vazia(self):
        """O único campo que admite lista vazia é o valor de uma afirmação; ela não vira ausência."""
        for valor in ([], ['Funcional'], ''):
            b = copy.deepcopy(BASE)
            b['itens']['python']['afirmacoes'].append({'alvo': 'atributos/paradigmas', 'valor': valor, 'estado': 'a_confirmar', 'referencia_editorial': False})
            b['itens']['python']['afirmacoes'].append({'alvo': 'atributos/paradigmas', 'valor': b['itens']['python']['atributos']['paradigmas'], 'estado': 'a_confirmar', 'referencia_editorial': True, 'motivo': 'teste'})
            self.assertEqual(v.validar(b), []); banco.importar(self.con, b, VERSAO)
            self.assertTrue(v.iguais(banco.reconstruir(self.con)['itens'], b['itens']), valor)

    def amostra_completa(self):
        """Poucos itens, com todos os campos do modelo preenchidos pelo menos uma vez."""
        b = copy.deepcopy(BASE); usados = ('python', 'numpy')
        b['itens'] = {i: b['itens'][i] for i in usados}
        p, n = b['itens']['python'], b['itens']['numpy']
        # Atributos e rótulos viram texto de teste; as afirmações sobre os valores reais deixam de valer
        p['afirmacoes'] = [a for a in p['afirmacoes'] if not a['alvo'].startswith(('atributos/', 'publicacao/'))]
        p['atributos'] |= {c: ['a', 'b'] for c in banco.LISTAS if c != 'sistemas'} | {c: 'software_aberto' if c == 'regime' else 'x' for c in banco.TECNICOS}
        n['atributos'] |= {'sistemas': ['Linux'], 'licenca': 'BSD'}
        p['afirmacoes'].append({'alvo': 'atributos/nota_licenca', 'valor': 'x', 'estado': 'a_confirmar', 'referencia_editorial': True})
        p['traducoes'] = {l: {'proposito': 'p', 'autoria': 'a', 'organizacao': 'o', 'licenca': 'x', 'nota_licenca': 'x', 'eventos': {'origem': l}} for l in ('en', 'es')}
        p['publicacao']['geral']['rotulos'] = {c: 'x' for c in banco.ROTULOS} | {'plataformas': ['a', 'b']}
        p['publicacao']['dev']['rotulos'] = {c: 'y' for c in banco.ROTULOS} | {'plataformas': ['c']}
        n['relacoes'] = [{'tipo': 'relacionado_a_linguagem', 'destino': 'python'}]
        p['afirmacoes'].append({'alvo': 'atributos/licenca', 'valor': 'x', 'estado': 'a_confirmar', 'referencia_editorial': True})
        p['afirmacoes'][0]['motivo'] = 'm'; p['afirmacoes'][0]['evidencias'][0]['localizacao'] = 'seção 1'
        ref = lambda valor: [{'alvo': 'eventos/vigencia/data', 'valor': valor, 'estado': 'a_confirmar', 'referencia_editorial': True}, {'alvo': 'autoria', 'valor': 'A', 'estado': 'a_confirmar', 'referencia_editorial': True}]
        for i, nat, extra, atr, pos in (('lei', 'norma_metodo', {'subtipo': 'legislacao'}, {'versao_vigente': '1', 'ambito': 'Brasil'}, 998), ('formato', 'protocolo_padrao', {'subtipo': 'formato-de-arquivo'}, {'versao_vigente': '2', 'licenca': 'L'}, 999)):
            b['itens'][i] = {'item_id': i, 'nome': i, 'natureza': nat, **extra, 'dominio': p['dominio'], 'areas_atlas': ['nuvem', 'analise'], 'classificacao': 'proposta', 'autoria': 'A', 'organizacao': 'O', 'proposito': 'P',
                             'documentacao': p['documentacao'], 'eventos': [{'evento_id': 'vigencia', 'tipo_evento': 'outro', 'data': '2020-05', 'precisao_temporal': 'mes', 'descricao': 'd'}], 'afirmacoes': ref('2020-05'),
                             'atributos': atr, 'publicacao': {'geral': {'posicao': pos, 'categoria': 'C', 'subgrupo': 'S', 'rotulos': {}}}}
        citadas = {x['documentacao'] for x in b['itens'].values()} | {e['fonte_id'] for x in b['itens'].values() for a in x['afirmacoes'] for e in a.get('evidencias', [])}
        b['fontes'] = [f for f in b['fontes'] if f['fonte_id'] in citadas]
        for f in b['fontes']:
            f |= {'titulo': 'T', 'organizacao': 'O', 'data_acesso': '2026-12-24'}; f['verificacao_automatica']['codigo'] = 200
        return b


class Destino(unittest.TestCase):
    def test_so_aceita_banco_descartavel(self):
        self.assertIsNone(recusa_do_destino('sim', 'banco', 'alexandria_teste', False))
        self.assertIsNone(recusa_do_destino('sim', '/var/run/postgresql', 'alexandria_teste', False))
        for caso in ((None, 'banco', 'alexandria_teste', False), ('nao', 'banco', 'alexandria_teste', False), ('sim', 'db.exemplo.com', 'alexandria_teste', False), ('sim', '10.0.0.5', 'alexandria_teste', False),
                     ('sim', 'banco', 'alexandria', False), ('sim', 'banco', 'alexandria_teste', True), ('sim', '', 'alexandria_teste', False)):
            self.assertTrue(recusa_do_destino(*caso), caso)


if __name__ == '__main__':
    unittest.main()
