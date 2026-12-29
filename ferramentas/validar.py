"""Confere o modelo canônico (pasta dados/) e a igualdade com os arquivos dos sites.

Uso:
  python3 ferramentas/validar.py          confere tudo
  python3 ferramentas/validar.py gerar    confere dados/ e reescreve os arquivos dos sites
  python3 ferramentas/validar.py contra REF   confere também contra outro commit, como origin/main
  python3 ferramentas/validar.py baixar   retira de dados/pendencias.json o que já ganhou prova (nunca acrescenta)
"""
import collections, datetime, hashlib, ipaddress, json, pathlib, re, subprocess, sys, unicodedata
from urllib.parse import urlsplit
from jsonschema import Draft202012Validator

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ler = lambda p: json.loads((RAIZ / p).read_text(encoding='utf-8'))
PRECISAO = {4: 'ano', 7: 'mes', 10: 'dia'}
COMPROVA = ('confirmada', 'divergente')  # estados que exigem evidência
AUSENTE = object()  # campo que não existe, diferente de campo nulo

# Campos do modelo e seus nomes nos arquivos dos sites
ATRIBUTOS = {'paradigmas': 'paradigma', 'exemplo': 'hello_world', 'recursos': 'formas_sintáticas_principais',
             'condicional': 'estrutura_condicional', 'repeticao': 'estrutura_loop',
             'operadores_matematicos': 'operadores_matemáticos', 'operadores_logicos': 'operadores_lógicos',
             'ferramentas': 'ides_principais', 'bibliotecas': 'bibliotecas_principais', 'licenca': 'licenca', 'regime': 'regime', 'nota_licenca': 'nota_licenca', 'sistemas': 'sistemas'}
# Nome do tipo mostrado nas fichas das categorias novas
TIPOS = {'motor-de-processamento': 'Motor de processamento distribuído', 'orquestrador-de-fluxos': 'Orquestrador de fluxos de trabalho',
         'transformacao-de-dados': 'Ferramenta de transformação de dados', 'sgbd-analitico-embarcado': 'Banco de dados analítico embarcado',
         'servico-de-analise-de-dados': 'Serviço gerenciado de análise de dados', 'formato-de-tabela': 'Formato aberto de tabela',
         'formato-de-arquivo': 'Formato aberto de arquivo', 'formato-de-modelo': 'Formato aberto de modelo', 'plataforma-de-mlops': 'Plataforma de operação de modelos (MLOps)',
         'biblioteca-de-modelos': 'Biblioteca de modelos', 'execucao-de-modelos': 'Ambiente de execução de modelos',
         'inferencia-de-modelos': 'Motor de inferência de modelos', 'computacao-distribuida': 'Framework de computação distribuída', 'sistema-matematico': 'Sistema de computação matemática'}
ROTULOS = {'memoria': 'gerenciamento_memoria', 'memoria_grupo': 'memoria_grupo', 'alvo_compilacao': 'alvo_compilacao',
           'ambiente_execucao': 'ambiente_execucao', 'plataformas': 'plataformas'}
MEMORIAS = ('GC', 'Contagem de referências', 'Contagem de referências e GC', 'Manual', 'Posse ou tipos lineares')


def carregar():
    trava = ler('dados/taxonomia/atlas.lock.json')
    bruto = (RAIZ / 'dados/taxonomia' / trava['arquivo']).read_bytes()
    itens = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in sorted((RAIZ / 'dados/itens').glob('*.json'))}
    return {'itens': itens, 'fontes': ler('dados/fontes.json'), 'trava': trava, 'atlas_bruto': bruto}


def valor_do_alvo(item, alvo):
    """Valor estrutural a que uma afirmação se refere; None se o alvo não existir."""
    p = alvo.split('/')
    if p[0] == 'eventos':
        achados = [e.get(p[2]) for e in item['eventos'] if e['evento_id'] == p[1]]
        return achados[0] if len(achados) == 1 else None
    if p[0] == 'publicacao':
        return item['publicacao'].get(p[1], {}).get('rotulos', {}).get(p[2])
    return item['atributos'].get(p[1]) if p[0] == 'atributos' else item.get(p[0])


