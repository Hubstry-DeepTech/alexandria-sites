"""Coleta as bases externas, em commits fixos, e gera o pacote e o manifesto. Não acessa banco, nuvem nem os sites.

  externas.py coletar PASTA     baixa as fontes de externas/fontes.json e grava PASTA/pacote.json.gz e PASTA/manifesto.json
  externas.py conferir PASTA    confere o conteúdo de PASTA/pacote.json.gz e compara com externas/manifesto.json, que está no repositório

Os arquivos são lidos como dados; nenhum é executado. O conteúdo deles não entra no repositório da Alexandria.
"""
import collections, datetime, gzip, hashlib, json, pathlib, re, subprocess, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
FONTES = json.loads((RAIZ / 'externas/fontes.json').read_text(encoding='utf-8'))
ESTADOS = ('explicita', 'herdada', 'conflitante', 'indeterminada')
# Procurados no texto em minúsculas, com pontuação de comentário e espaços reduzidos a um espaço
LICENCAS = {
    'GPL, LGPL ou AGPL': r'gnu (affero |lesser |library )?general public|\b[al]?gpl(v?\d|\b)',
    'Apache': r'apache license|\bapache[ _]2\.0\b',
    'MPL': r'mozilla public|spdx license identifier: mpl\b',
    'BSD': r'redistribution and use in source|\bbsd\b.{0,20}licen|spdx license identifier: bsd\b',
    'MIT': r'permission is hereby granted|\bmit\b.{0,12}licen|licen[sc]e.{0,12}\bmit\b|spdx license identifier: mit\b|\bapache 2\.0 or mit\b',
    'Domínio público': r'public domain|creativecommons\.org publicdomain|licen[sc]e.{0,12}\bcc0\b|\bcc0 1\.0\b',
}
# Lidos por uma pessoa: a busca de texto erra neles
REVISADOS = {'samples/RUNOFF/VMS_ZIP.RNH': 'copyright sem licença no arquivo'}  # o domínio público citado é o do formato ZIP
RESTRITA = r'non ?commercial|creativecommons\.org licenses by (nc|nd)|no derivative'


def classificar(conteudo, caminho=None):
    """Devolve (licença escrita no arquivo, estado, motivo da exclusão). É busca de texto, não parecer jurídico."""
    if caminho in REVISADOS:
        return None, 'indeterminada', REVISADOS[caminho]
    t = re.sub(r'[\s*#;%/!-]+', ' ', conteudo.decode('utf-8', 'replace').lower())
    if re.search(RESTRITA, t):
        return 'Restrita', 'explicita', 'uso não comercial ou sem derivados'
    achadas = [nome for nome, r in LICENCAS.items() if re.search(r, t)]
    if len(achadas) > 1:
        return ' + '.join(achadas), 'conflitante', 'mais de uma licença, à espera de revisão'
    if achadas:
        return achadas[0], 'explicita', None
    if re.search(r'creative ?commons', t):
        return 'Creative Commons', 'explicita', None
    if re.search(r'all rights reserved|confidential|proprietary', t):
        return None, 'indeterminada', 'direitos reservados, sem licença aberta'
    if re.search(r'copyright|\(c\) (19|20)\d\d|©', t):
        return None, 'indeterminada', 'copyright sem licença no arquivo'
    return None, 'herdada', None


def ler_conceito(texto):
    """Só as linhas de primeiro nível. As aninhadas trazem exemplos e dados de terceiros e ficam de fora."""
    linhas = texto.split('\n')
    fatos = [l.split(' ', 1) for l in linhas if re.match(r'[A-Za-z][A-Za-z0-9]* \S', l)]
    fatos = [(k, v.strip()) for k, v in fatos if k not in ('example', 'import')]
    primeiro = dict(reversed(fatos))
    ano = primeiro.get('appeared', '')
    return {'nome': primeiro.get('name'), 'tipos': primeiro.get('tags'), 'ano': int(ano) if re.fullmatch(r'-?\d{1,4}', ano) else None,
            'fatos': fatos, 'aninhadas': sum(l[:1] == ' ' and bool(l.strip()) for l in linhas)}


