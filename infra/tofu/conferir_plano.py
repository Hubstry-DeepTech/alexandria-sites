"""Trava do plano do OpenTofu: reprova qualquer mudança fora dos recursos da Alexandria.

  tofu show -json plano.tfplan | conferir_plano.py gcp|aws [--alterar | --destruir]

Sem opção, só aceita criar. --alterar aceita também mudança sem recriação. --destruir aceita só remoção.
Em todos os casos, vale a lista abaixo: endereço no código e identidade do recurso na nuvem.
"""
import json, sys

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
        'google_storage_bucket_iam_member.dados': {'bucket': DADOS_GCP, 'role': 'roles/storage.objectUser', 'member': 'serviceAccount:' + CONTA},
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
            for campo, esperado in PERMITIDOS[nuvem][e].items():
                atual = valores.get(campo)
                if (sorted(atual) if isinstance(atual, list) else atual) != esperado:
                    problemas.append(f'{e}: {campo} = {atual!r}, esperado {esperado!r}')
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
