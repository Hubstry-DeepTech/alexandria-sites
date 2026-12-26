"""Leva o pacote de dados do GitHub à AWS e ao Google Cloud e confere cada cópia.

  nuvem.py publicar PASTA      reconcilia, envia, carrega, valida, ativa, consulta e limpa versões antigas
  nuvem.py sincronizar PASTA SHA   usa a main como destino, inclusive na conferência diária
  nuvem.py ativar VERSAO       volta as duas nuvens a uma versão já guardada, depois de validá-la de novo
  nuvem.py reconciliar         confere se as duas nuvens estão na mesma versão e corrige, se uma execução foi interrompida
  nuvem.py provas              mostra que as duas identidades alcançam só o que é da Alexandria

Cada versão leva o nome do commit. As visões do BigQuery e do Athena leem um único indicador de versão ativa: trocá-lo
troca todas as tabelas daquela nuvem de uma vez. As duas trocas são seguidas, não simultâneas. Se a execução cair entre
elas, a seguinte percebe a diferença e a desfaz antes de qualquer outra coisa.
"""
import collections, datetime, hashlib, json, math, pathlib, re, sys, tempfile, time
import duckdb
import validar as v
from limites import ATHENA, ETIQUETAS, Conflito, Limitador, RegistroPerdido
from pacote import ESCRITA, ESQUEMA, normalizar, resumo_logico, sha256

PROJETO, CONJUNTO, LOCAL = 'innate-gizmo-464917-m6', 'alexandria', 'US'
BALDE_GCP, BALDE_AWS = 'innate-gizmo-464917-m6-alexandria-dados', 'hubstry-alexandria-dados'
CATALOGO, GRUPO = 'alexandria', 'alexandria'  # banco no Glue Data Catalog e grupo de trabalho do Athena
MANTER = 5
# O crédito do Google vence em 21/08/2027. A partir desta data nada roda sem um pull request que a mude, com o motivo.
VALIDADE = datetime.date(2027, 8, 1)


class Divergencia(RuntimeError):
    pass


class BaldeGCS:
    nome_curto = 'Cloud Storage'

    def __init__(self, cliente, nome=BALDE_GCP):
        self.nome, self.b = nome, cliente.bucket(nome)

    def ler(self, nome):
        from google.api_core.exceptions import NotFound
        b = self.b.blob(nome)
        try:
            dados = b.download_as_bytes()
        except NotFound:
            return None, 0
        return dados, b.generation

    def criar(self, nome, dados):
        """Só grava se o objeto ainda não existir."""
        from google.api_core.exceptions import PreconditionFailed
        try:
            self.b.blob(nome).upload_from_string(dados, content_type='application/octet-stream', if_generation_match=0)
        except PreconditionFailed as e:
            raise Conflito(nome) from e

    def listar(self, prefixo):
        return {b.name: b.time_created for b in self.b.list_blobs(prefix=prefixo)}

    def apagar(self, nome):
        self.b.blob(nome).delete()


class BaldeS3:
    nome_curto = 'S3'

    def __init__(self, cliente, nome=BALDE_AWS):
        self.nome, self.c = nome, cliente

    def ler(self, nome):
        from botocore.exceptions import ClientError
        try:
            r = self.c.get_object(Bucket=self.nome, Key=nome)
        except ClientError as e:
            # Sem permissão para listar o bucket inteiro, o S3 responde "acesso negado" também quando o objeto não existe
            if e.response['Error']['Code'] in ('NoSuchKey', 'AccessDenied') and nome not in self.listar(nome):
                return None, None
            raise
        return r['Body'].read(), r['ETag']

    def criar(self, nome, dados):
        from botocore.exceptions import ClientError
        try:
            self.c.put_object(Bucket=self.nome, Key=nome, Body=dados, IfNoneMatch='*', ChecksumAlgorithm='SHA256')
        except ClientError as e:
            if e.response['Error']['Code'] in ('PreconditionFailed', 'ConditionalRequestConflict'):
                raise Conflito(nome) from e
            raise

    def listar(self, prefixo):
        return {o['Key']: o['LastModified'] for p in self.c.get_paginator('list_objects_v2').paginate(Bucket=self.nome, Prefix=prefixo) for o in p.get('Contents', [])}

    def apagar(self, nome):
        self.c.delete_object(Bucket=self.nome, Key=nome)

    def trocar(self, nome, dados):
        """Troca o objeto inteiro de uma vez: quem lê vê o anterior ou o novo, nunca um pedaço."""
        self.c.put_object(Bucket=self.nome, Key=nome, Body=dados, ChecksumAlgorithm='SHA256')


