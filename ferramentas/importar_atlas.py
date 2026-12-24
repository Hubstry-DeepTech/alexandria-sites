"""Importa posições e subáreas de uma versão identificada do Atlas de Gestão de TI.

Uso: python3 ferramentas/importar_atlas.py CAMINHO_DO_REPOSITORIO_DO_ATLAS
Correções na taxonomia são feitas no Atlas; aqui só entra uma nova importação.
"""
import hashlib, json, pathlib, subprocess, sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ARQUIVO = 'public/data/atlas-modelo-v021-20261120.json'

repo = pathlib.Path(sys.argv[1])
git = lambda *a: subprocess.run(['git', '-C', str(repo), *a], check=True, capture_output=True).stdout
commit = git('rev-parse', 'HEAD').decode().strip()
bruto = git('show', f'{commit}:{ARQUIVO}')  # lê do commit, não da pasta, que pode ter mudanças locais
m = json.loads(bruto)
versao = m['meta']['versao_modelo']
saida = {
    'versao': versao,
    'autor': m['meta']['autor'],
    'origem': {'repositorio': 'https://github.com/guilherme-machado-ceo/atlas-gestao-ti', 'commit': commit,
               'caminho': ARQUIVO, 'sha256': hashlib.sha256(bruto).hexdigest()},
    'posicoes': [{k: p[k] for k in ('id', 'nome', 'tipo')} for p in m['posicoes']],
    'subareas': [{k: s[k] for k in ('id', 'nome', 'posicao')} for s in m['subareas']],
}
texto = json.dumps(saida, ensure_ascii=False, indent=2) + '\n'
nome = f'atlas-{versao}.json'
(RAIZ / 'dados/taxonomia' / nome).write_text(texto, encoding='utf-8')
trava = {'arquivo': nome, 'versao': versao, 'sha256': hashlib.sha256(texto.encode()).hexdigest()}
(RAIZ / 'dados/taxonomia/atlas.lock.json').write_text(json.dumps(trava, indent=2) + '\n', encoding='utf-8')
print(f'Atlas {versao}: {len(saida["posicoes"])} posições, {len(saida["subareas"])} subáreas, commit {commit[:7]}')
