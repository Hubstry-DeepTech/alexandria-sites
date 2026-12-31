"""Testa a coleta das bases externas sem rede e sem banco: classificação de licenças, leitura do PLDB, manifesto e limites do programa.

Com ALEXANDRIA_PACOTE=PASTA, confere também o pacote coletado e a recusa de pacotes adulterados.
"""
import ast, copy, datetime, gzip, hashlib, json, os, pathlib, sys, tempfile, unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'ferramentas'))
import carregar_bancos as c, externas as e

NOVOS = ('ferramentas/externas.py', 'ferramentas/carregar_bancos.py', 'ferramentas/requisitos-externas.in', 'externas/README.md', 'externas/fontes.json', 'externas/manifesto.json', 'externas/reclassificados.json',
         'testes/test_externas.py', 'testes/test_carregar.py', 'testes/bancos-externos.sh', '.github/workflows/externas.yml')
MANIFESTO = json.loads((RAIZ / 'externas/manifesto.json').read_text(encoding='utf-8'))


class Licencas(unittest.TestCase):
    def confere(self, texto, licenca, estado, excluido):
        l, s, m = e.classificar(texto.encode())
        self.assertEqual((l, s, bool(m)), (licenca, estado, excluido), texto)

    def test_estados(self):
        self.confere('// Licensed under the Apache License, Version 2.0', 'Apache', 'explicita', False)
        self.confere('# SPDX-License-Identifier: Apache-2.0', 'Apache', 'explicita', False)
        self.confere(' * under the terms of the GNU General\n * Public License', 'GPL, LGPL ou AGPL', 'explicita', False)
        self.confere('# Copyright: Public domain.', 'Domínio público', 'explicita', False)
        self.confere('print("oi")', None, 'herdada', False)
        self.confere('Permission is hereby granted, free of charge. Also GPL', 'GPL, LGPL ou AGPL + MIT', 'conflitante', True)
        self.confere('% SPDX-License-Identifier: (Apache-2.0 OR MIT)', 'Apache + MIT', 'conflitante', True)
        for texto, licenca in (('MIT', 'MIT'), ('BSD-3-Clause', 'BSD'), ('MPL-2.0', 'MPL')):
            self.confere(f'// Copyright X\n// SPDX-License-Identifier: {texto}', licenca, 'explicita', False)

    def test_parece_licenca_mas_nao_e(self):
        self.confere('useradd -s /sbin/nologin apache 2> /dev/null', None, 'herdada', False)
        self.confere('rename to work independently of apache 2.2', None, 'herdada', False)
        self.confere(';; Copyright X\n(set (cc0) (compare', None, 'indeterminada', True)
        self.confere('BY MARGARET HAMILTON OR MIT', None, 'herdada', False)

    def test_exclusoes(self):
        self.confere('(c) 1998 Fulano. All rights reserved.', None, 'indeterminada', True)
        self.confere('/* Copyright 2004 Fulano */', None, 'indeterminada', True)
        self.confere('© Fulano', None, 'indeterminada', True)
        self.confere('https://creativecommons.org/licenses/by-nc/4.0/', 'Restrita', 'explicita', True)
        self.confere('https://creativecommons.org/licenses/by-nd/4.0/', 'Restrita', 'explicita', True)

    def test_direitos_reservados_com_licenca_aberta_nao_exclui(self):
        self.confere('Copyright X. All rights reserved. Redistribution and use in source and binary forms', 'BSD', 'explicita', False)


class Pldb(unittest.TestCase):
    def test_so_primeiro_nivel(self):
        x = e.ler_conceito('id a\nname A\nappeared 1959\ntags pl\nrosettaCode http://x\n example\n  PRINT 1\n\ncreators B and C\n')
        self.assertEqual((x['nome'], x['tipos'], x['ano'], x['aninhadas']), ('A', 'pl', 1959, 2))
        self.assertEqual([k for k, _ in x['fatos']], ['id', 'name', 'appeared', 'tags', 'rosettaCode', 'creators'])

    def test_anos_fora_do_padrao(self):
        for texto, ano in (('-2700', -2700), ('825', 825), ('1959', 1959), ('c1959', None), ('', None)):
            self.assertEqual(e.ler_conceito(f'name A\nappeared {texto}\n')['ano'], ano)