class MotorBigQuery:
    """Única parte que fala com o BigQuery. Carga e leitura direta de tabela não são cobradas; consulta passa pelo Limitador."""

    def __init__(self, cliente):
        from google.cloud import bigquery
        self.c, self.bq = cliente, bigquery
        self.conjunto = bigquery.DatasetReference(PROJETO, CONJUNTO)

    def _config(self, parametros, **k):
        return self.bq.QueryJobConfig(default_dataset=self.conjunto, labels=ETIQUETAS, use_legacy_sql=False,
                                      query_parameters=[self.bq.ScalarQueryParameter(n, 'STRING', x) for n, x in (parametros or {}).items()], **k)

    def simular(self, sql, parametros):
        j = self.c.query(sql, job_config=self._config(parametros, dry_run=True, use_query_cache=False), location=LOCAL)
        return j.total_bytes_processed, len(j.referenced_tables)

    def executar(self, sql, parametros, job, teto):
        # Com identificador próprio, a biblioteca não repete a consulta por conta própria com outro job
        return [tuple(r.values()) for r in self.c.query(sql, job_id=job, location=LOCAL, job_config=self._config(parametros, maximum_bytes_billed=teto), job_retry=None).result(job_retry=None)]

    def jobs_desde(self, inicio):
        for j in self.c.list_jobs(min_creation_time=inicio):
            if j.job_type == 'query' and not j.parent_job_id and not j.dry_run:
                yield {'id': j.job_id, 'criado': j.created, 'terminado': j.state == 'DONE', 'faturado': j.total_bytes_billed, 'teto': j.maximum_bytes_billed}

    def existe(self, job):
        from google.api_core.exceptions import NotFound
        try:
            self.c.get_job(job, location=LOCAL)
        except NotFound:
            return False
        return True

    def colunas(self, tabela):
        from google.api_core.exceptions import NotFound
        try:
            t = self.c.get_table(self.conjunto.table(tabela))
        except NotFound:
            return None
        nomes = {'INTEGER': 'INT64', 'BOOLEAN': 'BOOL'}
        return [(c.name, nomes.get(c.field_type, c.field_type), c.mode == 'REQUIRED') for c in t.schema]

    def _campos(self, colunas):
        return [self.bq.SchemaField(n, t, mode='REQUIRED' if o else 'NULLABLE') for n, t, o in colunas]

    def criar_tabela(self, tabela, colunas, agrupar=None):
        t = self.bq.Table(self.conjunto.table(tabela), schema=self._campos(colunas))
        t.labels, t.clustering_fields = ETIQUETAS, agrupar
        self.c.create_table(t, exists_ok=True)

    def definir_visao(self, nome, sql):
        t = self.bq.Table(self.conjunto.table(nome))
        t.view_query, t.labels = sql, ETIQUETAS
        atual = self.c.create_table(t, exists_ok=True)
        if atual.view_query != sql:
            atual.view_query = sql
            self.c.update_table(atual, ['view_query'])

    def carregar_parquet(self, endereco, tabela, colunas):
        self.c.load_table_from_uri(endereco, self.conjunto.table(tabela), location=LOCAL, job_config=self.bq.LoadJobConfig(
            source_format='PARQUET', schema=self._campos(colunas), write_disposition='WRITE_TRUNCATE', labels=ETIQUETAS)).result()

    def gravar_linha(self, tabela, colunas, linha):
        """Troca todo o conteúdo da tabela por uma linha, numa só operação."""
        self.c.load_table_from_json([linha], self.conjunto.table(tabela), location=LOCAL, job_config=self.bq.LoadJobConfig(
            schema=self._campos(colunas), write_disposition='WRITE_TRUNCATE', labels=ETIQUETAS)).result()

    def ler(self, tabela):
        return [tuple(r.values()) for r in self.c.list_rows(self.conjunto.table(tabela))]

    def apagar_tabela(self, tabela):
        self.c.delete_table(self.conjunto.table(tabela), not_found_ok=True)

    def tabelas(self):
        return [t.table_id for t in self.c.list_tables(self.conjunto)]


