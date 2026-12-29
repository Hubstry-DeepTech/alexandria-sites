"""Prova que a validação aceita os dados atuais e recusa cada tipo de erro."""
import ast, copy, json, pathlib, re, subprocess, sys, unicodedata, unittest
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
            self.assertEqual((f['ano_de_lançamento'], f['estado_ano']), (2004, 'divergente')); self.assertIn('10-years-of-scala', f['fonte_ano'])
            self.assertEqual(f['divergencia_ano'], [{'valor': '2003', 'fonte': 'https://www.scala-lang.org/old/node/239'}])
        af = [a for a in self.b['itens']['scala']['afirmacoes'] if a['alvo'] == 'eventos/origem/data']
        self.assertEqual({(a['valor'], a['estado'], a['referencia_editorial']) for a in af}, {('2004', 'divergente', True), ('2003', 'divergente', False)})
        self.assertNotIn('plataformas', g['Visual Basic'])
        for nome in ('OWL', 'SPARQL'):
            self.assertNotIn('alvo_compilacao', g[nome])
        for nome in ('Solidity', 'Vyper'):
            self.assertEqual(g[nome]['gerenciamento_memoria'], d[nome]['gerenciamento_memoria'])


class Provas(unittest.TestCase):
    """Valor novo ou alterado só passa com evidência localizada. Aqui, os dados atuais fazem o papel da main."""
    def setUp(self):
        self.b, self.p = copy.deepcopy(BASE), v.ler('dados/pendencias.json')
        self.x = self.b['itens']['zig']

    def erros(self):
        return v.sem_prova(self.b, self.p) + v.contra_base(self.b, self.p, BASE['itens'])

    def recusa(self, trecho):
        erros = self.erros()
        self.assertTrue(any(trecho in e for e in erros), erros[:5])

    def afirmacao(self, item, alvo):
        return next(a for a in self.b['itens'][item]['afirmacoes'] if a['alvo'] == alvo and a['referencia_editorial'])

    def provar(self, item, alvo, valor, **mais):
        """Afirmação que a main não tem. Sem localização, a menos que o teste informe."""
        x = self.b['itens'][item]
        x['afirmacoes'] = [a for a in x['afirmacoes'] if a['alvo'] != alvo]
        a = {'alvo': alvo, 'valor': valor, 'estado': 'confirmada', 'referencia_editorial': True, 'data_conferencia': '2026-12-27', 'evidencias': [{'fonte_id': self.b['fontes'][0]['fonte_id']}]} | mais
        x['afirmacoes'].append(a); self.p.get(item, {}).pop(alvo, None)
        return a

    def test_dados_atuais(self):
        self.assertEqual(self.erros(), [])

    # Os seis casos da revisão de 26/12/2026: todos passavam antes desta regra
    def test_caso_1_organizacao_trocada_com_o_resumo_da_pendencia_refeito(self):
        self.x['organizacao'] = 'Empresa inventada'; self.p['zig']['organizacao'] = v.resumo('Empresa inventada')
        self.assertEqual(v.sem_prova(self.b, self.p), [])  # só a comparação com a main percebe
        self.recusa('zig: organizacao: valor novo'); self.recusa('zig: organizacao: pendência que não corresponde')

    def test_caso_2_afirmacao_nova_sem_localizacao_e_com_data_antiga(self):
        self.x['organizacao'] = 'Outra'
        a = self.provar('zig', 'organizacao', 'Outra', data_conferencia='2020-01-01')
        for local in (None, '', '  ', '\u00a0', '\u200b', ' . '):
            if local is not None:
                a['evidencias'][0]['localizacao'] = local
            self.recusa('zig: organizacao: afirmação nova ou alterada sem a localização')
        a['evidencias'][0]['localizacao'] = 'Seção 1'
        self.assertEqual(self.erros(), [])

    def test_caso_3_anuncio_vira_primeira_versao(self):
        ev = self.b['itens']['bigquery']['eventos'][0]
        self.assertEqual(ev['tipo_evento'], 'anuncio')
        ev['tipo_evento'] = 'primeira_versao'; self.recusa(f'bigquery: eventos/{ev["evento_id"]}/tipo_evento: valor novo')
        ev['descricao'] = 'primeira versão pública'; self.recusa(f'bigquery: eventos/{ev["evento_id"]}/descricao: valor novo')

    def test_caso_4_autoria_ficticia_como_incerta_com_o_link_anterior(self):
        self.x['autoria'] = 'Pessoa Inventada'; a = self.afirmacao('zig', 'autoria')
        a |= {'valor': 'Pessoa Inventada', 'estado': 'a_confirmar'}
        self.recusa('zig: autoria: afirmação a confirmar não pode levar a fonte'); self.recusa('zig: autoria: perdeu a comprovação')
        del a['evidencias']; self.recusa('zig: autoria: perdeu a comprovação')

    def test_caso_5_cobol_como_destino_de_compilacao_do_rust(self):
        for site in ('geral', 'dev'):
            self.b = copy.deepcopy(BASE); self.b['itens']['rust']['publicacao'][site]['rotulos']['alvo_compilacao'] = 'COBOL'
            if site == 'geral':
                self.recusa('rust: publicacao/geral/alvo_compilacao: valor novo'); continue
            self.assertTrue(any('rust: publicacao/dev/alvo_compilacao: o valor publicado difere' in e for e in v.validar(self.b)))  # no dev já há prova
            self.afirmacao('rust', 'publicacao/dev/alvo_compilacao')['valor'] = 'COBOL'; self.recusa('rust: publicacao/dev/alvo_compilacao: o valor mudou, mas a prova é a mesma')

    def test_caso_6_memoria_ficticia_no_solidity(self):
        for site in ('geral', 'dev'):
            self.b = copy.deepcopy(BASE); self.b['itens']['solidity']['publicacao'][site]['rotulos']['memoria'] = 'Memória gerida por duendes'
            self.assertTrue(any('solidity' in e and 'memoria' in e for e in v.validar(self.b)))  # difere da afirmação
            self.afirmacao('solidity', f'publicacao/{site}/memoria')['valor'] = 'Memória gerida por duendes'  # e com a afirmação trocada junto
            self.recusa(f'solidity: publicacao/{site}/memoria: o valor mudou, mas a prova é a mesma')

    # Outras tentativas de contornar a regra
    def test_prova_antiga_com_outra_formatacao_continua_antiga(self):
        original = self.afirmacao('fastify', 'organizacao')['evidencias']
        formatos = {
            'igual': lambda t: t, 'espaço no início': lambda t: '  ' + t, 'espaço no fim': lambda t: t + ' ', 'espaços repetidos': lambda t: t.replace(' ', '   '),
            'tabulação e quebra de linha': lambda t: '\t' + t.replace(' ', '\n'), 'espaço inseparável': lambda t: t.replace(' ', '\u00a0'), 'caractere invisível': lambda t: t[:2] + '\u200b' + t[2:] + '\ufeff',
            'Unicode decomposto': lambda t: unicodedata.normalize('NFD', t), 'letras de largura dupla': lambda t: ''.join(chr(ord(c) + 0xfee0) if '!' <= c <= '~' else c for c in t),
            'maiúsculas': str.upper, 'pontuação': lambda t: '"' + t.replace(' ', ' - ') + '."'}
        base = copy.deepcopy(BASE['itens'])
        # Localização com acento, para que a forma decomposta seja mesmo diferente
        for x in (base['fastify'], self.b['itens']['fastify']):
            next(a for a in x['afirmacoes'] if a['alvo'] == 'organizacao')['evidencias'] = [dict(p, localizacao='Seção 1, organização atual') for p in original]
        for nome, mudar in formatos.items():
            with self.subTest(nome):
                self.b['itens']['fastify']['organizacao'] = 'Fundação Inventada'
                a = self.afirmacao('fastify', 'organizacao'); texto = mudar('Seção 1, organização atual')
                a |= {'valor': 'Fundação Inventada', 'evidencias': [dict(p, localizacao=texto) for p in original]}
                erros = v.contra_base(self.b, self.p, base)
                self.assertIn('fastify: organizacao: o valor mudou, mas a prova é a mesma do valor anterior', erros)
                self.assertEqual(a['evidencias'][0]['localizacao'], texto)  # o conteúdo gravado não é tocado
        a['evidencias'] = [dict(p, localizacao='Seção 2, organização atual') for p in original]
        self.assertEqual(v.contra_base(self.b, self.p, base), [])  # outro trecho da mesma fonte é outra prova

    def test_pendencia_nao_pode_ser_acrescentada_nem_trocada(self):
        self.p['zig']['autoria'] = v.resumo(self.x['autoria']); self.recusa('zig: autoria: pendência')
        self.p = v.ler('dados/pendencias.json'); self.p['zig']['organizacao'] = '0' * 12; self.recusa('zig: organizacao: pendência que não corresponde')
        self.p = v.ler('dados/pendencias.json'); self.p['inventado'] = {'nome': '0' * 12}; self.recusa('inventado: nome: pendência que não corresponde')

    def test_valor_nao_perde_a_prova(self):
        self.x['afirmacoes'].remove(self.afirmacao('zig', 'autoria')); self.p['zig']['autoria'] = v.resumo(self.x['autoria'])
        self.recusa('zig: autoria: perdeu a comprovação')

    def test_a_confirmar_nao_serve_para_trocar_valor_existente(self):
        self.b['itens']['kotlin']['autoria'] = 'Outra pessoa'; self.provar('kotlin', 'autoria', 'Outra pessoa', estado='a_confirmar'); del self.afirmacao('kotlin', 'autoria')['evidencias']
        self.recusa('kotlin: autoria: valor novo')

    def test_cada_campo_alterado_e_recusado(self):
        for mudar in (lambda x: x.update(organizacao='Outra'), lambda x: x.update(nome='Outro'), lambda x: x['atributos'].update(paradigmas=['Lógica']),
                      lambda x: x['publicacao']['dev']['rotulos'].update(memoria='GC'), lambda x: x['atributos'].update(licenca='MIT')):
            self.b = copy.deepcopy(BASE); mudar(self.b['itens']['zig'])
            self.assertEqual(len([e for e in v.contra_base(self.b, self.p, BASE['itens']) if 'valor novo' in e]), 1)

    def test_item_novo_sem_prova(self):
        novo = copy.deepcopy(self.x); novo['afirmacoes'] = []; self.b['itens']['novo'] = novo
        self.recusa('novo: organizacao: valor novo'); self.recusa('novo: autoria: valor novo')

    def test_pendencia_resolvida_sai_da_lista(self):
        self.p['zig']['campo'] = 'x'; self.recusa('zig: campo: pendência resolvida')

    def test_sem_a_main_a_conferencia_para(self):
        with self.assertRaises(subprocess.CalledProcessError):
            v.itens_do_git('referencia-que-nao-existe')

    def test_link_so_aparece_quando_a_fonte_comprova(self):
        a = self.afirmacao('zig', 'autoria'); a['estado'] = 'a_confirmar'
        f = next(f for f in v.gerar(self.b, 'geral') if f['nome'] == 'Zig')
        self.assertEqual(f['estado_autor'], 'a_confirmar'); self.assertNotIn('fonte_autor', f)


