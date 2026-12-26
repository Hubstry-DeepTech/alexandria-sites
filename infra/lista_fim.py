"""Inventário de remoção. Não executa comandos destrutivos nem aceita nomes de recursos por parâmetro."""
import json, os, pathlib, re, subprocess, sys

PROJETO = 'innate-gizmo-464917-m6'
CONTA = '000185047928'
S3 = 'hubstry-alexandria-dados'


def ler(*args):
    return subprocess.check_output(args, text=True).strip()


def exigir(ok, mensagem):
    if not ok:
        sys.exit('Desligamento recusado: ' + mensagem)


def aws(servico, acao, *args):
    return ler('aws', servico, acao, '--region', 'us-east-1', *args)


def listar(nuvem):
    esquema = json.loads(pathlib.Path('dados/esquema/parquet.json').read_text())
    tabelas = set(esquema) | {'dados_' + t for t in esquema} | {'versao_ativa'}
    itens, nomes = [], []
    if nuvem == 'aws':
        dono = ('--bucket', S3, '--expected-bucket-owner', CONTA)
        aws('s3api', 'head-bucket', *dono)
        catalogo = ('--catalog-id', CONTA)
        exigir(aws('glue', 'get-database', *catalogo, '--name', 'alexandria',
                   '--query', 'Database.Name', '--output', 'text') == 'alexandria', 'catálogo')
        exigir(aws('athena', 'get-work-group', '--work-group', 'alexandria', '--output', 'text',
                   '--query', 'WorkGroup.Configuration.ResultConfiguration.OutputLocation')
               == f's3://{S3}/athena/resultados/', 'destino do workgroup')
        for acao, campo in [('list-named-queries', 'NamedQueryIds'), ('list-prepared-statements', 'PreparedStatements'),
                            ('list-notebook-metadata', 'NotebookMetadataList'), ('list-query-executions', 'QueryExecutionIds')]:
            valores = json.loads(aws('athena', acao, '--work-group', 'alexandria', '--query', campo, '--output', 'json'))
            exigir(isinstance(valores, list), acao)
            if campo == 'QueryExecutionIds':
                itens.append(['historico', sorted(valores)])
            else:
                exigir(not valores, 'conteúdo inesperado no workgroup: ' + campo)
        nomes = json.loads(aws('glue', 'get-tables', *catalogo, '--database-name', 'alexandria',
                               '--query', 'TableList[].Name', '--output', 'json'))
        resposta = json.loads(aws('s3api', 'list-object-versions', *dono, '--output', 'json'))
        exigir(not resposta.get('NextToken'), 'inventário S3 incompleto')
        objetos = []
        versoes = resposta.get('Versions') or []
        total = sum(o['Size'] for o in versoes)
        antigas = sum(o['Size'] for o in versoes if not o['IsLatest'])
        resultados = sum(o['Size'] for o in versoes if o['Key'].startswith('athena/resultados/'))
        itens.append(['bytes-total/anteriores/resultados', f'{total}/{antigas}/{resultados}'])
        for grupo in ('Versions', 'DeleteMarkers'):
            for o in resposta.get(grupo) or []:
                exigir(o['Key'].startswith(('athena/', 'controle/', 'selos/', 'versoes/')) and o['VersionId'], 'objeto S3 inesperado')
                objetos.append({'Key': o['Key'], 'VersionId': o['VersionId']})
        objetos.sort(key=lambda o: (o['Key'], o['VersionId']))
        for i in range(0, len(objetos), 1000):
            itens.append(['lote', {'Objects': objetos[i:i+1000], 'Quiet': True}])
        itens.append(['workgroup', 'alexandria'])
    else:
        estado = nuvem == 'estado'
        balde = 'gs://' + PROJETO + '-alexandria-' + ('estado' if estado else 'dados')
        b = json.loads(ler('gcloud', 'storage', 'buckets', 'describe', balde, '--raw', '--format=json'))
        exigir(str(b['projectNumber']) == os.environ['TF_VAR_numero_do_projeto'], 'bucket de outro projeto')
        itens.append(['desativar-soft-delete', balde])
        tamanho = ler('gcloud', 'storage', 'du', '--summarize', '--all-versions', balde)
        itens.append(['bytes-todas-geracoes', str(int(tamanho.split()[0]))])
        for linha in ler('gcloud', 'storage', 'ls', '--all-versions', '--recursive', balde).splitlines():
            if not linha or (linha.startswith(balde + '/') and linha.endswith(':')):
                continue
            prefixo = '(aws|gcp)' if estado else '(versoes|controle|selos)'
            exigir(re.fullmatch(re.escape(balde) + '/' + prefixo + r'/[a-zA-Z0-9_./-]+#[0-9]+', linha), 'geração inesperada: ' + linha)
            itens.append(['geracao', linha])
        if estado:
            itens.append(['bucket', balde])
        else:
            lista = json.loads(ler('bq', '--project_id=' + PROJETO, '--format=json', 'ls',
                                   '--max_results=1001', PROJETO + ':alexandria'))
            exigir(isinstance(lista, list) and len(lista) < 1001, 'inventário BigQuery incompleto')
            for t in lista:
                ref = t['tableReference']
                exigir((ref['projectId'], ref['datasetId']) == (PROJETO, 'alexandria'), 'dataset')
                nomes.append(ref['tableId'])
    exigir(isinstance(nomes, list), 'lista de tabelas ausente')
    for nome in nomes:
        carga = re.fullmatch(r'carga_[0-9a-f]{40}_(\w+)', nome)
        exigir(nome in tabelas or (nuvem == 'gcp' and carga and carga[1] in esquema), 'tabela inesperada: ' + nome)
        itens.append(['tabela', nome])
    for tipo, valor in sorted(itens, key=lambda x: (x[0], str(x[1]))):
        print(tipo, json.dumps(valor, sort_keys=True) if tipo in ('lote', 'historico') else valor, sep='\t')


if __name__ == '__main__':
    listar(sys.argv[1])
