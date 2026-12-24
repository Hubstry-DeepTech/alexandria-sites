"""Leva o pacote de dados do GitHub à AWS e ao Google Cloud e confere cada cópia.

  nuvem.py publicar PASTA      envia, carrega no BigQuery, valida, ativa, consulta e limpa versões antigas
  nuvem.py ativar VERSAO       volta a uma versão já carregada, depois de validá-la de novo
  nuvem.py provas              mostra que as duas identidades alcançam só o que é da Alexandria

Cada versão leva o nome do commit. As visões do BigQuery leem uma única linha, em versao_ativa: trocar essa linha
troca todas as tabelas de uma vez. Se algo falhar antes disso, a versão anterior continua valendo.
"""
import datetime, hashlib, json, pathlib, re, sys
import duckdb
import validar as v
from limites import ETIQUETAS, Conflito, Limitador
from pacote import ESQUEMA, normalizar, resumo_logico, sha256

PROJETO, CONJUNTO, LOCAL = 'hubstry-app', 'alexandria', 'US'
BALDE_GCP, BALDE_AWS = 'hubstry-app-alexandria-dados', 'hubstry-alexandria-dados'
MANTER = 5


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
        try:
            r = self.c.get_object(Bucket=self.nome, Key=nome)
        except self.c.exceptions.NoSuchKey:
            return None, None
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
                yield {'id': j.job_id, 'criado': j.created, 'terminado': j.state == 'DONE', 'faturado': j.total_bytes_billed or 0, 'teto': j.maximum_bytes_billed}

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


ATIVA = [('versao', 'STRING', True), ('anterior', 'STRING', False), ('ativada_em', 'TIMESTAMP', True)]


class Armazem:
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

    def ativa(self):
        linhas = self.m.ler('versao_ativa')
        if len(linhas) > 1:
            raise Divergencia('versao_ativa tem mais de uma linha')
        return linhas[0][:2] if linhas else (None, None)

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

    def carregar(self, versao, manifesto):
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

    def ativar(self, versao, manifesto):
        """Trocar a linha é o último passo: depois dele não há mais nada a montar."""
        self.validar(versao, manifesto)
        self.preparar_visoes()
        atual, _ = self.ativa()
        if atual != versao:
            agora = datetime.datetime.now(datetime.timezone.utc).isoformat()
            self.m.gravar_linha('versao_ativa', ATIVA, {'versao': versao, 'anterior': atual, 'ativada_em': agora})
        if self.ativa()[0] != versao:
            raise Divergencia('a versão ativa não é a esperada')

    def limpar(self, versoes):
        for t in self.esquema:
            for x in sorted({r[0] for r in self.m.ler(f'dados_{t}')} & set(versoes)):
                self.lim.consultar(f'DELETE FROM dados_{t} WHERE versao = @versao', {'versao': x})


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


def limpar(baldes, armazem, manter=MANTER):
    """Guarda os cinco últimos pacotes completos, a versão ativa e a anterior a ela."""
    protegidas = set(armazem.ativa())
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
    armazem.limpar(fora)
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


def publicar(pasta, s3, gcs, armazem):
    m = conferir_pacote(pasta)
    gabarito = consultar_local(pasta, armazem.esquema)
    for b in (s3, gcs):
        enviar(pasta, m, b)
        print(f'{b.nome_curto}: arquivos iguais aos do GitHub')
    armazem.carregar(m['commit'], m)
    anterior, _ = armazem.ativa()
    try:
        armazem.ativar(m['commit'], m)
        for nome, esperado in gabarito.items():
            obtido = armazem.lim.consultar((v.RAIZ / 'consultas' / f'{nome}.sql').read_text(encoding='utf-8'))
            if sorted(obtido, key=repr) != sorted(esperado, key=repr):
                raise Divergencia(f'consulta {nome}: resultado diferente do local')
    except Exception:
        # A troca pode ter valido mesmo que a resposta não tenha chegado; por isso, pergunta ao BigQuery
        if anterior and anterior != m['commit'] and armazem.ativa()[0] == m['commit']:
            voltar(anterior, gcs, armazem)
            print(f'Falha depois da troca; a versão {anterior} voltou a valer', file=sys.stderr)
        raise
    print(f'BigQuery: {len(armazem.esquema)} tabelas iguais ao PostgreSQL e {len(gabarito)} consultas conferidas')
    print('Versões antigas removidas:', len(limpar((s3, gcs), armazem)))


