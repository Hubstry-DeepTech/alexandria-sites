"""Trava do plano do OpenTofu: reprova qualquer mudança fora dos recursos da Alexandria.

  tofu show -json plano.tfplan | conferir_plano.py gcp|aws [--alterar | --destruir]

Sem opção, só aceita criar. --alterar aceita também mudança sem recriação. --destruir aceita só remoção.
Em todos os casos, vale a lista abaixo: endereço no código e identidade do recurso na nuvem.
O que será criado ou alterado também precisa ter exatamente as permissões, as condições e as proteções de CONTEUDO,
escritas aqui à parte do código do OpenTofu. Mudar uma permissão exige mudar os dois arquivos, no mesmo pull request.
"""
import json, re, sys

DADOS_GCP, DADOS_AWS = 'hubstry-app-alexandria-dados', 'hubstry-alexandria-dados'
CONTA = 'alexandria-dados@hubstry-app.iam.gserviceaccount.com'
# endereço: campos que identificam o recurso e o alcance dele
PERMITIDOS = {
    'gcp': {
        'google_storage_bucket.dados': {'name': DADOS_GCP, 'project': 'hubstry-app', 'force_destroy': False, 'public_access_prevention': 'enforced'},
        'google_bigquery_dataset.alexandria': {'dataset_id': 'alexandria', 'project': 'hubstry-app', 'delete_contents_on_destroy': False},
        'google_service_account.dados': {'account_id': 'alexandria-dados', 'project': 'hubstry-app'},
        'google_iam_workload_identity_pool.github': {'workload_identity_pool_id': 'alexandria-github', 'project': 'hubstry-app'},
        'google_iam_workload_identity_pool_provider.github': {'workload_identity_pool_id': 'alexandria-github', 'workload_identity_pool_provider_id': 'alexandria-dados', 'project': 'hubstry-app'},
        'google_service_account_iam_member.github': {'role': 'roles/iam.workloadIdentityUser'},
        **{f'google_storage_bucket_iam_member.{n}': {'bucket': DADOS_GCP, 'role': f'roles/storage.{p}', 'member': 'serviceAccount:' + CONTA} for n, p in (('ler', 'objectViewer'), ('criar', 'objectCreator'), ('limpar', 'objectUser'))},
        'google_bigquery_dataset_iam_member.dados': {'dataset_id': 'alexandria', 'project': 'hubstry-app', 'role': 'roles/bigquery.dataEditor', 'member': 'serviceAccount:' + CONTA},
        'google_project_iam_custom_role.jobs': {'role_id': 'alexandria_jobs', 'project': 'hubstry-app', 'permissions': ['bigquery.jobs.create', 'bigquery.jobs.list']},
        'google_project_iam_member.jobs': {'project': 'hubstry-app', 'role': 'projects/hubstry-app/roles/alexandria_jobs', 'member': 'serviceAccount:' + CONTA},
        'google_billing_budget.alexandria': {'display_name': 'Alexandria: alerta mensal bruto de R$ 30'},
    },
    'aws': {
        'aws_s3_bucket.dados': {'bucket': DADOS_AWS, 'force_destroy': False},
        **{f'aws_s3_bucket_{t}.dados': {'bucket': DADOS_AWS} for t in ('versioning', 'public_access_block', 'ownership_controls', 'server_side_encryption_configuration', 'lifecycle_configuration', 'policy')},
        'aws_iam_role.dados': {'name': 'github-alexandria-dados'},
        'aws_iam_role_policy.dados': {'name': 'dados-alexandria', 'role': 'github-alexandria-dados'},
        'aws_budgets_budget.alexandria': {'name': 'alexandria-alerta-mensal-bruto'},
    },
}


ASSUNTO = 'repo:Hubstry-DeepTech@218288586/alexandria-sites@1509988711:ref:refs/heads/main'
FLUXO = 'Hubstry-DeepTech/alexandria-sites/.github/workflows/dados.yml@refs/heads/main'
EMISSOR, BUCKET = 'token.actions.githubusercontent.com', f'arn:aws:s3:::{DADOS_AWS}'


