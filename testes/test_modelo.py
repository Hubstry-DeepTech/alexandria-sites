"""Prova que a validação aceita os dados atuais e recusa cada tipo de erro."""
import ast, copy, json, pathlib, re, subprocess, sys, unittest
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

    def test_paridade_distingue_ausente_nulo_vazio_e_tipo(self):
        ficha = v.gerar(self.b, 'geral')
        nome = ficha[0]['nome']
        for campo, valor in (('campo_novo', None), ('campo_novo', []), ('campo_novo', ''), ('ano_de_lançamento', str(ficha[0]['ano_de_lançamento'])), ('ano_de_lançamento', float(ficha[0]['ano_de_lançamento'])), ('autor', None)):
            mudado = [ficha[0] | {campo: valor}] + ficha[1:]
            self.assertEqual(v.comparar(self.b, {'geral': mudado}), [f'geral/{nome}: {campo}'], (campo, valor))
        for a, b in ((v.AUSENTE, None), (None, ''), ([], None), ([], ''), (1, True), (1, 1.0), (1, '1'), (0, False)):
            self.assertFalse(v.iguais(a, b), (a, b))
        self.assertTrue(v.iguais(v.AUSENTE, v.AUSENTE))

    def test_paridade_nao_troca_lista_vazia_pelo_arquivo(self):
        self.assertEqual(v.comparar(self.b, {'geral': []}), ['geral: fichas ou ordem diferentes'])
        self.assertEqual(v.comparar(self.b, {'geral': [], 'dev': []}), ['geral: fichas ou ordem diferentes', 'dev: fichas ou ordem diferentes'])

    def test_calendario(self):
        for d in ('2024-02-29', '2000-02-29', '1991', '1991-02', '1991-12-31'):
            self.assertTrue(v.data_existe(d), d)
        for d in ('2023-02-29', '1900-02-29', '2024-02-30', '2024-04-31', '2024-13', '2024-00', '2024-13-01', '2024-01-00', '2024-1-1', '0000', '9999', '2024-01-32', '20240101'):
            self.assertFalse(v.data_existe(d), d)

    def test_data_impossivel_no_evento(self):
        ev, af = self.x['eventos'][0], self.x['afirmacoes'][0]
        for d, p in (('1991-02-29', 'dia'), ('1991-13', 'mes')):
            ev['data'] = af['valor'] = d; ev['precisao_temporal'] = p; self.recusa('data inexistente')
        ev['data'] = af['valor'] = '1992-02-29'; ev['precisao_temporal'] = 'dia'
        self.assertEqual(v.validar(self.b), [])

    def test_data_impossivel_na_fonte_e_na_conferencia(self):
        self.b['fontes'][0]['verificacao_automatica']['data'] = '2026-02-30'; self.recusa('data inexistente')
        self.b = copy.deepcopy(BASE); self.b['itens']['python']['afirmacoes'][0]['data_conferencia'] = '2026-11-31'; self.recusa('data inexistente')

    def test_dimensoes_independentes(self):
        # fonte primária e acessível não confirma a afirmação; fonte secundária e não verificada não a derruba
        a = self.x['afirmacoes'][0]
        f = next(f for f in self.b['fontes'] if f['fonte_id'] == a['evidencias'][0]['fonte_id'])
        f.update(tipo_fonte='primaria', verificacao_automatica={'estado': 'acessivel', 'data': '2026-12-24'}); a['estado'] = 'a_confirmar'
        self.assertEqual(v.validar(self.b), [])
        f.update(tipo_fonte='secundaria', verificacao_automatica={'estado': 'nao_verificada', 'data': '2026-12-24'}); a['estado'] = 'confirmada'
        self.assertEqual(v.validar(self.b), [])

    def test_classificacao_da_fonte_declara_se_foi_inferida(self):
        f = next(f for f in self.b['fontes'] if f['tipo_fonte'] == 'primaria'); del f['classificacao']; self.recusa('classificacao')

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

    def test_regime_exige_afirmacao_sobre_a_licenca(self):
        self.x['atributos'] |= {'licenca': 'PSF', 'regime': 'software_aberto'}; self.recusa('sem afirmação sobre a licença')

    def test_formato_nao_aceita_atributo_de_linguagem(self):
        self.b['itens']['apache-parquet']['atributos']['paradigmas'] = ['x']; self.recusa('paradigmas')

    def test_traducao_incompleta(self):
        tr = self.b['itens']['dbt-core']['traducoes']
        del tr['en']['eventos']['versao-1-0']; self.recusa('não são os mesmos do item')
        del tr['es']['nota_licenca']; self.recusa('nota_licenca só pode existir')
        del tr['es']; self.recusa("'es' is a required")

    def test_nota_de_licenca_exige_afirmacao(self):
        a = self.b['itens']['dbt-core']['afirmacoes']; a[:] = [z for z in a if z['alvo'] != 'atributos/nota_licenca']; self.recusa('nota de licença sem afirmação')

    def test_varios_eventos_exigem_descricao(self):
        del self.b['itens']['duckdb']['eventos'][1]['descricao']; self.recusa('precisa descrever cada um')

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

    def test_exemplos_em_python_e_bash_tem_sintaxe_valida(self):
        """Só analisa a sintaxe; não executa o que está nas fichas."""
        analisados = 0
        for site in ('geral', 'dev'):
            for f in v.ler(f'sites/{site}/linguagens.json'):
                for campo in ('hello_world', 'estrutura_condicional', 'estrutura_loop'):
                    if f['nome'] in ('Python', 'Cirq', 'PennyLane', 'Qiskit', 'Ket', 'SageMath'):
                        with self.subTest(site=site, item=f['nome'], campo=campo):
                            ast.parse(f[campo])
                    elif f['nome'] == 'Bash':
                        r = subprocess.run(['bash', '-n'], input=f[campo], text=True, capture_output=True)
                        self.assertEqual(r.returncode, 0, f'{site}/{campo}: {r.stderr}')
                    else:
                        continue
                    analisados += 1
        self.assertEqual(analisados, 30)

    def test_correcoes_da_auditoria_de_26_12_2026(self):
        g, d = ({f['nome']: f for f in v.ler(f'sites/{s}/linguagens.json')} for s in ('geral', 'dev'))
        for f in (g['Q#'], d['Q#']):
            self.assertRegex(f['gerenciamento_memoria'], 'liberados no fim do escopo')
        self.assertRegex(g['Gherkin']['alvo_compilacao'], '^Pickles')
        self.assertNotIn('alvo_compilacao', g['GraphQL'])
        for nome, atual in (('Clojure', 'Nubank'), ('Solidity', 'Argot Collective'), ('Salt', 'Broadcom')):
            for site in (g, d):
                if nome in site:
                    self.assertRegex(site[nome]['empresa'], rf'\(origem\); {atual} \(mantenedora\)$')

    def test_correcoes_da_segunda_auditoria(self):
        g, d = ({f['nome']: f for f in v.ler(f'sites/{s}/linguagens.json')} for s in ('geral', 'dev'))
        for f in (g['Scala'], d['Scala']):
            self.assertEqual(f['ano_de_lançamento'], 2004); self.assertIn('2003', f['marco_ano']); self.assertIn('10-years-of-scala', f['fonte_ano'])
        af = [a for a in self.b['itens']['scala']['afirmacoes'] if a['alvo'] == 'eventos/origem/data']
        self.assertEqual({(a['valor'], a['estado'], a['referencia_editorial']) for a in af}, {('2004', 'divergente', True), ('2003', 'divergente', False)})
        self.assertNotIn('plataformas', g['Visual Basic'])
        for nome in ('OWL', 'SPARQL'):
            self.assertNotIn('alvo_compilacao', g[nome])
        for nome in ('Solidity', 'Vyper'):
            self.assertEqual(g[nome]['gerenciamento_memoria'], d[nome]['gerenciamento_memoria'])


