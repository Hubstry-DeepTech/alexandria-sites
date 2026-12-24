// Escapa texto dos dados antes de inserir na página
function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

let linguagens = [];
let categoriaAtiva = 'Tudo';
const cards = document.getElementById('cards');
const resultados = document.getElementById('resultados');
const modal = document.getElementById('modal');
const detalheConteudo = document.getElementById('detalheConteudo');
const docsList = document.getElementById('docsList');

// Cores por categoria
const coresCategoria = {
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

// Carrega linguagens.json e mostra cards ao abrir
async function carregarLinguagens() {
  try {
    const resp = await fetch('linguagens.json');
    if (!resp.ok) throw new Error('Não foi possível carregar linguagens.json');
    linguagens = await resp.json();
    atualizarSidebarDocs();
    filtrarPorCategoria('Linguagem');
  } catch (e) {
    cards.innerHTML = `<div style="color:#ffb300;text-align:center;margin-top:2em;">Erro ao carregar dados: ${e.message}</div>`;
  }
}
carregarLinguagens();

// Utilitário para normalizar texto (caixa/acentos)
function normalizar(txt) {
  return (txt || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, "");
}

// Helper: renderiza campo apenas se existe
function campo(label, valor) {
  if (!valor) return '';
  return `<div><b>${label}:</b> ${esc(valor)}</div>`;
}

// Helper: bloco de código, só quando existe
function campoPre(label, valor) {
  if (!valor) return '';
  return `<div><b>${label}:</b><pre>${esc(valor)}</pre></div>`;
}

// Helper: renderiza campo array apenas se existe e tem itens
function campoArr(label, arr) {
  if (!arr || !arr.length) return '';
  return `<div><b>${label}:</b> ${arr.map(esc).join(", ")}</div>`;
}

// Helper: badge de categoria
function badgeCategoria(cat) {
  const c = coresCategoria[cat] || { bg: '#232d4d', border: '#ffd600', text: '#ffd600' };
  return `<span style="background:${c.bg};color:${c.text};border:1px solid ${c.border};padding:0.2em 0.7em;border-radius:12px;font-size:0.78em;font-weight:bold;display:inline-block;">${cat}</span>`;
}

// Abas por categoria e botões de subgrupo
function botaoFiltro(texto, ativo, cor, acao) {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = texto;
  b.setAttribute('aria-pressed', ativo);
  b.style.cssText = `background:${ativo ? cor.border : cor.bg};color:${ativo ? '#08122e' : cor.text};border:1px solid ${cor.border};padding:0.45em 0.9em;border-radius:12px;font-size:0.9em;font-weight:bold;cursor:pointer;margin:0.2em;`;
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
    if (n) abas.appendChild(botaoFiltro(`${cor.rotulo} (${n})`, cat === categoriaAtiva, cor, () => filtrarPorCategoria(cat)));
  });
  const cor = coresCategoria[categoriaAtiva];
  if (cor) {
    const itens = linguagens.filter(l => l.categoria === categoriaAtiva);
    const nomes = [...new Set(itens.map(l => l.subgrupo).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'pt'));
    subs.appendChild(botaoFiltro('Todos', !subgrupoAtivo, cor, () => filtrarPorCategoria(categoriaAtiva)));
    nomes.forEach(s => subs.appendChild(botaoFiltro(`${s} (${itens.filter(l => l.subgrupo === s).length})`, s === subgrupoAtivo, cor, () => filtrarPorCategoria(categoriaAtiva, s))));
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
  const ligar = nomes => nomes.map(n => `<a href="#" data-ficha="${esc(n)}" style="color:var(--amarelo);text-decoration:underline">${esc(n)}</a>`).join(', ');
  const linha = (rotulo, nomes) => nomes.length ? `<div style="margin:0.3em 0;"><b>${rotulo}:</b> ${ligar(nomes)}</div>` : '';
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

// Atualiza sidebar com links de documentação — mostra de todas as categorias
function atualizarSidebarDocs() {
  if (!docsList) return;

  docsList.innerHTML = '';
  linguagens.forEach(lang => {
    if (lang.documentacao_oficial) {
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = lang.documentacao_oficial;
      a.target = '_blank';
      const cat = lang.categoria || '';
      const c = coresCategoria[cat] || { text: '#ffd600' };
      a.innerHTML = `<span style="color:${c.text};font-size:0.75em;">[${cat}]</span> ${lang.nome}`;
      a.title = `${lang.nome} (${cat}) — ${lang.propósito || ''}`;
      li.appendChild(a);
      docsList.appendChild(li);
    }
  });
}

// Renderiza os cards das linguagens com categoria e metadados
function renderCards(lista) {
  cards.innerHTML = "";
  if (!lista.length) {
    cards.innerHTML = '<div style="text-align:center;color:#ffe066;font-size:1.13em;margin-top:2em;">Nenhuma linguagem encontrada.</div>';
    return;
  }

  lista.forEach(lang => {
    const card = document.createElement('div');
    card.className = "card";

    // Badge de categoria no topo
    const cat = lang.categoria || 'Outro';

    let cardHTML = `
      <div style="margin-bottom:0.5em;">${badgeCategoria(cat)}</div>
      <h2>${lang.nome}</h2>
      <div class="meta-info">
        <strong>${lang.empresa || ""}</strong> • ${lang.ano_de_lançamento || ""}
      </div>
      <div class="paradigmas">${(lang.paradigma || []).map(p => `<span class="paradigma-badge">${p}</span>`).join(' ')}</div>
      <div style="font-size:0.98em;color:#ffe066;margin:0.6em 0 0.3em 0;min-height:2.2em;">
        ${lang.propósito || ""}
      </div>
    `;

    // Badges de infraestrutura
    if (lang.gerenciamento_memoria || lang.alvo_compilacao) {
      cardHTML += `<div style="margin:0.3em 0;">`;
      if (lang.gerenciamento_memoria) {
        cardHTML += `<span style="background:#1a3a1a;color:#7dff7d;padding:0.15em 0.5em;border-radius:4px;font-size:0.85em;margin-right:0.3em;">Memória: ${lang.gerenciamento_memoria}</span>`;
      }
      if (lang.alvo_compilacao) {
        cardHTML += `<span style="background:#1a1a3a;color:#7d7dff;padding:0.15em 0.5em;border-radius:4px;font-size:0.85em;">Target: ${lang.alvo_compilacao}</span>`;
      }
      cardHTML += `</div>`;
    }

    // Áreas da TI
    if (lang.areas_ti && lang.areas_ti.length > 0) {
      cardHTML += `
        <div class="areas-ti">
          <strong>Áreas da TI:</strong><br>
          ${lang.areas_ti.map(area => `<span>${area}</span>`).join(' ')}
        </div>
      `;
    }

    // Curva de aprendizagem
    if (lang.curva_aprendizagem_anos) {
      cardHTML += `
        <div class="curva-aprendizagem">
          <strong>Curva de Aprendizagem:</strong> ${lang.curva_aprendizagem_anos} anos
        </div>
      `;
    }

    // Frameworks principais
    if (lang.frameworks_principais && lang.frameworks_principais.length > 0) {
      cardHTML += `
        <div class="frameworks">
          <strong>Frameworks Principais:</strong><br>
          ${lang.frameworks_principais.map(fw => `<span>${fw}</span>`).join(' ')}
        </div>
      `;
    }

    if (lang.linguagens_relacionadas || lang.licenca) cardHTML += relacoes(lang);

    // Link para documentação oficial
    if (lang.documentacao_oficial) {
      cardHTML += `
        <a href="${lang.documentacao_oficial}" target="_blank" class="documentacao-link">
          📚 Documentação Oficial
        </a>
      `;
    }

    cardHTML += `<button class="detalhes-btn" onclick="mostrarDetalhes('${lang.nome.replace(/'/g, "\\'")}')">Detalhes</button>`;

    card.innerHTML = cardHTML;
    cards.appendChild(card);
  });
}

// Modal detalhado com todos os metadados
window.mostrarDetalhes = function(nome) {
  const lang = linguagens.find(l => l.nome === nome);
  if (!lang) return;

  const cat = lang.categoria || 'Outro';

  let html = `
    <div style="margin-bottom:0.5em;">${badgeCategoria(cat)}</div>
    <h2>${lang.nome}</h2>
    ${campo("Empresa", lang.empresa)}
    ${campo("Autor", lang.autor)}
    ${campo("Ano", lang.ano_de_lançamento)}
    ${campoArr("Paradigma(s)", lang.paradigma)}
    ${campo("Categoria", lang.categoria)}
    ${campo("Memória", lang.gerenciamento_memoria)}
    ${campo("Target", lang.alvo_compilacao)}
    ${campo("Runtime", lang.ambiente_execucao)}
    ${campo("Propósito", lang.propósito)}
    ${campoPre("Hello World", lang.hello_world)}
    ${campoArr("Formas sintáticas principais", lang.formas_sintáticas_principais)}
    ${campoArr("IDEs principais", lang.ides_principais)}
    ${campoArr("Bibliotecas principais", lang.bibliotecas_principais)}
    ${campoPre("Estrutura condicional", lang.estrutura_condicional)}
    ${campoPre("Estrutura de loop", lang.estrutura_loop)}
    ${campoArr("Operadores matemáticos", lang.operadores_matemáticos)}
    ${campoArr("Operadores lógicos", lang.operadores_lógicos)}
  `;

  if (lang.areas_ti && lang.areas_ti.length > 0) {
    html += `<div style="margin:0.3em 0;"><b>Áreas da TI:</b> ${lang.areas_ti.join(", ")}</div>`;
  }

  if (lang.curva_aprendizagem_anos) {
    html += `<div style="margin:0.3em 0;"><b>Curva de Aprendizagem:</b> ${lang.curva_aprendizagem_anos} anos</div>`;
  }

  if (lang.frameworks_principais && lang.frameworks_principais.length > 0) {
    html += `<div style="margin:0.3em 0;"><b>Frameworks Principais:</b> ${lang.frameworks_principais.join(", ")}</div>`;
  }

  if (lang.documentacao_oficial) {
    html += `<div style="margin:0.3em 0;"><b>Documentação Oficial:</b> <a href="${lang.documentacao_oficial}" target="_blank" style="color:var(--amarelo)">${lang.documentacao_oficial}</a></div>`;
  }

  detalheConteudo.innerHTML = html + relacoes(lang);
  modal.style.display = "flex";
};

// Fecha modal
window.fecharModal = function() {
  modal.style.display = "none";
};

// Fecha modal ao clicar fora
window.onclick = function(event) {
  if (event.target === modal) fecharModal();
};

// Listar todas
window.listarLinguagens = function() {
  filtrarPorCategoria('Tudo');
};

// Info linguagem
window.infoLinguagem = function() {
  const nome = document.getElementById('infoNome').value.trim();
  if (!nome) return;

  const lang = linguagens.find(l => normalizar(l.nome) === normalizar(nome));
  if (!lang) {
    resultados.innerHTML = `<div style="color:#ffb300;">Não encontrada: ${esc(nome)}</div>`;
    cards.innerHTML = "";
    return;
  }

  const cat = lang.categoria || 'Outro';

  let html = `
    <div class="card" style="max-width:640px;">
      <div style="margin-bottom:0.5em;">${badgeCategoria(cat)}</div>
      <h2>${lang.nome}</h2>
      ${campo("Empresa", lang.empresa)}
      ${campo("Autor", lang.autor)}
      ${campo("Ano", lang.ano_de_lançamento)}
      ${campoArr("Paradigma(s)", lang.paradigma)}
      ${campo("Categoria", lang.categoria)}
      ${campo("Memória", lang.gerenciamento_memoria)}
      ${campo("Target", lang.alvo_compilacao)}
      ${campo("Runtime", lang.ambiente_execucao)}
      ${campo("Propósito", lang.propósito)}
      ${campoPre("Hello World", lang.hello_world)}
      ${campoArr("Formas sintáticas principais", lang.formas_sintáticas_principais)}
      ${campoArr("IDEs principais", lang.ides_principais)}
      ${campoArr("Bibliotecas principais", lang.bibliotecas_principais)}
      ${campoPre("Estrutura condicional", lang.estrutura_condicional)}
      ${campoPre("Estrutura de loop", lang.estrutura_loop)}
      ${campoArr("Operadores matemáticos", lang.operadores_matemáticos)}
      ${campoArr("Operadores lógicos", lang.operadores_lógicos)}
  `;

  if (lang.areas_ti && lang.areas_ti.length > 0) {
    html += `<div><b>Áreas da TI:</b> ${lang.areas_ti.join(", ")}</div>`;
  }

  if (lang.curva_aprendizagem_anos) {
    html += `<div><b>Curva de Aprendizagem:</b> ${lang.curva_aprendizagem_anos} anos</div>`;
  }

  if (lang.frameworks_principais && lang.frameworks_principais.length > 0) {
    html += `<div><b>Frameworks Principais:</b> ${lang.frameworks_principais.join(", ")}</div>`;
  }

  if (lang.documentacao_oficial) {
    html += `<div><b>Documentação Oficial:</b> <a href="${lang.documentacao_oficial}" target="_blank" style="color:var(--amarelo)">${lang.documentacao_oficial}</a></div>`;
  }

  html += '</div>';
  resultados.innerHTML = html;
  cards.innerHTML = "";
};

// Comparar duas
window.compararLinguagens = function() {
  const a = document.getElementById('compA').value.trim();
  const b = document.getElementById('compB').value.trim();
  if (!a || !b) return;

  const langA = linguagens.find(l => normalizar(l.nome) === normalizar(a));
  const langB = linguagens.find(l => normalizar(l.nome) === normalizar(b));

  if (!langA || !langB) {
    resultados.innerHTML = `<div style="color:#ffb300;">Não encontrada(s): ${!langA ? esc(a) : ''} ${!langB ? esc(b) : ''}</div>`;
    cards.innerHTML = "";
    return;
  }

  if (langA.categoria !== langB.categoria) {
    resultados.innerHTML = `<div style="color:#ffb300;">Compare itens da mesma categoria: ${esc(langA.nome)} está em ${esc(coresCategoria[langA.categoria]?.rotulo)} e ${esc(langB.nome)}, em ${esc(coresCategoria[langB.categoria]?.rotulo)}.</div>`;
    cards.innerHTML = "";
    return;
  }

  function bloco(lang) {
    const cat = lang.categoria || 'Outro';
    let html = `
      <div class="card" style="min-width:230px;max-width:370px;">
        <div style="margin-bottom:0.5em;">${badgeCategoria(cat)}</div>
        <h2>${lang.nome}</h2>
        ${campo("Empresa", lang.empresa)}
        ${campo("Autor", lang.autor)}
        ${campo("Ano", lang.ano_de_lançamento)}
        ${campoArr("Paradigma(s)", lang.paradigma)}
        ${campo("Categoria", lang.categoria)}
        ${campo("Memória", lang.gerenciamento_memoria)}
        ${campo("Target", lang.alvo_compilacao)}
        ${campo("Runtime", lang.ambiente_execucao)}
        ${campo("Propósito", lang.propósito)}
        ${campoPre("Hello World", lang.hello_world)}
        ${campoArr("Formas sintáticas principais", lang.formas_sintáticas_principais)}
        ${campoArr("IDEs principais", lang.ides_principais)}
        ${campoArr("Bibliotecas principais", lang.bibliotecas_principais)}
        ${campoPre("Estrutura condicional", lang.estrutura_condicional)}
        ${campoPre("Estrutura de loop", lang.estrutura_loop)}
        ${campoArr("Operadores matemáticos", lang.operadores_matemáticos)}
        ${campoArr("Operadores lógicos", lang.operadores_lógicos)}
    `;

    if (lang.areas_ti && lang.areas_ti.length > 0) {
      html += `<div><b>Áreas da TI:</b> ${lang.areas_ti.join(", ")}</div>`;
    }

    if (lang.curva_aprendizagem_anos) {
      html += `<div><b>Curva de Aprendizagem:</b> ${lang.curva_aprendizagem_anos} anos</div>`;
    }

    if (lang.frameworks_principais && lang.frameworks_principais.length > 0) {
      html += `<div><b>Frameworks Principais:</b> ${lang.frameworks_principais.join(", ")}</div>`;
    }

    if (lang.documentacao_oficial) {
      html += `<div><b>Documentação:</b> <a href="${lang.documentacao_oficial}" target="_blank" style="color:var(--amarelo)">Link</a></div>`;
    }

    html += '</div>';
    return html;
  }

  resultados.innerHTML = `
    <div style="display:flex;gap:1.2em;flex-wrap:wrap;justify-content:center;">
      ${bloco(langA)}
      ${bloco(langB)}
    </div>
  `;
  cards.innerHTML = "";
};

// Hello World de todas
window.helloAll = function() {
  resultados.innerHTML = "<h3 style='color:#fffbe6'>Hello World de todas as tecnologias:</h3>";
  linguagens.filter(l => l.hello_world).forEach(lang => {
    resultados.innerHTML += `<div style="margin:0.45em 0 0.7em 0;">
      <b>${lang.nome}</b> ${badgeCategoria(lang.categoria || '')}
      <pre>${esc(lang.hello_world)}</pre>
    </div>`;
  });
  cards.innerHTML = "";
};

// Recomendar por paradigma
window.recomendarPorParadigma = function() {
  const paradigma = normalizar(document.getElementById('recomendParadigma').value.trim());
  if (!paradigma) return;

  const results = linguagens.filter(l =>
    (l.paradigma || []).some(p => normalizar(p).includes(paradigma))
  );

  resultados.innerHTML = results.length
    ? `<h3 style="color:#fffbe6">Tecnologias recomendadas (${paradigma}): ${results.length} resultado(s)</h3>`
    : `<div style="color:#ffb300;">Nenhuma tecnologia encontrada para paradigma "${paradigma}".</div>`;

  results.forEach(lang => {
    let html = `
      <div class="card" style="max-width:640px;margin-bottom:1.1em;">
        <div style="margin-bottom:0.5em;">${badgeCategoria(lang.categoria || '')}</div>
        <h2>${lang.nome}</h2>
        ${campo("Empresa", lang.empresa)}
        ${campo("Ano", lang.ano_de_lançamento)}
        ${campo("Propósito", lang.propósito)}
        ${campoArr("Paradigma(s)", lang.paradigma)}
        ${campo("Memória", lang.gerenciamento_memoria)}
        ${campo("Target", lang.alvo_compilacao)}
        ${campoArr("Formas sintáticas principais", lang.formas_sintáticas_principais)}
    `;

    if (lang.areas_ti && lang.areas_ti.length > 0) {
      html += `<div><b>Áreas da TI:</b> ${lang.areas_ti.join(", ")}</div>`;
    }

    if (lang.curva_aprendizagem_anos) {
      html += `<div><b>Curva de Aprendizagem:</b> ${lang.curva_aprendizagem_anos} anos</div>`;
    }

    if (lang.frameworks_principais && lang.frameworks_principais.length > 0) {
      html += `<div><b>Frameworks Principais:</b> ${lang.frameworks_principais.join(", ")}</div>`;
    }

    html += '</div>';
    resultados.innerHTML += html;
  });

  cards.innerHTML = "";
};

// Matriz de interoperabilidade: usa os campos plataformas e memoria_grupo dos dados
window.mostrarMatriz = function() {
  const linha = (rotulo, itens) => `<div style="margin-bottom:0.7em;"><b>${rotulo}:</b> ${itens.map(l => esc(l.nome)).join(", ") || "<span style='color:#ffe066'>Nenhuma</span>"}</div>`;
  const plataformas = [["Roda na JVM", "JVM"], ["Roda no BEAM (Erlang VM)", "BEAM"], ["Roda no .NET", ".NET"], ["Compila para JavaScript", "JavaScript"], ["Contratos inteligentes (EVM)", "EVM"]];
  const memorias = ["GC", "Contagem de referências", "Manual", "Posse ou tipos lineares"];
  resultados.innerHTML = "<h3 style='color:#fffbe6'>Matriz de interoperabilidade:</h3>"
    + plataformas.map(([r, p]) => linha(r, linguagens.filter(l => (l.plataformas || []).includes(p)))).join("")
    + linha("Computação quântica", linguagens.filter(l => (l.areas_ti || []).concat(l.paradigma || []).some(a => normalizar(a).includes("quant"))))
    + "<h3 style='color:#fffbe6'>Gerenciamento de memória:</h3>"
    + memorias.map(m => linha(m, linguagens.filter(l => l.memoria_grupo === m))).join("");
  cards.innerHTML = "";
};

// Função para alternar sidebar
window.toggleSidebar = function() {
  const sidebar = document.getElementById('sidebarDocs');
  sidebar.classList.toggle('collapsed');
};

// O painel de documentação começa recolhido para não cobrir o conteúdo
document.getElementById('sidebarDocs')?.classList.add('collapsed');