class Manifesto(unittest.TestCase):
    def test_resumo_nao_depende_da_ordem_nem_do_tipo_do_banco(self):
        a = [(1, 'ç', None, datetime.date(2026, 12, 31)), (2, 'b', b'\x00', datetime.date(2026, 1, 1))]
        b = [(2, 'b', bytearray(b'\x00'), datetime.date(2026, 1, 1)), (1, 'ç', None, datetime.date(2026, 12, 31))]
        self.assertEqual(e.resumo(a), e.resumo(b)); self.assertNotEqual(e.resumo(a), e.resumo(a[:1]))

    def test_contas_fecham_e_commits_sao_os_fixados(self):
        a, l = MANIFESTO['arquivos'], MANIFESTO['licencas']
        total = MANIFESTO['tabelas']['arquivo']['linhas']
        self.assertEqual(total, a['com_conteudo'] + a['so_registro']); self.assertEqual(total, sum(l['estado'].values())); self.assertEqual(total, sum(l['escrita_no_arquivo'].values()))
        self.assertEqual(a['so_registro'], sum(n for k, n in MANIFESTO['fora'].items() if 'conteúdo excluído' in k))
        self.assertLessEqual(set(l['estado']), set(e.ESTADOS))
        for n, f in e.FONTES.items():
            self.assertRegex(f['commit'], r'^[0-9a-f]{40}$'); self.assertEqual(MANIFESTO['fontes'][n]['commit'], f['commit'])

    def test_diferenca_reprova_mas_ficha_nova_nao(self):
        self.assertEqual(e.diferencas(MANIFESTO, MANIFESTO), [])
        m = copy.deepcopy(MANIFESTO); m['tabelas']['fato']['sha256'] = '0'; self.assertEqual(e.diferencas(m, MANIFESTO), ['tabelas'])
        m = copy.deepcopy(MANIFESTO); m['vinculo_candidato']['linhas'] = 0; self.assertEqual(e.diferencas(m, MANIFESTO), ['vinculo_candidato'])
        m['vinculo_candidato']['nomes_das_fichas_sha256'] = '0'; self.assertEqual(e.diferencas(m, MANIFESTO), [])


class Reclassificados(unittest.TestCase):
    LISTA = json.loads((RAIZ / 'externas/reclassificados.json').read_text(encoding='utf-8'))

    def test_as_nove_e_os_conflitantes_estao_na_lista(self):
        nove = [x for x in self.LISTA if not x['carga_de_31_12']['conteudo'] and x['primeira_versao_do_pr']['conteudo']]
        self.assertEqual(len(nove), 9)
        self.assertEqual(sum(x['agora']['estado'] == 'conflitante' for x in self.LISTA), MANIFESTO['licencas']['estado']['conflitante'])
        for x in self.LISTA:
            self.assertTrue(x['evidencia'] or x['nota'], x['caminho'])