class MotorAthena:
    """Única parte que fala com o Athena e o Glue. Criar tabela ou visão não é cobrado; consulta passa pelo Limitador."""

    TIPOS = {'STRING': 'string', 'INT64': 'bigint', 'BOOL': 'boolean', 'DATE': 'date', 'TIMESTAMP': 'string'}
    FIM = ('SUCCEEDED', 'FAILED', 'CANCELLED')

    def __init__(self, athena, glue, balde=BALDE_AWS, espera=1.0, prazo=300):
        self.c, self.g, self.balde, self.espera, self.prazo, self.vistas = athena, glue, balde, espera, prazo, {}
        self.vinculos = {}

    # Definições, no Glue Data Catalog
    def _tabela(self, nome):
        try:
            return self.g.get_table(DatabaseName=CATALOGO, Name=nome)['Table']
        except self.g.exceptions.EntityNotFoundException:
            return None

    def colunas(self, nome):
        t = self._tabela(nome)
        tipos = {'string': 'STRING', 'varchar': 'STRING', 'bigint': 'INT64', 'boolean': 'BOOL', 'date': 'DATE'}
        return t and [(c['Name'], tipos.get(c['Type'], c['Type'])) for c in t['StorageDescriptor']['Columns']]

    def local(self, nome):
        t = self._tabela(nome)
        return t and t['StorageDescriptor'].get('Location')

    def criar_tabela(self, nome, colunas, pasta, parquet=True):
        base = 'org.apache.hadoop.hive.ql.io.'
        formato = {'InputFormat': base + 'parquet.MapredParquetInputFormat', 'OutputFormat': base + 'parquet.MapredParquetOutputFormat',
                   'SerdeInfo': {'SerializationLibrary': base + 'parquet.serde.ParquetHiveSerDe'}} if parquet else {
                   'InputFormat': 'org.apache.hadoop.mapred.TextInputFormat', 'OutputFormat': base + 'HiveIgnoreKeyTextOutputFormat',
                   'SerdeInfo': {'SerializationLibrary': 'org.openx.data.jsonserde.JsonSerDe'}}
        try:
            self.g.create_table(DatabaseName=CATALOGO, TableInput={
                'Name': nome, 'TableType': 'EXTERNAL_TABLE', 'Parameters': {'EXTERNAL': 'TRUE', 'classification': 'parquet' if parquet else 'json'},
                'StorageDescriptor': {'Columns': [{'Name': n, 'Type': self.TIPOS[t]} for n, t in colunas], 'Location': f's3://{self.balde}/{pasta}', **formato}})
        except self.g.exceptions.AlreadyExistsException:
            pass

    def definir_visao(self, nome, sql):
        self._rodar(f'CREATE OR REPLACE VIEW "{nome}" AS {sql}', None)

    # Consultas
    def simular(self, sql, parametros):
        return ATHENA.por_consulta, None  # o Athena não prevê a leitura; o grupo de trabalho cancela o que passar disto

    def _resumo(self, e):
        """O que conta para o limite. O mínimo cobrado é de 10 MB; o que falhou ou foi cancelado entra pelo que leu."""
        estado, tipo = e['Status']['State'], e.get('StatementType')
        lido = e.get('Statistics', {}).get('DataScannedInBytes')
        if estado in self.FIM and tipo != 'DDL' and (lido is None or lido < 0):
            raise RegistroPerdido('Athena não informou os bytes finais')
        lido = lido or 0
        faturado = 0 if tipo == 'DDL' or (estado == 'FAILED' and not lido) else max(math.ceil(lido / 1e6), 10) * 10**6
        i = e['QueryExecutionId']
        return {'id': self.vinculos.get(i, i), 'criado': e['Status']['SubmissionDateTime'],
                'terminado': estado in MotorAthena.FIM, 'faturado': faturado, 'teto': 0 if tipo == 'DDL' else ATHENA.por_consulta}

    def _rodar(self, sql, job, extra=None):
        k = {'ClientRequestToken': job} if job else {}
        if extra:
            k['ExecutionParameters'] = extra
        i = self.c.start_query_execution(QueryString=sql, WorkGroup=GRUPO, QueryExecutionContext={'Catalog': 'AwsDataCatalog', 'Database': CATALOGO}, **k)['QueryExecutionId']
        limite, e = time.monotonic() + self.prazo, None
        try:
            if job:
                self.vinculos[i] = job
                if hasattr(self, 'registro'):
                    self.registro.criar(f'controle/execucoes/{i}/{job}', b'1')
            while True:
                e = self.c.get_query_execution(QueryExecutionId=i)['QueryExecution']
                if e['Status']['State'] in self.FIM:
                    break
                if time.monotonic() > limite:
                    raise TimeoutError(f'a consulta {i} passou de {self.prazo} s')
                time.sleep(self.espera)
        finally:
            if e is None or e['Status']['State'] not in self.FIM:  # interrupção: não deixa a consulta correndo sozinha
                self.c.stop_query_execution(QueryExecutionId=i)
            else:
                self.vistas[i] = self._resumo(e)
        if e['Status']['State'] != 'SUCCEEDED':
            raise RuntimeError(f'Athena: consulta {e["Status"]["State"]}: {e["Status"].get("StateChangeReason", "")}')
        return i

    def executar(self, sql, parametros, job, teto):
        i = self._rodar(f'/* {job} */ {sql}', job)
        linhas, tipos = [], None
        for n, p in enumerate(self.c.get_paginator('get_query_results').paginate(QueryExecutionId=i)):
            r = p['ResultSet']; tipos = tipos or [c['Type'] for c in r['ResultSetMetadata']['ColumnInfo']]
            linhas += [tuple(self._valor(x.get('VarCharValue'), t) for x, t in zip(l['Data'], tipos, strict=True)) for l in r['Rows'][0 if n else 1:]]  # a primeira linha é o cabeçalho
        return linhas

    @staticmethod
    def _valor(x, tipo):
        if x is None:
            return None
        return int(x) if tipo in ('bigint', 'integer') else x == 'true' if tipo == 'boolean' else x

    def _execucoes(self):
        """Todas as execuções do grupo de trabalho, de qualquer identidade. As terminadas não mudam e ficam guardadas."""
        ids = [i for p in self.c.get_paginator('list_query_executions').paginate(WorkGroup=GRUPO) for i in p['QueryExecutionIds']]
        faltam = [i for i in ids if not self.vistas.get(i, {}).get('terminado')]
        for n in range(0, len(faltam), 50):
            r = self.c.batch_get_query_execution(QueryExecutionIds=faltam[n:n + 50])
            if r.get('UnprocessedQueryExecutionIds') or {e['QueryExecutionId'] for e in r['QueryExecutions']} != set(faltam[n:n + 50]):
                raise RuntimeError('o Athena não informou todas as execuções; o consumo não pode ser conferido')
            self.vistas |= {e['QueryExecutionId']: self._resumo(e) for e in r['QueryExecutions']}
        return list(self.vistas.values())

    def jobs_desde(self, inicio):
        if hasattr(self, 'registro'):
            for chave in self.registro.listar('controle/execucoes/'):
                _, _, i, job = chave.split('/')
                if self.vinculos.setdefault(i, job) != job:
                    raise RegistroPerdido('vínculos incompatíveis no Athena')
        return [e for e in self._execucoes() if e['criado'] >= inicio and (e['faturado'] or e['teto'])]

    def existe(self, job):
        return any(e['id'] == job for e in self._execucoes())


ATIVA = [('versao', 'STRING', True), ('anterior', 'STRING', False), ('ativada_em', 'TIMESTAMP', True)]


