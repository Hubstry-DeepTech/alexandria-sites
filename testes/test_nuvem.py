"""Envio, carga, ativação e limites, com nuvens simuladas. Não usa credencial nem acessa a internet.

O S3 é simulado pelo moto e o Cloud Storage, pelo fake-gcs-server (se STORAGE_EMULATOR_HOST estiver definido; senão,
por um balde em memória). O BigQuery é imitado sobre o DuckDB: prova a lógica daqui, não o comportamento do Google.
Uso: test_nuvem.py PASTA_DO_PACOTE
"""
import datetime, json, os, pathlib, re, shutil, sys, tempfile, threading, unittest, uuid
from unittest import mock
sys.path[:0] = [str(pathlib.Path(__file__).parent.parent / p) for p in ('ferramentas', 'infra/tofu')]
import boto3, duckdb
from moto import mock_aws
import limites, nuvem, pacote, validar as v
from limites import GIB, MIB, Conflito, LimiteExcedido, Limitador, RegistroPerdido

PACOTE = pathlib.Path(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else None
AGORA = datetime.datetime(2027, 1, 15, 12, tzinfo=datetime.timezone.utc)
C1, C2 = 'a' * 40, 'b' * 40


class BaldeMemoria:
    nome_curto = 'memória'

    def __init__(self):
        self.o, self.g, self.trava, self.hora = {}, 0, threading.Lock(), AGORA

    def ler(self, nome):
        with self.trava:
            return self.o.get(nome, (None, 0))[:2]

    def criar(self, nome, dados):
        with self.trava:
            if nome in self.o:
                raise Conflito(nome)
            self.g += 1; self.hora += datetime.timedelta(seconds=1)
            self.o[nome] = (dados, self.g, self.hora)

    def listar(self, prefixo):
        return {n: x[2] for n, x in self.o.items() if n.startswith(prefixo)}

    def apagar(self, nome):
        del self.o[nome]


def balde_gcs():
    if not os.environ.get('STORAGE_EMULATOR_HOST'):
        return BaldeMemoria()
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import storage
    c = storage.Client('teste', AnonymousCredentials()); nome = f'teste-{uuid.uuid4().hex}'
    c.create_bucket(nome)
    return nuvem.BaldeGCS(c, nome)


class MotorFalso:
    """Imita o que nuvem.py usa do BigQuery. `falhar` recebe a operação e o alvo e pode levantar erro."""

    def __init__(self, balde, previsto=5 * MIB):
        self.d, self.balde, self.previsto, self.jobs, self.esq, self.vis, self.esq_visao = duckdb.connect(), balde, previsto, {}, {}, {}, {}
        self.falhar = lambda op, alvo: None
        self.trava = threading.Lock()

    def simular(self, sql, parametros):
        return self.previsto, 1

    def executar(self, sql, parametros, job, teto):
        self.falhar('executar', sql)
        with self.trava:
            self.jobs[job] = {'id': job, 'criado': AGORA, 'terminado': True, 'faturado': min(teto, 10 * MIB), 'teto': teto}
            for n, x in (parametros or {}).items():
                sql = sql.replace(f'@{n}', f"'{x}'")
            return self.d.execute(sql.replace('`', '"')).fetchall()

    def jobs_desde(self, inicio):
        with self.trava:
            return [dict(j) for j in self.jobs.values() if j['criado'] >= inicio]

    def existe(self, job):
        return job in self.jobs

    def colunas(self, t):
        if t in self.vis:
            return self.esq_visao.get(t) or [(n, x, False) for n, x, _ in self.esq[f'dados_{t}'][1:]]
        return self.esq.get(t)

    def criar_tabela(self, t, colunas, agrupar=None):
        if t not in self.esq:
            self.esq[t] = colunas
            tipos = pacote.DUCKDB | {'TIMESTAMP': 'VARCHAR'}
            self.d.execute(f'CREATE TABLE {t} ({", ".join(chr(34) + n + chr(34) + " " + tipos[x] + (" NOT NULL" if o else "") for n, x, o in colunas)})')

    def definir_visao(self, nome, sql):
        self.falhar('visao', nome)
        self.vis[nome] = sql
        self.d.execute(f'CREATE OR REPLACE VIEW {nome} AS ' + sql.replace('`hubstry-app.alexandria.', '`').replace('`', '"'))

    def carregar_parquet(self, endereco, tabela, colunas):
        self.falhar('carregar', tabela)
        dados, _ = self.balde.ler(endereco.split('/', 3)[3])
        with tempfile.NamedTemporaryFile(suffix='.parquet') as f:
            f.write(dados); f.flush()
            self.d.execute(f"CREATE OR REPLACE TABLE {tabela} AS SELECT * FROM read_parquet('{f.name}')")

    def gravar_linha(self, tabela, colunas, linha):
        self.falhar('ativar', linha['versao'])
        self.d.execute(f'BEGIN; DELETE FROM {tabela}'); self.d.execute(f'INSERT INTO {tabela} VALUES (?, ?, ?)', [linha[c[0]] for c in colunas]); self.d.execute('COMMIT')
        self.falhar('ativada', linha['versao'])

    def ler(self, tabela):
        return self.d.execute(f'SELECT * FROM {tabela}').fetchall()

    def apagar_tabela(self, tabela):
        self.d.execute(f'DROP TABLE IF EXISTS {tabela}')


class Limites(unittest.TestCase):
    def setUp(self):
        self.b, self.agora = balde_gcs(), AGORA
        self.m = MotorFalso(self.b)
        self.l = Limitador(self.b, self.m, lambda: self.agora)

    def usado(self, bytes_, dia=15, **k):
        """Job da mesma conta feito fora deste programa, com o registro do mês já iniciado."""
        if not self.b.listar('controle/2027-01/'):
            self.b.criar('controle/2027-01/00000001.json', b'{"mes": "2027-01", "jobs": {}}')
        i = uuid.uuid4().hex
        self.m.jobs[i] = {'id': i, 'criado': AGORA.replace(day=dia), 'terminado': True, 'faturado': bytes_, 'teto': None} | k

    def registro(self):
        return json.loads(self.b.ler(max(self.b.listar('controle/2027-01/')))[0])

    def test_consulta_normal_fica_registrada_pelo_valor_cobrado(self):
        self.assertEqual(self.l.consultar('SELECT 1'), [(1,)])
        (e,) = self.registro()['jobs'].values()
        self.assertEqual((e['faturado'], e['origem']), (10 * MIB, 'alexandria'))

    def test_teto_por_consulta(self):
        for previsto, passa in ((20 * GIB - MIB, True), (20 * GIB, False), (21 * GIB, False)):
            self.m.previsto = previsto
            if passa: self.l.consultar('SELECT 1')
            else:
                with self.assertRaisesRegex(LimiteExcedido, 'por consulta'): self.l.consultar('SELECT 1')
        self.assertEqual(len(self.m.jobs), 1)

    def test_teto_diario_e_mensal(self):
        self.usado(50 * GIB - 10 * MIB); self.l.consultar('SELECT 1')
        with self.assertRaisesRegex(LimiteExcedido, 'diário'): self.l.consultar('SELECT 1')
        self.agora = AGORA.replace(day=16)
        self.l.consultar('SELECT 1')  # dia novo
        for d in range(1, 10): self.usado(50 * GIB, dia=d)
        with self.assertRaisesRegex(LimiteExcedido, 'mensal'): self.l.consultar('SELECT 1')
        self.agora = datetime.datetime(2027, 2, 1, tzinfo=datetime.timezone.utc)
        self.l.consultar('SELECT 1')  # mês novo

    def test_consumo_por_fora_do_registro_conta(self):
        self.usado(45 * GIB); self.usado(5 * GIB)
        with self.assertRaisesRegex(LimiteExcedido, 'diário'): self.l.consultar('SELECT 1')

    def test_registro_apagado_ou_com_falha_recusa(self):
        for _ in range(3): self.l.consultar('SELECT 1')
        nomes = sorted(self.b.listar('controle/2027-01/')); self.assertEqual(len(nomes), 6); feitos = len(self.m.jobs)
        guardado = self.b.ler(nomes[2])[0]; self.b.apagar(nomes[2])
        with self.assertRaisesRegex(RegistroPerdido, 'falhas'): self.l.consultar('SELECT 1')
        self.b.criar(nomes[2], guardado); self.l.consultar('SELECT 1')  # restaurado por um administrador
        for n in self.b.listar('controle/2027-01/'): self.b.apagar(n)
        with self.assertRaisesRegex(RegistroPerdido, 'não existe'): self.l.consultar('SELECT 1')
        self.assertEqual(len(self.m.jobs), feitos + 1)

    def test_registro_nunca_e_trocado(self):
        self.l.consultar('SELECT 1')
        with self.assertRaises(Conflito): self.b.criar('controle/2027-01/00000001.json', b'{}')

    def test_registro_perdido_entre_reservas_ainda_nao_enviadas(self):
        """Várias execuções reservam, o registro é apagado antes de qualquer envio, e nenhuma pode prosseguir."""
        self.m.previsto = 10 * GIB - MIB
        reservaram, apagado, erros, perdidas = threading.Barrier(6), threading.Event(), [], []
        def uma():
            l = Limitador(self.b, self.m, lambda: AGORA, tentativas=200); original = l._confirmar
            def esperar(job): reservaram.wait(); apagado.wait(); original(job)
            l._confirmar = esperar
            try: l.consultar('SELECT 1')
            except RegistroPerdido: perdidas.append(1)
            except Exception as e: erros.append(e)
        ts = [threading.Thread(target=uma) for _ in range(5)]
        [t.start() for t in ts]; reservaram.wait()
        for n in self.b.listar('controle/2027-01/'): self.b.apagar(n)
        self.l._reservar('nova', 20 * GIB)  # outra execução começa do zero, sem saber das cinco
        apagado.set(); [t.join() for t in ts]
        self.assertEqual((erros, len(perdidas), self.m.jobs), ([], 5, {}))

    def test_virada_do_mes_nao_parece_perda(self):
        self.agora = datetime.datetime(2027, 1, 31, 23, 59, 59, tzinfo=datetime.timezone.utc)
        self.l._reservar('virada', 10 * MIB); self.agora += datetime.timedelta(seconds=2); self.l._confirmar('virada')
        self.m.jobs['virada'] = {'id': 'virada', 'criado': self.agora, 'terminado': True, 'faturado': 10 * MIB, 'teto': None}
        self.l.consultar('SELECT 1')

    def test_registro_estragado_recusa(self):
        self.b.criar('controle/2027-01/00000001.json', b'{')
        with self.assertRaises(ValueError): self.l.consultar('SELECT 1')
        self.assertEqual(self.m.jobs, {})

    def test_job_em_andamento_conta_pelo_teto(self):
        self.usado(0, terminado=False, teto=20 * GIB); self.usado(0, terminado=False)  # sem teto conhecido: 20 GiB
        self.usado(10 * GIB)
        with self.assertRaisesRegex(LimiteExcedido, 'diário'): self.l.consultar('SELECT 1')

    def test_reserva_orfa_so_e_liberada_depois_de_uma_hora(self):
        def cair(op, alvo): raise ConnectionError
        self.m.falhar = cair
        with self.assertRaises(ConnectionError): self.l.consultar('SELECT 1')
        (e,) = self.registro()['jobs'].values(); self.assertIsNone(e['faturado'])
        self.m.falhar = lambda *a: None; self.agora += datetime.timedelta(minutes=61)
        self.l.consultar('SELECT 1')
        self.assertIn('nunca chegou ao BigQuery', {e['origem'] for e in self.registro()['jobs'].values()})

    def test_execucoes_simultaneas_nao_furam_o_limite(self):
        self.m.previsto = 10 * GIB - MIB  # cinco consultas de 10 GiB cabem num dia
        original, self.m.executar = self.m.executar, None
        def cobrar(sql, parametros, job, teto):
            with self.m.trava: self.m.jobs[job] = {'id': job, 'criado': AGORA, 'terminado': True, 'faturado': teto, 'teto': teto}
            return []
        self.m.executar = cobrar
        fora, erros, largada = [], [], threading.Barrier(12)
        def uma():
            l = Limitador(self.b, self.m, lambda: AGORA, tentativas=200); largada.wait()
            try: l.consultar('SELECT 1')
            except LimiteExcedido: fora.append(1)
            except Exception as e: erros.append(e)
        ts = [threading.Thread(target=uma) for _ in range(12)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual((erros, len(fora), len(self.m.jobs)), ([], 7, 5))
        self.assertEqual(sum(j['faturado'] for j in self.m.jobs.values()), 50 * GIB)

    def test_disputa_sem_fim_recusa(self):
        with mock.patch.object(self.b, 'criar', side_effect=Conflito('x')), self.assertRaisesRegex(LimiteExcedido, 'disputam'):
            self.l.consultar('SELECT 1')
        self.assertEqual(self.m.jobs, {})


class PedidosAoBigQuery(unittest.TestCase):
    """Confere o que a biblioteca oficial enviaria ao Google."""

    def setUp(self):
        from google.auth.credentials import AnonymousCredentials
        from google.cloud import bigquery
        c = bigquery.Client('hubstry-app', AnonymousCredentials()); self.pedidos = []
        def api(**k):
            self.pedidos.append(k); q = k.get('data', {})
            return {'jobReference': q.get('jobReference', {'jobId': 'x', 'projectId': 'hubstry-app', 'location': 'US'}), 'configuration': q.get('configuration', {}), 'status': {'state': 'DONE'},
                    'statistics': {'totalBytesProcessed': '7', 'query': {'totalBytesProcessed': '7', 'totalBytesBilled': '0', 'referencedTables': [{'projectId': 'p', 'datasetId': 'd', 'tableId': 't'}]}}, 'jobComplete': True, 'totalRows': '0', 'schema': {'fields': []}}
        c._connection.api_request = api
        self.m = nuvem.MotorBigQuery(c)

    def test_simulacao(self):
        self.assertEqual(self.m.simular('SELECT 1', None), (7, 1))
        self.assertTrue(self.pedidos[0]['data']['configuration']['dryRun'])

    def test_execucao_leva_teto_etiqueta_e_identificador(self):
        self.m.executar('SELECT @versao', {'versao': C1}, 'alexandria-1', 123)
        d = self.pedidos[0]['data']; q = d['configuration']['query']
        self.assertEqual((q['maximumBytesBilled'], q['useLegacySql'], d['configuration']['labels'], d['jobReference']['jobId'], d['jobReference']['location']), ('123', False, {'projeto': 'alexandria'}, 'alexandria-1', 'US'))
        self.assertEqual(q['defaultDataset'], {'projectId': 'hubstry-app', 'datasetId': 'alexandria'})


@unittest.skipUnless(PACOTE, 'informe a pasta do pacote')
class Publicacao(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        p = mock_aws(); p.start(); self.addCleanup(p.stop)
        self.c = boto3.client('s3', region_name='us-east-1', aws_access_key_id='x', aws_secret_access_key='x')
        self.c.create_bucket(Bucket=nuvem.BALDE_AWS); self.c.put_bucket_versioning(Bucket=nuvem.BALDE_AWS, VersioningConfiguration={'Status': 'Enabled'})
        self.s3, self.gcs = nuvem.BaldeS3(self.c), balde_gcs()
        self.m = MotorFalso(self.gcs)
        self.a = nuvem.Armazem(self.m, Limitador(self.gcs, self.m, lambda: AGORA), v.ler(pacote.ESQUEMA))

    def pacote(self, commit, mudar=None):
        """Mesmo pacote com outro commit e, se pedido, um item a menos em item_paradigma."""
        d = pathlib.Path(self.t.name) / commit
        shutil.copytree(PACOTE, d, dirs_exist_ok=True)
        m = json.loads((d / 'manifesto.json').read_text()); m['commit'] = commit
        if mudar:
            e = self.a.esquema['item_paradigma']; f = d / 'item_paradigma.parquet'
            regs = pacote.ler_parquet(f, e)[:-1]; pacote.gravar_parquet(regs, e, f)
            m['parquet']['tabelas']['item_paradigma'] |= {'linhas': len(regs), 'sha256': pacote.sha256(f), 'sha256_logico': pacote.resumo_logico(regs, e)}
        (d / 'manifesto.json').write_text(v.texto(m), encoding='utf-8')
        return d

    def publicar(self, d):
        with mock.patch('builtins.print'):
            nuvem.publicar(d, self.s3, self.gcs, self.a)

    def linhas(self):
        return self.m.d.execute('SELECT count(*) FROM item_paradigma').fetchone()[0]

    def test_publicar_repetir_trocar_e_voltar(self):
        a, b = self.pacote(C1), self.pacote(C2, True)
        self.publicar(a); n = self.linhas(); jobs = len(self.m.jobs)
        self.assertEqual(self.a.ativa(), (C1, None))
        self.publicar(a)  # repetir não grava de novo: só as três consultas
        self.assertEqual((len(self.m.jobs) - jobs, self.linhas(), self.a.ativa()), (3, n, (C1, None)))
        self.publicar(b)
        self.assertEqual((self.linhas(), self.a.ativa()), (n - 1, (C2, C1)))
        nuvem.voltar(C1, self.gcs, self.a)
        self.assertEqual((self.linhas(), self.a.ativa()), (n, (C1, C2)))

    def test_falha_no_meio_da_carga_mantem_a_versao_anterior(self):
        self.publicar(self.pacote(C1)); n = self.linhas(); b = self.pacote(C2, True)
        def falhar(op, alvo):
            if op == 'carregar' and alvo.endswith('_publicacao'): raise ConnectionError('queda')
        self.m.falhar = falhar
        with self.assertRaises(ConnectionError): self.publicar(b)
        self.assertEqual((self.linhas(), self.a.ativa()), (n, (C1, None)))
        self.m.falhar = lambda *a: None
        self.publicar(b)
        self.assertEqual((self.linhas(), self.a.ativa()), (n - 1, (C2, C1)))

    def test_falha_ao_ativar_mantem_a_anterior(self):
        self.publicar(self.pacote(C1)); b = self.pacote(C2, True); n = self.linhas()
        def falhar(op, alvo):
            if op == 'ativar': raise ConnectionError
        self.m.falhar = falhar
        with self.assertRaises(ConnectionError): self.publicar(b)
        self.assertEqual((self.linhas(), self.a.ativa()), (n, (C1, None)))

    def test_queda_logo_depois_da_troca_devolve_a_anterior_e_permite_repetir(self):
        self.publicar(self.pacote(C1)); n = self.linhas(); b = self.pacote(C2, True)
        def falhar(op, alvo):
            if (op, alvo) == ('ativada', C2): raise ConnectionError('a troca valeu, mas a resposta não chegou')
        self.m.falhar = falhar
        with self.assertRaises(ConnectionError): self.publicar(b)
        self.assertEqual((self.linhas(), self.a.ativa()), (n, (C1, C2)))
        self.m.falhar = lambda *a: None; self.publicar(b)
        self.assertEqual((self.linhas(), self.a.ativa()), (n - 1, (C2, C1)))

    def test_visao_com_problema_impede_a_troca(self):
        self.publicar(self.pacote(C1)); n = self.linhas(); b = self.pacote(C2, True)
        def falhar(op, alvo):
            if (op, alvo) == ('visao', 'relacao'): raise ConnectionError
        self.m.falhar = falhar
        with self.assertRaises(ConnectionError): self.publicar(b)
        self.assertEqual((self.linhas(), self.a.ativa()), (n, (C1, None)))
        self.m.falhar = lambda *a: None; self.m.esq_visao['item'] = [('nome', 'STRING', False)]
        with self.assertRaisesRegex(nuvem.Divergencia, 'visão item'): self.publicar(b)
        self.assertEqual((self.linhas(), self.a.ativa()), (n, (C1, None)))

    def test_primeira_publicacao_prepara_as_visoes_antes_de_ativar(self):
        def falhar(op, alvo):
            if op == 'ativar': self.assertEqual(set(self.m.vis), set(self.a.esquema)); raise ConnectionError
        self.m.falhar = falhar
        with self.assertRaises(ConnectionError): self.publicar(self.pacote(C1))
        self.assertEqual((self.linhas(), self.a.ativa()), (0, (None, None)))

    def test_consulta_errada_devolve_a_versao_anterior(self):
        self.publicar(self.pacote(C1)); b = self.pacote(C2, True)
        with mock.patch.object(nuvem, 'consultar_local', return_value={'itens_por_natureza': [('x', 'y', 1)]}), self.assertRaisesRegex(nuvem.Divergencia, 'consulta'):
            self.publicar(b)
        self.assertEqual(self.a.ativa()[0], C1)

    def test_carga_parcial_e_refeita_e_versao_ativa_nao_e_sobrescrita(self):
        a = self.pacote(C1); self.a.preparar()
        self.m.d.execute(f"INSERT INTO dados_item_paradigma VALUES ('{C1}', 'python', 1, 'sobra')")
        self.publicar(a)
        self.m.d.execute("UPDATE dados_item_paradigma SET valor = 'x' WHERE item_id = 'python'")
        with self.assertRaisesRegex(nuvem.Divergencia, 'em uso'): self.publicar(a)

    def test_nulo_trocado_por_vazio_e_percebido_com_a_mesma_contagem(self):
        a = self.pacote(C1); self.publicar(a); m = nuvem.conferir_pacote(a)
        self.m.d.execute("UPDATE dados_fonte SET organizacao = '' WHERE organizacao IS NULL")
        with self.assertRaisesRegex(nuvem.Divergencia, 'fonte'): self.a.validar(C1, m)

    def test_esquema_diferente_para_antes_de_carregar(self):
        a = self.pacote(C1); self.publicar(a)
        self.m.esq['dados_item'] = self.m.esq['dados_item'][:-1]; antes = len(self.m.jobs)
        with self.assertRaisesRegex(nuvem.Divergencia, 'migração'): self.publicar(self.pacote(C2, True))
        self.assertEqual((len(self.m.jobs), self.a.ativa()[0]), (antes, C1))

    def test_arquivo_alterado_no_destino_ou_no_pacote_reprova(self):
        a = self.pacote(C1)
        self.s3.criar(f'versoes/{C1}/fonte.parquet', b'outro')
        with self.assertRaisesRegex(nuvem.Divergencia, 'S3'): self.publicar(a)
        self.assertEqual(self.s3.ler(f'versoes/{C1}/fonte.parquet')[0], b'outro')  # não troca o que já existe
        self.assertIsNone(self.s3.ler(f'versoes/{C1}/manifesto.json')[0])  # e a versão não conta como completa
        (a / 'item.parquet').write_bytes(b'x')
        with self.assertRaisesRegex(nuvem.Divergencia, 'SHA-256'): nuvem.conferir_pacote(a)
        (a / 'sobra.txt').write_text('')
        with self.assertRaisesRegex(nuvem.Divergencia, 'sobram'): nuvem.conferir_pacote(a)

    def test_limite_estourado_interrompe_sem_ativar(self):
        self.publicar(self.pacote(C1))
        self.m.jobs['fora'] = {'id': 'fora', 'criado': AGORA, 'terminado': True, 'faturado': 50 * GIB, 'teto': None}
        with self.assertRaises(LimiteExcedido): self.publicar(self.pacote(C2, True))
        self.assertEqual(self.a.ativa(), (C1, None))

    def test_retencao_guarda_cinco_a_ativa_e_a_anterior(self):
        self.publicar(self.pacote('0' * 40)); self.publicar(self.pacote('1' * 40, True))
        for i in range(2, 8):  # seis pacotes completos mais novos, ainda não ativados
            for b in (self.s3, self.gcs): b.criar(f'versoes/{str(i) * 40}/manifesto.json', b'{}')
        for b in (self.s3, self.gcs): b.criar('versoes/' + 'f' * 40 + '/item.parquet', b'')  # incompleto
        ordem = {str(i) * 40: i for i in range(8)}
        with mock.patch.object(nuvem, 'versoes_completas', lambda b: sorted({n.split('/')[1] for n in b.listar('versoes/') if n.endswith('manifesto.json')}, key=ordem.get, reverse=True)):
            self.assertEqual(nuvem.limpar((self.s3, self.gcs), self.a), {'2' * 40})
            self.assertEqual(nuvem.limpar((self.s3, self.gcs), self.a), set())
        nuvem.voltar('0' * 40, self.gcs, self.a)
        # O que foi apagado no S3 continua lá como versão interna
        self.assertTrue(any(x['Key'].startswith('versoes/' + '2' * 40) for x in self.c.list_object_versions(Bucket=nuvem.BALDE_AWS)['Versions']))

    def test_ordem_das_versoes_segue_a_chegada_do_manifesto(self):
        for x in (C2, C1): self.gcs.criar(f'versoes/{x}/manifesto.json', b'{}')
        self.assertEqual(nuvem.versoes_completas(self.gcs), [C1, C2])

    def test_consultas_iguais_no_parquet_e_nas_visoes(self):
        self.publicar(self.pacote(C1))
        self.assertEqual(len(nuvem.consultar_local(PACOTE, self.a.esquema)), 3)


if __name__ == '__main__':
    unittest.main()
