// Confere os links de documentação e das fontes de ano e autoria das fichas dos dois sites. Uso: node testes/links.js
const fichas = [...require('../sites/geral/linguagens.json'), ...require('../sites/dev/linguagens.json')];
const vistos = new Set();
const itens = fichas.flatMap(x => [x.documentacao_oficial, x.fonte_ano, x.fonte_autor].filter(Boolean).map(u => ({ nome: x.nome, url: u })))
  .filter(i => !vistos.has(i.url) && vistos.add(i.url));
const UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36';
async function ver(x) {
  for (let t = 0; t < 2; t++) {
    try {
      const r = await fetch(x.url, { redirect: 'follow', headers: { 'user-agent': UA, accept: 'text/html,*/*' }, signal: AbortSignal.timeout(20000) });
      await r.body?.cancel();
      const mudou = new URL(r.url).host !== new URL(x.url).host ? r.url : '';
      return { x, s: r.status, mudou };
    } catch (e) { if (t) return { x, s: e.cause?.code || e.name, mudou: '' }; }
  }
}
(async () => {
  const fila = [...itens], out = [];
  await Promise.all(Array.from({ length: 12 }, async () => { while (fila.length) out.push(await ver(fila.shift())); }));
  const ok = out.filter(o => o.s === 200), quebrados = out.filter(o => [404, 410, 'ENOTFOUND'].includes(o.s)), incertos = out.filter(o => !ok.includes(o) && !quebrados.includes(o));
  const linha = o => `  ${o.x.nome} | ${o.s} | ${o.x.url}${o.mudou ? ' -> ' + o.mudou : ''}`;
  console.log(`RESUMO ok=${ok.length} quebrados=${quebrados.length} incertos=${incertos.length}`);
  console.log('QUEBRADOS\n' + quebrados.map(linha).join('\n'));
  console.log('INCERTOS (bloqueio a robôs, lentidão ou erro do site)\n' + incertos.map(linha).join('\n'));
  console.log('MUDARAM DE ENDEREÇO\n' + ok.filter(o => o.mudou).map(linha).join('\n'));
  process.exit(quebrados.length ? 1 : 0);
})();