Estado = collections.namedtuple('Estado', 'versao anterior ativada_em')
VAZIO = Estado(None, None, None)


class Armazem:
    """Dados no BigQuery. O Athena herda daqui a ordem dos passos e troca só o que é próprio dele."""
    nome = 'BigQuery'

    def __init__(self, motor, limitador, esquema, balde=BALDE_GCP):
        self.m, self.lim, self.esquema, self.balde = motor, limitador, esquema, balde

    @staticmethod
    def _colunas(e):
        return [(c['nome'], c['tipo'], c['obrigatorio']) for c in e['colunas']]

    def preparar(self):
        self.m.criar_tabela('versao_ativa', ATIVA)
        for t, e in self.esquema.items():
            esperado = [('versao', 'STRING', True), *self._colunas(e)]
            atual = self.m.colunas(f'dados_{t}')
            if atual is None:
                self.m.criar_tabela(f'dados_{t}', esperado, ['versao'])
            elif atual != esperado:
                raise Divergencia(f'dados_{t}: colunas diferentes do esquema. Mudança de esquema pede uma migração revisada.')
        for t in self.m.tabelas():  # sobras de uma execução interrompida
            if t.startswith('carga_'):
                self.m.apagar_tabela(t)

    def estado(self):
        if self.m.colunas('versao_ativa') is None:
            return VAZIO
        linhas = self.m.ler('versao_ativa')
        if len(linhas) > 1:
            raise Divergencia('versao_ativa tem mais de uma linha')
        return Estado(*linhas[0][:2], str(linhas[0][2])) if linhas else VAZIO

    def ativa(self):
        return self.estado()[:2]

    def _marcar(self, linha):
        self.m.gravar_linha('versao_ativa', ATIVA, linha)

    def _resumo(self, t, versao):
        e = self.esquema[t]
        regs = [tuple(normalizar(x, c['tipo']) for x, c in zip(r[1:], e['colunas'], strict=True)) for r in self.m.ler(f'dados_{t}') if r[0] == versao]
        return len(regs), resumo_logico(regs, e)

    def validar(self, versao, manifesto):
        """Compara com o PostgreSQL, pelo manifesto: conteúdo, tipos, chaves, nulos e contagens de todas as tabelas."""
        if set(manifesto['parquet']['tabelas']) != set(self.esquema):
            raise Divergencia('o manifesto não traz as mesmas tabelas do esquema')
        for t, m in manifesto['parquet']['tabelas'].items():
            if self.m.colunas(f'dados_{t}') != [('versao', 'STRING', True), *self._colunas(self.esquema[t])]:
                raise Divergencia(f'{t}: tipos ou colunas diferentes')
            if self._resumo(t, versao) != (m['linhas'], m['sha256_logico']):
                raise Divergencia(f'{t}: conteúdo diferente do PostgreSQL na versão {versao}')

    def carregar(self, versao, manifesto, pasta=None):
        self.preparar()
        for t, m in manifesto['parquet']['tabelas'].items():
            linhas, resumo = self._resumo(t, versao)
            if (linhas, resumo) == (m['linhas'], m['sha256_logico']) and linhas:
                continue  # já carregada por uma tentativa anterior
            if linhas:
                if versao in self.ativa():
                    raise Divergencia(f'{t}: a versão em uso foi alterada no BigQuery; não vou sobrescrevê-la')
                self.lim.consultar(f'DELETE FROM dados_{t} WHERE versao = @versao', {'versao': versao})
            if not m['linhas']:
                continue
            temporaria, colunas = f'carga_{versao}_{t}', self._colunas(self.esquema[t])
            try:
                self.m.carregar_parquet(f'gs://{self.balde}/versoes/{versao}/{m["arquivo"]}', temporaria, colunas)
                nomes = ', '.join(f'`{n}`' for n, _, _ in colunas)
                self.lim.consultar(f'INSERT INTO dados_{t} (versao, {nomes}) SELECT @versao, {nomes} FROM {temporaria}', {'versao': versao})
            finally:
                self.m.apagar_tabela(temporaria)

    def preparar_visoes(self):
        """As visões só dependem da linha ativa. Ficam prontas e conferidas antes de ela mudar."""
        base = f'{PROJETO}.{CONJUNTO}'
        for t, e in self.esquema.items():
            nomes = ', '.join(f'`{c["nome"]}`' for c in e['colunas'])
            self.m.definir_visao(t, f'SELECT {nomes} FROM `{base}.dados_{t}` WHERE versao = (SELECT versao FROM `{base}.versao_ativa`)')
        for t, e in self.esquema.items():
            # Visão não guarda obrigatoriedade; comparam-se nomes, tipos e ordem
            if [c[:2] for c in self.m.colunas(t) or []] != [c[:2] for c in self._colunas(e)]:
                raise Divergencia(f'visão {t}: colunas ou tipos diferentes do esquema')

    def aprontar(self, versao, manifesto):
        """Tudo o que a troca exige, sem trocar nada."""
        self.validar(versao, manifesto)
        self.preparar_visoes()

    def trocar(self, versao):
        """Último passo: depois dele não há mais nada a montar nesta nuvem."""
        atual, _ = self.ativa()
        if atual != versao:
            agora = datetime.datetime.now(datetime.timezone.utc).isoformat()
            self._marcar({'versao': versao, 'anterior': atual, 'ativada_em': agora})
        if self.ativa()[0] != versao:
            raise Divergencia(f'{self.nome}: a versão ativa não é a esperada')

    @staticmethod
    def dialeto(sql):
        return sql

    def conferir_consultas(self, gabarito):
        for nome, esperado in gabarito.items():
            obtido = self.lim.consultar(self.dialeto((v.RAIZ / 'consultas' / f'{nome}.sql').read_text(encoding='utf-8')))
            if sorted(obtido, key=repr) != sorted(esperado, key=repr):
                raise Divergencia(f'{self.nome}, consulta {nome}: resultado diferente do local')

    def limpar(self, versoes):
        for t in self.esquema:
            for x in sorted({r[0] for r in self.m.ler(f'dados_{t}')} & set(versoes)):
                self.lim.consultar(f'DELETE FROM dados_{t} WHERE versao = @versao', {'versao': x})


