// Verifica os dados e o código dos dois sites antes de publicar. Uso: node testes/verificar.js
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const raiz = path.join(__dirname, '..', 'sites');
const ler = s => JSON.parse(fs.readFileSync(path.join(raiz, s, 'linguagens.json'), 'utf8'));
const sites = { geral: ler('geral'), dev: ler('dev') };
const CATEGORIAS = ['Linguagem', 'IDE', 'Biblioteca', 'Framework', 'Execução', 'Dados e análise', 'IA e modelos', 'Banco de Dados', 'DevOps', 'Observabilidade'];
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
    try { if (new URL(x.documentacao_oficial).protocol !== 'https:') e('link sem https'); } catch { e('link inválido'); }
    for (const k of ['ano', 'autor']) {
      if (!['confirmada', 'divergente', 'a_confirmar'].includes(x['estado_' + k])) e('sem estado: ' + k);
      if (!!x['fonte_' + k] !== (x['estado_' + k] !== 'a_confirmar')) e('a fonte precisa acompanhar o estado: ' + k);
      if (x['divergencia_' + k] && x['estado_' + k] !== 'divergente') e('divergência sem o estado correspondente: ' + k);
    }
    for (const m of x.marcos || []) if ((m.estado === 'divergente') !== !!m.divergencia?.length) e('linha do tempo: divergência sem o estado correspondente, ou sem a outra data: ' + m.data);
    if (!!x.fonte_ano !== !!x.marco_ano) e('fonte do ano e marco precisam vir juntos');
    if (['Dados e análise', 'IA e modelos'].includes(x.categoria)) for (const k of ['tipo', 'fonte_ano', 'fonte_autor', 'licenca', 'regime', 'fonte_licenca', 'licenca_conferida', 'tipo_evento', 'traducoes']) if (!x[k]) e('sem ' + k);
    if (site === 'geral' && x.marco_ano && !x.tipo_evento) e('ano sem tipo de evento');
    for (const l of x.traducoes ? ['en', 'es'] : []) { const v = x.traducoes[l]; if (!v?.propósito || v.propósito === x.propósito || (x.marcos && v.marcos?.length !== x.marcos.length)) e('tradução incompleta: ' + l); }
    for (const f of [x.fonte_ano, x.fonte_autor, x.fonte_licenca, x.fonte_nota_licenca, ...(x.marcos || []).flatMap(m => [m.fonte, ...(m.divergencia || []).map(d => d.fonte)])].filter(Boolean)) { try { if (!/^https?:$/.test(new URL(f).protocol)) e('fonte inválida'); if (/wikipedia\.org/.test(f)) e('Wikipédia não é fonte primária'); } catch { e('fonte inválida'); } }
    if (site === 'geral') {
      if (!CATEGORIAS.includes(x.categoria) || !x.subgrupo) e('categoria ou subgrupo inválido');
    }
  }
}
const nomes = new Set(sites.geral.filter(x => x.categoria === 'Linguagem').map(x => x.nome));
for (const x of sites.geral) for (const l of x.linguagens_relacionadas || []) if (!nomes.has(l)) erros.push(`geral/${x.nome}: linguagem sem ficha: ${l}`);
// Perda acidental de fichas: atualize os números ao incluir ou retirar itens
const ESPERADO = { geral: 198, dev: 64 };
for (const [k, n] of Object.entries(ESPERADO)) if (sites[k].length !== n) erros.push(`${k}: ${sites[k].length} fichas, esperado ${n}`);
// A mesma linguagem precisa ter os mesmos dados nos dois sites. O texto de memória e o de compilação ficam de fora, porque o dev usa rótulos curtos; grupo e plataformas são iguais
const COMUNS = ['ano_de_lançamento', 'marco_ano', 'fonte_ano', 'estado_ano', 'divergencia_ano', 'marcos', 'empresa', 'autor', 'fonte_autor', 'estado_autor', 'divergencia_autor', 'memoria_grupo', 'plataformas', 'propósito', 'paradigma', 'hello_world', 'estrutura_condicional', 'estrutura_loop', 'operadores_matemáticos', 'operadores_lógicos', 'formas_sintáticas_principais', 'ides_principais', 'bibliotecas_principais', 'documentacao_oficial'];
for (const d of sites.dev) {
  const g = sites.geral.find(x => x.nome === d.nome);
  if (g) for (const k of COMUNS) if (JSON.stringify(g[k]) !== JSON.stringify(d[k])) erros.push(`${d.nome}: ${k} difere entre geral e dev`);
}
if (erros.length) { console.error(erros.join('\n')); process.exit(1); }
const comFonte = l => `${l.filter(x => x.fonte_ano).length} com fonte do ano, ${l.filter(x => x.fonte_autor).length} com fonte da autoria`;
console.log(`OK: geral ${sites.geral.length} fichas (${comFonte(sites.geral)}), dev ${sites.dev.length} linguagens (${comFonte(sites.dev)})`);
