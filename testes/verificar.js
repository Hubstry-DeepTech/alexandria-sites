// Verifica os dados e o código dos dois sites antes de publicar. Uso: node testes/verificar.js
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const raiz = path.join(__dirname, '..', 'sites');
const ler = s => JSON.parse(fs.readFileSync(path.join(raiz, s, 'linguagens.json'), 'utf8'));
const sites = { geral: ler('geral'), dev: ler('dev') };
const CATEGORIAS = ['Linguagem', 'IDE', 'Biblioteca', 'Framework', 'Execução', 'Banco de Dados', 'DevOps', 'Observabilidade'];
const erros = [];
for (const [site, lista] of Object.entries(sites)) {
  execFileSync(process.execPath, ['--check', path.join(raiz, site, 'app.js')]);
  if (!fs.readFileSync(path.join(raiz, site, 'index.html'), 'utf8').includes('app.js')) erros.push(`${site}: index.html sem app.js`);
  const vistos = new Set();
  for (const x of lista) {
    const e = m => erros.push(`${site}/${x.nome}: ${m}`);
    if (vistos.has(x.nome)) e('nome repetido'); vistos.add(x.nome);
    for (const k of ['nome', 'autor', 'empresa', 'propósito']) if (!x[k]) e('sem ' + k);
    const ano = x['ano_de_lançamento'];
    if (!Number.isInteger(ano) || ano < 1940 || ano > new Date().getFullYear()) e('ano inválido: ' + ano);
    if (x['propósito'] === 'Desenvolvimento de software') e('propósito genérico');
    if (/^console\.log/.test(x.hello_world || '') && !['JavaScript', 'TypeScript'].includes(x.nome)) e('exemplo em JavaScript');
    if (/[\u4e00-\u9fff]/.test(JSON.stringify(x))) e('texto em chinês');
    if (site === 'geral') {
      if (!CATEGORIAS.includes(x.categoria) || !x.subgrupo) e('categoria ou subgrupo inválido');
      try { if (new URL(x.documentacao_oficial).protocol !== 'https:') e('link sem https'); } catch { e('link inválido'); }
    }
  }
}
const nomes = new Set(sites.geral.filter(x => x.categoria === 'Linguagem').map(x => x.nome));
for (const x of sites.geral) for (const l of x.linguagens_relacionadas || []) if (!nomes.has(l)) erros.push(`geral/${x.nome}: linguagem sem ficha: ${l}`);
// A mesma linguagem precisa ter o mesmo ano nos dois sites
for (const d of sites.dev) {
  const g = sites.geral.find(x => x.nome === d.nome);
  if (g && g['ano_de_lançamento'] !== d['ano_de_lançamento']) erros.push(`${d.nome}: ano ${g['ano_de_lançamento']} no geral e ${d['ano_de_lançamento']} no dev`);
}
if (erros.length) { console.error(erros.join('\n')); process.exit(1); }
console.log(`OK: geral ${sites.geral.length} fichas, dev ${sites.dev.length} linguagens`);