class ArmazemAthena(Armazem):
    """Os mesmos dados no S3, em Parquet, lidos pelo Athena. Cada versão é um arquivo na pasta da tabela."""
    nome = 'Athena'
    DADOS, ATIVA = 'athena/dados', 'athena/ativa/versao.json'

    def __init__(self, motor, limitador, esquema, balde):
        super().__init__(motor, limitador, esquema, balde)

    @staticmethod
    def _colunas(e):
        return [(c['nome'], c['tipo']) for c in e['colunas']]

    @staticmethod
    def dialeto(sql):
        """O Athena dá outros nomes a dois tipos usados nas consultas."""
        return sql.replace(' AS STRING)', ' AS VARCHAR)').replace(' AS INT64)', ' AS BIGINT)')

    def _tabelas(self):
        yield 'versao_ativa', [(n, t) for n, t, _ in ATIVA], self.ATIVA.rsplit('/', 1)[0] + '/', False
        for t, e in self.esquema.items():
            yield f'dados_{t}', [('versao', 'STRING'), *self._colunas(e)], f'{self.DADOS}/{t}/', True

    def _conferir_tabelas(self):
        for nome, colunas, pasta, _ in self._tabelas():
            esperado = [(n, 'STRING' if t == 'TIMESTAMP' else t) for n, t in colunas]
            if self.m.colunas(nome) != esperado or self.m.local(nome) != f's3://{self.balde.nome}/{pasta}':
                raise Divergencia(f'{nome}: colunas ou pasta diferentes do esquema no Athena. Mudança de esquema pede uma migração revisada.')

    def preparar(self):
        for nome, colunas, pasta, parquet in self._tabelas():
            if self.m.colunas(nome) is None:
                self.m.criar_tabela(nome, colunas, pasta, parquet)
        self._conferir_tabelas()

    def estado(self):
        bruto, _ = self.balde.ler(self.ATIVA)
        return VAZIO if bruto is None else Estado(*(json.loads(bruto)[c] for c in Estado._fields))

    def _marcar(self, linha):
        self.balde.trocar(self.ATIVA, json.dumps(linha).encode())

    def _com_versao(self, origem, versao, e):
        """O mesmo Parquet do pacote, com a coluna da versão na frente. Bytes sempre iguais para os mesmos dados."""
        with tempfile.TemporaryDirectory() as d, duckdb.connect(config={'threads': 1}) as b:
            nomes = ', '.join(f'"{n}"' for n, _ in self._colunas(e))
            b.execute(f"COPY (SELECT '{versao}' AS versao, {nomes} FROM read_parquet('{origem}')) TO '{d}/x' ({ESCRITA})")
            return pathlib.Path(d, 'x').read_bytes()

    def carregar(self, versao, manifesto, pasta=None):
        self.preparar()
        for t, m in manifesto['parquet']['tabelas'].items():
            destino, dados = f'{self.DADOS}/{t}/{versao}.parquet', self._com_versao(pathlib.Path(pasta) / m['arquivo'], versao, self.esquema[t])
            atual, _ = self.balde.ler(destino)
            if atual == dados:
                continue
            if atual is not None:
                if versao in self.ativa():
                    raise Divergencia(f'{t}: a versão em uso foi alterada no S3; não vou sobrescrevê-la')
                self.balde.apagar(destino)
            self.balde.criar(destino, dados)

    def validar(self, versao, manifesto):
        """Uma só consulta traz todas as tabelas, com cada valor em texto e os nulos preservados."""
        if set(manifesto['parquet']['tabelas']) != set(self.esquema):
            raise Divergencia('o manifesto não traz as mesmas tabelas do esquema')
        self._conferir_tabelas()
        partes = ["SELECT '{}' AS tabela, json_format(CAST(ARRAY[{}] AS JSON)) AS linha FROM dados_{} WHERE versao = '{}'".format(
            t, ', '.join(f'CAST("{n}" AS VARCHAR)' for n, _ in self._colunas(e)), t, versao) for t, e in self.esquema.items()]
        lidas = {t: [] for t in self.esquema}
        for t, linha in self.lim.consultar(' UNION ALL '.join(partes)):
            lidas[t].append(json.loads(linha))
        for t, m in manifesto['parquet']['tabelas'].items():
            cs = self.esquema[t]['colunas']
            regs = [tuple(None if x is None else int(x) if c['tipo'] == 'INT64' else x == 'true' if c['tipo'] == 'BOOL' else x for x, c in zip(l, cs, strict=True)) for l in lidas[t]]
            if (len(regs), resumo_logico(regs, self.esquema[t])) != (m['linhas'], m['sha256_logico']):
                raise Divergencia(f'{t}: conteúdo diferente do PostgreSQL na versão {versao}, no Athena')

    def preparar_visoes(self):
        for t, e in self.esquema.items():
            esperado = self._colunas(e)
            if self.m.colunas(t) != esperado:
                self.m.definir_visao(t, 'SELECT {} FROM dados_{} WHERE versao = (SELECT versao FROM versao_ativa)'.format(', '.join(f'"{n}"' for n, _ in esperado), t))
            if self.m.colunas(t) != esperado:
                raise Divergencia(f'visão {t}: colunas ou tipos diferentes do esquema no Athena')

    def limpar(self, versoes):
        for t in self.esquema:
            for n in self.balde.listar(f'{self.DADOS}/{t}/'):
                if pathlib.PurePosixPath(n).stem in versoes:
                    self.balde.apagar(n)


