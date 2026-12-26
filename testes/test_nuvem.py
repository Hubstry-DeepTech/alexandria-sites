"""Envio, carga, ativação e limites, com nuvens simuladas. Não usa credencial nem acessa a internet.

O S3 e o Glue são simulados pelo moto e o Cloud Storage, pelo fake-gcs-server (se STORAGE_EMULATOR_HOST estiver definido;
senão, por um balde em memória). O BigQuery e o Athena são imitados sobre o DuckDB: prova a lógica daqui, não o
comportamento dos serviços. O SQL do Athena roda também num Trino de verdade, em testes/trino.sh.
Uso: test_nuvem.py PASTA_DO_PACOTE
"""
import datetime, json, os, pathlib, re, shutil, sys, tempfile, threading, unittest, uuid
from unittest import mock
sys.path[:0] = [str(pathlib.Path(__file__).parent.parent / p) for p in ('ferramentas', 'infra/tofu')]
import boto3, duckdb
from moto import mock_aws
import limites, nuvem, pacote, validar as v
from limites import ATHENA, GB, GIB, MIB, Conflito, LimiteExcedido, Limitador, RegistroPerdido

PACOTE = pathlib.Path(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else None
AGORA = datetime.datetime(2027, 1, 15, 12, tzinfo=datetime.timezone.utc)
C1, C2 = 'a' * 40, 'b' * 40
RASCUNHO = tempfile.TemporaryDirectory()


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

    def trocar(self, nome, dados):
        self.o.pop(nome, None); self.criar(nome, dados)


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
        self.d.execute(f'CREATE OR REPLACE VIEW {nome} AS ' + sql.replace(f'`{nuvem.PROJETO}.alexandria.', '`').replace('`', '"'))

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
        self.d.execute(f'DROP TABLE IF EXISTS {tabela}'); self.esq.pop(tabela, None)

    def tabelas(self):
        return [r[0] for r in self.d.execute("SELECT table_name FROM duckdb_tables() WHERE table_name <> 'versao'").fetchall()]


class MotorAthenaFalso:
    """Imita o que nuvem.py usa do Athena: lê os arquivos que estão no balde na hora da consulta."""

    def __init__(self, balde):
        self.d, self.balde, self.jobs, self.tab, self.vis, self.pasta = duckdb.connect(), balde, {}, {}, {}, tempfile.mkdtemp(dir=RASCUNHO.name)
        self.d.execute('CREATE MACRO json_format(j) AS j::VARCHAR')
        self.falhar, self.lido = lambda op, alvo: None, 10 * 10**6

    def colunas(self, t): return self.vis[t][0] if t in self.vis else [(n, 'STRING' if x == 'TIMESTAMP' else x) for n, x in self.tab[t][0]] if t in self.tab else None
    def local(self, t): return f's3://{self.balde.nome}/{self.tab[t][1]}' if t in self.tab else None
    def criar_tabela(self, t, colunas, pasta, parquet=True): self.tab[t] = (colunas, pasta, parquet)

    def definir_visao(self, nome, sql):
        self.falhar('visao', nome); self.vis[nome] = (self.tab[f'dados_{nome}'][0][1:], sql)

    def simular(self, sql, parametros): return ATHENA.por_consulta, None

    def executar(self, sql, parametros, job, teto):
        self.falhar('executar', sql)
        for t, (colunas, pasta, parquet) in self.tab.items():
            nomes = sorted(self.balde.listar(pasta)); arqs = []
            for n in nomes:
                f = pathlib.Path(self.pasta, n.replace('/', '_')); f.write_bytes(self.balde.ler(n)[0]); arqs.append(str(f))
            tipos = pacote.DUCKDB | {'TIMESTAMP': 'VARCHAR'}
            fonte = f"read_parquet({arqs})" if parquet else f"read_json({arqs}, format='newline_delimited', columns={ {n: tipos[x] for n, x in colunas} })"
            self.d.execute(f'CREATE OR REPLACE VIEW {t} AS ' + (f'SELECT * FROM {fonte}' if arqs else 'SELECT ' + ', '.join(f'NULL::{tipos[x]} AS "{n}"' for n, x in colunas) + ' WHERE false'))
        for t, (_, consulta) in self.vis.items(): self.d.execute(f'CREATE OR REPLACE VIEW "{t}" AS {consulta}')
        self.jobs[job] = {'id': job, 'criado': AGORA, 'terminado': True, 'faturado': self.lido, 'teto': teto}
        return self.d.execute(sql).fetchall()

    def jobs_desde(self, inicio): return [dict(j) for j in self.jobs.values() if j['criado'] >= inicio]
    def existe(self, job): return job in self.jobs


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
        try:
            with self.assertRaises(RegistroPerdido):
                self.l._reservar('nova', 20 * GIB)
        finally:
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

    def test_reserva_orfa_conta_ate_chegar_o_job(self):
        def cair(op, alvo): raise ConnectionError
        self.m.falhar = cair
        with self.assertRaises(ConnectionError): self.l.consultar('SELECT 1')
        (e,) = self.registro()['jobs'].values(); self.assertIsNone(e['faturado'])
        self.m.falhar = lambda *a: None; self.agora += datetime.timedelta(minutes=61)
        i, = self.registro()['jobs']
        self.l.consultar('SELECT 1')
        self.assertIsNone(self.registro()['jobs'][i]['faturado'])
        self.assertEqual(self.l.consumo(self.registro(), '2027-01-15')[0], 20*MIB)
        self.m.jobs[i] = dict(id=i, criado=AGORA, terminado=True, faturado=10*MIB, teto=10*MIB)
        self.l.consultar('SELECT 1')
        self.assertEqual(self.registro()['jobs'][i]['faturado'], 10*MIB)

    def test_perda_da_cauda_mesmo_sem_job(self):
        self.l._reservar('a', GIB)
        self.l._reservar('b', GIB)
        self.b.apagar(max(self.b.listar('controle/2027-01/')))
        with self.assertRaises(RegistroPerdido):
            self.l.consultar('SELECT 1')
        self.assertFalse(self.m.jobs)

    def test_exclusao_de_todo_prefixo_controle(self):
        self.l._reservar('a', GIB)
        for n in self.b.listar('controle/'):
            self.b.apagar(n)
        with self.assertRaises(RegistroPerdido):
            self.l.consultar('SELECT 1')

    def test_sem_faturamento_nao_vira_zero(self):
        self.usado(None)
        self.l.consultar('SELECT 1')
        self.assertEqual(self.l.consumo(self.registro(), '2027-01-15')[0], 20*GIB + 10*MIB)

    def test_quarenta_dias_e_mes_sem_atividade(self):
        self.l._reservar('incerta', GIB)
        self.agora += datetime.timedelta(days=40)
        self.l._reservar('segunda', GIB)
        self.agora += datetime.timedelta(days=70)
        self.l._reservar('terceira', GIB)
        r, _ = self.l._ultimo('2027-05')
        self.assertEqual(self.l.consumo(r, '2027-05-05'), (3*GIB, 3*GIB))
        self.assertIn('incerta', self.registro()['jobs'])

    def test_estados_e_metrica_tardia(self):
        self.l._reservar('x', GIB)
        self.m.jobs['x'] = dict(id='x', criado=AGORA, terminado=False, faturado=None, teto=GIB)
        self.l._reservar('y', GIB)
        self.assertEqual(self.registro()['jobs']['x']['estado'], 'em_andamento')
        self.m.jobs['x']['terminado'] = True
        self.l._reservar('z', GIB)
        self.assertEqual(self.registro()['jobs']['x']['estado'], 'sem_metrica')
        self.assertEqual(self.l.consumo(self.registro(), '2027-01-15')[0], 3*GIB)
        self.m.jobs['x']['faturado'] = 11*MIB
        self.l._atualizar(lambda *_: None)
        self.assertEqual(self.l.consumo(self.registro(), '2027-01-15')[0], 2*GIB + 11*MIB)

    def test_orfas_esgotam_margem_sem_apagar_historico(self):
        for i in range(5): self.l._reservar(str(i), 10*GIB)
        self.agora += datetime.timedelta(days=40)
        with self.assertRaises(LimiteExcedido): self.l._reservar('nova', MIB)
        self.assertEqual(len(self.registro()['jobs']), 5)

    def test_encerramento_vence_envio_atrasado_e_reciproca(self):
        import concurrent.futures
        pronto, retomar = threading.Event(), threading.Event()
        original = self.l._confirmar
        def pausa(job):
            pronto.set()
            self.assertTrue(retomar.wait(10))
            original(job)
        with mock.patch.object(self.l, '_confirmar', pausa), concurrent.futures.ThreadPoolExecutor(1) as pool:
            futuro = pool.submit(self.l.consultar, 'SELECT 1')
            try:
                self.assertTrue(pronto.wait(10))
                job, = self.registro()['jobs']
                self.l.impedir_envio(job, 'decisão auditada')
            finally:
                retomar.set()
            with self.assertRaises(Conflito): futuro.result()
        self.assertFalse(self.m.jobs)
        self.assertEqual(self.registro()['jobs'][job]['estado'], 'interditada')
        self.l._reservar('outro', GIB); self.l._confirmar('outro')
        with self.assertRaises(Conflito): self.l.impedir_envio('outro', 'não pode liberar')

    def test_selo_intermediario_ausente(self):
        self.l.consultar('SELECT 1')
        self.b.apagar('selos/2027-01/00000001')
        with self.assertRaises(RegistroPerdido): self.l.consultar('SELECT 1')

    def test_outro_leitor_termina_selo_sem_duplicar_reserva(self):
        original = self.b.criar
        def criar(nome, dados):
            if nome == 'selos/2027-01/00000001':
                original(nome, dados)  # concorrente completou a testemunha
            original(nome, dados)
        with mock.patch.object(self.b, 'criar', criar):
            self.l._reservar('a', GIB)
        self.assertEqual(len(self.registro()['jobs']), 1)

    def test_corrida_entre_leitura_e_criacao_da_porta(self):
        original = self.b.criar
        def criar(nome, dados):
            if dados == b'enviar':
                self.l.impedir_envio(nome.split('/')[-1], 'fechar antes de enviar')
            original(nome, dados)
        with mock.patch.object(self.b, 'criar', criar), self.assertRaises(Conflito):
            self.l.consultar('SELECT 1')
        self.assertFalse(self.m.jobs)

    def test_metrica_tardia_mes_seguinte_preserva_historico(self):
        self.l._reservar('x', GIB)
        self.m.jobs['x'] = dict(id='x', criado=AGORA, terminado=True, faturado=None, teto=GIB)
        self.agora += datetime.timedelta(days=40)
        self.l._reservar('y', GIB)
        r = self.l._ultimo('2027-02')[0]
        self.assertEqual(self.l.consumo(r, '2027-02-24'), (2*GIB, 2*GIB))
        self.m.jobs['x']['faturado'] = 11*MIB
        self.l._atualizar(lambda *_: None)
        r = self.l._ultimo('2027-02')[0]
        self.assertEqual(r['jobs']['x']['faturado'], 11*MIB)
        self.assertEqual(self.l.consumo(r, '2027-02-24'), (GIB, GIB))
        self.assertIsNone(self.registro()['jobs']['x']['faturado'])

    def test_virada_reserva_pendente_conta_no_novo_mes(self):
        self.agora = AGORA.replace(day=31, hour=23, minute=59)
        self.l._reservar('a', 20 * GIB)
        self.l._reservar('b', 20 * GIB)
        self.agora += datetime.timedelta(minutes=2)
        with self.assertRaises(LimiteExcedido):
            self.l._reservar('c', 20 * GIB)

    def test_mudanca_de_dia_nao_libera_pendentes(self):
        self.agora = AGORA.replace(hour=23, minute=59)
        self.l._reservar('a', 20 * GIB)
        self.l._reservar('b', 20 * GIB)
        self.agora += datetime.timedelta(minutes=2)
        with self.assertRaises(LimiteExcedido):
            self.l._reservar('c', 20 * GIB)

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
        c = bigquery.Client('innate-gizmo-464917-m6', AnonymousCredentials()); self.pedidos = []
        def api(**k):
            self.pedidos.append(k); q = k.get('data', {})
            return {'jobReference': q.get('jobReference', {'jobId': 'x', 'projectId': 'innate-gizmo-464917-m6', 'location': 'US'}), 'configuration': q.get('configuration', {}), 'status': {'state': 'DONE'},
                    'statistics': {'totalBytesProcessed': '7', 'query': {'totalBytesProcessed': '7', 'totalBytesBilled': '0', 'referencedTables': [{'projectId': 'p', 'datasetId': 'd', 'tableId': 't'}]}}, 'jobComplete': True, 'totalRows': '0', 'schema': {'fields': []}}
        c._connection.api_request = api
        self.m = nuvem.MotorBigQuery(c)

    def test_simulacao(self):
        self.assertEqual(self.m.simular('SELECT 1', None), (7, 1))
        self.assertTrue(self.pedidos[0]['data']['configuration']['dryRun'])

    def test_faturamento_ausente_nao_e_zero(self):
        j = mock.Mock(job_type='query', parent_job_id=None, dry_run=False, job_id='x',
                      created=AGORA, state='DONE', total_bytes_billed=None, maximum_bytes_billed=GIB)
        with mock.patch.object(self.m.c, 'list_jobs', return_value=[j]):
            self.assertIsNone(next(self.m.jobs_desde(AGORA))['faturado'])

    def test_execucao_leva_teto_etiqueta_e_identificador(self):
        self.m.executar('SELECT @versao', {'versao': C1}, 'alexandria-1', 123)
        d = self.pedidos[0]['data']; q = d['configuration']['query']
        self.assertEqual((q['maximumBytesBilled'], q['useLegacySql'], d['configuration']['labels'], d['jobReference']['jobId'], d['jobReference']['location']), ('123', False, {'projeto': 'alexandria'}, 'alexandria-1', 'US'))
        self.assertEqual(q['defaultDataset'], {'projectId': 'innate-gizmo-464917-m6', 'datasetId': 'alexandria'})


class LimitesDoAthena(unittest.TestCase):
    def setUp(self):
        self.b, self.agora = BaldeMemoria(), AGORA; self.b.nome = 'x'
        self.m = MotorAthenaFalso(self.b); self.l = self.limitador()

    def limitador(self): return Limitador(self.b, self.m, lambda: self.agora, limites=ATHENA, tentativas=200)

    def test_reserva_o_teto_e_registra_o_que_foi_lido(self):
        self.l.consultar('SELECT 1')
        nomes = sorted(self.b.listar('controle/2027-01/'))
        primeiro, ultimo = (list(json.loads(self.b.ler(n)[0])['jobs'].values())[0] for n in (nomes[0], nomes[-1]))
        self.assertEqual((primeiro['reservado'], primeiro['faturado'], ultimo['faturado']), (GB, None, 10 * 10**6))

    def test_limite_mensal_de_50_gb(self):
        self.m.lido = GB
        for _ in range(50): self.l.consultar('SELECT 1')
        with self.assertRaises(LimiteExcedido): self.l.consultar('SELECT 1')
        self.assertEqual(len(self.m.jobs), 50)
        self.agora = datetime.datetime(2027, 2, 1, tzinfo=datetime.timezone.utc); self.l.consultar('SELECT 1')

    def test_consultas_simultaneas_nao_passam_do_mes(self):
        self.m.lido = GB; self.b.criar('controle/2027-01/00000001.json', b'{"mes": "2027-01", "jobs": {}}')
        for i in range(45): self.m.jobs[f'f{i}'] = {'id': f'f{i}', 'criado': AGORA, 'terminado': True, 'faturado': GB, 'teto': GB}
        trava, original, fora, erros, largada = threading.Lock(), self.m.executar, [], [], threading.Barrier(12)
        def um_por_vez(*a):
            with trava: return original(*a)
        self.m.executar = um_por_vez
        def uma():
            l = self.limitador(); largada.wait()
            try: l.consultar('SELECT 1')
            except LimiteExcedido: fora.append(1)
            except Exception as e: erros.append(e)
        ts = [threading.Thread(target=uma) for _ in range(12)]; [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual((erros, len(fora), len(self.m.jobs)), ([], 7, 50))

    def test_consulta_feita_por_fora_no_mesmo_grupo_conta(self):
        self.l.consultar('SELECT 1')
        for i in range(50): self.m.jobs[f'f{i}'] = {'id': f'f{i}', 'criado': AGORA, 'terminado': True, 'faturado': GB, 'teto': GB}
        with self.assertRaises(LimiteExcedido): self.l.consultar('SELECT 1')


class PedidosAoAthena(unittest.TestCase):
    """O cliente oficial confere cada pedido contra a definição do serviço."""
    CEDO = AGORA - datetime.timedelta(days=1)

    def setUp(self):
        from botocore.stub import ANY, Stubber
        k = dict(region_name='us-east-1', aws_access_key_id='x', aws_secret_access_key='x')
        self.c, self.any = boto3.client('athena', **k), ANY
        self.st = Stubber(self.c); self.st.activate(); self.addCleanup(self.st.deactivate)
        self.m = nuvem.MotorAthena(self.c, None, espera=0)

    @staticmethod
    def execucao(estado, lido=0, sql='SELECT 1', tipo='DML', i='e1'):
        return {'QueryExecutionId': i, 'Query': sql, 'StatementType': tipo, 'Status': {'State': estado, 'SubmissionDateTime': AGORA}, 'Statistics': {'DataScannedInBytes': lido}}

    def enviar(self, *estados):
        job = 'alexandria-' + 'a' * 32
        self.st.add_response('start_query_execution', {'QueryExecutionId': 'e1'}, {'QueryString': f'/* {job} */ SELECT 1', 'WorkGroup': 'alexandria', 'ClientRequestToken': job,
                             'QueryExecutionContext': {'Catalog': 'AwsDataCatalog', 'Database': 'alexandria'}})
        for e in estados: self.st.add_response('get_query_execution', {'QueryExecution': self.execucao(e, 12_300_001, f'/* {job} */ SELECT 1')}, {'QueryExecutionId': 'e1'})
        return job

    def listar(self, execucoes):
        self.st.add_response('list_query_executions', {'QueryExecutionIds': [e['QueryExecutionId'] for e in execucoes]}, {'WorkGroup': 'alexandria'})

    def test_execucao_tipos_e_consumo(self):
        job = self.enviar('QUEUED', 'RUNNING', 'SUCCEEDED')
        celula = lambda x: {} if x is None else {'VarCharValue': x}
        self.st.add_response('get_query_results', {'ResultSet': {'ResultSetMetadata': {'ColumnInfo': [{'Name': n, 'Type': t} for n, t in (('a', 'bigint'), ('b', 'varchar'), ('c', 'boolean'), ('d', 'varchar'))]},
                             'Rows': [{'Data': [celula(x) for x in l]} for l in (('a', 'b', 'c', 'd'), ('7', '', 'true', None))]}}, {'QueryExecutionId': 'e1'})
        self.assertEqual(self.m.executar('SELECT 1', None, job, GB), [(7, '', True, None)])
        self.listar([self.execucao('SUCCEEDED')])  # já conhecida: não pede os detalhes de novo
        self.assertEqual(self.m.jobs_desde(self.CEDO), [{'id': job, 'criado': AGORA, 'terminado': True, 'faturado': 13 * 10**6, 'teto': GB}])
        self.st.assert_no_pending_responses()

    def test_interrupcao_cancela_a_consulta(self):
        job = self.enviar('RUNNING'); self.st.add_response('stop_query_execution', {}, {'QueryExecutionId': 'e1'})
        with mock.patch.object(nuvem.time, 'sleep', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt): self.m.executar('SELECT 1', None, job, GB)
        self.st.assert_no_pending_responses()

    def test_cancelada_por_teto_falha_e_conta(self):
        job = self.enviar('CANCELLED')
        with self.assertRaisesRegex(RuntimeError, 'CANCELLED'): self.m.executar('SELECT 1', None, job, GB)
        self.listar([self.execucao('CANCELLED')]); self.assertEqual(self.m.jobs_desde(self.CEDO)[0]['faturado'], 13 * 10**6)

    def test_o_que_conta_no_consumo(self):
        casos = [('SUCCEEDED', 0, 'DML', 10 * 10**6), ('SUCCEEDED', 25_000_000, 'DML', 25 * 10**6), ('CANCELLED', 3, 'DML', 10 * 10**6), ('FAILED', 0, 'DML', 0), ('SUCCEEDED', 0, 'DDL', 0)]
        for estado, lido, tipo, espera in casos: self.assertEqual(self.m._resumo(self.execucao(estado, lido, tipo=tipo))['faturado'], espera, (estado, tipo))
        andando = self.m._resumo(self.execucao('RUNNING')); self.assertEqual((andando['terminado'], andando['teto']), (False, GB))

    def test_sem_estatistica_final_e_sem_comentario(self):
        for estado in ('CANCELLED', 'FAILED', 'SUCCEEDED'):
            with self.subTest(estado=estado):
                e = self.execucao(estado)
                del e['Statistics']
                self.assertIsNone(self.m._resumo(e)['faturado'])
        job = 'alexandria-' + 'e' * 32
        self.m.vinculos['e1'] = job
        self.assertEqual(self.m._resumo(self.execucao('SUCCEEDED'))['id'], job)

    def test_athena_rele_final_sem_metrica(self):
        e = self.execucao('CANCELLED')
        del e['Statistics']
        self.listar([e]); self.st.add_response('batch_get_query_execution', {'QueryExecutions':[e]})
        self.assertIsNone(self.m.jobs_desde(self.CEDO)[0]['faturado'])
        e = self.execucao('CANCELLED', 15_000_000)
        self.listar([e]); self.st.add_response('batch_get_query_execution', {'QueryExecutions':[e]})
        self.assertEqual(self.m.jobs_desde(self.CEDO)[0]['faturado'], 15_000_000)

    def test_athena_incerteza_consome_teto_mas_deixa_margem(self):
        for estado in ('CANCELLED','FAILED'):
            with self.subTest(estado=estado):
                self.m.vistas.clear()
                b = BaldeMemoria()
                agora = AGORA
                l = Limitador(b, self.m, lambda: agora, limites=ATHENA)
                with mock.patch.object(self.m, 'jobs_desde', return_value=[]):
                    l._reservar('e1', GB)
                agora += datetime.timedelta(days=40)
                e = self.execucao(estado)
                del e['Statistics']
                self.listar([e]); self.st.add_response('batch_get_query_execution', {'QueryExecutions':[e]})
                l._reservar('independente', GB)
                r = l._ultimo('2027-02')[0]
                self.assertEqual(r['jobs']['e1']['estado'], 'sem_metrica')
                self.assertEqual(l.consumo(r, '2027-02-24'), (2*GB, 2*GB))
                e = self.execucao(estado, 12_300_001)
                self.listar([e]); self.st.add_response('batch_get_query_execution', {'QueryExecutions':[e]})
                l._atualizar(lambda *_: None)
                r = l._ultimo('2027-02')[0]
                self.assertEqual(r['jobs']['e1']['faturado'], 13_000_000)
                self.assertEqual(l.consumo(r, '2027-02-24'), (GB, GB))

    def test_vinculo_duplo_bloqueia(self):
        self.m.registro = BaldeMemoria()
        for i in ('a','b'): self.m.registro.criar('controle/execucoes/'+i+'/mesmo', b'1')
        with mock.patch.object(self.m, '_execucoes', return_value=[]), self.assertRaises(RegistroPerdido):
            self.m.jobs_desde(self.CEDO)

    def test_lote_incompleto_sem_lista_de_erros(self):
        self.listar([self.execucao('SUCCEEDED')])
        self.st.add_response('batch_get_query_execution', {'QueryExecutions': []})
        with self.assertRaises(RuntimeError):
            self.m.jobs_desde(self.CEDO)

    def test_definicoes_no_catalogo(self):
        from botocore.stub import Stubber
        g = boto3.client('glue', region_name='us-east-1', aws_access_key_id='x', aws_secret_access_key='x'); st = Stubber(g); m = nuvem.MotorAthena(None, g)
        qual, cs = {'DatabaseName': 'alexandria', 'Name': 'dados_x'}, [('versao', 'STRING'), ('n', 'INT64'), ('b', 'BOOL'), ('d', 'DATE')]
        colunas = [{'Name': n, 'Type': t} for n, t in (('versao', 'string'), ('n', 'bigint'), ('b', 'boolean'), ('d', 'date'))]
        base = 'org.apache.hadoop.hive.ql.io.parquet.'
        st.add_client_error('get_table', 'EntityNotFoundException', expected_params=qual)
        pedido = {'DatabaseName': 'alexandria', 'TableInput': {'Name': 'dados_x', 'TableType': 'EXTERNAL_TABLE', 'Parameters': {'EXTERNAL': 'TRUE', 'classification': 'parquet'}, 'StorageDescriptor': {
            'Columns': colunas, 'Location': 's3://hubstry-alexandria-dados/athena/dados/x/', 'InputFormat': base + 'MapredParquetInputFormat', 'OutputFormat': base + 'MapredParquetOutputFormat',
            'SerdeInfo': {'SerializationLibrary': base + 'serde.ParquetHiveSerDe'}}}}
        st.add_response('create_table', {}, pedido); st.add_client_error('create_table', 'AlreadyExistsException', expected_params=pedido)
        st.add_response('get_table', {'Table': {'Name': 'dados_x', 'StorageDescriptor': {'Columns': colunas}}}, qual)
        with st:
            self.assertIsNone(m.colunas('dados_x'))
            for _ in range(2): m.criar_tabela('dados_x', cs, 'athena/dados/x/')  # repetir não falha
            self.assertEqual(m.colunas('dados_x'), cs); st.assert_no_pending_responses()

    @mock_aws
    def test_objeto_ausente_sem_permissao_de_listar_tudo(self):
        """O S3 responde "acesso negado" para o que não existe; e um negado de verdade não pode virar ausência."""
        from botocore.exceptions import ClientError
        c = boto3.client('s3', region_name='us-east-1', aws_access_key_id='x', aws_secret_access_key='x'); c.create_bucket(Bucket=nuvem.BALDE_AWS); b = nuvem.BaldeS3(c)
        negar = ClientError({'Error': {'Code': 'AccessDenied'}}, 'GetObject'); b.trocar('athena/ativa/versao.json', b'1')
        with mock.patch.object(c, 'get_object', side_effect=negar):
            self.assertEqual(b.ler('athena/ativa/outro.json'), (None, None))
            with self.assertRaises(ClientError): b.ler('athena/ativa/versao.json')

    def test_execucao_sem_resposta_impede_a_conferencia(self):
        self.listar([self.execucao('RUNNING')])
        self.st.add_response('batch_get_query_execution', {'QueryExecutions': [], 'UnprocessedQueryExecutionIds': [{'QueryExecutionId': 'e1'}]}, {'QueryExecutionIds': ['e1']})
        with self.assertRaisesRegex(RuntimeError, 'consumo'): self.m.jobs_desde(self.CEDO)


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
        self.ma = MotorAthenaFalso(self.s3)
        self.at = nuvem.ArmazemAthena(self.ma, Limitador(self.s3, self.ma, lambda: AGORA, limites=ATHENA), self.a.esquema, self.s3)
        self.baldes, self.armazens = (self.s3, self.gcs), (self.a, self.at)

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
            nuvem.publicar(d, self.baldes, self.armazens)

    def linhas(self):
        return self.m.d.execute('SELECT count(*) FROM item_paradigma').fetchone()[0]

    def test_publicar_repetir_trocar_e_voltar(self):
        a, b = self.pacote(C1), self.pacote(C2, True)
        self.publicar(a); n = self.linhas(); jobs = len(self.m.jobs)
        self.assertEqual(self.a.ativa(), (C1, None))
        self.publicar(a)  # repetir não grava de novo: três consultas da conferência inicial e três da final
        self.assertEqual((len(self.m.jobs) - jobs, self.linhas(), self.a.ativa()), (6, n, (C1, None)))
        self.publicar(b)
        self.assertEqual((self.linhas(), self.a.ativa()), (n - 1, (C2, C1)))
        nuvem.voltar(C1, self.baldes, self.armazens)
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
        self.assertEqual((len(self.m.jobs) - antes, self.a.ativa()[0], self.at.ativa()[0]), (3, C1, C1))  # só a conferência inicial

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
            self.assertEqual(nuvem.limpar(self.baldes, self.armazens), {'2' * 40})
            self.assertEqual(nuvem.limpar(self.baldes, self.armazens), set())
        nuvem.voltar('0' * 40, self.baldes, self.armazens)
        # O que foi apagado no S3 continua lá como versão interna
        self.assertTrue(any(x['Key'].startswith('versoes/' + '2' * 40) for x in self.c.list_object_versions(Bucket=nuvem.BALDE_AWS)['Versions']))

    def test_ordem_das_versoes_segue_a_chegada_do_manifesto(self):
        for x in (C2, C1): self.gcs.criar(f'versoes/{x}/manifesto.json', b'{}')
        self.assertEqual(nuvem.versoes_completas(self.gcs), [C1, C2])

    def test_consultas_iguais_no_parquet_e_nas_visoes(self):
        self.publicar(self.pacote(C1))
        self.assertEqual(len(nuvem.consultar_local(PACOTE, self.a.esquema)), 3)


class Morte(BaseException):
    """O GitHub Actions caiu: nenhum tratamento de erro chega a rodar e nada mais responde."""


class Vida:
    """Conta as gravações e mata a execução antes ou logo depois da de número k."""

    def __init__(self, k=None, depois=False): self.k, self.depois, self.n, self.morta = k, depois, 0, False

    def gravar(self, f, *a, **k):
        if self.morta: raise Morte
        self.n += 1; agora = self.n == self.k
        if agora and not self.depois: self.morta = True; raise Morte
        r = f(*a, **k)
        if agora: self.morta = True; raise Morte
        return r


class Mortal:
    GRAVAM = {'criar', 'apagar', 'trocar', 'executar', 'criar_tabela', 'definir_visao', 'carregar_parquet', 'gravar_linha', 'apagar_tabela'}

    def __init__(self, alvo, vida): self.__dict__.update(alvo=alvo, vida=vida)

    def __getattr__(self, nome):
        x = getattr(self.alvo, nome)
        if nome in self.GRAVAM: return lambda *a, **k: self.vida.gravar(x, *a, **k)
        if self.vida.morta: raise Morte
        return x


@unittest.skipUnless(PACOTE, 'informe a pasta do pacote')
class Interrupcao(unittest.TestCase):
    """A execução cai em cada gravação possível; a seguinte precisa reconhecer e consertar, sem ajuda da que caiu."""
    TABELAS = ('item', 'evento', 'afirmacao', 'evidencia', 'fonte', 'item_paradigma')

    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        completo = v.ler(pacote.ESQUEMA); self.esquema = {t: completo[t] for t in self.TABELAS}
        self.p = {c: self.pacote(c, i) for i, c in enumerate((C1, C2, 'c' * 40))}

    def pacote(self, commit, menos):
        """Pacote reduzido às tabelas usadas nas consultas; cada commit tem menos itens, para os resultados diferirem."""
        d = pathlib.Path(self.t.name) / commit; d.mkdir(); m = json.loads((PACOTE / 'manifesto.json').read_text())
        m |= {'commit': commit}; m['parquet']['tabelas'] = {t: x for t, x in m['parquet']['tabelas'].items() if t in self.TABELAS}
        for t, x in m['parquet']['tabelas'].items():
            regs = pacote.ler_parquet(PACOTE / x['arquivo'], self.esquema[t]); regs = regs[:len(regs) - menos] if t in ('item', 'evento') else regs
            pacote.gravar_parquet(regs, self.esquema[t], d / x['arquivo'])
            x |= {'linhas': len(regs), 'sha256': pacote.sha256(d / x['arquivo']), 'sha256_logico': pacote.resumo_logico(regs, self.esquema[t])}
        (d / 'manifesto.json').write_text(v.texto(m), encoding='utf-8')
        return d

    def nuvens(self):
        s3, gcs = BaldeMemoria(), BaldeMemoria(); s3.nome = 's3'
        return s3, gcs, MotorFalso(gcs), MotorAthenaFalso(s3)

    def execucao(self, nuvens, vida=None):
        """Objetos novos sobre as mesmas nuvens, como numa execução nova do GitHub Actions."""
        s3, gcs, bq, ath = (Mortal(x, vida) for x in nuvens) if vida else nuvens
        return (s3, gcs), (nuvem.Armazem(bq, Limitador(gcs, bq, lambda: AGORA), self.esquema), nuvem.ArmazemAthena(ath, Limitador(s3, ath, lambda: AGORA, limites=ATHENA), self.esquema, s3))

    def rodar(self, nuvens, acao, *a, vida=None):
        baldes, armazens = self.execucao(nuvens, vida)
        with mock.patch('builtins.print'), mock.patch.object(nuvem, 'datetime', RELOGIO):
            try: return getattr(nuvem, acao)(*a, baldes, armazens)
            except Morte: return 'morreu'

    def situacao(self, nuvens):
        baldes, (bq, at) = self.execucao(nuvens)
        return bq.ativa()[0], at.ativa()[0]

    def certas(self, nuvens, versao):
        """As duas nuvens na versão pedida e respondendo igual ao pacote dela."""
        baldes, armazens = self.execucao(nuvens); self.assertEqual(self.situacao(nuvens), (versao, versao))
        gabarito = nuvem.consultar_local(self.p[versao], self.esquema)
        for a in armazens: a.conferir_consultas(gabarito)

    def test_queda_em_cada_gravacao_da_publicacao(self):
        def pronto():
            n = self.nuvens(); self.rodar(n, 'publicar', self.p[C1]); return n
        conta = Vida(); self.rodar(pronto(), 'publicar', self.p[C2], vida=conta)
        divididas = 0
        for k in range(1, conta.n + 1):
            for depois in (False, True):
                with self.subTest(gravacao=k, depois=depois):
                    n = pronto(); self.assertEqual(self.rodar(n, 'publicar', self.p[C2], vida=Vida(k, depois)), 'morreu')
                    antes = self.situacao(n); divididas += antes[0] != antes[1]
                    with mock.patch.object(sys.modules[__name__], 'AGORA', AGORA + datetime.timedelta(hours=2)):
                        feito = self.rodar(n, 'reconciliar'); atual = self.situacao(n)
                        self.assertEqual(bool(feito), antes[0] != antes[1]); self.assertIn(atual[0], (C1, C2)); self.certas(n, atual[0])
                        self.rodar(n, 'publicar', self.p['c' * 40]); self.certas(n, 'c' * 40)
                    self.assertEqual([t for t in n[2].tabelas() if t.startswith('carga_')], [])
        self.assertGreater(divididas, 0)
        print(f'\nInterrupção: {2 * conta.n} quedas simuladas em {conta.n} gravações; em {divididas}, só uma nuvem tinha trocado', file=sys.stderr)

    def test_queda_na_primeira_publicacao(self):
        conta = Vida(); self.rodar(self.nuvens(), 'publicar', self.p[C1], vida=conta)
        for k in range(1, conta.n + 1):
            with self.subTest(gravacao=k):
                n = self.nuvens(); self.rodar(n, 'publicar', self.p[C1], vida=Vida(k, True))
                with mock.patch.object(sys.modules[__name__], 'AGORA', AGORA + datetime.timedelta(hours=2)):
                    self.rodar(n, 'reconciliar'); a, b = self.situacao(n); self.assertEqual(a, b)
                    self.rodar(n, 'publicar', self.p[C2]); self.certas(n, C2)
        print(f'Primeira publicação: {conta.n} quedas depois de gravar; retomada +2h', file=sys.stderr)

    def dividida(self):
        """BigQuery em C2, Athena em C1."""
        n = self.nuvens(); self.rodar(n, 'publicar', self.p[C1])
        with mock.patch.object(nuvem.ArmazemAthena, 'trocar', side_effect=Morte): self.assertEqual(self.rodar(n, 'publicar', self.p[C2]), 'morreu')
        self.assertEqual(self.situacao(n), (C2, C1)); return n

    def test_queda_durante_a_propria_reconciliacao(self):
        conta = Vida(); self.rodar(self.dividida(), 'reconciliar', vida=conta)
        for k in range(1, conta.n + 1):
            with self.subTest(gravacao=k):
                n = self.dividida(); self.rodar(n, 'reconciliar', vida=Vida(k, True))
                with mock.patch.object(sys.modules[__name__], 'AGORA', AGORA + datetime.timedelta(hours=2)):
                    self.rodar(n, 'reconciliar'); self.certas(n, C2)
        print(f'Reconciliação: {conta.n} quedas depois de gravar; retomada +2h', file=sys.stderr)

    def test_nova_versao_estragada_faz_todas_voltarem(self):
        n = self.dividida(); n[2].d.execute(f"UPDATE dados_item SET natureza = 'x' WHERE versao = '{C2}'")
        self.assertIn('voltaram', self.rodar(n, 'reconciliar')); self.certas(n, C1)

    def test_queda_depois_das_duas_trocas_e_antes_da_conferencia(self):
        n = self.nuvens(); self.rodar(n, 'publicar', self.p[C1])
        with mock.patch.object(nuvem.ArmazemAthena, 'conferir_consultas', side_effect=[None, Morte]): self.assertEqual(self.rodar(n, 'publicar', self.p[C2]), 'morreu')
        self.assertIsNone(self.rodar(n, 'reconciliar')); self.certas(n, C2)
        n[2].d.execute(f"UPDATE dados_item SET natureza = 'x' WHERE versao = '{C2}'")  # desta vez a versão nova não responde certo
        self.assertIn('voltaram', self.rodar(n, 'reconciliar')); self.certas(n, C1)

    def test_erro_na_segunda_nuvem_devolve_a_primeira_na_mesma_execucao(self):
        n = self.nuvens(); self.rodar(n, 'publicar', self.p[C1])
        with mock.patch.object(nuvem.ArmazemAthena, 'trocar', side_effect=ConnectionError), mock.patch('sys.stderr'), self.assertRaises(ConnectionError): self.rodar(n, 'publicar', self.p[C2])
        self.certas(n, C1); self.assertIsNone(self.rodar(n, 'reconciliar'))

    def test_erro_de_conexao_nao_e_tomado_por_versao_estragada(self):
        n = self.dividida()
        with mock.patch.object(nuvem.ArmazemAthena, 'validar', side_effect=ConnectionError), self.assertRaises(ConnectionError): self.rodar(n, 'reconciliar')
        self.assertEqual(self.situacao(n), (C2, C1)); self.rodar(n, 'reconciliar'); self.certas(n, C2)

    def test_retencao_tambem_no_athena(self):
        n = self.nuvens()
        for c in self.p: self.rodar(n, 'publicar', self.p[c])
        for i in range(5): n[0].criar(f'versoes/{str(i) * 40}/manifesto.json', b'{}'); n[1].criar(f'versoes/{str(i) * 40}/manifesto.json', b'{}')
        baldes, armazens = self.execucao(n); self.assertEqual(nuvem.limpar(baldes, armazens), {C1})
        self.assertEqual({x.rsplit('/', 1)[1][:40] for x in n[0].listar('athena/dados/')}, {C2, 'c' * 40}); self.certas(n, 'c' * 40)


class RelogioDeTeste:
    """Cada ativação ganha um instante próprio, para a ordem não depender da rapidez da máquina."""
    timezone, timedelta, date = datetime.timezone, datetime.timedelta, datetime.date

    class datetime(datetime.datetime):
        passo = 0
        @classmethod
        def now(cls, tz=None): cls.passo += 1; return AGORA + datetime.timedelta(seconds=cls.passo)


RELOGIO = RelogioDeTeste


class Provas(unittest.TestCase):
    def setUp(self):
        from botocore.exceptions import ClientError
        negado = ClientError({'Error': {'Code':'AccessDenied'}}, 'teste')
        self.s3, self.ath, self.glue, self.sessao, self.gcs, self.bq = [mock.Mock() for _ in range(6)]
        self.s3.list_objects_v2.side_effect = [{}, negado]
        self.s3.get_object.side_effect = self.glue.get_tables.side_effect = negado
        self.ath.get_work_group.side_effect = [{'WorkGroup': {'State':'ENABLED','Configuration': {
            'EnforceWorkGroupConfiguration': True, 'BytesScannedCutoffPerQuery':GB,
            'ResultConfiguration':{'OutputLocation':'s3://hubstry-alexandria-dados/athena/resultados/'}}}}, negado]
        self.sessao.post.return_value.json.return_value = {'permissions':['bigquery.jobs.create']}
        self.gcs.b.test_iam_permissions.return_value = []
        self.bq.list_datasets.return_value = []
        self.s3.delete_object.side_effect = self.ath.update_work_group.side_effect = self.gcs.apagar.side_effect = AssertionError('mutação')

    def rodar(self):
        with mock.patch('builtins.print'):
            nuvem.provas((self.s3, self.ath, self.glue), self.sessao, self.gcs, self.bq)

    def test_so_leitura(self):
        self.rodar()
        for cliente, permitidas in [(self.s3, {'list_objects_v2','get_object'}), (self.ath, {'get_work_group'}),
                                    (self.glue, {'get_database','get_tables'}), (self.bq, {'list_datasets'}),
                                    (self.gcs, {'listar','b.test_iam_permissions'})]:
            self.assertLessEqual({c[0] for c in cliente.mock_calls}, permitidas)
        self.sessao.post.assert_called_once()
        self.assertTrue(self.sessao.post.call_args.args[0].endswith(':testIamPermissions'))

    def test_exclusao_ampla_recusada_sem_tocar_objeto(self):
        self.gcs.b.test_iam_permissions.return_value = ['storage.objects.delete']
        with self.assertRaises(nuvem.Divergencia): self.rodar()


class Fluxo(unittest.TestCase):
    def setUp(self):
        import yaml
        self.fluxo = yaml.load((v.RAIZ / '.github/workflows/dados.yml').read_text(), Loader=yaml.BaseLoader)

    def test_dois_merges_agenda_e_despacho(self):
        import fnmatch
        caminhos = self.fluxo['on']['push'].get('paths', ['*'])
        fila = [sha for sha, arquivo in [(C1, 'dados/itens/x.json'), (C2, 'README.md')]
                if any(fnmatch.fnmatch(arquivo, p) for p in caminhos)]
        self.assertEqual([sha for sha in fila if sha == C2], [C2])
        jobs = self.fluxo['jobs']
        self.assertIn('20270801', jobs['pacote']['steps'][0].get('run', ''))
        self.assertIn("github.event_name == 'schedule'", jobs['pacote']['if'])
        self.assertIn("inputs.acao == 'reconciliar'", jobs['pacote']['if'])
        self.assertNotIn("github.event_name == 'schedule'", jobs['nuvens']['if'])
        self.assertIn('!cancelled()', jobs['nuvens']['if'])
        self.assertIn("needs.pacote.result == 'success'", jobs['nuvens']['if'])

    def test_reexecucao_e_validade_antes_da_identidade(self):
        import subprocess
        for nome in ('provas', 'nuvens'):
            passos = self.fluxo['jobs'][nome]['steps']
            i = next(i for i, p in enumerate(passos) if 'configure-aws' in p.get('uses', ''))
            guarda = passos[i-1]['run']
            self.assertIn('conferir_validade', guarda)
            for head, tentativa, acao, ok in [(C1, '1', 'publicar', False), (C2, '2', 'ativar', False),
                                               (C2, '1', 'ativar', True), (C2, '2', 'publicar', True)]:
                script = 'gh(){ echo "$HEAD_ATUAL"; };\n' + guarda.replace('/tmp/venv/bin/python', sys.executable)
                r = subprocess.run(['bash','-e','-c',script], env=dict(HEAD_ATUAL=head, GITHUB_SHA=C2,
                    GITHUB_RUN_ATTEMPT=tentativa, ACAO=acao, GITHUB_REPOSITORY='local'), capture_output=True)
                self.assertEqual(r.returncode == 0, ok, r.stderr)

    def test_ambas_atrasadas_ou_divididas_seguem_main(self):
        with mock.patch.object(nuvem, 'publicar') as publicar, mock.patch.object(nuvem, 'conferir_pacote', return_value={'commit': C2}):
            for estados in [(C1,C1), (C2,C1)]:
                lojas = [mock.Mock() for _ in estados]
                for loja, sha in zip(lojas, estados): loja.ativa.return_value = (sha,None)
                nuvem.sincronizar('pasta', C2, [], lojas)
                publicar.assert_called_once_with('pasta', [], lojas, destino=C2)
                publicar.reset_mock()
            with self.assertRaises(nuvem.Divergencia):
                nuvem.sincronizar('pasta', C1, [], lojas)
            publicar.assert_not_called()


class Validade(unittest.TestCase):
    def test_para_antes_do_vencimento(self):
        d = datetime.date
        with mock.patch('builtins.print') as p:
            nuvem.conferir_validade(d(2027, 1, 1)); p.assert_not_called()
            nuvem.conferir_validade(d(2027, 7, 31)); self.assertIn('warning', p.call_args[0][0])
        for dia in (d(2027, 8, 1), d(2028, 1, 1)):
            with self.assertRaisesRegex(SystemExit, 'desligar'): nuvem.conferir_validade(dia)
        self.assertLess(nuvem.VALIDADE, d(2027, 8, 21))

    def test_vale_para_todas_as_acoes(self):
        with mock.patch.object(nuvem, 'VALIDADE', datetime.date(2020, 1, 1)):
            for a in (['publicar', 'x'], ['ativar', C1], ['reconciliar'], ['provas']):
                with self.assertRaises(SystemExit): nuvem.main(*a)


if __name__ == '__main__':
    unittest.main()