def data_existe(texto, hoje=None):
    """Confere no calendário uma data AAAA, AAAA-MM ou AAAA-MM-DD, que não pode estar no futuro."""
    if not re.fullmatch(r'[0-9]{4}(-[0-9]{2}){0,2}', texto):
        return False
    try:
        dia = datetime.date.fromisoformat(texto + {4: '-01-01', 7: '-01'}.get(len(texto), ''))
    except ValueError:
        return False
    return 1800 <= dia.year and dia <= (hoje or datetime.date.today())


def datas(objeto, caminho=''):
    """Percorre um registro e devolve cada campo de data completa, como data_acesso."""
    if isinstance(objeto, dict):
        for k, v in objeto.items():
            if k in ('data', 'data_acesso', 'data_conferencia') and isinstance(v, str):
                yield f'{caminho}/{k}', v
            else:
                yield from datas(v, f'{caminho}/{k}')
    elif isinstance(objeto, list):
        for i, v in enumerate(objeto):
            yield from datas(v, f'{caminho}/{i}')


def iguais(a, b):
    """Igualdade que distingue ausência, nulo, valor e tipo (1, 1.0, true e "1" são diferentes)."""
    if a is AUSENTE or b is AUSENTE:
        return a is b
    return json.dumps(a, ensure_ascii=False, sort_keys=True) == json.dumps(b, ensure_ascii=False, sort_keys=True)


def endereco_aceito(url):
    try:
        u = urlsplit(url)
        host = u.hostname or ''
        if u.scheme not in ('http', 'https') or u.username or u.port not in (None, 80, 443):
            return False
        try:
            return ipaddress.ip_address(host).is_global
        except ValueError:
            return bool(re.fullmatch(r'([a-z0-9-]+\.)+[a-z][a-z0-9-]*', host)) and not host.endswith(('.localhost', '.local', '.internal'))
    except ValueError:
        return False