def baixar(nome, pasta):
    f, destino = FONTES[nome], pathlib.Path(pasta) / nome
    git = lambda *a: subprocess.run(['git', '-C', str(destino), *a], check=True, capture_output=True).stdout
    if not (destino / '.git').is_dir():
        destino.mkdir(parents=True, exist_ok=True); git('init', '-q')
    git('fetch', '-q', '--depth', '1', f['endereco'], f['commit']); git('checkout', '-q', '-f', f['commit'])
    if git('rev-parse', 'HEAD').decode().strip() != f['commit']:
        raise RuntimeError(f'{nome}: commit diferente do fixado')
    for entrada in sorted(git('ls-files', '-s', '-z').decode().split('\0')[:-1], key=lambda e: e.split('\t', 1)[1]):
        dados, caminho = entrada.split('\t', 1)
        if re.fullmatch(f['caminhos'], caminho):
            yield caminho, None if dados.startswith('120000') else (destino / caminho).read_bytes()  # 120000 é atalho


def coletar(pasta):
    arquivos, conceitos, fatos, fora = [], [], [], collections.Counter()
    for nome in FONTES:
        for caminho, b in baixar(nome, pasta):
            if b is None:
                fora[f'{nome}: atalho, não é arquivo'] += 1; continue
            sha = hashlib.sha256(b).hexdigest()
            if nome == 'pldb':
                c, i = ler_conceito(b.decode('utf-8')), pathlib.PurePosixPath(caminho).stem
                fora['pldb: linhas aninhadas de terceiros'] += c['aninhadas']
                if not c['nome']:
                    fora['pldb: arquivo sem nome'] += 1; continue
                conceitos.append([i, c['nome'], c['tipos'], c['ano'], caminho, sha])
                fatos += [[i, n, k, v] for n, (k, v) in enumerate(c['fatos'], 1)]
                continue
            licenca, estado, motivo = classificar(b, caminho)
            if motivo:
                fora[f'{nome}: conteúdo excluído, {motivo}'] += 1
            linguagem = 'Apollo Guidance Computer Assembly' if nome == 'apollo-11' else caminho.split('/')[1]
            arquivos.append([nome, caminho, linguagem, len(b), contar_linhas(b), licenca, FONTES[nome]['licenca_repositorio'], estado, motivo, sha, None if motivo else b.hex()])
    return {'coletado_em': datetime.date.today().isoformat(), 'arquivo': arquivos, 'conceito': conceitos, 'fato': fatos, 'vinculo_candidato': vincular(arquivos, conceitos), 'fora': dict(sorted(fora.items()))}


def contar_linhas(b):
    return b.count(b'\n') + (b[-1:] not in (b'\n', b''))


def vincular(arquivos, conceitos):
    ids = collections.defaultdict(list)
    for item, n in nomes_da_alexandria():
        ids[n.casefold()].append(item)
    alvos = {('linguist', a[2], a[2]) for a in arquivos if a[0] == 'linguist'} | {('pldb', c[0], c[1]) for c in conceitos}
    return sorted([i, fonte, alvo, 'nome igual', 'candidato'] for fonte, alvo, n in alvos for i in ids.get(n.casefold(), []))


def nomes_da_alexandria():
    return sorted((x['item_id'], x['nome']) for x in (json.loads(p.read_text(encoding='utf-8')) for p in (RAIZ / 'dados/itens').glob('*.json')))


def resumo(linhas):
    """Quantidade e SHA-256 do conteúdo, sem depender da ordem nem do banco de onde as linhas vieram."""
    normal = lambda x: x.isoformat()[:10] if isinstance(x, datetime.date) else hashlib.sha256(x).hexdigest() if isinstance(x, (bytes, bytearray)) else x
    textos = sorted(json.dumps([normal(x) for x in l], ensure_ascii=False, sort_keys=True) for l in linhas)
    return {'linhas': len(textos), 'sha256': hashlib.sha256('\n'.join(textos).encode()).hexdigest()}


