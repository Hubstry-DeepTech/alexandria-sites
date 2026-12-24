"""Testa o banco com um PostgreSQL de verdade e vazio. Usa PGHOST, PGUSER, PGPASSWORD e PGDATABASE. Apaga o esquema alexandria."""
import copy, pathlib, random, sys, unittest
import psycopg
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'ferramentas'))
import banco, validar as v

BASE, VERSAO = v.carregar(), v.ler('dados/colecao.json')['versao_esquema']


def retrato(con):
    return {t: sorted(map(repr, con.execute(f'SELECT * FROM {t}').fetchall())) for t in banco.TABELAS}


class Banco(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con = banco.conectar(); cls.con.autocommit = True
        cls.con.execute('DROP SCHEMA IF EXISTS alexandria CASCADE')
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


if __name__ == '__main__':
    unittest.main()
