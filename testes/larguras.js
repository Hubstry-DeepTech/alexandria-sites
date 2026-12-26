// Abre os sites num Chrome de verdade. No geral, confere larguras de celular, idiomas e teclado; nos dois, abre todas as fichas em seis telas. Uso: node testes/larguras.js [PASTA_DAS_IMAGENS]
const { spawn, execFileSync } = require('child_process'), http = require('http'), fs = require('fs'), os = require('os'), path = require('path'), assert = require('assert');
const chrome = process.env.CHROME || ['google-chrome', 'chromium', 'chromium-browser'].find(c => { try { execFileSync('which', [c]); return true; } catch { return false; } });
let pasta = path.join(__dirname, '..', 'sites', 'geral'); const imagens = process.argv[2];
const servidor = http.createServer((q, r) => {
  const f = path.join(pasta, path.basename(new URL(q.url, 'http://x').pathname) || 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'content-type': { '.html': 'text/html', '.js': 'application/javascript', '.json': 'application/json' }[path.extname(f)] + '; charset=utf-8' }); r.end(fs.readFileSync(f));
});
(async () => {
  await new Promise(ok => servidor.listen(0, '127.0.0.1', ok));
  const perfil = fs.mkdtempSync(path.join(os.tmpdir(), 'chrome-'));
  const p = spawn(chrome, ['--headless=new', '--no-sandbox', '--disable-gpu', '--remote-debugging-port=0', `--user-data-dir=${perfil}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  let codigo = 1;
  try {
    const porta = await new Promise((ok, falha) => { let s = ''; p.stderr.on('data', d => { s += d; const m = s.match(/ws:\/\/127\.0\.0\.1:(\d+)/); if (m) ok(m[1]); }); p.on('exit', () => falha(new Error(s))); });
    const alvo = (await (await fetch(`http://127.0.0.1:${porta}/json`)).json()).find(x => x.type === 'page');
    const ws = new WebSocket(alvo.webSocketDebuggerUrl); await new Promise(ok => { ws.onopen = ok; });
    let n = 0; const espera = new Map();
    ws.onmessage = m => { const d = JSON.parse(m.data); if (espera.has(d.id)) { espera.get(d.id)(d); espera.delete(d.id); } };
    const cdp = (method, params = {}) => new Promise((ok, falha) => { espera.set(++n, d => d.error ? falha(new Error(d.error.message)) : ok(d.result)); ws.send(JSON.stringify({ id: n, method, params })); });
    const js = async e => { const r = await cdp('Runtime.evaluate', { expression: e, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || e); return r.result.value; };
    const tecla = async (key, mod = 0) => { const c = { Tab: 9, Escape: 27, Enter: 13 }[key]; for (const type of ['keyDown', 'keyUp']) await cdp('Input.dispatchKeyEvent', { type, key, code: key, windowsVirtualKeyCode: c, modifiers: mod, ...(key === 'Enter' && type === 'keyDown' ? { text: '\r' } : {}) }); };
    const problemas = [];
    for (const largura of [320, 360, 390]) for (const idioma of ['pt', 'en', 'es']) {
      await cdp('Emulation.setDeviceMetricsOverride', { width: largura, height: 740, deviceScaleFactor: 1, mobile: true });
      await cdp('Page.navigate', { url: `http://127.0.0.1:${servidor.address().port}/` });
      for (let i = 0; i < 50 && !(await js(`document.readyState === 'complete' && document.querySelectorAll('#cards .card').length > 0`)); i++) await new Promise(r => setTimeout(r, 100));
      await js(`changeLanguage('${idioma}')`);
      const medir = async tela => {
        const r = await js(`(() => { const w = document.documentElement.clientWidth; const fora = [...document.querySelectorAll('#contadoresCategoria button, #cards .card, #resultados .card, .painel-cmd input, .painel-cmd button, #modal .conteudo')].filter(e => { const b = e.getBoundingClientRect(); return b.width && (b.right > w + 1 || b.left < -1); }).length; return { w, s: document.documentElement.scrollWidth, fora }; })()`);
        if (r.s > largura || r.fora) problemas.push(`${largura}px ${idioma} ${tela}: ${JSON.stringify(r)}`);
      };
      for (const cat of ['Linguagem', 'Dados e análise', 'IA e modelos', 'DevOps']) { await js(`filtrarPorCategoria('${cat}')`); await medir(cat); }
      await js(`filtrarPorCategoria('Dados e análise')`);
      if (imagens) { fs.mkdirSync(imagens, { recursive: true }); await js(`document.getElementById('contadoresCategoria').scrollIntoView({ block: 'start' })`); fs.writeFileSync(path.join(imagens, `${largura}-${idioma}.png`), Buffer.from((await cdp('Page.captureScreenshot')).data, 'base64')); }
      await js(`mostrarDetalhes('dbt Core')`); await medir('ficha');
      if (imagens && idioma === 'pt') fs.writeFileSync(path.join(imagens, `${largura}-ficha.png`), Buffer.from((await cdp('Page.captureScreenshot')).data, 'base64'));
      await js('fecharModal()');
      if (largura !== 360) continue;
      // Só com o teclado: escolhe o grupo, mantém o foco, abre a ficha, circula nela e volta
      await js(`filtrarPorCategoria('Linguagem'); document.querySelector('#contadoresCategoria button').focus()`);
      await tecla('Tab'); await tecla('Enter');
      assert.equal(await js('categoriaAtiva'), 'Banco de Dados');
      assert.ok(await js(`document.activeElement === document.querySelectorAll('#contadoresCategoria button')[1]`), 'o foco se perdeu ao trocar de grupo');
      await js(`document.querySelector('#cards .detalhes-btn').focus()`); await tecla('Enter');
      assert.equal(await js(`modal.style.display + document.activeElement.className`), 'flexfechar');
      for (let i = 0; i < 30; i++) await tecla('Tab');
      assert.ok(await js('modal.contains(document.activeElement)'), 'o foco saiu da ficha aberta');
      await tecla('Escape');
      assert.equal(await js(`modal.style.display + document.activeElement.className`), 'nonedetalhes-btn');
      await js(`infoNome.value = 'orquestrador'; infoNome.focus()`); await tecla('Enter');
      assert.match(await js('cards.textContent'), /Apache Airflow/);
    }
    let abertas = 0;
    for (const site of ['geral', 'dev']) {
      pasta = path.join(__dirname, '..', 'sites', site);
      for (const [largura, altura] of [[320, 740], [360, 740], [390, 740], [568, 320], [768, 1024], [1366, 768]]) {
        await cdp('Emulation.setDeviceMetricsOverride', { width: largura, height: altura, deviceScaleFactor: 1, mobile: largura < 800 });
        await cdp('Page.navigate', { url: `http://127.0.0.1:${servidor.address().port}/?${site}-${largura}` });
        for (let i = 0; i < 50 && !(await js(`location.search === '?${site}-${largura}' && document.readyState === 'complete' && document.querySelectorAll('#cards .card').length > 0`)); i++) await new Promise(r => setTimeout(r, 100));
        const r = await js(`(() => {
          const d = document.documentElement, c = document.querySelector('#modal .conteudo'), b = document.querySelector('#modal .fechar'), ruins = [];
          const visivel = () => { const q = b.getBoundingClientRect(); return q.top >= 0 && q.left >= 0 && q.bottom <= ${altura} && q.right <= d.clientWidth + 1; };
          const pagina = d.scrollWidth - d.clientWidth;
          for (const l of linguagens) {
            mostrarDetalhes(l.nome); const q = c.getBoundingClientRect();
            if (!visivel()) ruins.push(l.nome + ': botão de fechar fora da tela');
            if (q.top < 0 || q.bottom > ${altura}) ruins.push(l.nome + ': ficha maior que a tela');
            if (c.scrollWidth > c.clientWidth + 1) ruins.push(l.nome + ': rolagem lateral na ficha');
            c.scrollTop = c.scrollHeight;
            if (c.scrollTop + c.clientHeight < c.scrollHeight - 1) ruins.push(l.nome + ': o fim da ficha não é alcançável');
            ${site === 'dev' ? "if (!visivel()) ruins.push(l.nome + ': botão some ao rolar');" : ''}
            fecharModal();
          }
          return { n: linguagens.length, pagina, ruins };
        })()`);
        abertas += r.n;
        if (r.pagina > 0) problemas.push(`${site} ${largura}x${altura}: página ${r.pagina}px mais larga que a tela`);
        problemas.push(...r.ruins.slice(0, 5).map(x => `${site} ${largura}x${altura} ${x} (${r.ruins.length} casos)`));
      }
      // Teclado: abre pelo botão, circula na ficha, fecha com Esc e devolve o foco
      await js(`document.querySelector('#cards .detalhes-btn').focus()`); await tecla('Enter');
      assert.equal(await js(`modal.style.display + document.activeElement.className`), 'flexfechar', site);
      for (let i = 0; i < 12; i++) await tecla('Tab');
      assert.ok(await js('modal.contains(document.activeElement)'), `${site}: o foco saiu da ficha`);
      await tecla('Escape');
      assert.equal(await js(`modal.style.display + document.activeElement.className`), 'nonedetalhes-btn', site);
    }
    assert.deepEqual(problemas, []);
    console.log(`OK: ${abertas} aberturas de ficha, em seis telas de 320 a 1366 px, com botão de fechar visível e sem rolagem lateral`);
    console.log('OK: 320, 360 e 390 px, em português, inglês e espanhol, sem corte lateral; navegação completa por teclado');
    codigo = 0;
  } catch (e) { console.error(e); } finally { p.kill(); servidor.close(); process.exit(codigo); }
})();