def validar(b):
    erros = []
    conferir = {n: Draft202012Validator(ler(f'dados/esquema/{n}.schema.json')) for n in ('item', 'fontes')}
    for e in conferir['fontes'].iter_errors(b['fontes']):
        erros.append(f'fontes{e.json_path[1:]}: {e.message[:200]}')
    for i, x in b['itens'].items():
        erros += [f'{i}{e.json_path[1:]}: {e.message[:200]}' for e in conferir['item'].iter_errors(x)]
    if hashlib.sha256(b['atlas_bruto']).hexdigest() != b['trava']['sha256']:
        erros.append('atlas: o arquivo importado foi alterado')
    if erros:
        return erros  # sem a forma correta, as regras abaixo não fazem sentido

    atlas = json.loads(b['atlas_bruto'])
    if atlas['versao'] != b['trava']['versao']:
        erros.append('atlas: versão diferente da declarada')
    areas = {s['id'] for s in atlas['subareas']}
    fontes = {f['fonte_id']: f for f in b['fontes']}
    if len(fontes) != len(b['fontes']):
        erros.append('fontes: identificador repetido')
    for f in b['fontes']:
        if f['fonte_id'] != 'f-' + hashlib.sha256(f['endereco'].encode()).hexdigest()[:10]:
            erros.append(f'{f["fonte_id"]}: identificador não corresponde ao endereço')
        if not endereco_aceito(f['endereco']):
            erros.append(f'{f["fonte_id"]}: endereço recusado')
        if re.search(r'(^|\.)wikipedia\.org$', urlsplit(f['endereco']).hostname or '') and f['tipo_fonte'] != 'terciaria':
            erros.append(f'{f["fonte_id"]}: Wikipédia é fonte terciária')

    for dono, registro in [(f['fonte_id'], f) for f in b['fontes']] + list(b['itens'].items()):
        erros += [f'{dono}{c}: data inexistente ou futura: {d}' for c, d in datas(registro) if not data_existe(d)]

    usadas, nomes, posicoes = set(), collections.Counter(), collections.Counter()
    for i, x in b['itens'].items():
        e = lambda m: erros.append(f'{i}: {m}')
        if x['item_id'] != i:
            e('item_id diferente do nome do arquivo')
        nomes[x['nome']] += 1
        for s, p in x['publicacao'].items():
            posicoes[s, p['posicao']] += 1
        for a in x['areas_atlas']:
            if a not in areas:
                e(f'área do Atlas inexistente: {a}')
        for r in x.get('relacoes', []):
            if r['destino'] not in b['itens']:
                e(f'relação com item inexistente: {r["destino"]}')
        ids = [v['evento_id'] for v in x['eventos']]
        if len(set(ids)) != len(ids):
            e('evento repetido')
        if len(x['eventos']) > 1 and any('descricao' not in v for v in x['eventos']):
            e('item com vários eventos precisa descrever cada um')
        for v in x['eventos']:
            if PRECISAO[len(v['data'])] != v['precisao_temporal']:
                e(f'evento {v["evento_id"]}: data e precisão não combinam')
        if x['documentacao'] not in fontes:
            e('documentação sem fonte cadastrada')
        usadas.add(x['documentacao'])
        for idioma, tr in x.get('traducoes', {}).items():
            if set(tr['eventos']) != {v['evento_id'] for v in x['eventos'] if 'descricao' in v}:
                e(f'tradução {idioma}: os eventos não são os mesmos do item')
            for c in ('licenca', 'nota_licenca'):
                if (c in tr) != (c in x['atributos']):
                    e(f'tradução {idioma}: {c} só pode existir junto com o texto em português')
        por_alvo = collections.defaultdict(list)
        for a in x['afirmacoes']:
            por_alvo[a['alvo']].append(a)
            for ev in a.get('evidencias', []):
                usadas.add(ev['fonte_id'])
                if ev['fonte_id'] not in fontes:
                    e(f'{a["alvo"]}: evidência sem fonte cadastrada')
                elif fontes[ev['fonte_id']]['tipo_fonte'] == 'nao_classificada':
                    e(f'{a["alvo"]}: fonte usada como evidência sem classificação')
        for alvo in ['autoria'] + [f'eventos/{v}/data' for v in ids]:
            if alvo not in por_alvo:
                e(f'{alvo}: sem afirmação')
        if 'regime' in x['atributos'] and 'atributos/licenca' not in por_alvo:
            e('regime informado sem afirmação sobre a licença')
        if 'nota_licenca' in x['atributos'] and 'atributos/nota_licenca' not in por_alvo:
            e('nota de licença sem afirmação')
        for alvo, l in por_alvo.items():
            atual = valor_do_alvo(x, alvo)
            if atual is None:
                e(f'{alvo}: atributo ou evento inexistente')
                continue
            ref = [a for a in l if a['referencia_editorial']]
            if len(ref) != 1:
                e(f'{alvo}: precisa de uma única referência editorial')
            elif ref[0]['valor'] != atual:
                e(f'{alvo}: o valor publicado difere da afirmação de referência')
            if len({json.dumps(a['valor']) for a in l}) > 1:
                if any(a['estado'] == 'confirmada' for a in l):
                    e(f'{alvo}: há divergência, mas uma afirmação consta como confirmada')
                if ref and not ref[0].get('motivo'):
                    e(f'{alvo}: divergência sem o motivo da escolha')
            elif any(a['estado'] == 'divergente' for a in l):
                e(f'{alvo}: divergente, mas só há um valor')
    erros += [f'nome repetido: {n}' for n, q in nomes.items() if q > 1]
    erros += [f'{s}: posição {p} repetida' for (s, p), q in posicoes.items() if q > 1]
    erros += [f'{f}: fonte sem uso' for f in fontes if f not in usadas]
    return erros


def campos_publicados(x):
    """Cada campo factual que chega às fichas, com o nome usado nas afirmações."""
    c = {k: x[k] for k in ('nome', 'autoria', 'organizacao', 'proposito')}
    c |= {f'eventos/{e["evento_id"]}/{k}': e[k] for e in x['eventos'] for k in ('data', 'tipo_evento', 'descricao') if k in e}
    c |= {f'atributos/{k}': z for k, z in x['atributos'].items()}
    return c | {f'publicacao/{s}/{k}': z for s, p in x['publicacao'].items() for k, z in p['rotulos'].items()}


def canonico(valor):
    return json.dumps(valor, ensure_ascii=False, sort_keys=True)


def resumo(valor):
    return hashlib.sha256(canonico(valor).encode()).hexdigest()[:12]


def sem_formatacao(texto):
    """Só letras e números, para comparar textos sem contar espaços, acentos, maiúsculas, pontuação e caracteres invisíveis."""
    t = unicodedata.normalize('NFKD', texto)
    t = unicodedata.normalize('NFKD', ''.join(c for c in t if unicodedata.category(c) not in ('Mn', 'Cf')).casefold())
    return ' '.join(re.findall(r'[^\W_]+', t))


