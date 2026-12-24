"""Limites de consulta da Alexandria no BigQuery: 20 GiB por consulta, 50 GiB por dia e 500 GiB por mês (dias em UTC).

São controles deste programa, não cotas do Google: quem consultar por fora dele não é impedido, só contabilizado
quando usar a mesma conta de serviço. O registro fica no Cloud Storage e é refeito, a cada consulta, com os jobs
que o BigQuery diz ter executado. Na dúvida, a consulta é recusada.
"""
import datetime, json, uuid

MIB, GIB = 2**20, 2**30
POR_CONSULTA, POR_DIA, POR_MES = 20 * GIB, 50 * GIB, 500 * GIB
MINIMO_POR_TABELA = 10 * MIB  # o BigQuery cobra pelo menos isso por tabela citada
ETIQUETAS = {'projeto': 'alexandria'}
SEM_JOB = datetime.timedelta(hours=1)


class LimiteExcedido(RuntimeError):
    pass


class Conflito(RuntimeError):
    """Outra execução gravou o registro primeiro."""


class Limitador:
    def __init__(self, balde, motor, agora=lambda: datetime.datetime.now(datetime.timezone.utc), tentativas=8):
        self.balde, self.motor, self.agora, self.tentativas = balde, motor, agora, tentativas

    def _atualizar(self, mudar):
        """Lê, muda e grava só se ninguém gravou no meio. Registro ilegível interrompe tudo."""
        for _ in range(self.tentativas):
            agora = self.agora()
            nome = f'controle/consumo-{agora:%Y-%m}.json'
            bruto, geracao = self.balde.ler(nome)
            r = json.loads(bruto) if bruto is not None else {'mes': f'{agora:%Y-%m}', 'jobs': {}}
            if r['mes'] != f'{agora:%Y-%m}':
                raise ValueError(f'{nome}: mês trocado')
            self._reconciliar(r, agora)
            mudar(r, agora)
            try:
                self.balde.substituir(nome, json.dumps(r, indent=1, sort_keys=True).encode(), geracao)
                return r
            except Conflito:
                continue
        raise LimiteExcedido('muitas execuções ao mesmo tempo disputam o registro de consumo; nada foi consultado')

    def _reconciliar(self, r, agora):
        """O que o BigQuery cobrou prevalece sobre o que foi reservado."""
        inicio = agora.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        vistos = set()
        for j in self.motor.jobs_desde(inicio):
            vistos.add(j['id'])
            e = r['jobs'].setdefault(j['id'], {'dia': j['criado'].strftime('%Y-%m-%d'), 'reservado': 0, 'hora': j['criado'].isoformat(), 'faturado': None, 'origem': 'encontrado no BigQuery'})
            if j['terminado']:
                e['faturado'] = j['faturado']
            else:
                e['reservado'] = max(e['reservado'], j['teto'] or POR_CONSULTA)
        for i, e in r['jobs'].items():
            # Reserva sem job correspondente: o processo caiu antes de enviar a consulta
            if e['faturado'] is None and i not in vistos and agora - datetime.datetime.fromisoformat(e['hora']) > SEM_JOB and not self.motor.existe(i):
                e['faturado'], e['origem'] = 0, 'nunca chegou ao BigQuery'

    @staticmethod
    def consumo(r, dia):
        usado = [(e['dia'], e['reservado'] if e['faturado'] is None else e['faturado']) for e in r['jobs'].values()]
        return sum(b for d, b in usado if d == dia), sum(b for _, b in usado)

    def _reservar(self, job, teto):
        def mudar(r, agora):
            dia, mes = self.consumo(r, f'{agora:%Y-%m-%d}')
            if dia + teto > POR_DIA:
                raise LimiteExcedido(f'limite diário: {dia / GIB:.2f} GiB usados, a consulta pede até {teto / GIB:.2f} GiB')
            if mes + teto > POR_MES:
                raise LimiteExcedido(f'limite mensal: {mes / GIB:.2f} GiB usados, a consulta pede até {teto / GIB:.2f} GiB')
            r['jobs'][job] = {'dia': f'{agora:%Y-%m-%d}', 'hora': agora.isoformat(), 'reservado': teto, 'faturado': None, 'origem': 'alexandria'}
        self._atualizar(mudar)

    def consultar(self, sql, parametros=None):
        """Simula, confere o saldo, reserva e só então executa. Devolve as linhas."""
        previsto, tabelas = self.motor.simular(sql, parametros)
        teto = max(-(-previsto // MIB) * MIB + tabelas * MIB, max(tabelas, 1) * MINIMO_POR_TABELA)
        if teto > POR_CONSULTA:
            raise LimiteExcedido(f'limite por consulta: seriam até {teto / GIB:.2f} GiB')
        job = f'alexandria-{uuid.uuid4().hex}'
        self._reservar(job, teto)
        try:
            return self.motor.executar(sql, parametros, job, teto)
        finally:
            self._atualizar(lambda r, agora: None)  # troca a reserva pelo que foi cobrado de fato