def manifesto(p):
    a = p['arquivo']
    contar = lambda valores: dict(sorted(collections.Counter(valores).items()))
    return {
        'fontes': {n: {'commit': f['commit'], 'arquivos': sum(x[0] == n for x in a) or len(p['conceito'])} for n, f in FONTES.items()},
        'arquivos': {'com_conteudo': sum(x[10] is not None for x in a), 'so_registro': sum(x[10] is None for x in a), 'bytes': sum(x[3] for x in a),
                     'linhas': sum(x[4] for x in a), 'linguagens': len({x[2] for x in a})},
        'licencas': {'estado': contar(x[7] for x in a), 'escrita_no_arquivo': contar(x[5] or '(nenhuma)' for x in a)},
        'conceitos': {'com_ano': sum(c[3] is not None for c in p['conceito']), 'sem_ano': sum(c[3] is None for c in p['conceito'])},
        'fora': p['fora'],
        'tabelas': {'arquivo': resumo(x[:10] for x in a), 'conceito': resumo(p['conceito']), 'fato': resumo(p['fato'])},
        # Dependem também dos nomes das fichas, que mudam com o acervo
        'vinculo_candidato': resumo(p['vinculo_candidato']) | {'nomes_das_fichas_sha256': resumo(nomes_da_alexandria())['sha256']},
    }


def diferencas(novo, fixado):
    """Partes que mudaram. Os vínculos só são comparados se os nomes das fichas forem os mesmos."""
    k = 'nomes_das_fichas_sha256'
    mesmos_nomes = novo['vinculo_candidato'][k] == fixado['vinculo_candidato'][k]
    return [c for c in fixado if novo.get(c) != fixado[c] and (c != 'vinculo_candidato' or mesmos_nomes)]


def conferir_pacote(p):
    """Refaz as contas a partir do próprio pacote e para no primeiro desacordo com externas/manifesto.json."""
    if set(p) != {'coletado_em', 'arquivo', 'conceito', 'fato', 'vinculo_candidato', 'fora'}:
        raise ValueError('pacote com partes a mais ou a menos')
    datetime.date.fromisoformat(p['coletado_em'])
    for a in p['arquivo']:
        fonte, caminho, _, tamanho, linhas, licenca, licenca_repositorio, estado, motivo, sha, conteudo = a
        if (conteudo is None) != bool(motivo) or licenca_repositorio != FONTES[fonte]['licenca_repositorio']:
            raise ValueError(f'{caminho}: conteúdo ou licença em desacordo com o registro')
        if conteudo is not None:
            b = bytes.fromhex(conteudo)
            if (hashlib.sha256(b).hexdigest(), len(b), contar_linhas(b), classificar(b, caminho)) != (sha, tamanho, linhas, (licenca, estado, motivo)):
                raise ValueError(f'{caminho}: o conteúdo não é o registrado')
    if p['vinculo_candidato'] != vincular(p['arquivo'], p['conceito']):
        raise ValueError('as ligações candidatas não correspondem às fichas atuais: colete de novo')
    if d := diferencas(manifesto(p), json.loads((RAIZ / 'externas/manifesto.json').read_text(encoding='utf-8'))):
        raise ValueError(f'pacote diferente do manifesto do repositório: {", ".join(d)}')
    return p


def ler_pacote(pasta):
    """Só devolve um pacote conferido. Quem carrega usa este mesmo objeto, sem abrir o arquivo de novo."""
    with gzip.open(pathlib.Path(pasta) / 'pacote.json.gz', 'rt', encoding='utf-8') as f:
        return conferir_pacote(json.load(f))


def main(acao=None, pasta=None):
    if acao not in ('coletar', 'conferir') or not pasta:
        sys.exit(__doc__)
    destino = pathlib.Path(pasta)
    if acao == 'coletar':
        p = coletar(destino)
        with gzip.open(destino / 'pacote.json.gz', 'wt', encoding='utf-8') as f:
            json.dump(p, f, ensure_ascii=False)
        (destino / 'manifesto.json').write_text(json.dumps(manifesto(p), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print((destino / 'manifesto.json').read_text(encoding='utf-8'))
    else:
        try:
            ler_pacote(destino)
        except ValueError as e:
            sys.exit(f'Pacote recusado: {e}')
        print('OK: o conteúdo do pacote corresponde a externas/manifesto.json')


if __name__ == '__main__':
    main(*sys.argv[1:])