def identidade(prova):
    """A mesma prova continua a mesma quando só a formatação muda. O texto gravado não é alterado."""
    return prova['fonte_id'], sem_formatacao(prova.get('localizacao', ''))


def provadas(x):
    return {a['alvo'] for a in x['afirmacoes'] if a['referencia_editorial'] and a['estado'] in COMPROVA}


def avisado(x, alvo):
    """A própria ficha avisa o leitor de que falta confirmar: só acontece no ano e na autoria."""
    return (alvo == 'autoria' or re.fullmatch('eventos/[^/]+/data', alvo)) and any(a['alvo'] == alvo and a['referencia_editorial'] and a['estado'] == 'a_confirmar' for a in x['afirmacoes'])


def sem_prova(b, pendencias):
    """Todo campo publicado tem prova, aviso na ficha ou registro em pendencias.json com o mesmo valor."""
    erros, vistas = [], set()
    for i, x in b['itens'].items():
        com_prova = provadas(x)
        for alvo, valor in campos_publicados(x).items():
            if alvo in com_prova or avisado(x, alvo):
                continue
            if pendencias.get(i, {}).get(alvo) == resumo(valor):
                vistas.add((i, alvo))
            else:
                erros.append(f'{i}: {alvo}: valor novo ou alterado sem comprovação')
    return erros + [f'{i}: {alvo}: pendência resolvida ou inexistente; rode "validar.py baixar"' for i, l in pendencias.items() for alvo in l if (i, alvo) not in vistas]


def contra_base(b, pendencias, base):
    """Compara com os itens da main. A comparação é do conteúdo: datas declaradas no arquivo não dispensam nada.

    Confere que a prova existe e diz onde está; se ela sustenta mesmo o valor é decisão de quem revisa.
    """
    erros = []
    for i, x in b['itens'].items():
        e, x0 = lambda m: erros.append(f'{i}: {m}'), base.get(i)
        antes = campos_publicados(x0) if x0 else {}
        com_prova, com_prova_antes = provadas(x), provadas(x0) if x0 else set()
        conhecidas = {canonico(a) for a in x0['afirmacoes']} if x0 else set()
        provas_antes = {(a['alvo'], identidade(p)): a['valor'] for a in (x0['afirmacoes'] if x0 else []) for p in a.get('evidencias', [])}
        for a in x['afirmacoes']:
            if canonico(a) in conhecidas:
                continue
            if a['estado'] in COMPROVA and not all(sem_formatacao(p.get('localizacao', '')) for p in a.get('evidencias', [{}])):
                e(f'{a["alvo"]}: afirmação nova ou alterada sem a localização da prova')
            if a['estado'] in COMPROVA and all(provas_antes.get((a['alvo'], identidade(p)), a['valor']) != a['valor'] for p in a.get('evidencias', [])):
                e(f'{a["alvo"]}: o valor mudou, mas a prova é a mesma do valor anterior')
            if a['estado'] == 'a_confirmar' and 'evidencias' in a:
                e(f'{a["alvo"]}: afirmação a confirmar não pode levar a fonte como se fosse prova')
        for alvo, valor in campos_publicados(x).items():
            if alvo in com_prova:
                continue
            if alvo in com_prova_antes:
                e(f'{alvo}: perdeu a comprovação que tinha na main')
            elif alvo in antes and canonico(antes[alvo]) == canonico(valor):
                continue
            elif x0 or not avisado(x, alvo):  # só item novo pode entrar com ano ou autoria a confirmar
                e(f'{alvo}: valor novo ou alterado sem comprovação')
    for i, l in pendencias.items():
        antes = campos_publicados(base[i]) if i in base else {}
        for alvo, h in l.items():
            if alvo not in antes or resumo(antes[alvo]) != h or alvo in provadas(base[i]):
                erros.append(f'{i}: {alvo}: pendência que não corresponde a um valor sem prova da main')
    return erros


def itens_do_git(ref):
    """Itens como estavam em outro commit. Sem acesso ao commit, para: não há comparação pela metade."""
    git = lambda *a: subprocess.run(['git', *a], cwd=RAIZ, capture_output=True, check=True).stdout
    nomes = git('ls-tree', '--name-only', '-z', ref, 'dados/itens/').decode().split('\0')
    itens = {pathlib.PurePath(n).stem: json.loads(git('show', f'{ref}:{n}')) for n in nomes if n.endswith('.json')}
    if not itens:
        raise SystemExit(f'{ref}: nenhum item encontrado')
    return itens