def conferir_pacote(pasta):
    pasta = pathlib.Path(pasta)
    m = json.loads((pasta / 'manifesto.json').read_text(encoding='utf-8'))
    if not re.fullmatch('[0-9a-f]{40}', m.get('commit') or ''):
        raise Divergencia('o manifesto não traz o commit')
    if m['parquet']['esquema_sha256'] != sha256(v.RAIZ / ESQUEMA):
        raise Divergencia('o pacote foi feito com outro esquema')
    if {p.name for p in pasta.iterdir()} != {t['arquivo'] for t in m['parquet']['tabelas'].values()} | {'manifesto.json'}:
        raise Divergencia('faltam ou sobram arquivos no pacote')
    for t in m['parquet']['tabelas'].values():
        if sha256(pasta / t['arquivo']) != t['sha256']:
            raise Divergencia(f'{t["arquivo"]}: SHA-256 diferente do manifesto')
    return m


def enviar(pasta, m, balde):
    """O manifesto vai por último: versão sem ele está incompleta. Objeto já gravado nunca é trocado."""
    for nome in [t['arquivo'] for t in m['parquet']['tabelas'].values()] + ['manifesto.json']:
        dados, destino = (pathlib.Path(pasta) / nome).read_bytes(), f'versoes/{m["commit"]}/{nome}'
        try:
            balde.criar(destino, dados)
        except Conflito:
            pass  # já existe; a conferência abaixo decide se é o mesmo
        lido, _ = balde.ler(destino)
        if lido is None or hashlib.sha256(lido).digest() != hashlib.sha256(dados).digest():
            raise Divergencia(f'{balde.nome_curto}: {destino} difere do que saiu do GitHub')


def versoes_completas(balde):
    """Da mais nova para a mais antiga, pela data em que o manifesto chegou."""
    datas = {n.split('/')[1]: d for n, d in balde.listar('versoes/').items() if n.endswith('/manifesto.json')}
    return sorted(datas, key=lambda x: (datas[x], x), reverse=True)


def vencidas(completas, protegidas, manter=MANTER):
    return [x for x in completas[manter:] if x not in protegidas]


def limpar(baldes, armazens, manter=MANTER):
    """Guarda os cinco últimos pacotes completos e, em cada nuvem, a versão ativa e a anterior a ela."""
    protegidas = {x for a in armazens for x in a.ativa()}
    fora = set()
    for b in baldes:
        velhas = vencidas(versoes_completas(b), protegidas, manter)
        for x in velhas:
            nomes = sorted(b.listar(f'versoes/{x}/'), key=lambda n: not n.endswith('manifesto.json'))
            for n in nomes:  # sem o manifesto, a versão deixa de contar como completa
                b.apagar(n)
        fora |= set(velhas)
    for b in baldes:
        fora -= set(versoes_completas(b))
    for a in armazens:
        a.limpar(fora)
    return fora


def consultar_local(pasta, esquema):
    """Executa as mesmas consultas sobre o Parquet, sem nuvem, para servir de gabarito."""
    saida = {}
    with duckdb.connect() as d:
        for t in esquema:
            d.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{pathlib.Path(pasta) / t}.parquet')")
        for c in sorted((v.RAIZ / 'consultas').glob('*.sql')):
            saida[c.stem] = d.execute(c.read_text(encoding='utf-8')).fetchall()
    return saida


def pacote_guardado(versao, baldes, pasta):
    """Traz de volta um pacote completo, de qualquer das duas nuvens, e o confere como se viesse do GitHub."""
    for b in baldes:
        if b.ler(f'versoes/{versao}/manifesto.json')[0] is not None:
            for n in b.listar(f'versoes/{versao}/'):
                (pathlib.Path(pasta) / n.rsplit('/', 1)[1]).write_bytes(b.ler(n)[0])
            m = conferir_pacote(pasta)
            if m['commit'] != versao:
                raise Divergencia(f'a versão {versao} guarda o pacote de outro commit')
            return m
    raise Divergencia(f'a versão {versao} não está guardada')


def levar(versao, baldes, armazens):
    """Põe todas as nuvens numa versão guardada. Nenhuma troca antes de todas estarem prontas."""
    with tempfile.TemporaryDirectory() as d:
        m = pacote_guardado(versao, baldes, d)
        for a in armazens:
            a.carregar(versao, m, d)
        for a in armazens:
            a.aprontar(versao, m)
        for a in armazens:
            a.trocar(versao)
        gabarito = consultar_local(d, armazens[0].esquema)
        for a in armazens:
            a.conferir_consultas(gabarito)


