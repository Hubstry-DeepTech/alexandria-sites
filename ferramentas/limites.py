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


class LimiteExcedido(RuntimeError):
    pass


class RegistroPerdido(RuntimeError):
    """Falta parte do registro de consumo. Um administrador precisa restaurar o arquivo apagado antes de continuar."""


class Conflito(RuntimeError):
    """Outra execução gravou o registro primeiro."""


class Limitador:
    def __init__(self, balde, motor, agora=lambda: datetime.datetime.now(datetime.timezone.utc), tentativas=8, limites=BIGQUERY):
        self.balde, self.motor, self.agora, self.tentativas, self.limites = balde, motor, agora, tentativas, limites

    def _selar(self, mes, numero):
        chave = f'selos/{mes}/{numero:08d}'
        try:
            self.balde.criar(chave, b'1')
        except Conflito:
            # Outro leitor pode ter completado a testemunha. A criação
            # exclusiva do diário, não a do selo, decidiu quem gravou.
            if self.balde.ler(chave)[0] != b'1':
                raise RegistroPerdido(f'{chave}: selo incompatível')

    def _ultimo(self, mes):
        """Último registro do mês e o número dele. A sequência precisa estar completa desde o 1."""
        # Ler as testemunhas antes do diário: uma gravação concorrente pode
        # aumentar o diário, nunca produzir uma falsa perda da cauda.
        selos = sorted(self.balde.listar(f'selos/{mes}/'))
        nomes = sorted(self.balde.listar(f'controle/{mes}/'))
        if nomes != [f'controle/{mes}/{n:08d}.json' for n in range(1, len(nomes) + 1)]:
            raise RegistroPerdido(f'controle/{mes}/: a sequência tem falhas')
        if len(selos) > len(nomes):
            raise RegistroPerdido(f'controle/{mes}/: o fim do registro não existe')
        if selos != [f'selos/{mes}/{n:08d}' for n in range(1, len(selos)+1)]:
            raise RegistroPerdido(f'selos/{mes}/: lacuna na sequência')
        if selos and self.balde.ler(selos[-1])[0] != b'1':
            raise RegistroPerdido(f'{selos[-1]}: selo incompatível')
        if not nomes:
            return {'mes': mes, 'jobs': {}}, 0
        bruto, _ = self.balde.ler(nomes[-1])
        if bruto is None:
            raise RegistroPerdido(f'{nomes[-1]} sumiu durante a leitura')
        r = json.loads(bruto)
        if r['mes'] != mes:
            raise ValueError(f'{nomes[-1]}: mês trocado')
        if len(selos) < len(nomes):
            # Pode ter havido uma queda entre o diário e seu selo. Releia
            # antes de reparar somente a última testemunha, nunca o diário.
            atuais = sorted(self.balde.listar(f'selos/{mes}/'))
            if len(atuais) < len(nomes) - 1:
                raise RegistroPerdido(f'selos/{mes}/: faltam testemunhas')
            if len(atuais) == len(nomes) - 1:
                self._selar(mes, len(nomes))
        return r, len(nomes)

    def _anterior(self, mes):
        # O último mês com atividade pode não ser o mês civil anterior.
        meses = {n.split('/')[1] for p in ('selos/2', 'controle/2') for n in self.balde.listar(p)}
        ultimo = max((m for m in meses if m < mes), default=None)
        return self._ultimo(ultimo)[0]['jobs'] if ultimo else {}

    def _atualizar(self, mudar):
        """Lê, muda e grava com o número seguinte. Se outra execução já o usou, recomeça."""
        for _ in range(self.tentativas):
            agora = self.agora()
            mes = f'{agora:%Y-%m}'
            inicio = agora.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            # Os jobs vêm primeiro: a reserva de cada um deles já tem de estar no registro lido em seguida
            pendentes = {i: e for i, e in self._anterior(mes).items()
                         if e['faturado'] is None and e.get('estado') != 'interditada'}
            desde = min([inicio] + [datetime.datetime.fromisoformat(e['hora']) for e in pendentes.values()])
            jobs = [j for j in self.motor.jobs_desde(desde) if j['criado'] >= inicio or j['id'] in pendentes]
            r, numero = self._ultimo(mes)
            for i, e in pendentes.items():
                r['jobs'].setdefault(i, e)
            self._reconciliar(r, numero, jobs)
            mudar(r, agora)
            try:
                self.balde.criar(f'controle/{mes}/{numero + 1:08d}.json', json.dumps(r, sort_keys=True).encode())
            except Conflito:
                continue
            self._selar(mes, numero + 1)
            return r
        raise LimiteExcedido('muitas execuções ao mesmo tempo disputam o registro de consumo; nada foi consultado')

    def _reconciliar(self, r, numero, jobs):
        """Só um resultado final com métrica conhecida liquida uma reserva."""
        vistos = set()
        if jobs and not numero:
            # Todo job nasce de uma reserva. Só é normal não haver registro se ela foi feita na virada do mês.
            if any(j['id'] not in r['jobs'] for j in jobs):
                raise RegistroPerdido(f"controle/{r['mes']}/: o serviço mostra consultas, mas o registro do mês não existe")
        for j in jobs:
            if j['id'] in vistos:
                raise RegistroPerdido('duas execuções para a mesma reserva')
            vistos.add(j['id'])
            e = r['jobs'].setdefault(j['id'], {'dia': j['criado'].strftime('%Y-%m-%d'), 'reservado': 0, 'hora': j['criado'].isoformat(), 'faturado': None, 'origem': 'encontrado no serviço'})
            if e.get('estado') == 'interditada':
                raise RegistroPerdido('execução vinculada a reserva interditada')
            if j['terminado'] and type(j['faturado']) is int and j['faturado'] >= 0:
                e['faturado'] = j['faturado']
                e['estado'] = 'liquidada'
                e['dia'] = j['criado'].astimezone(datetime.timezone.utc).date().isoformat()
            elif e['faturado'] is None:
                # Não rebaixar uma liquidação anterior por uma resposta atrasada.
                e['estado'] = 'sem_metrica' if j['terminado'] else 'em_andamento'
                e['reservado'] = max(e['reservado'], j['teto'] or 0) or self.limites.por_consulta

    @staticmethod
    def consumo(r, dia):
        usado = []
        for e in r['jobs'].values():
            if e['faturado'] is None:
                usado.append((e['dia'] if e.get('estado') == 'interditada' else dia, e['reservado']))
            elif e['dia'].startswith(r['mes']):
                usado.append((e['dia'], e['faturado']))
        return sum(b for d, b in usado if d == dia), sum(b for _, b in usado)

    def _reservar(self, job, teto):
        def mudar(r, agora):
            dia, mes = self.consumo(r, f'{agora:%Y-%m-%d}')
            if dia + teto > self.limites.por_dia:
                raise LimiteExcedido(f'limite diário: {dia / GIB:.2f} GiB usados, a consulta pede até {teto / GIB:.2f} GiB')
            if mes + teto > self.limites.por_mes:
                raise LimiteExcedido(f'limite mensal: {mes / GIB:.2f} GiB usados, a consulta pede até {teto / GIB:.2f} GiB')
            if job in r['jobs']:
                raise Conflito('identificador de reserva repetido')
            r['jobs'][job] = {'dia': f'{agora:%Y-%m-%d}', 'hora': agora.isoformat(), 'reservado': teto,
                              'faturado': None, 'origem': 'alexandria', 'estado': 'sem_envio_comprovado', 'porta': 1}
        self._atualizar(mudar)

    def _confirmar(self, job):
        """A autorização e a interdição disputam a MESMA criação condicional."""
        mes = self.agora().strftime('%Y-%m')
        e = self._ultimo(mes)[0]['jobs'].get(job) or self._anterior(mes).get(job)
        if not e:
            raise RegistroPerdido('a reserva sumiu do registro antes do envio; nada foi consultado')
        if e.get('estado') != 'sem_envio_comprovado' or e['faturado'] is not None:
            raise Conflito('reserva não disponível para envio')
        self.balde.criar(f'selos/envios/{job}', b'enviar')

    def impedir_envio(self, job, motivo):
        """Operação administrativa local, sem ação no workflow. Não cancela jobs já admitidos."""
        if not motivo.strip():
            raise ValueError('registre o motivo')
        chave = f'selos/envios/{job}'
        decisao = json.dumps({'interditar': motivo}, sort_keys=True).encode()
        def mudar(r, agora):
            e = r['jobs'].get(job)
            if not e or e.get('porta') != 1 or e.get('estado') != 'sem_envio_comprovado':
                raise Conflito('reserva antiga, ausente ou já conciliada')
            try:
                self.balde.criar(chave, decisao)
            except Conflito:
                if self.balde.ler(chave)[0] != decisao:
                    raise Conflito('envio já admitido ou outra decisão registrada')
            # A prova é a exclusão mútua, não a idade. Manter o teto no
            # período desta decisão, sem inventar uma métrica do serviço.
            e.update(estado='interditada', motivo=motivo, dia=agora.date().isoformat())
        self._atualizar(mudar)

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