class Provas(unittest.TestCase):
    """Valor novo ou alterado só é publicado com evidência; o que já faltava continua listado."""
    TETO = 1897  # campos sem fonte em 26/12/2026. Só pode diminuir

    def setUp(self):
        self.b, self.p = copy.deepcopy(BASE), v.ler('dados/pendencias.json')
        self.x = self.b['itens']['zig']

    def recusa(self, trecho):
        erros = v.sem_prova(self.b, self.p)
        self.assertTrue(any(trecho in e for e in erros), erros[:5])

    def test_dados_atuais(self):
        self.assertEqual(v.sem_prova(self.b, self.p), [])

    def test_pendencias_so_diminuem(self):
        self.assertLessEqual(sum(map(len, self.p.values())), self.TETO)

    def test_valor_alterado_sem_prova(self):
        for mudar in (lambda x: x.update(organizacao='Outra'), lambda x: x.update(nome='Outro'), lambda x: x['atributos'].update(paradigmas=['Lógica']),
                      lambda x: x['publicacao']['dev']['rotulos'].update(memoria='GC'), lambda x: x['atributos'].update(licenca='MIT')):
            self.b = copy.deepcopy(BASE); mudar(self.b['itens']['zig']); self.recusa('zig: ')
            self.assertEqual(len([e for e in v.sem_prova(self.b, self.p) if 'sem comprovação' in e]), 1)

    def test_item_novo_sem_prova(self):
        self.b['itens']['novo'] = copy.deepcopy(self.x); self.recusa('novo: organizacao: valor novo')

    def test_valor_alterado_com_prova(self):
        self.x['organizacao'] = 'Outra'
        a = {'alvo': 'organizacao', 'valor': 'Outra', 'estado': 'a_confirmar', 'referencia_editorial': True}
        self.x['afirmacoes'].append(a); self.recusa('zig: organizacao: valor novo')  # a ficha não avisa o leitor neste campo
        a |= {'estado': 'confirmada', 'data_conferencia': '2026-12-27', 'evidencias': [{'fonte_id': self.b['fontes'][0]['fonte_id']}]}
        self.recusa('precisa dizer onde está a prova')
        a['evidencias'][0]['localizacao'] = 'Seção 1'; del self.p['zig']['organizacao']
        self.assertEqual(v.sem_prova(self.b, self.p), [])

    def test_autoria_a_confirmar_passa_onde_a_ficha_avisa(self):
        for i, aceita in (('kotlin', True), ('docker', False)):
            self.b = copy.deepcopy(BASE); x = self.b['itens'][i]; x['autoria'] = 'Outra pessoa'
            next(a for a in x['afirmacoes'] if a['alvo'] == 'autoria')['valor'] = 'Outra pessoa'
            self.assertEqual(v.sem_prova(self.b, self.p) == [], aceita, i)

    def test_pendencia_resolvida_sai_da_lista(self):
        self.p['zig']['campo'] = 'x'; self.recusa('zig: campo: pendência resolvida')