def reconciliar(baldes, armazens):
    """Desfaz o que uma execução interrompida deixou pela metade. Devolve o que fez, ou None se estava tudo certo.

    Nuvens em versões diferentes: todas vão para a que foi ativada por último, que já tinha passado pela conferência.
    Se ela não servir, vão para a anterior dela. Nuvens na mesma versão, mas com resultado errado: voltam à anterior.
    """
    estados = [a.estado() for a in armazens]
    recente = max(estados, key=lambda e: datetime.datetime.fromisoformat(e.ativada_em) if e.ativada_em else datetime.datetime.min.replace(tzinfo=datetime.timezone.utc))
    if recente.versao is None:
        return None
    iguais = {e.versao for e in estados} == {recente.versao}
    if iguais:
        with tempfile.TemporaryDirectory() as d:
            pacote_guardado(recente.versao, baldes, d); gabarito = consultar_local(d, armazens[0].esquema)
    try:
        if iguais:
            for a in armazens:
                a.conferir_consultas(gabarito)
            return None
        levar(recente.versao, baldes, armazens)
        return f'as nuvens estavam em versões diferentes; todas foram para {recente.versao}'
    except Divergencia as erro:
        # Entre as anteriores, a que ainda está em uso em alguma nuvem vem primeiro
        voltas = [x for x in [e.versao for e in estados] + [recente.anterior] if x and x != recente.versao]
        if not voltas:
            raise
        levar(voltas[0], baldes, armazens)
        return f'{recente.versao} não passou na conferência ({erro}); todas voltaram para {voltas[0]}'


def trocar_todas(versao, gabarito, armazens):
    """Troca uma nuvem depois da outra e confere. Falhou, as que trocaram voltam; caiu, a próxima execução reconcilia."""
    antes = {a.nome: a.ativa()[0] for a in armazens}
    try:
        for a in armazens:
            a.trocar(versao)
        for a in armazens:
            a.conferir_consultas(gabarito)
    except Exception:
        for a in armazens:
            anterior = antes[a.nome]
            # A troca pode ter valido mesmo que a resposta não tenha chegado; por isso, pergunta-se à nuvem
            if anterior and anterior != versao and a.ativa()[0] == versao:
                a.trocar(anterior)
                print(f'Falha depois da troca; no {a.nome}, a versão {anterior} voltou a valer', file=sys.stderr)
        raise


def sincronizar(pasta, sha, baldes, armazens):
    if conferir_pacote(pasta)['commit'] != sha:
        raise Divergencia('o artefato não pertence à main esperada')
    if all(a.ativa()[0] == sha for a in armazens):
        # Validar contra o GitHub, não contra duas cópias possivelmente atrasadas.
        gabarito = consultar_local(pasta, armazens[0].esquema)
        for a in armazens:
            a.conferir_consultas(gabarito)
        return
    publicar(pasta, baldes, armazens, destino=sha)


def publicar(pasta, baldes, armazens, *, destino=None):
    m = conferir_pacote(pasta)
    if destino is not None and m['commit'] != destino:
        raise Divergencia('pacote trocado antes da publicação')
    gabarito = consultar_local(pasta, armazens[0].esquema)
    if destino is None and (feito := reconciliar(baldes, armazens)):
        print('Reconciliação:', feito)
    for b in baldes:
        enviar(pasta, m, b)
        print(f'{b.nome_curto}: arquivos iguais aos do GitHub')
    for a in armazens:
        a.carregar(m['commit'], m, pasta)
    for a in armazens:
        a.aprontar(m['commit'], m)
    trocar_todas(m['commit'], gabarito, armazens)
    for a in armazens:
        print(f'{a.nome}: {len(a.esquema)} tabelas iguais ao PostgreSQL e {len(gabarito)} consultas conferidas')
    print('Versões antigas removidas:', len(limpar(baldes, armazens)))


def voltar(versao, baldes, armazens):
    with tempfile.TemporaryDirectory() as d:
        m = pacote_guardado(versao, baldes, d)
        for a in armazens:
            a.carregar(versao, m, d)
        for a in armazens:
            a.aprontar(versao, m)
        trocar_todas(versao, consultar_local(d, armazens[0].esquema), armazens)


def conferir_validade(hoje):
    if hoje >= VALIDADE:
        sys.exit(f'Parado desde {VALIDADE:%d/%m/%Y}, antes do vencimento dos créditos. Para eliminar o armazenamento, siga infra/desligar.md. '
                 'Para continuar, mude VALIDADE em ferramentas/nuvem.py num pull request, com o novo crédito que cobre o gasto.')
    if hoje >= VALIDADE - datetime.timedelta(days=45):
        print(f'::warning::O fluxo para em {VALIDADE:%d/%m/%Y}. Decida entre renovar os créditos e desligar (infra/desligar.md).')


def recusado(nome, chamada):
    """A recusa precisa ser por falta de permissão, não por erro de outro tipo."""
    from botocore.exceptions import ClientError
    try:
        chamada()
    except ClientError as e:
        if e.response['Error']['Code'] not in ('AccessDenied', 'AccessDeniedException'):
            raise
        print(f'OK: a AWS recusou: {nome}')
    else:
        raise Divergencia(f'a identidade da AWS alcança: {nome}')