def gerar(b, site):
    """Monta a lista de fichas de um site a partir do modelo canônico."""
    fontes = {f['fonte_id']: f['endereco'] for f in b['fontes']}
    saida = []
    for x in sorted((x for x in b['itens'].values() if site in x['publicacao']), key=lambda x: x['publicacao'][site]['posicao']):
        ref = {a['alvo']: a for a in x['afirmacoes'] if a['referencia_editorial']}
        origem, pub = x['eventos'][0], x['publicacao'][site]
        ficha = {'nome': x['nome'], 'ano_de_lançamento': int(origem['data'][:4]), 'empresa': x['organizacao'],
                 'autor': x['autoria'], 'propósito': x['proposito'], 'documentacao_oficial': fontes[x['documentacao']]}
        if 'descricao' in origem:
            ficha['marco_ano'] = origem['descricao']
        divergencias = lambda alvo: [{'valor': a['valor'], 'fonte': fontes[a['evidencias'][0]['fonte_id']]} for a in x['afirmacoes'] if a['alvo'] == alvo and not a['referencia_editorial'] and a['estado'] == 'divergente']
        for alvo, campo in ((f'eventos/{origem["evento_id"]}/data', 'ano'), ('autoria', 'autor')):
            ficha[f'estado_{campo}'] = ref[alvo]['estado']
            if ref[alvo]['estado'] in COMPROVA:
                ficha[f'fonte_{campo}'] = fontes[ref[alvo]['evidencias'][0]['fonte_id']]
            if outras := divergencias(alvo):
                ficha[f'divergencia_{campo}'] = outras
        if site == 'geral' and origem['tipo_evento'] != 'nao_determinado':
            ficha['tipo_evento'] = origem['tipo_evento']
        em_ordem = sorted(x['eventos'], key=lambda ev: (ev['data'], ev['evento_id']))
        if len(x['eventos']) > 1:  # linha do tempo: separa início, anúncio, versão pública e versão 1.0
            ficha['marcos'] = []
            for ev in em_ordem:
                af = ref[f'eventos/{ev["evento_id"]}/data']
                provas = af['evidencias'] if af['estado'] in COMPROVA else None
                ficha['marcos'].append({'data': ev['data'], 'tipo': ev['tipo_evento'], 'marco': ev['descricao'], 'estado': af['estado']} | ({'fonte': fontes[provas[0]['fonte_id']]} if provas else {})
                                       | ({'divergencia': outras} if (outras := divergencias(f'eventos/{ev["evento_id"]}/data')) else {}))
        if x.get('subtipo') in TIPOS:
            ficha['tipo'] = TIPOS[x['subtipo']]
        ficha.update({ATRIBUTOS[k]: v for k, v in x['atributos'].items()})
        if 'evidencias' in ref.get('atributos/licenca', {}):
            ficha['fonte_licenca'] = fontes[ref['atributos/licenca']['evidencias'][0]['fonte_id']]
            ficha['licenca_conferida'] = ref['atributos/licenca']['data_conferencia']
        if 'evidencias' in ref.get('atributos/nota_licenca', {}):
            ficha['fonte_nota_licenca'] = fontes[ref['atributos/nota_licenca']['evidencias'][0]['fonte_id']]
        if 'traducoes' in x:
            nomes = {'proposito': 'propósito', 'autoria': 'autor', 'organizacao': 'empresa', 'licenca': 'licenca', 'nota_licenca': 'nota_licenca'}
            ficha['traducoes'] = {l: {nomes[c]: tr[c] for c in nomes if c in tr} | {'marco_ano': tr['eventos'][origem['evento_id']]}
                                  | ({'marcos': [tr['eventos'][ev['evento_id']] for ev in em_ordem]} if len(em_ordem) > 1 else {}) for l, tr in x['traducoes'].items()}
        rotulos = dict(pub['rotulos'])
        if site == 'dev':  # grupo e plataformas vêm do geral, para que os dois sites contem do mesmo jeito
            rotulos |= {k: v for k, v in x['publicacao'].get('geral', {}).get('rotulos', {}).items() if k in ('memoria_grupo', 'plataformas')}
            if 'geral' not in x['publicacao'] and rotulos.get('memoria') in MEMORIAS:
                rotulos.setdefault('memoria_grupo', rotulos['memoria'])
        ficha.update({ROTULOS[k]: v for k, v in rotulos.items()})
        if site == 'geral':
            ficha.update(categoria=pub['categoria'], subgrupo=pub['subgrupo'])
            if 'relacoes' in x:
                ficha['linguagens_relacionadas'] = [b['itens'][r['destino']]['nome'] for r in x['relacoes']]
        saida.append(ficha)
    return saida


