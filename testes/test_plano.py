"""Trava do plano: parte de planos simulados aprovados e estraga um ponto de cada vez. Uso: test_plano.py PASTA_DOS_PLANOS"""
import copy, json, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / 'infra/tofu'))
from conferir_plano import PERMITIDOS, conferir

PASTA = pathlib.Path(sys.argv.pop(1))
BASE = {n: json.loads((PASTA / f'{n}.json').read_text()) for n in ('gcp', 'aws')}
FLUXO = 'Hubstry-DeepTech/alexandria-sites/.github/workflows/dados.yml@refs/heads/main'


def rec(plano, endereco):
    return next(r for r in plano['resource_changes'] if r['address'] == endereco)


class Plano(unittest.TestCase):
    def test_destruicao_nao_remove_vinculo_de_outra_conta(self):
        p = copy.deepcopy(BASE['gcp'])
        for r in p['resource_changes']:
            if r['mode'] == 'managed':
                r['change'].update(actions=['delete'], before=r['change']['after'], after=None)
        self.assertEqual(conferir(p, 'gcp', 'destruir'), [])
        vinculo = rec(p, 'google_service_account_iam_member.github')['change']['before']
        vinculo['service_account_id'] = 'projects/outro/serviceAccounts/outra'
        self.assertTrue(conferir(p, 'gcp', 'destruir'))

    def reprova(self, nuvem, endereco, mudar, trecho, modo='criar'):
        p = copy.deepcopy(BASE[nuvem]); mudar(rec(p, endereco))
        self.assertRegex('\n'.join(conferir(p, nuvem, modo)), trecho)

    def test_criacao_completa_aprovada(self):
        for n, p in BASE.items():
            self.assertEqual(conferir(p, n), [])
            self.assertEqual({r['address'] for r in p['resource_changes'] if r['mode'] == 'managed'}, set(PERMITIDOS[n]))

    def test_recurso_alheio(self):
        for tipo in ('google_project_iam_policy', 'google_project_iam_binding', 'google_service_usage_consumer_quota_override', 'google_storage_bucket'):
            self.reprova('gcp', 'google_storage_bucket.dados', lambda r: r.update(address=f'{tipo}.outro'), 'fora da lista')

    def test_mesmo_endereco_apontando_para_outro_recurso(self):
        self.reprova('gcp', 'google_bigquery_dataset.alexandria', lambda r: r['change']['after'].update(dataset_id='mkt_analytics_marts'), 'mkt_analytics')
        self.reprova('gcp', 'google_storage_bucket.dados', lambda r: r['change']['after'].update(project='outro'), 'project')
        self.reprova('aws', 'aws_iam_role.dados', lambda r: r['change']['after'].update(name='github-alexandria-sites'), 'github-alexandria-sites')

    def test_permissao_ampliada(self):
        self.reprova('gcp', 'google_project_iam_member.jobs', lambda r: r['change']['after'].update(role='roles/editor'), 'roles/editor')
        self.reprova('gcp', 'google_project_iam_custom_role.jobs', lambda r: r['change']['after']['permissions'].append('bigquery.datasets.create'), 'permissions')

    def test_campo_desconhecido_reprova(self):
        self.reprova('gcp', 'google_storage_bucket.dados', lambda r: r['change']['after'].pop('name'), 'name = None')

    def test_apagar_recriar_e_importar(self):
        for acoes in (['delete'], ['delete', 'create'], ['create', 'delete'], ['forget'], ['update']):
            self.reprova('aws', 'aws_s3_bucket.dados', lambda r: r['change'].update(actions=acoes), 'não autorizada')
        self.reprova('aws', 'aws_s3_bucket.dados', lambda r: r['change'].update(importing={'id': 'x'}), 'importação')

    def test_modos(self):
        p = copy.deepcopy(BASE['aws']); r = rec(p, 'aws_iam_role.dados')
        r['change'].update(actions=['update'], before=r['change']['after'])
        self.assertEqual(conferir(p, 'aws', 'alterar'), [])
        for r in p['resource_changes']:
            if r['mode'] == 'managed': r['change'].update(actions=['delete'], before=r['change']['after'], after=None)
        self.assertEqual(conferir(p, 'aws', 'destruir'), [])
        rec(p, 'aws_s3_bucket.dados')['change']['before']['bucket'] = 'alexandria-landing-2025'
        self.assertIn('alexandria-landing-2025', conferir(p, 'aws', 'destruir')[0])

    def test_plano_incompleto_ou_estranho(self):
        self.assertTrue(conferir({}, 'gcp')); self.assertTrue(conferir(BASE['gcp'] | {'errored': True}, 'gcp')); self.assertTrue(conferir(BASE['gcp'] | {'format_version': '2.0'}, 'gcp'))

    def politica(self, endereco, campo, mudar):
        def f(r):
            p = json.loads(r['change']['after'][campo]); mudar(p['Statement']); r['change']['after'][campo] = json.dumps(p)
        self.reprova('aws', endereco, f, campo)

    def test_conteudo_da_confianca_na_aws(self):
        for mudar in (lambda s: s[0]['Principal'].update(Federated='*'), lambda s: s[0].update(Action='sts:*'), lambda s: s[0].pop('Condition'),
                      lambda s: s[0]['Condition'].update(StringLike={'x': '*'}), lambda s: s.append({'Effect': 'Allow', 'Principal': '*', 'Action': 'sts:AssumeRole'}),
                      *(lambda s, k=k: s[0]['Condition']['StringEquals'].pop(f'token.actions.githubusercontent.com:{k}') for k in ('aud', 'sub', 'repository_id', 'job_workflow_ref'))):
            self.politica('aws_iam_role.dados', 'assume_role_policy', mudar)

    def test_acoes_e_recursos_na_aws(self):
        def regra(s, sid): return next(r for r in s if r['Sid'] == sid)
        for mudar in (lambda s: regra(s, 'LerGravarELimparDados')['Action'].append('s3:DeleteObjectVersion'), lambda s: regra(s, 'LerGravarELimparDados').update(Resource='arn:aws:s3:::alexandria-landing-2025/*'),
                      lambda s: regra(s, 'LerGravarELimparDados').update(Resource='*'), lambda s: regra(s, 'ListarSoAsPastasDoFluxo').pop('Condition'), lambda s: regra(s, 'LerGravarELimparDados').update(NotAction='iam:*'),
                      lambda s: regra(s, 'LerEGravarSemApagar')['Action'].append('s3:DeleteObject'), lambda s: s.append({'Effect': 'Allow', 'Action': 'iam:PassRole', 'Resource': '*'})):
            self.politica('aws_iam_role_policy.dados', 'policy', mudar)
        # Outras frentes da mesma conta: grupo de trabalho, catálogo e mudança do próprio teto
        for mudar in (lambda s: regra(s, 'ConsultarSoNoProprioGrupo').update(Resource='arn:aws:athena:us-east-1:000185047928:workgroup/*'), lambda s: regra(s, 'ConsultarSoNoProprioGrupo')['Action'].append('athena:UpdateWorkGroup'),
                      lambda s: regra(s, 'SoOCatalogoDaAlexandria')['Resource'].append('arn:aws:glue:us-east-1:000185047928:database/*'), lambda s: regra(s, 'SoOCatalogoDaAlexandria')['Action'].append('glue:DeleteTable')):
            self.politica('aws_iam_role_policy.dados', 'policy', mudar)
        self.politica('aws_s3_bucket_policy.dados', 'policy', lambda s: s.remove(regra(s, 'RegistroDeConsumoSoCresce')))
        self.politica('aws_s3_bucket_policy.dados', 'policy', lambda s: s.append({'Effect': 'Allow', 'Principal': '*', 'Action': 's3:GetObject', 'Resource': '*'}))
        self.reprova('aws', 'aws_s3_bucket_public_access_block.dados', lambda r: r['change']['after'].update(block_public_policy=False), 'block_public_policy')

    def test_teto_e_destino_do_athena(self):
        e = 'aws_athena_workgroup.alexandria'
        for campo, valor in (('bytes_scanned_cutoff_per_query', 10**12), ('bytes_scanned_cutoff_per_query', None), ('enforce_workgroup_configuration', False), ('execution_role', 'arn:aws:iam::1:role/x')):
            self.reprova('aws', e, lambda r: r['change']['after']['configuration'][0].update({campo: valor}), campo)
        self.reprova('aws', e, lambda r: r['change']['after']['configuration'][0]['result_configuration'][0].update(output_location='s3://alexandria-landing-2025/'), 'alexandria-landing-2025')
        self.reprova('aws', 'aws_glue_catalog_database.alexandria', lambda r: r['change']['after'].update(name='default'), 'default')

    def test_projeto_do_google_e_o_que_recebe_os_creditos(self):
        for r in BASE['gcp']['resource_changes']:
            if 'project' in (r['change']['after'] or {}): self.assertEqual(r['change']['after']['project'], 'innate-gizmo-464917-m6', r['address'])
        self.reprova('gcp', 'google_project_iam_custom_role.jobs', lambda r: r['change']['after']['permissions'].append('bigquery.jobs.list'), 'permissions')

    def test_porta_lateral_no_papel_da_aws(self):
        p = copy.deepcopy(BASE['aws'])
        next(r for r in p['configuration']['root_module']['resources'] if r['address'] == 'aws_iam_role.dados')['expressions']['managed_policy_arns'] = {}
        self.assertRegex('\n'.join(conferir(p, 'aws')), 'managed_policy_arns')

    def test_conteudo_da_confianca_no_google(self):
        e = 'google_iam_workload_identity_pool_provider.github'
        for campo, valor in (('attribute_condition', 'true'), ('attribute_condition', None), ('attribute_mapping', {'google.subject': 'assertion.actor'}), ('aws', [{'account_id': '1'}]),
                             ('oidc', [{'issuer_uri': 'https://outro', 'allowed_audiences': None, 'discovery_uri': None, 'jwks_json': None}])):
            self.reprova('gcp', e, lambda r: r['change']['after'].update({campo: valor}), campo)
        e = 'google_service_account_iam_member.github'
        for membro in ('allUsers', 'principalSet://iam.googleapis.com/projects/1/locations/global/workloadIdentityPools/alexandria-github/*'):
            self.reprova('gcp', e, lambda r: r['change']['after'].update(member=membro), 'member')
        self.reprova('gcp', e, lambda r: r['change']['after'].update(service_account_id='projects/innate-gizmo-464917-m6/serviceAccounts/outra'), 'service_account_id')
        self.reprova('gcp', e, lambda r: r['change']['after_unknown'].update(member=True), 'só seria conhecido')

    def test_registro_de_consumo_nao_pode_ser_apagado_pelo_fluxo(self):
        self.reprova('gcp', 'google_storage_bucket_iam_member.limpar', lambda r: r['change']['after'].update(condition=[]), 'condition')
        self.reprova('gcp', 'google_storage_bucket_iam_member.criar', lambda r: r['change']['after'].update(role='roles/storage.objectUser'), 'role')

    def test_somente_o_fluxo_de_dados_entra(self):
        c = rec(BASE['gcp'], 'google_iam_workload_identity_pool_provider.github')['change']['after']['attribute_condition']
        self.assertEqual(c.split(' && ')[2], f"assertion.job_workflow_ref == '{FLUXO}'"); self.assertNotIn('||', c)
        s = json.loads(rec(BASE['aws'], 'aws_iam_role.dados')['change']['after']['assume_role_policy'])['Statement']
        s = s if isinstance(s, dict) else s[0]
        sites = json.loads((pathlib.Path(__file__).parent.parent / 'infra/aws/confianca-github.json').read_text())['Statement'][0]
        esperado = {k: x.replace('publicar.yml', 'dados.yml') for k, x in sites['Condition']['StringEquals'].items()}
        self.assertEqual((s['Condition'], s['Action']), ({'StringEquals': esperado}, 'sts:AssumeRoleWithWebIdentity'))


if __name__ == '__main__':
    unittest.main()