def provas(aws, gcp_sessao, gcs, bq):
    """Só leitura. Mostra que o fluxo alcança a Alexandria e que não alcança as outras frentes das duas contas."""
    s3, athena, glue = aws
    s3.list_objects_v2(Bucket=BALDE_AWS, Prefix='versoes/', MaxKeys=1); gcs.listar('versoes/')
    g = athena.get_work_group(WorkGroup=GRUPO)['WorkGroup']; c = g['Configuration']
    if g['State'] != 'ENABLED' or not c['EnforceWorkGroupConfiguration'] or c.get('BytesScannedCutoffPerQuery') != ATHENA.por_consulta \
            or c['ResultConfiguration'].get('OutputLocation') != f's3://{BALDE_AWS}/athena/resultados/':
        raise Divergencia('o grupo de trabalho do Athena não impõe o teto e o destino esperados')
    glue.get_database(Name=CATALOGO)
    print('OK: as duas identidades leem os dados da Alexandria, e o Athena impõe teto e destino')
    recusado('bucket dos sites', lambda: s3.list_objects_v2(Bucket='alexandria-landing-2025', MaxKeys=1))
    recusado('objeto fora das pastas do fluxo', lambda: s3.get_object(Bucket=BALDE_AWS, Key='fora/prova'))
    recusado('apagar no registro de consumo', lambda: s3.delete_object(Bucket=BALDE_AWS, Key='controle/prova-objeto-que-nao-existe'))
    recusado('grupo de trabalho principal do Athena', lambda: athena.get_work_group(WorkGroup='primary'))
    recusado('catálogo de outra frente', lambda: glue.get_tables(DatabaseName='default'))
    recusado('mudar o teto do Athena', lambda: athena.update_work_group(WorkGroup=GRUPO, Description=g.get('Description', '')))
    from google.api_core.exceptions import Forbidden
    try:
        gcs.apagar('controle/prova-objeto-que-nao-existe')  # com permissão, a resposta seria "não encontrado"
    except Forbidden:
        print('OK: o Google recusou apagar no registro de consumo')
    else:
        raise Divergencia('a identidade do Google apaga no registro de consumo')
    permitidas = {'bigquery.jobs.create'}
    pedidas = sorted(permitidas | {'bigquery.jobs.list', 'bigquery.jobs.listAll', 'bigquery.datasets.create', 'bigquery.datasets.get', 'bigquery.tables.get', 'bigquery.tables.getData',
                                   'bigquery.tables.updateData', 'bigquery.tables.delete', 'storage.buckets.create', 'storage.buckets.list', 'storage.objects.get', 'storage.objects.list',
                                   'storage.objects.delete', 'run.services.list', 'secretmanager.versions.access', 'aiplatform.endpoints.predict', 'iam.serviceAccounts.create',
                                   'iam.serviceAccounts.getAccessToken', 'iam.roles.update', 'resourcemanager.projects.setIamPolicy', 'serviceusage.services.enable'})
    r = gcp_sessao.post(f'https://cloudresourcemanager.googleapis.com/v1/projects/{PROJETO}:testIamPermissions', json={'permissions': pedidas}, timeout=30)
    r.raise_for_status()
    if set(r.json().get('permissions', [])) != permitidas:
        raise Divergencia(f'permissões no projeto: {r.json()}')
    # Um conjunto de dados pode dar acesso por conta própria, sem passar pelo projeto; a lista só traz os alcançáveis
    if (outros := {d.dataset_id for d in bq.list_datasets(PROJETO)} - {CONJUNTO}):
        raise Divergencia(f'conjuntos de dados de outras frentes ao alcance: {sorted(outros)}')
    print('OK: no projeto do Google, a identidade só cria jobs e não vê os dados das outras frentes')


def main(acao, *resto):
    conferir_validade(datetime.datetime.now(datetime.timezone.utc).date())
    import boto3, google.auth
    from google.auth.transport.requests import AuthorizedSession
    from google.cloud import bigquery, storage
    credencial, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    aws = [boto3.client(n, region_name='us-east-1') for n in ('s3', 'athena', 'glue')]
    s3, gcs, bq = BaldeS3(aws[0]), BaldeGCS(storage.Client(PROJETO, credencial)), bigquery.Client(PROJETO, credencial, location=LOCAL)
    if acao == 'provas':
        return provas(aws, AuthorizedSession(credencial), gcs, bq)
    esquema, google_, amazon = v.ler(ESQUEMA), MotorBigQuery(bq), MotorAthena(*aws[1:])
    baldes = (s3, gcs)
    amazon.registro = s3
    armazens = (Armazem(google_, Limitador(gcs, google_), esquema), ArmazemAthena(amazon, Limitador(s3, amazon, limites=ATHENA), esquema, s3))
    if acao == 'sincronizar':
        sincronizar(*resto, baldes, armazens)
    elif acao == 'publicar':
        publicar(resto[0], baldes, armazens)
    elif acao == 'ativar':
        voltar(resto[0], baldes, armazens); print('Versão ativa nas duas nuvens:', resto[0])
    elif acao == 'reconciliar':
        print('Reconciliação:', reconciliar(baldes, armazens) or 'as duas nuvens estão na mesma versão e respondem igual')


if __name__ == '__main__':
    if len(sys.argv) != {'sincronizar': 4, 'publicar': 3, 'ativar': 3, 'reconciliar': 2, 'provas': 2}.get(sys.argv[1] if sys.argv[1:] else ''):
        sys.exit(__doc__)
    main(*sys.argv[1:])
