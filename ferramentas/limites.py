"""Limites de consulta da Alexandria (dias e meses em UTC).

BigQuery: 20 GiB por consulta, 50 GiB por dia e 500 GiB por mês. Athena: 1 GB por consulta e 50 GB por mês.

São controles deste programa, não cotas das nuvens: quem consultar por fora dele não é impedido, só contabilizado,
no BigQuery quando usar a mesma conta de serviço e no Athena quando usar o mesmo grupo de trabalho. No Athena, o teto
por consulta também é imposto pelo próprio grupo de trabalho.

Cada nuvem tem o seu registro, no seu armazenamento, como uma sequência numerada que só cresce: cada mudança cria um
arquivo novo, e a identidade do fluxo não pode apagar nem trocar os anteriores. A cada consulta ele é conferido com o que
o serviço diz ter executado. Se faltar algum pedaço, nada é consultado. A reserva vem antes do envio e pelo valor máximo;
por isso, consultas simultâneas, canceladas ou interrompidas não passam do limite.
"""
import collections, datetime, json, uuid

MIB, GIB = 2**20, 2**30
GB = 10**9
Limites = collections.namedtuple('Limites', 'por_consulta por_dia por_mes')
BIGQUERY = Limites(20 * GIB, 50 * GIB, 500 * GIB)
ATHENA = Limites(1 * GB, 50 * GB, 50 * GB)  # sem limite diário próprio: o mensal vale também para o dia
MINIMO_POR_TABELA = 10 * MIB  # o BigQuery cobra pelo menos isso por tabela citada
ETIQUETAS = {'projeto': 'alexandria'}
SEM_JOB = datetime.timedelta(hours=1)


class LimiteExcedido(RuntimeError):
    pass


class RegistroPerdido(RuntimeError):
    """Falta parte do registro de consumo. Um administrador precisa restaurar o arquivo apagado antes de continuar."""


class Conflito(RuntimeError):
    """Outra execução gravou o registro primeiro."""