class EntreSites(unittest.TestCase):
    """Memória e plataforma têm textos diferentes nos dois sites, mas precisam dizer a mesma coisa."""
    # Contradições conhecidas, à espera da revisão da taxonomia (PR B). Cada uma precisa continuar existindo para ficar aqui
    MEMORIA_PENDENTE = {'MATLAB'}
    PLATAFORMA_PENDENTE = {'Nim'}
    ALVOS = {'JVM': 'JVM', 'JavaScript': 'JavaScript', 'EVM': 'EVM', 'BEAM': 'BEAM', 'CLR': '.NET'}

    def setUp(self):
        g, d = ({f['nome']: f for f in v.ler(f'sites/{s}/linguagens.json')} for s in ('geral', 'dev'))
        self.pares = {n: (g[n], d[n]) for n in d if n in g}

    @staticmethod
    def mecanismos(texto):
        t = re.sub(r'sem (coletor|coleta) de lixo|sem gc', '', texto.lower())
        regras = {'gc': r'\bgc\b|colet(a|or) de lixo|garbage', 'referencias': r'contagem .*refer', 'manual': r'\bmanual', 'posse': 'ownership', 'qubits': 'qubits', 'estatica': 'estática'}
        return {k for k, r in regras.items() if re.search(r, t)}

    def test_compara_todas_as_fichas_em_comum(self):
        self.assertEqual(len(self.pares), 56)

    def test_memoria(self):
        diferem = {n for n, (g, d) in self.pares.items() if self.mecanismos(g['gerenciamento_memoria']) != self.mecanismos(d['gerenciamento_memoria'])}
        self.assertEqual(diferem, self.MEMORIA_PENDENTE)

    def test_plataforma(self):
        diferem = set()
        for n, (g, d) in self.pares.items():
            alvo, plataformas = self.ALVOS.get(d.get('alvo_compilacao')), g.get('plataformas', [])
            if (alvo and alvo not in plataformas) or (plataformas and not alvo):
                diferem.add(n)
        self.assertEqual(diferem, self.PLATAFORMA_PENDENTE)

    def test_o_comparador_percebe_contradicao(self):
        self.assertNotEqual(self.mecanismos('Manual'), self.mecanismos('Memória da EVM, sem coletor de lixo'))
        self.assertNotEqual(self.mecanismos('contagem de referências automática'), self.mecanismos('Contagem de referências e GC'))
        self.assertEqual(self.mecanismos('coleta de lixo por processo'), self.mecanismos('GC'))


if __name__ == '__main__':
    unittest.main()