@unittest.skipUnless(os.environ.get('ALEXANDRIA_PACOTE'), 'sem ALEXANDRIA_PACOTE')
class Pacote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = e.ler_pacote(os.environ['ALEXANDRIA_PACOTE'])

    def recusa(self, mudar, motivo):
        p = {**self.p, 'arquivo': [list(a) for a in self.p['arquivo']]}; mudar(p)
        with self.assertRaisesRegex(ValueError, motivo):
            e.conferir_pacote(p)

    def test_recusa_pacote_adulterado(self):
        com = next(i for i, a in enumerate(self.p['arquivo']) if a[10]); sem = next(i for i, a in enumerate(self.p['arquivo']) if a[10] is None)

        def outro_codigo(p):
            p['arquivo'][com][10] = b'outro'.hex()

        def outro_codigo_com_sha_refeito(p):
            b, a = b'print(1)\n', p['arquivo'][com]; l, s, m = e.classificar(b)
            a[3:6], a[7:] = [len(b), 1, l], [s, m, hashlib.sha256(b).hexdigest(), b.hex()]

        def codigo_excluido(p):
            p['arquivo'][sem][10] = b'x'.hex()

        self.recusa(outro_codigo, 'não é o registrado')
        self.recusa(outro_codigo_com_sha_refeito, 'diferente do manifesto')
        self.recusa(codigo_excluido, 'em desacordo')
        self.recusa(lambda p: p['arquivo'].pop(com), 'diferente do manifesto')
        self.recusa(lambda p: p.update(fato=p['fato'][1:]), 'diferente do manifesto')
        self.recusa(lambda p: p.update(vinculo_candidato=[[*x[:4], 'homologado'] for x in p['vinculo_candidato']]), 'ligações candidatas')

    def test_manifesto_certo_nao_salva_pacote_errado_e_o_banco_nem_e_aberto(self):
        """O caso apontado na revisão: pacote antigo ao lado do manifesto correto."""
        conectar, abertas = c.conectar, []
        with tempfile.TemporaryDirectory() as t:
            with gzip.open(pathlib.Path(t) / 'pacote.json.gz', 'wt', encoding='utf-8') as f:
                json.dump({**self.p, 'conceito': self.p['conceito'][1:]}, f)
            (pathlib.Path(t) / 'manifesto.json').write_text(json.dumps(MANIFESTO), encoding='utf-8')
            c.conectar = abertas.append
            try:
                with self.assertRaises(SystemExit):
                    e.main('conferir', t)
                for motor in ('mysql', 'oracle', 'oracle-json'):
                    with self.assertRaises(ValueError):
                        c.main('externas', motor, t, '--recriar')
            finally:
                c.conectar = conectar
        self.assertEqual(abertas, [])

    def test_a_lista_de_reclassificados_corresponde_ao_pacote(self):
        por_caminho = {(a[0], a[1]): a for a in self.p['arquivo']}
        for x in Reclassificados.LISTA:
            a = por_caminho[x['fonte'], x['caminho']]
            self.assertEqual((a[9], a[5], a[7], a[10] is not None), (x['sha256'], *x['agora'].values()), x['caminho'])


class Limites(unittest.TestCase):
    def test_nada_privado_nos_arquivos_novos(self):
        for nome in NOVOS:
            texto = (RAIZ / nome).read_text(encoding='utf-8')
            self.assertNotRegex(texto, r'ocid1\.[a-z]+\.oc', nome)
            self.assertNotRegex(texto, r'\b(10|172\.(1[6-9]|2\d|3[01])|192\.168|24\d)(\.\d{1,3}){2,3}\b', nome)  # endereços internos
            self.assertNotRegex(texto, r'-----BEGI[N]|(?i:password|senha)\s*=\s*[\'"][^\'"{$]+[\'"]', nome)

    def test_o_carregador_nao_chama_programas_nem_a_nuvem(self):
        proibidos = {'subprocess', 'socket', 'requests', 'urllib', 'http', 'boto3', 'oci', 'shutil'}
        arvore = ast.parse((RAIZ / 'ferramentas/carregar_bancos.py').read_text(encoding='utf-8'))
        usados = {a.name.split('.')[0] for n in ast.walk(arvore) if isinstance(n, ast.Import) for a in n.names} | {n.module.split('.')[0] for n in ast.walk(arvore) if isinstance(n, ast.ImportFrom)}
        self.assertEqual(usados & proibidos, set())
        self.assertNotRegex((RAIZ / 'ferramentas/carregar_bancos.py').read_text(encoding='utf-8'), r'\b(eval|exec|system|popen)\(')

    def test_nenhum_fluxo_de_publicacao_usa_as_bases_externas(self):
        for f in ('publicar.yml', 'dados.yml'):
            self.assertNotRegex((RAIZ / '.github/workflows' / f).read_text(encoding='utf-8'), r'externas|carregar_bancos')
        self.assertNotIn('extern', (RAIZ / 'infra/aws/publicar.sh').read_text(encoding='utf-8'))
        self.assertNotRegex((RAIZ / '.github/workflows/externas.yml').read_text(encoding='utf-8'), r'id-token|secrets\.|aws-actions|google-github-actions')

    def test_so_a_camada_importada_pode_ser_recriada(self):
        with self.assertRaises(ValueError):
            c.carregar(None, c.CAMADA_FICHAS, {}, recriar=True)
        with self.assertRaises(SystemExit):
            c.main('fichas', 'mysql', '--recriar')


if __name__ == '__main__':
    unittest.main()