def comparar(b, publicado=None):
    """Lista toda diferença de valor, tipo ou ordem das fichas entre o modelo e os sites."""
    difs = []
    for site in ('geral', 'dev'):
        novo = gerar(b, site)
        atual = ler(f'sites/{site}/linguagens.json') if publicado is None or site not in publicado else publicado[site]
        if [x['nome'] for x in novo] != [x.get('nome') for x in atual]:
            difs.append(f'{site}: fichas ou ordem diferentes')
            continue
        for n, a in zip(novo, atual):
            difs += [f'{site}/{a["nome"]}: {k}' for k in sorted(set(n) | set(a)) if not iguais(n.get(k, AUSENTE), a.get(k, AUSENTE))]
    return difs


def texto(objeto):
    """Forma única de gravar JSON, para que os mesmos dados gerem sempre os mesmos bytes."""
    return json.dumps(objeto, ensure_ascii=False, indent=2) + '\n'


def fora_da_forma(b):
    """Arquivos que não têm exatamente os bytes que seriam gerados."""
    esperado = {f'sites/{s}/linguagens.json': gerar(b, s) for s in ('geral', 'dev')} | {'dados/fontes.json': b['fontes']}
    esperado |= {f'dados/itens/{i}.json': x for i, x in b['itens'].items()}
    return [f'{p}: difere do arquivo gerado; rode "validar.py gerar"' for p, x in esperado.items() if (RAIZ / p).read_text(encoding='utf-8') != texto(x)]


if __name__ == '__main__':
    base = carregar()
    problemas = validar(base)
    if not problemas and sys.argv[1:] == ['gerar']:
        for s in ('geral', 'dev'):
            (RAIZ / f'sites/{s}/linguagens.json').write_text(texto(gerar(base, s)), encoding='utf-8')
    pendencias = ler('dados/pendencias.json')
    if not problemas and sys.argv[1:] == ['baixar']:
        velhas = {tuple(e.split(': ')[:2]) for e in sem_prova(base, pendencias) if 'rode "validar.py baixar"' in e}
        pendencias = {i: r for i, l in pendencias.items() if (r := {a: z for a, z in l.items() if (i, a) not in velhas})}
        (RAIZ / 'dados/pendencias.json').write_text(texto(pendencias), encoding='utf-8')
    problemas = problemas or sem_prova(base, pendencias)
    if not problemas and sys.argv[1:2] == ['contra']:
        problemas = contra_base(base, pendencias, itens_do_git(sys.argv[2]))
    problemas = problemas or comparar(base) or fora_da_forma(base)
    if problemas:
        sys.exit('\n'.join(problemas))
    af = collections.Counter((a['alvo'].split('/')[0], a['estado']) for x in base['itens'].values() for a in x['afirmacoes'])
    print(f'OK: {len(base["itens"])} itens, {len(base["fontes"])} fontes, esquema {ler("dados/colecao.json")["versao_esquema"]}, Atlas {base["trava"]["versao"]}')
    print('Naturezas:', dict(collections.Counter(x['natureza'] for x in base['itens'].values())))
    print('Afirmações:', {f'{k[0]} {k[1]}': v for k, v in sorted(af.items())})
    print('Natureza das fontes (tipo, revisão):', dict(collections.Counter(f'{f["tipo_fonte"]}, {f["classificacao"]}' if 'classificacao' in f else f['tipo_fonte'] for f in base['fontes'])))
    print('Verificação automática:', dict(collections.Counter(f['verificacao_automatica']['estado'] for f in base['fontes'])))
    print('Campos publicados ainda sem fonte individual:', sum(map(len, pendencias.values())))
    print('Paridade: geral', len(gerar(base, 'geral')), 'e dev', len(gerar(base, 'dev')), 'fichas iguais às dos sites')
