"""Pacote Parquet: mesmos dados, mesmos bytes. Lê o banco indicado em PGDATABASE, já importado; não altera nada."""
import pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / 'ferramentas'))
import banco, pacote, validar as v

E = {'chave': ['k'], 'colunas': [{'nome': 'k', 'tipo': 'STRING', 'obrigatorio': True}, {'nome': 'n', 'tipo': 'INT64', 'obrigatorio': False}, {'nome': 'd', 'tipo': 'DATE', 'obrigatorio': False}]}


class Pacote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con = banco.conectar(); cls.addClassCleanup(cls.con.close)
        cls.t = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.t.cleanup)
        cls.p = pathlib.Path(cls.t.name)
        cls.m = pacote.gerar(cls.con, cls.p / 'a')

    def test_duas_geracoes_iguais(self):
        self.assertEqual(self.m, pacote.gerar(self.con, self.p / 'b'))
        for a in (self.p / 'a').iterdir():
            self.assertEqual(a.read_bytes(), (self.p / 'b' / a.name).read_bytes(), a.name)

    def test_contagens_iguais_as_do_banco(self):
        self.assertEqual({t: x['linhas'] for t, x in self.m['parquet']['tabelas'].items()}, banco.contar(self.con))

    def test_tipos_gravados(self):
        esquema = v.ler(pacote.ESQUEMA)
        self.assertEqual(set(esquema), set(banco.TABELAS))
        for t, e in esquema.items():
            pacote.ler_parquet(self.p / 'a' / f'{t}.parquet', e)
        self.assertIn('DATE', {c['tipo'] for c in esquema['evento']['colunas']})

    def test_ordem_de_entrada_nao_muda_o_arquivo(self):
        regs = [('é', 1, None), ('a', None, '1972-01-01'), ('Z', 3, None)]
        for nome, r in (('x', regs), ('y', regs[::-1])):
            pacote.gravar_parquet(pacote.ordenar(r, E), E, self.p / nome)
        self.assertEqual((self.p / 'x').read_bytes(), (self.p / 'y').read_bytes())
        self.assertEqual([r[0] for r in pacote.ler_parquet(self.p / 'x', E)], ['Z', 'a', 'é'])

    def test_nulo_vazio_e_zero_sao_diferentes(self):
        s = {pacote.resumo_logico([('a', n, d)], E) for n, d in ((None, None), (0, None), (None, '1970-01-01'))}
        self.assertEqual(len(s), 3)
        self.assertNotEqual(pacote.resumo_logico([('', None, None)], E), pacote.resumo_logico([], E))

    def test_mudar_tipo_muda_o_resumo(self):
        outro = {**E, 'colunas': [E['colunas'][0], {**E['colunas'][1], 'tipo': 'STRING'}, E['colunas'][2]]}
        self.assertNotEqual(pacote.resumo_logico([('a', None, None)], E), pacote.resumo_logico([('a', None, None)], outro))

    def test_recusa_nulo_obrigatorio_chave_repetida_e_tipo_trocado(self):
        with self.assertRaises(ValueError): pacote.conferir_linhas([(None, 1, None)], E, 't')
        with self.assertRaises(ValueError): pacote.conferir_linhas([('a', 1, None), ('a', 2, None)], E, 't')
        with self.assertRaises(TypeError): pacote.normalizar(True, 'INT64')
        with self.assertRaises(TypeError): pacote.normalizar(1, 'STRING')


if __name__ == '__main__':
    unittest.main()
