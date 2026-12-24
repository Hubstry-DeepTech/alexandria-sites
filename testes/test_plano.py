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
