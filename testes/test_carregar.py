"""Testa a carga num banco de verdade, local e descartável, com as fichas e as bases externas reais.

Uso: test_carregar.py MOTOR PASTA_DO_PACOTE. Só roda com ALEXANDRIA_TESTE_DESTRUTIVO=sim e num servidor local.
"""
import copy, json, os, pathlib, sys, unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'ferramentas'))
import carregar_bancos as c, externas as e

MOTOR, PASTA = sys.argv[1], sys.argv[2]
MANIFESTO = json.loads((RAIZ / 'externas/manifesto.json').read_text(encoding='utf-8'))
DOCUMENTO = MOTOR == 'oracle-json'


def exigir_descartavel():
    destino = os.environ.get('BANCO_HOST') if MOTOR == 'mysql' else os.environ.get('BANCO_DSN', '').split(':')[0]
    if os.environ.get('ALEXANDRIA_TESTE_DESTRUTIVO') != 'sim' or destino not in c.LOCAIS:
        sys.exit('Só roda com ALEXANDRIA_TESTE_DESTRUTIVO=sim, num servidor local.')


class Carga(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = c.conectar(MOTOR); p = e.ler_pacote(PASTA)
        cls.fichas = c.documentos_das_fichas() if DOCUMENTO else c.tabelas_das_fichas()
        cls.externas = c.documentos_externos(p) if DOCUMENTO else c.tabelas_externas(p, com_codigo=MOTOR == 'mysql')
        cls.com_codigo = MANIFESTO['arquivos']['com_conteudo'] if MOTOR != 'oracle' else None
        cls.tabela, cls.campo = ('codigo', 'caminho') if DOCUMENTO else ('arquivo', 'linguagem')

    def carregar(self):
        return c.carregar(self.m, c.CAMADA_FICHAS, self.fichas), c.carregar(self.m, c.CAMADA_EXTERNA, self.externas)

    def estado(self):
        return c.retrato(self.m, c.CAMADA_FICHAS), c.retrato(self.m, c.CAMADA_EXTERNA)

    def test_1_duas_cargas_iguais(self):
        um = self.carregar(); antes = self.estado(); dois = self.carregar()
        self.assertEqual(um[0]['tabelas'], dois[0]['tabelas']); self.assertEqual(um[1]['tabelas'], dois[1]['tabelas']); self.assertEqual(self.estado(), antes)
        self.assertEqual(dois[1]['codigos_com_sha256_conferido'], self.com_codigo); self.assertEqual(dois[1]['outra_camada_intacta'], c.CAMADA_FICHAS)
        n = len(list((RAIZ / 'dados/itens').glob('*.json')))
        self.assertEqual(dois[0]['tabelas']['fichas' if DOCUMENTO else 'item']['linhas'], n)
        if DOCUMENTO:
            self.assertEqual(dois[1]['tabelas']['codigo']['linhas'], MANIFESTO['tabelas']['arquivo']['linhas'])
        else:
            for t in ('conceito', 'fato'):
                self.assertEqual(dois[1]['tabelas'][t], MANIFESTO['tabelas'][t], t)
            self.m.cur.execute(f'SELECT DISTINCT situacao FROM {c.CAMADA_EXTERNA}.vinculo_candidato')
            self.assertEqual([tuple(x) for x in self.m.cur.fetchall()], [('candidato',)])
        print(json.dumps({'fichas': dois[0], 'externas': dois[1]}, ensure_ascii=False, indent=1))

    def test_2_corrige_o_que_foi_alterado_no_banco(self):
        self.carregar(); antes = self.estado()
        self.m.cur.execute(f"UPDATE {c.CAMADA_EXTERNA}.{self.tabela} SET {self.campo} = 'alterado' WHERE caminho = 'Luminary099/AGS_INITIALIZATION.agc'")
        self.assertEqual(self.m.cur.rowcount, 1); self.m.con.commit()
        self.assertNotEqual(self.estado(), antes); self.carregar(); self.assertEqual(self.estado(), antes)

    def test_3_falha_no_meio_nao_deixa_nada_pela_metade(self):
        self.carregar(); antes = self.estado(); ruim = copy.copy(self.externas); t = ruim[self.tabela]
        ruim[self.tabela] = t._replace(linhas=[*t.linhas, t.linhas[0]])  # chave repetida, no fim da carga
        with self.assertRaises(Exception):
            c.carregar(self.m, c.CAMADA_EXTERNA, ruim)
        self.assertEqual(self.estado(), antes)

    def test_4_formato_antigo_para_e_recriar_preserva_as_fichas(self):
        self.carregar(); antes = self.estado()
        self.m.cur.execute(f'ALTER TABLE {c.CAMADA_EXTERNA}.{self.tabela} ADD {"" if MOTOR != "mysql" else "COLUMN "}antiga INTEGER'); com_sobra = self.estado()
        with self.assertRaisesRegex(RuntimeError, 'outro formato'):
            c.carregar(self.m, c.CAMADA_EXTERNA, self.externas)
        self.assertEqual(self.estado(), com_sobra)
        c.carregar(self.m, c.CAMADA_EXTERNA, self.externas, recriar=True); self.assertEqual(self.estado(), antes)


if __name__ == '__main__':
    exigir_descartavel(); sys.argv = sys.argv[:1]
    unittest.main(failfast=True)
