/* Aplica as correções sobre os arquivos publicados. Aborta se um trecho esperado não existir. */
(function (raiz) {
  const D = raiz.ALEX_DADOS || require('../dados/correcoes.js');
  const C = raiz.ALEX_CATEGORIAS || require('../dados/categorias.js');
  const GENERICO = 'Desenvolvimento de software';
  const clone = x => JSON.parse(JSON.stringify(x));

  function trocar(txt, de, para, rotulo, min = 1) {
    const partes = typeof de === 'string' ? txt.split(de) : null;
    const n = partes ? partes.length - 1 : (txt.match(de) || []).length;
    if (n < min) throw new Error(`Trecho não encontrado (${n}/${min}): ${rotulo}`);
    return partes ? partes.join(para) : txt.replace(de, para);
  }
  function aplicar(lista, mapa) {
    for (const [nome, campos] of Object.entries(mapa)) {
      const item = lista.find(x => x.nome === nome);
      if (!item) throw new Error('Item não encontrado: ' + nome);
      Object.assign(item, campos);
    }
  }
  const ESC = `// Escapa texto dos dados antes de inserir na página\nfunction esc(v) {\n  return String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));\n}\n\n`;

  function dadosDev(devOrig, geralOrig) {
    const L = clone(devOrig);
    aplicar(L, D.dev);
    for (const nome of D.doGeralParaDev) {
      const g = geralOrig.find(x => x.nome === nome);
      const n = clone(g);
      for (const k of ['curva_aprendizagem_anos', 'areas_ti', 'frameworks_principais', 'categoria']) delete n[k];
      n.gerenciamento_memoria = { COBOL: 'Manual', Prolog: 'GC', SQL: 'N/A (Banco de Dados)' }[nome];
      n.ambiente_execucao = n.alvo_compilacao; n.alvo_compilacao = '';
      if (nome === 'Prolog') n.autor = D.geral.Prolog.autor;
      L.push(n);
    }
    for (const f of D.novas) if (!L.some(x => x.nome === f.nome)) L.push(clone(f));
    return L;
  }

  function dadosGeral(geralOrig, devOrig) {
    const L = clone(geralOrig), dev = dadosDev(devOrig, geralOrig);
    const sintaxe = ['paradigma', 'propósito', 'hello_world', 'formas_sintáticas_principais', 'ides_principais', 'bibliotecas_principais', 'estrutura_condicional', 'estrutura_loop', 'operadores_matemáticos', 'operadores_lógicos'];
    for (const x of L) {
      delete x.curva_aprendizagem_anos;
      if (x['propósito'] !== GENERICO) continue;
      x.frameworks_principais = []; x.areas_ti = [];
      if (x.categoria === 'Linguagem') {
        const d = dev.find(y => y.nome === x.nome);
        if (!d) throw new Error('Sem ficha para ' + x.nome);
        for (const k of sintaxe) x[k] = clone(d[k]);
        if (x.nome === 'Rust') { x['ano_de_lançamento'] = d['ano_de_lançamento']; x.empresa = d.empresa; }
      } else {
        if (!D.propositos[x.nome]) throw new Error('Sem propósito para ' + x.nome);
        x['propósito'] = D.propositos[x.nome];
        x.paradigma = []; x.hello_world = ''; x.estrutura_condicional = ''; x.estrutura_loop = '';
        for (const k of ['formas_sintáticas_principais', 'ides_principais', 'bibliotecas_principais', 'operadores_matemáticos', 'operadores_lógicos']) x[k] = [];
      }
    }
    aplicar(L, D.geral);
    const incluir = (f, doc) => {
      if (L.some(x => x.nome === f.nome)) return;
      const n = clone(f); n.categoria = 'Linguagem'; if (doc) n.documentacao_oficial = doc; L.push(n);
    };
    for (const [nome, doc] of Object.entries(D.doDevParaGeral)) incluir(dev.find(x => x.nome === nome), doc);
    for (const f of D.novas) incluir(f);
    for (const f of C.fichas) {
      if (L.some(x => x.nome === f.nome)) throw new Error('Ficha repetida: ' + f.nome);
      L.push(clone(f));
    }
    for (const x of L) {
      const achados = Object.entries(C.grupos).flatMap(([cat, subs]) => Object.entries(subs).filter(([, itens]) => itens.includes(x.nome)).map(([sub]) => [cat, sub]));
      if (achados.length !== 1) throw new Error(`Categoria de ${x.nome}: ${achados.length} encontradas`);
      [x.categoria, x.subgrupo] = achados[0];
      if (C.relacoes[x.nome]) x.linguagens_relacionadas = C.relacoes[x.nome];
      for (const l of x.linguagens_relacionadas || []) if (!C.grupos.Linguagem || !Object.values(C.grupos.Linguagem).flat().includes(l)) throw new Error(`${x.nome}: linguagem sem ficha: ${l}`);
    }
    const por = (mapa, nome) => Object.keys(mapa).filter(k => mapa[k].includes(nome));
    for (const x of L) if (x.categoria === 'Linguagem') { x.plataformas = por(D.plataformas, x.nome); x.memoria_grupo = por(D.memoria, x.nome)[0] || ''; }
    return L;
  }

  const PARADIGMA_DE = "document.getElementById('recomendParadigma').value.trim().toLowerCase()";
  const PARADIGMA_PARA = "normalizar(document.getElementById('recomendParadigma').value.trim())";

  function appGeral(s) {
    s = ESC + s;
    s = trocar(s, /<div><b>([^<]+):<\/b>\s*<pre>\$\{lang\.([^\s}|]+) \|\| ""\}<\/pre><\/div>/g, '${campoPre("$1", lang.$2)}', 'blocos de código', 9);
    s = trocar(s, '<pre>${lang.hello_world || ""}</pre>', '<pre>${esc(lang.hello_world)}</pre>', 'hello world geral');
    s = trocar(s, /(Hello World de todas as tecnologias[\s\S]{0,40}?\n\s*)linguagens\.forEach/, '$1linguagens.filter(l => l.hello_world).forEach', 'lista hello');
    s = trocar(s, 'return `<div><b>${label}:</b> ${valor}</div>`;\n}', 'return `<div><b>${label}:</b> ${esc(valor)}</div>`;\n}\n\n// Helper: bloco de código, só quando existe\nfunction campoPre(label, valor) {\n  if (!valor) return \'\';\n  return `<div><b>${label}:</b><pre>${esc(valor)}</pre></div>`;\n}', 'campo');
    s = trocar(s, '${arr.join(", ")}', '${arr.map(esc).join(", ")}', 'campoArr');
    s = trocar(s, PARADIGMA_DE, PARADIGMA_PARA, 'acento');
    s = trocar(s, 'Não encontrada: ${nome}', 'Não encontrada: ${esc(nome)}', 'eco da busca');
    s = trocar(s, "${!langA ? a : ''} ${!langB ? b : ''}", "${!langA ? esc(a) : ''} ${!langB ? esc(b) : ''}", 'eco da comparação');
    const i = s.indexOf('// Matriz de interoperabilidade'), f = s.indexOf('// Função para alternar sidebar');
    if (i < 0 || f < i) throw new Error('Matriz não encontrada');
    s = s.slice(0, i) + `// Matriz de interoperabilidade: usa os campos plataformas e memoria_grupo dos dados
window.mostrarMatriz = function() {
  const linha = (rotulo, itens) => \`<div style="margin-bottom:0.7em;"><b>\${rotulo}:</b> \${itens.map(l => esc(l.nome)).join(", ") || "<span style='color:#ffe066'>Nenhuma</span>"}</div>\`;
  const plataformas = [["Roda na JVM", "JVM"], ["Roda no BEAM (Erlang VM)", "BEAM"], ["Roda no .NET", ".NET"], ["Compila para JavaScript", "JavaScript"], ["Contratos inteligentes (EVM)", "EVM"]];
  const memorias = ["GC", "Contagem de referências", "Manual", "Posse ou tipos lineares"];
  resultados.innerHTML = "<h3 style='color:#fffbe6'>Matriz de interoperabilidade:</h3>"
    + plataformas.map(([r, p]) => linha(r, linguagens.filter(l => (l.plataformas || []).includes(p)))).join("")
    + linha("Computação quântica", linguagens.filter(l => (l.areas_ti || []).concat(l.paradigma || []).some(a => normalizar(a).includes("quant"))))
    + "<h3 style='color:#fffbe6'>Gerenciamento de memória:</h3>"
    + memorias.map(m => linha(m, linguagens.filter(l => l.memoria_grupo === m))).join("");
  cards.innerHTML = "";
};

` + s.slice(f);
    s = categoriasNaTela(s);
    return s + "\n// O painel de documentação começa recolhido para não cobrir o conteúdo\ndocument.getElementById('sidebarDocs')?.classList.add('collapsed');\n";
  }

  // Troca o trecho entre dois marcadores
  function trecho(s, ini, fim, novo) {
    const i = s.indexOf(ini), f = s.indexOf(fim, i);
    if (i < 0 || f < 0) throw new Error('Trecho não encontrado: ' + ini);
    return s.slice(0, i) + novo + s.slice(f);
  }

  function categoriasNaTela(s) {
    s = trecho(s, 'const coresCategoria = {', '// Carrega linguagens.json', `const coresCategoria = {
  'Linguagem':       { bg: '#1a3a5c', border: '#4da6ff', text: '#4da6ff', rotulo: 'Linguagens' },
  'IDE':             { bg: '#1a4a4a', border: '#4de0d0', text: '#4de0d0', rotulo: 'IDEs e editores' },
  'Biblioteca':      { bg: '#4a1a3a', border: '#ff7dc4', text: '#ff7dc4', rotulo: 'Bibliotecas' },
  'Framework':       { bg: '#3a1a5c', border: '#c987ff', text: '#c987ff', rotulo: 'Frameworks' },
  'Execução':        { bg: '#1a5c3a', border: '#4dff88', text: '#4dff88', rotulo: 'Execução' },
  'Banco de Dados':  { bg: '#5c4a1a', border: '#ffc84d', text: '#ffc84d', rotulo: 'Bancos de dados' },
  'DevOps':          { bg: '#5c1a1a', border: '#ff8080', text: '#ff8080', rotulo: 'DevOps' },
  'Observabilidade': { bg: '#1a4a5c', border: '#4dc8ff', text: '#4dc8ff', rotulo: 'Observabilidade' }
};
let subgrupoAtivo = '';

`);
    s = trocar(s, '    renderCards(linguagens);\n    atualizarSidebarDocs();\n    atualizarContadores();', "    atualizarSidebarDocs();\n    filtrarPorCategoria('Linguagem');", 'carga inicial');
    s = trecho(s, '// Atualiza contadores de categoria no painel', '// Atualiza sidebar com links', `// Abas por categoria e botões de subgrupo
function botaoFiltro(texto, ativo, cor, acao) {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = texto;
  b.setAttribute('aria-pressed', ativo);
  b.style.cssText = \`background:\${ativo ? cor.border : cor.bg};color:\${ativo ? '#08122e' : cor.text};border:1px solid \${cor.border};padding:0.45em 0.9em;border-radius:12px;font-size:0.9em;font-weight:bold;cursor:pointer;margin:0.2em;\`;
  b.onclick = acao;
  return b;
}

function atualizarContadores() {
  const container = document.getElementById('contadoresCategoria');
  if (!container) return;
  container.innerHTML = '';
  const abas = document.createElement('div'), subs = document.createElement('div');
  subs.style.marginTop = '0.6em';
  Object.entries(coresCategoria).forEach(([cat, cor]) => {
    const n = linguagens.filter(l => l.categoria === cat).length;
    if (n) abas.appendChild(botaoFiltro(\`\${cor.rotulo} (\${n})\`, cat === categoriaAtiva, cor, () => filtrarPorCategoria(cat)));
  });
  const cor = coresCategoria[categoriaAtiva];
  if (cor) {
    const itens = linguagens.filter(l => l.categoria === categoriaAtiva);
    const nomes = [...new Set(itens.map(l => l.subgrupo).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'pt'));
    subs.appendChild(botaoFiltro('Todos', !subgrupoAtivo, cor, () => filtrarPorCategoria(categoriaAtiva)));
    nomes.forEach(s => subs.appendChild(botaoFiltro(\`\${s} (\${itens.filter(l => l.subgrupo === s).length})\`, s === subgrupoAtivo, cor, () => filtrarPorCategoria(categoriaAtiva, s))));
  }
  container.append(abas, subs);
}

window.filtrarPorCategoria = function(cat, sub = '') {
  categoriaAtiva = cat;
  subgrupoAtivo = sub;
  resultados.innerHTML = "";
  renderCards(linguagens.filter(l => (cat === 'Tudo' || l.categoria === cat) && (!sub || l.subgrupo === sub)));
  atualizarContadores();
};

// Fichas ligadas: linguagem mostra suas IDEs e bibliotecas, e vice-versa
function relacoes(item) {
  const ligar = nomes => nomes.map(n => \`<a href="#" data-ficha="\${esc(n)}" style="color:var(--amarelo);text-decoration:underline">\${esc(n)}</a>\`).join(', ');
  const linha = (rotulo, nomes) => nomes.length ? \`<div style="margin:0.3em 0;"><b>\${rotulo}:</b> \${ligar(nomes)}</div>\` : '';
  const daCategoria = cat => linguagens.filter(l => l.categoria === cat && (l.linguagens_relacionadas || []).includes(item.nome)).map(l => l.nome);
  return campo('Grupo', item.subgrupo) + campoArr('Sistemas', item.sistemas) + campo('Licença', item.licenca)
    + linha('Linguagens', item.linguagens_relacionadas || [])
    + (item.categoria === 'Linguagem' ? linha('IDEs com ficha', daCategoria('IDE')) + linha('Bibliotecas com ficha', daCategoria('Biblioteca')) : '');
}
document.addEventListener('click', e => {
  const a = e.target.closest?.('[data-ficha]');
  if (!a) return;
  e.preventDefault();
  mostrarDetalhes(a.dataset.ficha);
});

`);
    s = trocar(s, 'detalheConteudo.innerHTML = html;', 'detalheConteudo.innerHTML = html + relacoes(lang);', 'relações no detalhe');
    s = trocar(s, '    // Link para documentação oficial\n', "    if (lang.linguagens_relacionadas || lang.licenca) cardHTML += relacoes(lang);\n\n    // Link para documentação oficial\n", 'relações no cartão');
    s = trocar(s, '<div style="margin:0.3em 0;"><b>Paradigma(s):</b> ${(lang.paradigma || []).join(", ")}</div>', '${campoArr("Paradigma(s)", lang.paradigma)}', 'paradigma no detalhe');
    s = trocar(s, '<div><b>Paradigma(s):</b> ${(lang.paradigma || []).join(", ")}</div>', '${campoArr("Paradigma(s)", lang.paradigma)}', 'paradigma nas buscas', 3);
    s = trocar(s, '    cards.innerHTML = "";\n    return;\n  }\n\n  function bloco(lang) {', `    cards.innerHTML = "";
    return;
  }

  if (langA.categoria !== langB.categoria) {
    resultados.innerHTML = \`<div style="color:#ffb300;">Compare itens da mesma categoria: \${esc(langA.nome)} está em \${esc(coresCategoria[langA.categoria]?.rotulo)} e \${esc(langB.nome)}, em \${esc(coresCategoria[langB.categoria]?.rotulo)}.</div>\`;
    cards.innerHTML = "";
    return;
  }

  function bloco(lang) {`, 'comparação por categoria');
    s = trocar(s, "  categoriaAtiva = 'Tudo';\n  resultados.innerHTML = \"\";\n  renderCards(linguagens);", "  filtrarPorCategoria('Tudo');", 'listar todas');
    return s;
  }

  function appDev(s) {
    s = ESC + s;
    s = trocar(s, 'valor.join(", ") : valor;', 'valor.map(esc).join(", ") : esc(valor);', 'campo');
    s = trocar(s, '<pre>${valor}</pre>', '<pre>${esc(valor)}</pre>', 'campoPre');
    s = trocar(s, '<pre>${lang.hello_world || ""}</pre>', '<pre>${esc(lang.hello_world)}</pre>', 'hello world');
    s = trocar(s, PARADIGMA_DE, PARADIGMA_PARA, 'acento');
    s = trocar(s, 'Não encontrada: ${nome}', 'Não encontrada: ${esc(nome)}', 'eco da busca');
    s = trocar(s, "${!langA ? a : ''} ${!langB ? b : ''}", "${!langA ? esc(a) : ''} ${!langB ? esc(b) : ''}", 'eco da comparação');
    // Popularidade, complexidade e versatilidade eram calculadas pelo ano e pelo tamanho das listas, sem medição
    s = trocar(s, /\n  \/\/ V2: Draw radar chart\n  drawRadarChart\(langA, langB\);/, '\n  // Radar desativado: os eixos não tinham medição real por trás\n  hideRadarChart();', 'radar');
    return s;
  }

  function htmlGeral(h, total, nLing) {
    h = trocar(h, "element.textContent = element.getAttribute('data-' + lang)", "element.innerHTML = element.getAttribute('data-' + lang)", 'tradução');
    h = trocar(h, "event.target.classList.add('active');", "document.querySelector(`.language-selector button[onclick*=\"${lang}\"]`)?.classList.add('active');\n      document.documentElement.lang = { pt: 'pt-BR', en: 'en', es: 'es' }[lang] || 'pt-BR';", 'botão de idioma');
    const t = (de, para, min) => { h = trocar(h, de, para, de.slice(0, 50), min); };
    t('142 artefatos', total + ' artefatos'); t('142 artifacts', total + ' artifacts'); t('142 artefactos', total + ' artefactos');
    t('64 linguagens', nLing + ' linguagens', 2); t('64 languages', nLing + ' languages'); t('64 programming languages', nLing + ' programming languages');
    t('64 lenguajes', nLing + ' lenguajes', 2);
    t('dos 66 artefatos com alvo de compilação e ambiente de execução declarados (por VM, alvo, etc)', 'das linguagens, por plataforma e gerenciamento de memória');
    t('of the 66 artifacts with declared compilation target and runtime environment', 'of the languages, by platform and memory management');
    t('de los 66 artefactos con objetivo de compilación y entorno de ejecución declarados', 'de los lenguajes, por plataforma y gestión de memoria');
    t('Cada linguagem é analisada através de mais de 50 métricas padronizadas, incluindo performance, legibilidade, ecossistema, adoção no mercado e suporte corporativo.', 'Nesta fase, o corpus registra atributos descritivos: paradigma, sintaxe, gerenciamento de memória, plataforma e ecossistema. As métricas da seção 3 compõem o plano de avaliação e ainda não foram medidas.');
    t('Each language is analyzed through more than 50 standardized metrics, including performance, readability, ecosystem, market adoption, and corporate support.', 'At this stage, the corpus records descriptive attributes: paradigm, syntax, memory management, platform and ecosystem. The metrics in section 3 form the evaluation plan and have not been measured yet.');
    t('Cada lenguaje se analiza a través de más de 50 métricas estandarizadas, incluyendo rendimiento, legibilidad, ecosistema, adopción en el mercado y soporte corporativo.', 'En esta fase, el corpus registra atributos descriptivos: paradigma, sintaxis, gestión de memoria, plataforma y ecosistema. Las métricas de la sección 3 forman el plan de evaluación y aún no se han medido.');
    t('em sete categorias', 'em oito categorias'); t('across seven categories', 'across eight categories'); t('en siete categorías', 'en ocho categorías');
    t('mais frameworks, runtimes, bancos de dados', 'mais IDEs, bibliotecas, frameworks, runtimes, bancos de dados', 2);
    t('plus frameworks, runtimes, databases', 'plus IDEs, libraries, frameworks, runtimes, databases');
    t('más frameworks, runtimes, bases de datos', 'más IDEs, bibliotecas, frameworks, runtimes, bases de datos');
    t('METRICAS DE AVALIAÇÃO', 'MÉTRICAS DE AVALIAÇÃO');
    h = h.split('APLICAÇÕES PRÁCTICAS').join('APLICAÇÕES PRÁTICAS');
    return h;
  }

  function htmlDev(h) {
    h = trocar(h, 'guilherme.ceo@hubstry.com', 'guilhermemachado.ceo@hubstry.dev', 'e-mail');
    h = trocar(h, /posiciona-se como pioneira em um mercado com potencial de US\$ 15B até 2030 \(segundo projections da Gartner para ferramentas de análise de software\)/, 'propõe uma base comum para comparar tecnologias de software', 'Gartner');
    h = trocar(h, 'Torch (Rust)', 'Burn (Rust)', 'Torch');
    return h;
  }

  function verificar(L, nome) {
    const erros = [];
    if (new Set(L.map(x => x.nome)).size !== L.length) erros.push('nomes repetidos');
    for (const x of L) {
      const s = JSON.stringify(x);
      if (/[\u4e00-\u9fff]/.test(s)) erros.push('texto em chinês: ' + x.nome);
      if (/ /.test(x.documentacao_oficial || '')) erros.push('link inválido: ' + x.nome);
      if (/^console\.log/.test(x.hello_world || '') && !['JavaScript', 'TypeScript'].includes(x.nome)) erros.push('JavaScript em ' + x.nome);
      if (x['propósito'] === GENERICO || !x['propósito']) erros.push('propósito vazio: ' + x.nome);
      if (/Framework (?!Lucky)/.test((x.frameworks_principais || []).filter(f => f === 'Framework ' + x.nome).join())) erros.push('framework genérico: ' + x.nome);
      if ('curva_aprendizagem_anos' in x) erros.push('curva: ' + x.nome);
    }
    if (erros.length) throw new Error(nome + ': ' + erros.join('; '));
  }

  function corrigir(o) {
    const g = JSON.parse(o.geral.json), d = JSON.parse(o.dev.json);
    if (!g.some(x => x['propósito'] === GENERICO)) throw new Error('O site geral já está corrigido.');
    const G = dadosGeral(g, d), V = dadosDev(d, g);
    verificar(G, 'geral'); verificar(V, 'dev');
    const nLing = G.filter(x => x.categoria === 'Linguagem').length;
    return {
      geral: { html: htmlGeral(o.geral.html, G.length, nLing), js: appGeral(o.geral.js), json: JSON.stringify(G, null, 2) + '\n' },
      dev: { html: htmlDev(o.dev.html), js: appDev(o.dev.js), json: JSON.stringify(V, null, 2) + '\n' },
      resumo: { geral: G.length, linguagensGeral: nLing, dev: V.length, categorias: G.reduce((m, x) => ({ ...m, [x.categoria]: (m[x.categoria] || 0) + 1 }), {}) }
    };
  }

  raiz.ALEX_CORRIGIR = corrigir;
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { corrigir };
    if (require.main === module) {
      const fs = require('fs'), path = require('path');
      const [, , origem, destino] = process.argv;
      const ler = s => ({ html: fs.readFileSync(path.join(origem, s, 'index.html'), 'utf8'), js: fs.readFileSync(path.join(origem, s, 'app.js'), 'utf8'), json: fs.readFileSync(path.join(origem, s, 'linguagens.json'), 'utf8') });
      const r = corrigir({ geral: ler('geral'), dev: ler('dev') });
      for (const s of ['geral', 'dev']) {
        fs.mkdirSync(path.join(destino, s), { recursive: true });
        fs.writeFileSync(path.join(destino, s, 'index.html'), r[s].html);
        fs.writeFileSync(path.join(destino, s, 'app.js'), r[s].js);
        fs.writeFileSync(path.join(destino, s, 'linguagens.json'), r[s].json);
      }
      console.log(JSON.stringify(r.resumo));
    }
  }
})(typeof globalThis !== 'undefined' ? globalThis : this);