def politica(*regras):
    return {'Version': '2012-10-17', 'Statement': list(regras)}


# Permissões, condições e proteções que o plano precisa ter, por extenso. Campo ausente vale como None, [] ou False.
CONTEUDO = {
    'google_storage_bucket.dados': {'uniform_bucket_level_access': True, 'versioning': [{'enabled': True}], 'location': 'US-CENTRAL1'},
    'google_bigquery_dataset.alexandria': {'location': 'US'},
    'google_iam_workload_identity_pool_provider.github': {
        'attribute_condition': f"assertion.sub == '{ASSUNTO}' && assertion.repository_id == '1509988711' && assertion.job_workflow_ref == '{FLUXO}'",
        'attribute_mapping': {'google.subject': 'assertion.sub'}, 'aws': None, 'saml': None, 'x509': None,
        'oidc': [{'allowed_audiences': None, 'discovery_uri': None, 'issuer_uri': f'https://{EMISSOR}', 'jwks_json': None}]},
    'google_service_account_iam_member.github': {
        'service_account_id': f'projects/hubstry-app/serviceAccounts/{CONTA}', 'condition': None,
        'member': re.compile(r'principal://iam\.googleapis\.com/projects/[0-9]+/locations/global/workloadIdentityPools/alexandria-github/subject/' + re.escape(ASSUNTO))},
    'google_storage_bucket_iam_member.ler': {'condition': None},
    'google_storage_bucket_iam_member.criar': {'condition': None},
    'google_storage_bucket_iam_member.limpar': {'condition': [{'description': None, 'title': 'somente versoes', 'expression': f'resource.name.startsWith("projects/_/buckets/{DADOS_GCP}/objects/versoes/")'}]},
    'google_bigquery_dataset_iam_member.dados': {'condition': None},
    'google_project_iam_member.jobs': {'condition': None},
    'aws_s3_bucket_versioning.dados': {'versioning_configuration': [{'status': 'Enabled'}]},
    'aws_s3_bucket_public_access_block.dados': dict.fromkeys(('block_public_acls', 'block_public_policy', 'ignore_public_acls', 'restrict_public_buckets'), True),
    'aws_s3_bucket_ownership_controls.dados': {'rule': [{'object_ownership': 'BucketOwnerEnforced'}]},
    'aws_s3_bucket_policy.dados': {'policy': politica(
        {'Sid': 'SomenteConexaoCifrada', 'Effect': 'Deny', 'Principal': '*', 'Action': 's3:*', 'Resource': [BUCKET, f'{BUCKET}/*'], 'Condition': {'Bool': {'aws:SecureTransport': 'false'}}})},
    'aws_iam_role.dados': {'max_session_duration': 3600, 'path': '/', 'permissions_boundary': None, 'assume_role_policy': politica(
        {'Sid': 'SomenteFluxoDeDadosNaMain', 'Effect': 'Allow', 'Principal': {'Federated': f'arn:aws:iam::000185047928:oidc-provider/{EMISSOR}'}, 'Action': 'sts:AssumeRoleWithWebIdentity',
         'Condition': {'StringEquals': {f'{EMISSOR}:aud': 'sts.amazonaws.com', f'{EMISSOR}:sub': ASSUNTO, f'{EMISSOR}:repository_id': '1509988711', f'{EMISSOR}:job_workflow_ref': FLUXO}}})},
    'aws_iam_role_policy.dados': {'policy': politica(
        {'Sid': 'ListarVersoes', 'Effect': 'Allow', 'Action': 's3:ListBucket', 'Resource': BUCKET, 'Condition': {'StringLike': {'s3:prefix': 'versoes/*'}}},
        {'Sid': 'LerGravarELimparVersoes', 'Effect': 'Allow', 'Action': ['s3:DeleteObject', 's3:GetObject', 's3:PutObject'], 'Resource': f'{BUCKET}/versoes/*'})},
}
# Outras portas de entrada para permissões num papel da AWS. Não podem aparecer no código.
PROIBIDOS_NO_CODIGO = {'aws_iam_role.dados': {'inline_policy', 'managed_policy_arns'}}


