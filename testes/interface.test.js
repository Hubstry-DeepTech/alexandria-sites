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
    assert.match(p.$('conferencia').textContent, new RegExp(String(p.dados.filter(x => x.estado_ano !== 'a_confirmar').length)));
    assert.deepEqual(p.erros, []);
  });
  test(`${site}: toda ficha abre, e a que não tem fonte avisa`, async () => {
    const p = await abrir(site);
    for (const x of p.dados) {
      p.window.mostrarDetalhes(x.nome); const t = p.$('detalheConteudo').textContent;
      assert.ok(t.includes(x.nome)); assert.doesNotMatch(t, /undefined/, x.nome);
      assert.equal(/a confirmar em fonte primária/.test(t), x.estado_ano === 'a_confirmar', x.nome);
      assert.equal(/autoria a confirmar/.test(t), x.estado_autor === 'a_confirmar', x.nome);
      if (x.fonte_autor) assert.ok([...p.$('detalheConteudo').querySelectorAll('a')].some(a => a.getAttribute('href') === x.fonte_autor), x.nome);
    }
  });
  test(`${site}: o aviso vem do estado, mesmo que haja um link`, async () => {
    const base = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'sites', site, 'linguagens.json'))).find(x => x.nome === 'Zig');
    const p = await abrir(site, [{ ...base, nome: 'Incerta', marcos: undefined, estado_ano: 'a_confirmar', estado_autor: 'a_confirmar' }]);
    p.window.mostrarDetalhes('Incerta'); const t = p.$('detalheConteudo').textContent;
    assert.match(t, /a confirmar em fonte primária/); assert.match(t, /autoria a confirmar/);
    assert.ok(![...p.$('detalheConteudo').querySelectorAll('a')].some(a => [base.fonte_ano, base.fonte_autor].filter(f => f !== base.documentacao_oficial).includes(a.getAttribute('href'))));
  });
  test(`${site}: a divergência do Scala aparece em todos os idiomas`, async () => {
    const p = await abrir(site);
    for (const [l, frase] of site === 'geral' ? [['pt', 'outra fonte indica'], ['en', 'another source says'], ['es', 'otra fuente indica']] : [['pt', 'outra fonte indica']]) {
      if (site === 'geral') p.window.changeLanguage(l);
      p.window.mostrarDetalhes('Scala'); const d = p.$('detalheConteudo');
      assert.match(d.textContent, new RegExp(`2004.*${frase} 2003`, 's'), l);
      assert.match([...d.querySelectorAll('li')].map(i => i.textContent).find(i => i.startsWith('2004')), new RegExp(`${frase} 2003`), l);  // também na linha do tempo
      for (const f of ['10-years-of-scala', 'old/node/239']) assert.ok([...d.querySelectorAll('a')].some(a => a.href.includes(f)), l + f);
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
test('os contadores dizem o que contam', async () => {
  for (const site of ['geral', 'dev']) {
    const p = await abrir(site);
    assert.match(p.window.document.body.textContent, /Anos com fonte indicada/);
    assert.doesNotMatch(p.window.document.body.textContent + JSON.stringify([...p.window.document.querySelectorAll('[data-pt]')].map(e => ({ ...e.dataset }))), /conferidos em fonte primária|checked in a primary source|verificados en fuente primaria/);
  }
  const p = await abrir('dev'), esperado = p.dados.filter(x => /\bGC\b/.test(x.memoria_grupo || '')).map(x => x.nome);
  assert.ok(esperado.includes('Python') && esperado.includes('PHP')); assert.equal(p.$('statGC').textContent, String(esperado.length));
});
test('os dois sites agrupam as linguagens em comum do mesmo jeito', async () => {
  const grupos = {}, dados = {};
  for (const site of ['geral', 'dev']) {
    const p = await abrir(site); dados[site] = new Set(p.dados.map(x => x.nome)); p.window.mostrarMatriz();
    grupos[site] = Object.fromEntries([...p.$('resultados').querySelectorAll('div')].map(d => { const [r, nomes] = d.textContent.split(/:\s*(.*)/s); return [r.trim(), nomes.trim()]; }));
  }
  const emComum = (site, r) => (grupos[site][r] || '').split(', ').filter(n => dados.geral.has(n) && dados.dev.has(n)).sort();
  for (const [g, d] of [['GC', 'GC'], ['Contagem de referências', 'Contagem de referências'], ['Manual', 'Manual'], ['Posse ou tipos lineares', 'Posse ou tipos lineares'], ['Roda na JVM', 'Compilam para JVM'],
    ['Compila para JavaScript', 'Compilam para JavaScript'], ['Roda no .NET', 'Rodam no .NET (CLR)'], ['Roda no BEAM (Erlang VM)', 'Rodam no BEAM (Erlang VM)'], ['Contratos inteligentes (EVM)', 'Smart contracts (EVM/Web3)']]) {
    assert.ok(emComum('geral', g).length, g); assert.deepEqual(emComum('geral', g), emComum('dev', d), g);
  }
  for (const site of ['geral', 'dev']) assert.match(grupos[site]['Outros casos'], /COBOL \(Estática/);
});
test('dev: contador e filtro dão o mesmo número', async () => {
  const p = await abrir('dev'), botao = v => [...p.window.document.querySelectorAll('.filter-tag')].find(b => b.dataset.value === v), total = () => Number(p.$('filterResultCount').textContent.match(/\d+/)[0]);
  for (const [v, id] of [['GC', 'statGC'], ['Manual', 'statManual'], ['JVM', 'statJVM'], ['JavaScript', 'statJS'], ['EVM', 'statEVM'], ['BEAM', 'statBEAM'], ['.NET', 'statCLR'], ['HHVM', 'statHHVM']]) {
    botao(v).click(); assert.ok(total() > 0, v); assert.equal(p.$(id).textContent, String(total()), v); botao(v).click();
  }
  assert.equal(total(), p.dados.length);
});
test('dev: Esc fecha a ficha e o foco volta', async () => {
  const p = await abrir('dev'), d = p.window.document, botao = d.querySelector('#cards .detalhes-btn');
  botao.focus(); p.window.mostrarDetalhes('Assembly'); assert.equal(d.activeElement.className, 'fechar');
  d.dispatchEvent(new p.window.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  assert.equal(p.$('modal').style.display, 'none'); assert.equal(d.activeElement, botao);
});
test('geral: categorias, subgrupos e idiomas', async () => {
  const p = await abrir('geral');
  for (const c of new Set(p.dados.map(x => x.categoria))) { p.window.filtrarPorCategoria(c); assert.equal(p.cartoes(), p.dados.filter(x => x.categoria === c).length); }
  p.window.filtrarPorCategoria('IDE'); assert.ok(p.cartoes() > 0);
  p.digitar('compA', 'Python'); p.digitar('compB', 'Docker'); p.window.compararLinguagens(); assert.match(p.$('resultados').textContent, /mesma categoria/);
  for (const [l, t] of [['en', /View entry/], ['es', /Lenguajes/], ['pt', /Linguagens/]]) { p.window.changeLanguage(l); assert.match(p.window.document.body.textContent, t); }
  const els = [...p.window.document.querySelectorAll('[data-pt]')]; assert.ok(els.every(e => e.dataset.en && e.dataset.es), 'texto sem tradução');
});
test('geral: todo rótulo da navegação e da ficha tem tradução', async () => {
  const p = await abrir('geral'), dic = p.window.eval('DIC'), js = fs.readFileSync(path.join(__dirname, '..', 'sites', 'geral', 'app.js'), 'utf8');
  const usados = new Set([...p.dados.flatMap(x => [x.categoria, x.subgrupo, x.tipo].filter(Boolean)), ...p.window.eval('Object.keys(GRUPOS).concat(Object.values(TIPO_EVENTO), Object.values(coresCategoria).map(c => c.rotulo))'),
    ...[...js.matchAll(/(?:\bt|campo|campoArr|campoPre|linha)\((["'])([^"']+)\1/g)].map(m => m[2])]);
  for (const r of usados) assert.equal(dic[r]?.filter(Boolean).length, 2, 'sem tradução: ' + r);
  for (const e of p.window.document.querySelectorAll('[placeholder], .fechar, #modal')) for (const a of ['placeholder', 'aria-label']) if (e.hasAttribute(a)) assert.ok(dic[e.dataset[a === 'placeholder' ? 'dica' : 'rotulo'] || e.getAttribute(a)], e.outerHTML);
  p.window.changeLanguage('en'); assert.equal(p.$('infoNome').placeholder, 'Name or topic (e.g. Python)'); p.window.changeLanguage('pt'); assert.equal(p.$('infoNome').placeholder, 'Nome ou assunto (ex.: Python)');
  p.window.changeLanguage('en'); p.window.filtrarPorCategoria('Dados e análise'); const t = p.$('contadoresCategoria').textContent;
  assert.match(t, /Data and AI.*Data and analytics.*Open formats/s); assert.doesNotMatch(t, /Dados|Formatos/);
  p.window.mostrarDetalhes('BigQuery'); assert.match(p.$('detalheConteudo').textContent, /Timeline:.*License: Proprietary service/s);
  p.window.changeLanguage('es'); assert.match(p.$('detalheConteudo').textContent, /Línea de tiempo:.*Licencia: Servicio propietario/s);
});
test('geral: grupos cobrem todas as categorias, uma vez cada', async () => {
  const p = await abrir('geral'), cats = p.window.eval('Object.values(GRUPOS).flat()');
  assert.deepEqual([...cats].sort(), [...p.window.eval('Object.keys(coresCategoria)').filter(c => c !== 'Tudo')].sort());
  for (const x of p.dados) assert.ok(cats.includes(x.categoria), x.categoria);
  const g = () => [...p.$('contadoresCategoria').children].map(d => d.children.length);
  p.window.filtrarPorCategoria('Dados e análise'); assert.equal(g()[0], 3); assert.equal(p.$('contadoresCategoria').querySelectorAll('[aria-pressed=true]').length, 3);
  p.window.listarLinguagens(); assert.deepEqual(g(), [3]);
});
test('geral: busca em todas as categorias, linha do tempo, licença e comparação por natureza', async () => {
  const p = await abrir('geral'), nomes = () => [...p.window.document.querySelectorAll('#cards h2')].map(h => h.textContent), buscar = v => { p.digitar('infoNome', v); p.window.infoLinguagem(); };
  buscar('parquet'); assert.deepEqual(nomes(), ['Apache Parquet']); buscar('google'); assert.ok(new Set(p.dados.filter(x => nomes().includes(x.nome)).map(x => x.categoria)).size >= 3); buscar('ANÁLISE'); assert.ok(nomes().includes('BigQuery'));
  p.window.mostrarDetalhes('Apache Airflow'); const t = p.$('detalheConteudo').textContent;
  assert.match(t, /10\/2014: início.*06\/2015: anúncio.*01\/2019: projeto principal/s); assert.match(t, /Licença: Software aberto\. Apache 2\.0 \(conferida em 24\/12\/2026\)/);
  const comparar = (a, b) => { p.digitar('compA', a); p.digitar('compB', b); p.window.compararLinguagens(); return p.$('resultados'); };
  assert.match(comparar('Apache Parquet', 'DuckDB').textContent, /formatos com formatos/); assert.equal(comparar('Apache Parquet', 'Apache Iceberg').querySelectorAll('h2').length, 2);
});
test('geral: fichas traduzidas mostram o texto do idioma, sem repetir o português', async () => {
  const p = await abrir('geral'), novas = p.dados.filter(x => x.traducoes); assert.ok(novas.length === 17);
  for (const l of ['en', 'es']) { p.window.changeLanguage(l); for (const x of novas) {
    p.window.mostrarDetalhes(x.nome); const t = p.$('detalheConteudo').textContent, v = x.traducoes[l];
    for (const k of ['propósito', 'autor', 'empresa', 'licenca', 'nota_licenca', 'marco_ano']) if (v[k]) assert.ok(t.includes(v[k]), `${l} ${x.nome} ${k}`);
    for (const m of v.marcos || []) assert.ok(t.includes(m), `${l} ${x.nome} ${m}`);
    for (const k of ['propósito', 'marco_ano', 'tipo']) if (k === 'tipo' ? l === 'en' : v[k] !== x[k]) assert.ok(!t.includes(x[k]), `${l} ${x.nome}: ${k} em português`);
    assert.ok([...p.$('detalheConteudo').querySelectorAll('a')].length >= 4);
  } }
  p.window.changeLanguage('en'); p.digitar('infoNome', 'workflow orchestrator'); p.window.infoLinguagem(); assert.match(p.$('cards').textContent, /Apache Airflow/);
});
test('geral: a divergência da Splunk aparece na linha do tempo, com a ressalva, nos três idiomas', async () => {
  const p = await abrir('geral');
  for (const [l, ressalva, frase, v1] of [['pt', 'primeira versão, segundo a cronologia publicada pela empresa', 'outra fonte indica', 'versão 1.0'], ['en', 'first version, according to the timeline published by the company', 'another source says', 'version 1.0'], ['es', 'primera versión, según la cronología publicada por la empresa', 'otra fuente indica', 'versión 1.0']]) {
    p.window.changeLanguage(l); p.window.mostrarDetalhes('Splunk'); const itens = [...p.$('detalheConteudo').querySelectorAll('.marcos li')], [a, b, c] = itens.map(i => i.textContent.toLowerCase());
    assert.equal(itens.length, 3, l); assert.match(a, /^2003: .*erik swan, (que a fonte grafa eric|spelled eric in the source|escrito eric en la fuente)/); assert.ok(b.startsWith('2004: ') && b.includes(ressalva), l); assert.match(b, new RegExp(`${frase} 2005`), l); assert.ok(c.startsWith('2005: ') && c.includes(v1), l);
    for (const x of [a, c]) assert.ok(!x.includes(frase), l);  // só a primeira versão é disputada
    assert.deepEqual([...itens[1].querySelectorAll('a')].map(x => x.getAttribute('href').split('/').pop()), ['what-splunk-does.html', 'exploring-splunk.pdf'], l);
  }
});
test('geral: o ano sempre diz que fato marca, e a comparação avisa quando os fatos diferem', async () => {
  const p = await abrir('geral'), tipos = p.window.eval('TIPO_EVENTO');
  for (const l of ['pt', 'en']) { p.window.changeLanguage(l); p.window.listarLinguagens(); for (const [i, c] of [...p.window.document.querySelectorAll('#cards .card')].entries()) { const x = p.dados[i]; if (x.fonte_ano) { assert.ok(tipos[x.tipo_evento], x.nome); assert.match(c.textContent, new RegExp(`${x.ano_de_lançamento} \\([^)]+`), x.nome); } } }
  p.window.changeLanguage('pt');
  const comparar = (a, b) => { p.digitar('compA', a); p.digitar('compB', b); p.window.compararLinguagens(); return p.$('resultados').textContent; };
  assert.match(comparar('DuckDB', 'BigQuery'), /fatos diferentes: DuckDB, Primeira versão; BigQuery, Anúncio público/);
  assert.doesNotMatch(comparar('BigQuery', 'Apache Airflow'), /fatos diferentes/);
});
test('geral: licença do dbt Core separada da outra distribuição', async () => {
  const p = await abrir('geral'); p.window.mostrarDetalhes('dbt Core'); const t = p.$('detalheConteudo').textContent;
  assert.match(t, /Licença: Software aberto\. Apache 2\.0, no código-fonte e no pacote dbt-core.*Outras distribuições: O pacote dbt \(versão 2\.0\.20/s);
});
test('dev: filtros combinados', async () => {
  const p = await abrir('dev'); const b = [...p.window.document.querySelectorAll('.filter-tag')].find(x => x.dataset.value === 'JVM');
  b.click(); assert.equal(p.cartoes(), p.dados.filter(x => (x.plataformas || []).includes('JVM')).length); p.window.limparFiltros(); assert.equal(p.cartoes(), p.dados.length);
});
