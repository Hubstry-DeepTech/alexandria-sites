"""Prova que a validação aceita os dados atuais e recusa cada tipo de erro."""
import copy, json, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'ferramentas'))
import validar as v

BASE = v.carregar()


class Modelo(unittest.TestCase):
    def setUp(self):
        self.b = copy.deepcopy(BASE)
        self.x = self.b['itens']['python']

    def recusa(self, trecho):
        erros = v.validar(self.b)
        self.assertTrue(any(trecho in e for e in erros), erros[:5])

    def test_dados_atuais(self):
        self.assertEqual(v.validar(self.b), [])

    def test_paridade_com_os_sites(self):
        self.assertEqual(v.comparar(self.b), [])

    def test_paridade_percebe_mudanca_em_cada_campo(self):
        for site in ('geral', 'dev'):
            publicado = v.gerar(self.b, site)
            for i, ficha in enumerate(publicado):
                for campo in ficha:
                    mudado = list(publicado)
                    mudado[i] = {k: z for k, z in ficha.items() if k != campo}
                    if campo == 'nome':
                        continue
                    self.assertEqual(v.comparar(self.b, {site: mudado}), [f'{site}/{ficha["nome"]}: {campo}'])
                if i == 4:
                    break  # cinco fichas por site bastam para percorrer os campos

    def test_confirmada_sem_evidencia(self):
        del self.x['afirmacoes'][0]['evidencias']; self.recusa('evidencias')

    def test_valor_publicado_diferente_da_afirmacao(self):
        self.x['autoria'] = 'Outra pessoa'; self.recusa('valor publicado difere')

    def test_alvo_inexistente(self):
        self.x['afirmacoes'][0]['alvo'] = 'eventos/outro/data'; self.recusa('evento inexistente')

    def test_duas_referencias_editoriais(self):
        self.x['afirmacoes'].append(copy.deepcopy(self.x['afirmacoes'][0])); self.recusa('única referência editorial')

    def test_divergencia_preservada(self):
        a = self.x['afirmacoes'][0]
        outra = copy.deepcopy(a) | {'valor': '1990', 'referencia_editorial': False, 'estado': 'divergente'}
        self.x['afirmacoes'].append(outra)
        self.recusa('consta como confirmada')
        a['estado'] = 'divergente'; self.recusa('sem o motivo')
        a['motivo'] = 'Data da primeira publicação do código'
        self.assertEqual(v.validar(self.b), [])

    def test_area_do_atlas_inexistente(self):
        self.x['areas_atlas'] = ['area-que-nao-existe']; self.recusa('área do Atlas inexistente')

    def test_atlas_alterado(self):
        self.b['atlas_bruto'] += b' '; self.recusa('foi alterado')

    def test_data_e_precisao(self):
        self.x['eventos'][0]['precisao_temporal'] = 'dia'; self.recusa('não combinam')

    def test_atributo_estranho_a_natureza(self):
        self.x['atributos']['versao_vigente'] = '3'; self.recusa('versao_vigente')

    def test_norma_exige_subtipo_e_ambito(self):
        self.x['natureza'] = 'norma_metodo'; self.recusa('subtipo'); self.recusa('ambito')

    def test_relacao_com_item_inexistente(self):
        self.x['relacoes'] = [{'tipo': 'relacionado_a_linguagem', 'destino': 'nada'}]; self.recusa('item inexistente')

    def test_fonte_alterada(self):
        self.b['fontes'][0]['endereco'] += 'x'; self.recusa('não corresponde ao endereço')

    def test_enderecos_recusados(self):
        for u in ('http://localhost/', 'http://127.0.0.1/', 'http://[::1]/', 'http://[::ffff:10.0.0.1]/', 'http://169.254.169.254/latest/meta-data/',
                  'http://metadata.google.internal/', 'http://10.0.0.5/', 'http://[fd00:ec2::254]/', 'https://a:b@exemplo.com/', 'https://exemplo.com:8080/',
                  'file:///etc/passwd', 'http://2130706433/', 'http://0x7f.1/'):
            self.assertFalse(v.endereco_aceito(u), u)
        self.assertTrue(v.endereco_aceito('https://docs.python.org/3/'))


if __name__ == '__main__':
    unittest.main()