def normal(x):
    """Ordem de listas e lista de um só elemento não mudam o sentido de uma política."""
    if isinstance(x, dict):
        return {k: normal(v) for k, v in x.items()}
    if isinstance(x, list):
        itens = sorted((normal(i) for i in x), key=lambda i: json.dumps(i, sort_keys=True))
        return itens[0] if len(itens) == 1 else itens
    return x


def igual(atual, esperado):
    if isinstance(esperado, re.Pattern):
        return isinstance(atual, str) and bool(esperado.fullmatch(atual))
    if esperado is None:
        return atual in (None, [], False, '')
    if isinstance(esperado, dict) and isinstance(atual, str):
        try:
            atual = json.loads(atual)
        except ValueError:
            return False
    return type(normal(atual)) is type(normal(esperado)) and normal(atual) == normal(esperado)


def conferir(plano, nuvem, modo='criar'):
    """Devolve a lista de problemas. Campo de identidade ainda desconhecido no plano também reprova."""
    aceitas = {'criar': [['create']], 'alterar': [['create'], ['update']], 'destruir': [['delete']]}[modo]
    problemas = []
    if not str(plano.get('format_version', '')).startswith('1.') or 'resource_changes' not in plano:
        return ['formato de plano desconhecido']
    if plano.get('errored') or plano.get('complete') is False:
        problemas.append('plano com erro ou incompleto')
    for r in plano['resource_changes']:
        e, acoes = r['address'], r['change']['actions']
        if r.get('mode') == 'data':
            if acoes not in (['read'], ['no-op']):
                problemas.append(f'{e}: ação {acoes} em consulta')
            continue
        if e not in PERMITIDOS[nuvem]:
            problemas.append(f'{e}: recurso fora da lista da Alexandria'); continue
        if r['change'].get('importing') or r.get('previous_address') or r.get('deposed'):
            problemas.append(f'{e}: importação, mudança de endereço ou sobra de recriação')
        if acoes == ['no-op']:
            continue
        if acoes not in aceitas:
            problemas.append(f'{e}: ação {"+".join(acoes)} não autorizada no modo {modo}')
        for lado in ('before', 'after'):
            valores = r['change'].get(lado)
            if valores is None:
                continue
            exigidos = PERMITIDOS[nuvem][e] | (CONTEUDO.get(e, {}) if lado == 'after' else {})
            for campo, esperado in exigidos.items():
                atual = valores.get(campo)
                if lado == 'after' and (r['change'].get('after_unknown') or {}).get(campo) is True:
                    problemas.append(f'{e}: {campo} só seria conhecido depois de aplicar')
                elif not igual(atual, esperado):
                    problemas.append(f'{e}: {campo} = {atual!r}, esperado {esperado!r}')
    for r in plano.get('configuration', {}).get('root_module', {}).get('resources', []):
        if sobra := PROIBIDOS_NO_CODIGO.get(r['address'], set()) & set(r.get('expressions', {})):
            problemas.append(f'{r["address"]}: {", ".join(sorted(sobra))} não é permitido')
    if plano.get('configuration', {}).get('root_module', {}).get('module_calls'):
        problemas.append('módulos externos não são permitidos')
    return problemas


if __name__ == '__main__':
    args = sys.argv[1:]
    if not args or args[0] not in PERMITIDOS or args[1:] not in ([], ['--alterar'], ['--destruir']):
        sys.exit(__doc__)
    plano = json.load(sys.stdin)
    problemas = conferir(plano, args[0], args[1][2:] if args[1:] else 'criar')
    contagem = {}
    for r in plano.get('resource_changes', []):
        chave = '+'.join(r['change']['actions']); contagem[chave] = contagem.get(chave, 0) + 1
    print('Ações do plano:', contagem or 'nenhuma')
    if problemas:
        sys.exit('REPROVADO\n' + '\n'.join(problemas))
    print('OK: o plano só alcança recursos da Alexandria')