class Limitador:
    def __init__(self, balde, motor, agora=lambda: datetime.datetime.now(datetime.timezone.utc), tentativas=8, limites=BIGQUERY):
        self.balde, self.motor, self.agora, self.tentativas, self.limites = balde, motor, agora, tentativas, limites

    def _ultimo(self, mes):
        """Último registro do mês e o número dele. A sequência precisa estar completa desde o 1."""
        # Ler as testemunhas antes do diário: uma gravação concorrente pode
        # aumentar o diário, nunca produzir uma falsa perda da cauda.
        selos = self.balde.listar(f'selos/{mes}/')
        nomes = sorted(self.balde.listar(f'controle/{mes}/'))
        if nomes != [f'controle/{mes}/{n:08d}.json' for n in range(1, len(nomes) + 1)]:
            raise RegistroPerdido(f'controle/{mes}/: a sequência tem falhas')
        if selos and max(selos).split('/')[-1] > f'{len(nomes):08d}':
            raise RegistroPerdido(f'controle/{mes}/: o fim do registro não existe')
        if not nomes:
            return {'mes': mes, 'jobs': {}}, 0
        bruto, _ = self.balde.ler(nomes[-1])
        if bruto is None:
            raise RegistroPerdido(f'{nomes[-1]} sumiu durante a leitura')
        r = json.loads(bruto)
        if r['mes'] != mes:
            raise ValueError(f'{nomes[-1]}: mês trocado')
        return r, len(nomes)

    def _atualizar(self, mudar):
        """Lê, muda e grava com o número seguinte. Se outra execução já o usou, recomeça."""
        for _ in range(self.tentativas):
            agora = self.agora()
            mes = f'{agora:%Y-%m}'
            inicio = agora.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            # Os jobs vêm primeiro: a reserva de cada um deles já tem de estar no registro lido em seguida
            anterior, _ = self._ultimo(f'{inicio - datetime.timedelta(days=1):%Y-%m}')
            pendentes = {i: e for i, e in anterior['jobs'].items() if e['faturado'] is None}
            desde = min([inicio] + [datetime.datetime.fromisoformat(e['hora']) for e in pendentes.values()])
            jobs = [j for j in self.motor.jobs_desde(desde) if j['criado'] >= inicio or j['id'] in pendentes]
            r, numero = self._ultimo(mes)
            for i, e in pendentes.items():
                r['jobs'].setdefault(i, e)
            self._reconciliar(r, agora, numero, jobs, inicio)
            mudar(r, agora)
            try:
                self.balde.criar(f'controle/{mes}/{numero + 1:08d}.json', json.dumps(r, sort_keys=True).encode())
                self.balde.criar(f'selos/{mes}/{numero + 1:08d}', b'1')
                return r
            except Conflito:
                continue
        raise LimiteExcedido('muitas execuções ao mesmo tempo disputam o registro de consumo; nada foi consultado')

    def _reconciliar(self, r, agora, numero, jobs, inicio):
        """Só um resultado final com métrica conhecida liquida uma reserva."""
        vistos = set()
        if jobs and not numero:
            # Todo job nasce de uma reserva. Só é normal não haver registro se ela foi feita na virada do mês.
            anterior, _ = self._ultimo(f'{inicio - datetime.timedelta(days=1):%Y-%m}')
            if any(j['id'] not in anterior['jobs'] for j in jobs):
                raise RegistroPerdido(f'controle/{agora:%Y-%m}/: o serviço mostra consultas, mas o registro do mês não existe')
        for j in jobs:
            if j['id'] in vistos:
                raise RegistroPerdido('duas execuções para a mesma reserva')
            vistos.add(j['id'])
            e = r['jobs'].setdefault(j['id'], {'dia': j['criado'].strftime('%Y-%m-%d'), 'reservado': 0, 'hora': j['criado'].isoformat(), 'faturado': None, 'origem': 'encontrado no serviço'})
            if j['terminado']:
                if not isinstance(j['faturado'], int) or j['faturado'] < 0:
                    raise RegistroPerdido('execução sem faturamento conhecido')
                e['faturado'] = j['faturado']
                e['dia'] = j['criado'].astimezone(datetime.timezone.utc).date().isoformat()
            else:
                e['faturado'] = None
                e['reservado'] = max(e['reservado'], j['teto'] or self.limites.por_consulta)
        for i, e in r['jobs'].items():
            if e['faturado'] is None and i not in vistos and agora - datetime.datetime.fromisoformat(e['hora']) > SEM_JOB:
                raise RegistroPerdido(f'{i}: reserva sem execução comprovada; conferir antes de continuar')

    @staticmethod
    def consumo(r, dia):
        usado = [(dia, e['reservado']) if e['faturado'] is None else (e['dia'], e['faturado'])
                 for e in r['jobs'].values() if e['faturado'] is None or e['dia'].startswith(r['mes'])]
        return sum(b for d, b in usado if d == dia), sum(b for _, b in usado)

    def _reservar(self, job, teto):
        def mudar(r, agora):
            dia, mes = self.consumo(r, f'{agora:%Y-%m-%d}')
            if dia + teto > self.limites.por_dia:
                raise LimiteExcedido(f'limite diário: {dia / GIB:.2f} GiB usados, a consulta pede até {teto / GIB:.2f} GiB')
            if mes + teto > self.limites.por_mes:
                raise LimiteExcedido(f'limite mensal: {mes / GIB:.2f} GiB usados, a consulta pede até {teto / GIB:.2f} GiB')
            r['jobs'][job] = {'dia': f'{agora:%Y-%m-%d}', 'hora': agora.isoformat(), 'reservado': teto, 'faturado': None, 'origem': 'alexandria'}
        self._atualizar(mudar)

    def _confirmar(self, job):
        """Última conferência antes de enviar: a reserva ainda precisa estar no registro."""
        if not any(job in self._ultimo(f'{m:%Y-%m}')[0]['jobs'] for m in {self.agora(), self.agora() - datetime.timedelta(minutes=5)}):
            raise RegistroPerdido('a reserva sumiu do registro antes do envio; nada foi consultado')

    def consultar(self, sql, parametros=None):
        """Simula, confere o saldo, reserva e só então executa. Devolve as linhas."""
        previsto, tabelas = self.motor.simular(sql, parametros)
        if tabelas is None:  # o serviço não sabe prever: reserva-se o máximo que a consulta pode ler
            teto = previsto
        else:
            teto = max(-(-previsto // MIB) * MIB + tabelas * MIB, max(tabelas, 1) * MINIMO_POR_TABELA)
        if teto > self.limites.por_consulta:
            raise LimiteExcedido(f'limite por consulta: seriam até {teto / GIB:.2f} GiB')
        job = f'alexandria-{uuid.uuid4().hex}'
        self._reservar(job, teto)
        self._confirmar(job)
        try:
            return self.motor.executar(sql, parametros, job, teto)
        finally:
            self._atualizar(lambda r, agora: None)  # troca a reserva pelo que foi cobrado de fato
