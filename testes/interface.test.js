// Abre as duas páginas num navegador simulado e usa a busca, os filtros, a comparação e os idiomas.
const test = require('node:test'), assert = require('node:assert'), fs = require('fs'), path = require('path');
const { JSDOM } = require('jsdom');
async function abrir(site, extra = []) {
  const dir = path.join(__dirname, '..', 'sites', site);
  const dados = [...JSON.parse(fs.readFileSync(path.join(dir, 'linguagens.json'))), ...extra];
  const html = fs.readFileSync(path.join(dir, 'index.html'), 'utf8').replace(/<script src="app\.js[^>]*><\/script>/, () => `<script>${fs.readFileSync(path.join(dir, 'app.js'), 'utf8')}</script>`);
  const erros = [], vc = new (require('jsdom').VirtualConsole)();
  vc.on('jsdomError', e => erros.push(e.message));
  const { window } = new JSDOM(html, { url: 'https://exemplo.test/', runScripts: 'dangerously', virtualConsole: vc, beforeParse(w) { w.fetch = async () => ({ ok: true, json: async () => dados }); } });
  await new Promise(r => setTimeout(r, 150));
  const $ = id => window.document.getElementById(id);
  return { window, $, dados, erros, cartoes: () => window.document.querySelectorAll('#cards .card').length, digitar: (id, v) => { $(id).value = v; } };
}
for (const site of ['geral', 'dev']) {
  test(`${site}: abre, busca e compara`, async () => {
    const p = await abrir(site);
    assert.deepEqual(p.erros, []);
    p.window.listarLinguagens(); assert.equal(p.cartoes(), p.dados.length);
    p.digitar('infoNome', 'python'); p.window.infoLinguagem();
    assert.match(p.$('resultados').textContent, /Guido van Rossum/); assert.match(p.$('resultados').innerHTML, /docs\.python\.org/);
    p.digitar('compA', 'Rust'); p.digitar('compB', 'Go'); p.window.compararLinguagens();
    assert.equal(p.$('resultados').querySelectorAll('h2').length, 2);
    p.digitar('infoNome', 'nao-existe'); p.window.infoLinguagem(); assert.match(p.$('resultados').textContent, /Não encontrada/);
    p.digitar('recomendParadigma', 'funcional'); p.window.recomendarPorParadigma(); assert.match(p.window.document.body.textContent, /Haskell/);
    p.window.helloAll(); p.window.mostrarMatriz(); p.window.mostrarDetalhes('Zig');
    assert.match(p.$('detalheConteudo').textContent, /Andrew Kelley/); assert.doesNotMatch(p.window.document.querySelector('#detalheConteudo').textContent, /undefined|null/);
    assert.match(p.$('conferencia').textContent, new RegExp(String(p.dados.filter(x => x.fonte_ano).length)));
    assert.deepEqual(p.erros, []);
  });
  test(`${site}: toda ficha abre, e a que não tem fonte avisa`, async () => {
    const p = await abrir(site);
    for (const x of p.dados) {
      p.window.mostrarDetalhes(x.nome); const t = p.$('detalheConteudo').textContent;
      assert.ok(t.includes(x.nome)); assert.doesNotMatch(t, /undefined/, x.nome);
      assert.equal(/a confirmar em fonte primária/.test(t), !x.fonte_ano, x.nome);
      const lingua = site === 'dev' || x.categoria === 'Linguagem';
      assert.equal(/autoria a confirmar/.test(t), lingua && !x.fonte_autor, x.nome);
      if (x.fonte_autor) assert.ok([...p.$('detalheConteudo').querySelectorAll('a')].some(a => a.getAttribute('href') === x.fonte_autor), x.nome);
    }
  });
  test(`${site}: texto malicioso não vira código`, async () => {
    const mal = '<img src=x onerror=alert(1)>"\'';
    const base = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'sites', site, 'linguagens.json')))[0];
    const x = Object.fromEntries(Object.entries(base).map(([k, v]) => [k, Array.isArray(v) ? [mal] : typeof v === 'string' && k !== 'categoria' ? mal : v]));
    const p = await abrir(site, [x]);
    const limpo = () => assert.equal(p.window.document.querySelectorAll('img[src="x"]').length, 0);
    p.window.listarLinguagens(); limpo(); p.window.mostrarDetalhes(mal); limpo(); p.window.helloAll(); limpo(); p.window.mostrarMatriz(); limpo();
    p.digitar('infoNome', mal); p.window.infoLinguagem(); limpo(); p.digitar('infoNome', mal + 'z'); p.window.infoLinguagem(); limpo();
    p.digitar('compA', mal + 'a'); p.digitar('compB', mal); p.window.compararLinguagens(); limpo();
    p.digitar('recomendParadigma', mal); p.window.recomendarPorParadigma(); limpo();
    p.digitar('recomendParadigma', mal + 'z'); p.window.recomendarPorParadigma(); limpo();
    if (p.window.recomendarPorTarget && p.$('recomendTarget')) { p.digitar('recomendTarget', mal); p.window.recomendarPorTarget(); limpo(); }
  });
}
test('geral: categorias, subgrupos e idiomas', async () => {
  const p = await abrir('geral');
  for (const c of new Set(p.dados.map(x => x.categoria))) { p.window.filtrarPorCategoria(c); assert.equal(p.cartoes(), p.dados.filter(x => x.categoria === c).length); }
  p.window.filtrarPorCategoria('IDE'); assert.ok(p.cartoes() > 0);
  p.digitar('compA', 'Python'); p.digitar('compB', 'Docker'); p.window.compararLinguagens(); assert.match(p.$('resultados').textContent, /mesma categoria/);
  for (const [l, t] of [['en', /Open entry/], ['es', /Ver|Abrir ficha/], ['pt', /Abrir ficha/]]) { p.window.changeLanguage(l); assert.match(p.window.document.body.textContent, t); }
  const els = [...p.window.document.querySelectorAll('[data-pt]')]; assert.ok(els.every(e => e.dataset.en && e.dataset.es), 'texto sem tradução');
});
test('dev: filtros combinados', async () => {
  const p = await abrir('dev'); const b = [...p.window.document.querySelectorAll('.filter-tag')].find(x => x.dataset.value === 'JVM');
  b.click(); assert.equal(p.cartoes(), p.dados.filter(x => x.alvo_compilacao === 'JVM').length); p.window.limparFiltros(); assert.equal(p.cartoes(), p.dados.length);
});