class EntreSites(unittest.TestCase):
    """Memória e plataforma têm textos diferentes nos dois sites, mas precisam dizer a mesma coisa.

    O vocabulário é fechado: texto que não está aqui é recusado até alguém dizer o que ele significa.
    """
    MEMORIA = {
        'gc': ['GC', 'GC (Boehm)', 'GC (JavaScript)', 'Garbage collector do JavaScript', 'garbage collector da JVM', 'coleta de lixo automática', 'coletor de lixo automático',
               'coletor de lixo .NET', 'coletor de lixo incremental', 'coleta de lixo incremental ou por gerações', 'coleta de lixo por processo', 'Coletor de lixo e retrocesso (backtracking)',
               'GC da JVM, do WebAssembly (WasmGC) ou do Kotlin/Native, conforme o destino; no JavaScript, a confirmar'],
        'referencias': ['Contagem de referências', 'contagem automática de referências', 'contagem de referências automática'],
        'referencias e gc': ['Contagem de referências e GC', 'contagem de referências e GC', 'Contagem de referências e coletor de ciclos (ORC); outros modos opcionais'],
        'manual': ['Manual', 'Manual (allocators explícitos)', 'Manual (pointers, new/dispose)', 'Alocação explícita e liberação automática de arrays locais alocáveis ao sair do escopo', 'manual pelo programador'],
        'posse e emprestimo': ['Ownership e borrowing', 'ownership e borrow checker'],
        'posse e tipos lineares': ['Ownership e tipos lineares', 'ownership e tipos lineares'],
        'evm': ['Memória da EVM, sem coletor de lixo'],
        'qubits': ['Qubits alocados com use ou borrow e liberados no fim do escopo', 'Qubits liberados no fim do escopo'],
        'estatica': ['Estática', 'Estática, em geral'],
        'pilha': ['Automático (pilha)'], 'varia': ['Automático (varia por dialeto)'], 'automatico': ['Automático'],
        'nao se aplica: shell': ['N/A (Shell)', 'Não se aplica (gerenciada pelo interpretador)'],
        'nao se aplica: banco': ['N/A (Banco de Dados)', 'N/A (declarativo, gerido pelo engine)'], 'nao se aplica: quantico': ['N/A (Quântico)']}
    # Plataformas que cada texto do geral declara, nos termos do filtro de plataformas
    DESTINOS = {
        'JVM': {'JVM'}, 'bytecode JVM': {'JVM'}, 'JVM, JavaScript, WebAssembly e código nativo': {'JVM', 'JavaScript'}, 'JVM, JavaScript e código nativo': {'JVM', 'JavaScript'}, 'JavaScript': {'JavaScript'},
        'código nativo, JavaScript ou WebAssembly': {'JavaScript'}, 'C, C++, Objective-C ou JavaScript': {'JavaScript'}, 'EVM (Ethereum Virtual Machine)': {'EVM'}, 'EVM': {'EVM'}, 'bytecode BEAM': {'BEAM'},
        'bytecode CIL ou código nativo (Native AOT)': {'.NET'}, 'bytecode CIL/.NET': {'.NET'}, 'bytecode .NET intermediário': {'.NET'}} | dict.fromkeys([
        None, 'Depende do motor; no V8, bytecode e código de máquina', 'Bytecode, código nativo ou interpretação, conforme a implementação', 'Código de máquina', 'Código nativo', 'Interpretado / Compilado', 'Mainframe (z/OS) ou código nativo', 'Native', 'Query plan (banco de dados)',
        'Simulador ou computador quântico', 'bytecode com compilação JIT', 'bytecode interno Zend Engine', 'bytecode interno interpretado', 'bytecode interpretado (.pyc)',
        'bytecode interpretado internamente', 'bytecode para máquina virtual', 'código de máquina JIT', 'código de máquina nativo', 'código de máquina x86-64', 'código nativo ou bytecode',
        'código nativo via LLVM', 'código nativo de máquina', 'interpretado diretamente pelo shell'], frozenset())
    ALVOS = DESTINOS | {'BEAM': {'BEAM'}, 'CLR': {'.NET'}, 'HHVM': {'HHVM'}, 'Código nativo (LLVM)': frozenset()}  # o dev tem também rótulos curtos
    # Grupo de memória que cada mecanismo permite. Os que não estão aqui ficam sem grupo, em "Outros casos"
    GRUPOS = {'gc': 'GC', 'referencias': 'Contagem de referências', 'referencias e gc': 'Contagem de referências e GC', 'manual': 'Manual',
              'posse e emprestimo': 'Posse ou tipos lineares', 'posse e tipos lineares': 'Posse ou tipos lineares'}

    def setUp(self):
        self.g, self.d = ({f['nome']: f for f in v.ler(f'sites/{s}/linguagens.json')} for s in ('geral', 'dev'))
        self.comuns = [n for n in self.d if n in self.g]

    @classmethod
    def memoria_difere(cls, g, d):
        """Verdadeiro também para texto desconhecido, mesmo que seja igual nos dois sites."""
        sentido = {t: k for k, textos in cls.MEMORIA.items() for t in textos}
        a, b = (sentido.get(f.get('gerenciamento_memoria')) for f in (g, d))
        return a is None or a != b or any(f.get('memoria_grupo') != cls.GRUPOS.get(a) for f in (g, d))

    @classmethod
    def plataforma_difere(cls, g, d):
        a, b = cls.DESTINOS.get(g.get('alvo_compilacao')), cls.ALVOS.get(d.get('alvo_compilacao'))
        return a is None or b is None or not (set(a) == set(b) == set(g.get('plataformas', [])) == set(d.get('plataformas', [])))

    def test_compara_todas_as_fichas_em_comum(self):
        self.assertEqual(len(self.comuns), 56)

    def test_memoria(self):
        self.assertEqual({n for n in self.comuns if self.memoria_difere(self.g[n], self.d[n])}, set())

    def test_plataforma(self):
        self.assertEqual({n for n in self.comuns if self.plataforma_difere(self.g[n], self.d[n])}, set())

    # Só têm um texto, que fala de compilação e fica em Execução nos dois sites. Falta decidir com fonte; nenhuma outra pode entrar aqui
    SEM_DESTINO = {'ALGOL 60', 'BASIC', 'Delphi', 'Forth', 'Simula'}

    @staticmethod
    def execucao_trocada(f, g=None):
        """Verdadeiro quando Execução traz a forma de compilação. Quem compila e também roda numa plataforma, como JVM / JVM, não entra."""
        texto = f.get('ambiente_execucao', '')
        compila = re.match(r'(bytecode|c[óo]digo (nativo|de máquina)|compilad[oa]\b|interpretad[oa]\b|query plan|plano de)', texto, re.I)
        return bool(compila) or bool(g and texto and texto == g.get('alvo_compilacao') != g.get('ambiente_execucao'))

    def test_execucao_nao_guarda_a_forma_de_compilacao(self):
        for s in (self.g, self.d):
            self.assertEqual({n for n, f in s.items() if self.execucao_trocada(f, self.g.get(n))}, self.SEM_DESTINO & set(s))
        for n in ('Rust', 'Swift', 'COBOL', 'Prolog', 'SQL'):  # no dev, o texto foi para Compila para
            self.assertIn('alvo_compilacao', self.d[n]); self.assertNotIn('ambiente_execucao', self.d[n])
        for n in ('Rust', 'COBOL', 'SQL'):  # a troca antiga volta a ser percebida, inclusive a que só aparece na comparação com o geral
            self.assertTrue(self.execucao_trocada({'ambiente_execucao': self.d[n]['alvo_compilacao']}, self.g[n]), n)
        self.assertNotEqual(self.g['Rust']['alvo_compilacao'], self.d['Rust']['alvo_compilacao'])  # os dois sites podem ter textos diferentes

    def test_vocabulario_das_fichas_que_estao_em_um_so_site(self):
        self.assertEqual([n for n, f in self.d.items() if set(self.ALVOS.get(f.get('alvo_compilacao'), {'?'})) != set(f.get('plataformas', []))], [])
        for f in [*self.g.values(), *self.d.values()]:
            self.assertIn(f.get('memoria_grupo', v.MEMORIAS[0]), v.MEMORIAS)
        self.assertEqual({n for n, f in self.d.items() if n not in self.g and f.get('memoria_grupo') != ('GC' if f['gerenciamento_memoria'] == 'GC' else None)}, set())

    def test_correcoes_da_taxonomia(self):
        for s in (self.g, self.d):
            self.assertEqual({n for n, f in s.items() if 'JVM' in f.get('plataformas', []) and 'JavaScript' in f['plataformas']}, {'Scala', 'Kotlin'})
            self.assertEqual({n for n, f in s.items() if f.get('memoria_grupo') == 'Contagem de referências e GC'}, {'Python', 'PHP', 'Nim'})
            self.assertNotIn('memoria_grupo', s['MATLAB']); self.assertEqual(s['MATLAB']['gerenciamento_memoria'], 'Automático')
        self.assertEqual((self.g['SageMath']['categoria'], self.g['SageMath']['tipo']), ('Dados e análise', 'Sistema de computação matemática'))

    def test_marcos_e_divergencias(self):
        self.assertEqual({n: (f['ano_de_lançamento'], f['divergencia_ano'][0]['valor']) for n, f in self.g.items() if 'divergencia_ano' in f and f['categoria'] == 'Linguagem'},
                         {'Scala': (2004, '2003')})  # duas fontes para o mesmo fato
        fatos = {'Elixir': [('2011', 'primeiro_commit'), ('2012', 'inicio_projeto')], 'Erlang': [('1986', 'primeira_versao'), ('1987', 'inicio_projeto')]}
        self.assertEqual({n: [(m['data'], m['tipo']) for m in self.g[n]['marcos']] for n in fatos}, fatos)  # fatos diferentes, sem divergência
        self.assertEqual(self.g['Splunk']['estado_autor'], 'a_confirmar')  # fundar a empresa não comprova a autoria
        s = self.g['Splunk']  # o ano da ficha é o da fundação; só a data da primeira versão é disputada, e a versão 1.0 é outro fato
        self.assertEqual((s['ano_de_lançamento'], s['tipo_evento'], 'divergencia_ano' in s), (2003, 'fundacao_organizacao', False))
        self.assertEqual([(m['data'], m['tipo']) for m in s['marcos']], [('2003', 'fundacao_organizacao'), ('2004', 'primeira_versao'), ('2005', 'versao_1_0')])
        self.assertEqual([(m['estado'], [d['valor'] for d in m.get('divergencia', [])]) for m in s['marcos']], [('confirmada', []), ('divergente', ['2005']), ('confirmada', [])])
        self.assertTrue(s['fonte_ano'].endswith('/what-splunk-does.html'))  # a página "about" não fala em fundação
        for s in (self.g, self.d):  # versão 1.0 e anúncio são fatos diferentes, e os dois aparecem
            self.assertIn(('2003-11', 'versao_1_0'), [(m['data'], m['tipo']) for m in s['Scala']['marcos']])
        for n, f in (self.g | self.d).items():
            if 'marcos' in f:
                self.assertEqual([m['data'] for m in f['marcos']], sorted(m['data'] for m in f['marcos']), n)
                self.assertIn(f['ano_de_lançamento'], [int(m['data'][:4]) for m in f['marcos']], n)

    def test_o_comparador_percebe_contradicao(self):
        for texto in ('Memória gerida por duendes', 'GC', 'Manual'):  # caso 6, e textos válidos de outro mecanismo
            f = self.d['Solidity'] | {'gerenciamento_memoria': texto}
            self.assertTrue(self.memoria_difere(self.g['Solidity'], f)); self.assertTrue(self.memoria_difere(f, self.d['Solidity']))
        inventado = {'gerenciamento_memoria': 'Memória gerida por duendes'}; self.assertTrue(self.memoria_difere(inventado, inventado))
        for texto in ('COBOL', 'JVM'):  # caso 5, e um destino válido de outra linguagem
            f = self.d['Rust'] | {'alvo_compilacao': texto}
            self.assertTrue(self.plataforma_difere(self.g['Rust'], f)); self.assertTrue(self.plataforma_difere(f, self.d['Rust']))
        self.assertTrue(self.plataforma_difere(self.g['Rust'] | {'plataformas': ['JVM']}, self.d['Rust']))
        self.assertTrue(self.memoria_difere(self.g['Python'] | {'memoria_grupo': 'Contagem de referências'}, self.d['Python']))
        self.assertTrue(self.memoria_difere(self.g['MATLAB'] | {'memoria_grupo': 'GC'}, self.d['MATLAB']))


if __name__ == '__main__':
    unittest.main()