def voltar(versao, gcs, armazem):
    bruto, _ = gcs.ler(f'versoes/{versao}/manifesto.json')
    if bruto is None:
        raise Divergencia(f'a versão {versao} não está guardada')
    m = json.loads(bruto)
    if m['commit'] != versao or m['parquet']['esquema_sha256'] != sha256(v.RAIZ / ESQUEMA):
        raise Divergencia(f'a versão {versao} usa outro esquema; volte pelo commit correspondente')
    armazem.ativar(versao, m)


def provas(s3, gcp_sessao, gcs):
    """Só leitura. Cada recusa precisa ser por falta de permissão, não por erro de outro tipo."""
    from botocore.exceptions import ClientError
    s3.list_objects_v2(Bucket=BALDE_AWS, Prefix='versoes/', MaxKeys=1); gcs.listar('versoes/')
    print('OK: as duas identidades leem os dados da Alexandria')
    for nome, chamada in {'bucket dos sites': lambda: s3.list_objects_v2(Bucket='alexandria-landing-2025', MaxKeys=1),
                          'fora de versoes/': lambda: s3.get_object(Bucket=BALDE_AWS, Key='fora/prova')}.items():
        try:
            chamada()
        except ClientError as e:
            if e.response['Error']['Code'] != 'AccessDenied':
                raise
            print(f'OK: a AWS recusou o acesso: {nome}')
        else:
            raise Divergencia(f'a identidade da AWS alcança: {nome}')
    from google.api_core.exceptions import Forbidden
    try:
        gcs.apagar('controle/prova-objeto-que-nao-existe')  # com permissão, a resposta seria "não encontrado"
    except Forbidden:
        print('OK: o Google recusou apagar no registro de consumo')
    permitidas = {'bigquery.jobs.create', 'bigquery.jobs.list'}
    pedidas = sorted(permitidas | {'bigquery.datasets.create', 'bigquery.datasets.get', 'bigquery.tables.getData', 'storage.buckets.create', 'storage.objects.list',
                                   'iam.serviceAccounts.create', 'iam.roles.update', 'resourcemanager.projects.setIamPolicy', 'serviceusage.services.enable'})
    r = gcp_sessao.post(f'https://cloudresourcemanager.googleapis.com/v1/projects/{PROJETO}:testIamPermissions', json={'permissions': pedidas}, timeout=30)
    r.raise_for_status()
    if set(r.json().get('permissions', [])) != permitidas:
        raise Divergencia(f'permissões no projeto: {r.json()}')
    print('OK: no projeto do Google, a identidade só cria e lista jobs')


def main(acao, *resto):
    import boto3, google.auth
    from google.auth.transport.requests import AuthorizedSession
    from google.cloud import bigquery, storage
    credencial, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    s3, gcs = boto3.client('s3', region_name='us-east-1'), BaldeGCS(storage.Client(PROJETO, credencial))
    if acao == 'provas':
        return provas(s3, AuthorizedSession(credencial), gcs)
    motor = MotorBigQuery(bigquery.Client(PROJETO, credencial, location=LOCAL))
    armazem = Armazem(motor, Limitador(gcs, motor), v.ler(ESQUEMA))
    if acao == 'publicar':
        publicar(resto[0], BaldeS3(s3), gcs, armazem)
    elif acao == 'ativar':
        voltar(resto[0], gcs, armazem); print('Versão ativa:', resto[0])


if __name__ == '__main__':
    if sys.argv[1:2] not in (['publicar'], ['ativar'], ['provas']) or len(sys.argv) != (2 if sys.argv[1] == 'provas' else 3):
        sys.exit(__doc__)
    main(*sys.argv[1:])
