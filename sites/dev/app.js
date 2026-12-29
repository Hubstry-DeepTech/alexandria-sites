// Escapa texto dos dados antes de inserir na página
function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

let linguagens = [];
const cards = document.getElementById('cards');
const resultados = document.getElementById('resultados');
const modal = document.getElementById('modal');
const detalheConteudo = document.getElementById('detalheConteudo');

// =============================================
// V2: Filter State
// =============================================
let activeFilters = {
  paradigma: new Set(),
  memoria: new Set(),
  target: new Set()
};

// =============================================
// Carregar linguagens.json e mostrar cards ao carregar página
// =============================================
async function carregarLinguagens() {
  try {
    const resp = await fetch('linguagens.json');
    if (!resp.ok) throw new Error('Não foi possível carregar linguagens.json');
    linguagens = await resp.json();
    initV2Features();
    renderCards(linguagens);
    const conf = document.getElementById('conferencia');
    if (conf) conf.textContent = `${linguagens.filter(l => comprovado(l.estado_ano)).length} de ${linguagens.length}`;
    const alvoAutor = document.getElementById('conferencia-autor');
    if (alvoAutor) {
      const base = linguagens;
      alvoAutor.textContent = `${base.filter(l => comprovado(l.estado_autor)).length} de ${base.length}`;
    }
    resultados.innerHTML = "";
  } catch (e) {
    cards.innerHTML = `<div style="color:#ffb300;text-align:center;margin-top:2em;">Erro ao carregar dados: ${e.message}</div>`;
  }
}
carregarLinguagens();

function normalizar(txt) {
  return (txt || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, "");
}

// =============================================
// Renderiza os cards das linguagens
// =============================================
function renderCards(lista) {
  cards.innerHTML = "";
  if (!lista.length) {
    cards.innerHTML = '<div style="text-align:center;color:#ffe066;font-size:1.13em;margin-top:2em;">Nenhuma linguagem encontrada.</div>';
    return;
  }
  lista.forEach(lang => {
    const card = document.createElement('div');
    card.className = "card";

    const runtimeTag = lang.alvo_compilacao || lang.ambiente_execucao || '';
    const gerTag = lang.gerenciamento_memoria || '';

    card.innerHTML = `
      <h2>${esc(lang.nome)}</h2>
      <small>${esc(lang.empresa)}</small>
      <div style="font-size:0.85em;">${anoComFonte(lang)}</div>
      <div class="paradigmas">${(lang.paradigma || []).map(p => `<span class="paradigma-badge">${esc(p)}</span>`).join(' ')}</div>
      ${runtimeTag ? `<div style="font-size:0.78em;color:#b0bec5;margin:0.2em 0;">Plataforma: <b>${esc(runtimeTag)}</b></div>` : ''}
      ${gerTag ? `<div style="font-size:0.78em;color:#b0bec5;margin:0.2em 0;">Memória: <b>${esc(gerTag)}</b></div>` : ''}
      <div style="font-size:0.98em;color:#ffe066;margin:0.6em 0 0.3em 0;min-height:2.2em;">
        ${esc(lang.propósito)}
      </div>
      <button class="detalhes-btn" data-nome="${esc(lang.nome)}">Ver ficha</button>
    `;
    cards.appendChild(card);
  });
  cards.querySelectorAll('.detalhes-btn').forEach(btn => {
    btn.addEventListener('click', function(e) {
      mostrarDetalhes(this.getAttribute('data-nome'));
      e.stopPropagation();
    });
  });
}

// =============================================
// Gera linhas do modal
// =============================================
function campo(label, valor) {
  if (valor === undefined || valor === null || valor === '' || (Array.isArray(valor) && valor.length === 0)) return '';
  const display = Array.isArray(valor) ? valor.map(esc).join(", ") : esc(valor);
  return `<div><b>${label}:</b> ${display}</div>`;
}

// Ano com o fato a que se refere e a fonte primária; sem fonte, avisa
function anoComFonte(lang) {
  const ano = lang.ano_de_lançamento;
  if (!comprovado(lang.estado_ano)) return `<div><b>Ano:</b> ${esc(ano)} <span class="sem-fonte">a confirmar em fonte primária</span></div>`;
  return `<div><b>Ano:</b> ${esc(ano)} (${esc(lang.marco_ano)}) · <a href="${esc(lang.fonte_ano)}" target="_blank" rel="noopener" style="color:inherit">fonte</a>${divergencia(lang.divergencia_ano)}</div>`;
}

// O aviso depende do estado da afirmação, e não da existência de um link
const comprovado = estado => estado === 'confirmada' || estado === 'divergente';
// Fontes que discordam do valor mostrado
const divergencia = outras => (outras || []).map(d => ` · outra fonte indica ${esc(d.valor)} · <a href="${esc(d.fonte)}" target="_blank" rel="noopener" style="color:inherit">fonte</a>`).join('');

// Criação com o link da fonte da autoria
function autorComFonte(lang) {
  const base = `<b>Criação:</b> ${esc(lang.autor)}`;
  if (comprovado(lang.estado_autor)) return `<div>${base} · <a href="${esc(lang.fonte_autor)}" target="_blank" rel="noopener" style="color:inherit">fonte</a>${divergencia(lang.divergencia_autor)}</div>`;
  return `<div>${base} <span class="sem-fonte">autoria a confirmar</span></div>`;
}

// Datas com sentidos diferentes, cada uma com a sua fonte; os mesmos marcos do site geral
function linhaDoTempo(lang) {
  if (!lang.marcos) return '';
  return `<div><b>Linha do tempo:</b><ul style="margin:0.3em 0 0.3em 1.2em;padding:0">${lang.marcos.map(m => `<li>${esc(m.data.split('-').reverse().join('/'))}: ${esc(m.marco)}${comprovado(m.estado) ? ` · <a href="${esc(m.fonte)}" target="_blank" rel="noopener" style="color:inherit">fonte</a>${divergencia((m.divergencia || []).map(d => ({ ...d, valor: d.valor.split('-').reverse().join('/') })))}` : ' <span class="sem-fonte">a confirmar em fonte primária</span>'}</li>`).join('')}</ul></div>`;
}

// Corpo da ficha, usado no detalhe, na busca e na comparação
function corpoFicha(lang) {
  return `<h2>${esc(lang.nome)}</h2>
    ${anoComFonte(lang)}
    ${linhaDoTempo(lang)}
    ${autorComFonte(lang)}
    ${campo('Organização', lang.empresa)}
    ${campo('Uso', lang.propósito)}
    ${campo('Paradigmas', lang.paradigma)}
    ${campo('Memória', lang.gerenciamento_memoria)}
    ${campo('Compila para', lang.alvo_compilacao)}
    ${campo('Execução', lang.ambiente_execucao)}
    ${campo('Recursos da linguagem', lang.formas_sintáticas_principais)}
    ${campoPre('Exemplo', lang.hello_world)}
    ${campoPre('Condicional', lang.estrutura_condicional)}
    ${campoPre('Repetição', lang.estrutura_loop)}
    ${campo('Operadores matemáticos', lang.operadores_matemáticos)}
    ${campo('Operadores lógicos', lang.operadores_lógicos)}
    ${campo('Ferramentas (exemplos)', lang.ides_principais)}
    ${campo('Bibliotecas (exemplos)', lang.bibliotecas_principais)}
    <div><a href="${esc(lang.documentacao_oficial)}" target="_blank" rel="noopener" style="color:inherit">Documentação de referência</a></div>`;
}

function campoPre(label, valor) {
  if (!valor) return '';
  return `<div><b>${label}:</b><pre>${esc(valor)}</pre></div>`;
}

// =============================================
// Modal detalhado
// =============================================
window.mostrarDetalhes = function(nome) {
  const lang = linguagens.find(l => l.nome === nome);
  if (!lang) return;
  let html = `
    ${corpoFicha(lang)}
  `;
  detalheConteudo.innerHTML = html;
  if (modal.style.display !== "flex") focoAnterior = document.activeElement;
  modal.style.display = "flex";
  modal.querySelector('.conteudo').scrollTop = 0;
  modal.querySelector('.fechar').focus();
};
let focoAnterior = null;

// Teclado: Esc fecha a ficha e Tab fica dentro dela
document.addEventListener('keydown', e => {
  if (modal.style.display !== "flex") return;
  if (e.key === 'Escape') return fecharModal();
  if (e.key !== 'Tab') return;
  const alvos = [...modal.querySelectorAll('button, a[href]')], primeiro = alvos[0], ultimo = alvos[alvos.length - 1];
  if (e.shiftKey && document.activeElement === primeiro) { e.preventDefault(); ultimo.focus(); }
  else if (!e.shiftKey && document.activeElement === ultimo) { e.preventDefault(); primeiro.focus(); }
});

window.fecharModal = function() {
  modal.style.display = "none";
  focoAnterior?.focus?.();
};

window.onclick = function(event) {
  if (event.target === modal) fecharModal();
};

// =============================================
// Listar todas as linguagens
// =============================================
window.listarLinguagens = function() {
  resultados.innerHTML = "";
  renderFilteredCards();
};

// =============================================
// Exibe info detalhada de uma linguagem buscada
// =============================================
window.infoLinguagem = function() {
  const nome = document.getElementById('infoNome').value.trim();
  if (!nome) return;
  const lang = linguagens.find(l => normalizar(l.nome) === normalizar(nome));
  resultados.innerHTML = lang ?
    `<div class="card" style="max-width:640px;">
      ${corpoFicha(lang)}
    </div>`
    : `<div style="color:#ffb300;">Não encontrada: ${esc(nome)}</div>`;
  cards.innerHTML = "";
};

// =============================================
// Compara duas linguagens
// =============================================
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
  function bloco(lang) {
    return `<div class="card" style="min-width:230px;max-width:370px;">
      ${corpoFicha(lang)}
    </div>`;
  }
  resultados.innerHTML = `
  <div style="display:flex;gap:1.2em;flex-wrap:wrap;justify-content:center;">
    ${bloco(langA)}
    ${bloco(langB)}
  </div>
  `;
  cards.innerHTML = "";

};

// =============================================
// Mostra Hello World de todas
// =============================================
window.helloAll = function() {
  resultados.innerHTML = "<h3 style='color:#fffbe6'>Exemplos de código:</h3>";
  linguagens.filter(l => l.hello_world).forEach(lang => {
    resultados.innerHTML += `<div style="margin:0.45em 0 0.7em 0;">
    <b>${esc(lang.nome)}</b>:
    <pre>${esc(lang.hello_world)}</pre>
    </div>`;
  });
  cards.innerHTML = "";
};

// =============================================
// Recomenda por paradigma
// =============================================
window.recomendarPorParadigma = function() {
  const paradigma = normalizar(document.getElementById('recomendParadigma').value.trim());
  if (!paradigma) return;
  const results = linguagens.filter(l =>
    (l.paradigma || []).some(p => normalizar(p).includes(paradigma))
  );
  resultados.innerHTML = results.length
    ? `<h3 style="color:#fffbe6">Paradigma "${esc(paradigma)}": ${results.length} linguagem(ns)</h3>`
    : `<div style="color:#ffb300;">Nenhuma linguagem encontrada para o paradigma "${esc(paradigma)}".</div>`;
  results.forEach(lang => {
    resultados.innerHTML += `<div class="card" style="max-width:640px;margin-bottom:1.1em;">
      <h2>${esc(lang.nome)}</h2>
      ${campo('Empresa', lang.empresa)}
      ${campo('Ano', lang.ano_de_lançamento)}
      ${campo('Memória', lang.gerenciamento_memoria)}
      ${campo('Target', lang.alvo_compilacao)}
      ${campo('Propósito', lang.propósito)}
      ${campo('Paradigma(s)', lang.paradigma)}
      ${campo('Formas sintáticas', lang.formas_sintáticas_principais)}
    </div>`;
  });
  cards.innerHTML = "";
};

// Grupos de memória, iguais aos do site geral. Quem combina dois mecanismos aparece nos dois
const OUTROS = 'Outros casos', MEMORIAS = ['GC', 'Contagem de referências', 'Manual', 'Posse ou tipos lineares', OUTROS];
const mecanismos = l => l.memoria_grupo ? l.memoria_grupo.split(' e ') : [OUTROS];

// =============================================
// Recomenda por target/runtime
// =============================================
window.recomendarPorTarget = function() {
  const target = document.getElementById('recomendTarget').value.trim().toLowerCase();
  if (!target) return;
  const results = linguagens.filter(l => {
    const alvo = normalizar(l.alvo_compilacao || '');
    const amb = normalizar(l.ambiente_execucao || '');
    return alvo.includes(target) || amb.includes(target) || (l.plataformas || []).some(p => normalizar(p).includes(target));
  });
  resultados.innerHTML = results.length
    ? `<h3 style="color:#fffbe6">Linguagens com plataforma "${esc(target)}":</h3>`
    : `<div style="color:#ffb300;">Nenhuma linguagem encontrada para a plataforma "${esc(target)}".</div>`;
  results.forEach(lang => {
    resultados.innerHTML += `<div class="card" style="max-width:640px;margin-bottom:1.1em;">
      <h2>${esc(lang.nome)}</h2>
      ${campo('Paradigma(s)', lang.paradigma)}
      ${campo('Target', lang.alvo_compilacao)}
      ${campo('Runtime', lang.ambiente_execucao)}
      ${campo('Memória', lang.gerenciamento_memoria)}
      ${campo('Propósito', lang.propósito)}
    </div>`;
  });
  cards.innerHTML = "";
};

// =============================================
// Matriz de interoperabilidade
// =============================================
window.mostrarMatriz = function() {
  let matrizes = [
    { label: "Compilam para JVM", key: "JVM", nomes: [] },
    { label: "Compilam para JavaScript", key: "JavaScript", nomes: [] },
    { label: "Smart contracts (EVM/Web3)", key: "EVM", nomes: [] },
    { label: "Rodam no BEAM (Erlang VM)", key: "BEAM", nomes: [] },
    { label: "Rodam no .NET (CLR)", key: ".NET", nomes: [] },
    { label: "Rodam no HHVM", key: "HHVM", nomes: [] }
  ];
  matrizes.forEach(mat => {
    mat.nomes = linguagens.filter(l => (l.plataformas || []).includes(mat.key)).map(l => l.nome);
  });
  resultados.innerHTML = "<h3 style='color:#fffbe6'>Por plataforma:</h3>";
  matrizes.forEach(mat => {
    resultados.innerHTML += `<div style="margin-bottom:0.7em;">
      <b>${mat.label}:</b> ${mat.nomes.map(esc).join(", ") || "<span style='color:#ffe066'>Nenhuma</span>"}
    </div>`;
  });
  resultados.innerHTML += "<h3 style='color:#fffbe6;margin-top:1.2em;'>Por gerenciamento de memória:</h3>";
  let memGroups = {};
  linguagens.forEach(l => {
    mecanismos(l).forEach(m => {
      if (!memGroups[m]) memGroups[m] = [];
      memGroups[m].push(m === OUTROS ? `${l.nome} (${l.gerenciamento_memoria || 'sem informação'})` : l.nome);
    });
  });
  MEMORIAS.filter(m => memGroups[m]).forEach(m => {
    resultados.innerHTML += `<div style="margin-bottom:0.5em;">
      <b>${esc(m)}:</b> ${memGroups[m].map(esc).join(", ")}
    </div>`;
  });
  cards.innerHTML = "";
};


// =============================================================
// V2 FEATURE 1: MULTI-AXIS FILTER PANEL
// =============================================================

function initV2Features() {
  buildStatsDashboard();
  buildFilterPanel();
  applyFilters();
}

function buildFilterPanel() {
  // --- Paradigms ---
  const allParadigms = new Set();
  linguagens.forEach(l => (l.paradigma || []).forEach(p => allParadigms.add(p)));
  const sortedParadigms = [...allParadigms].sort();
  const paradigmContainer = document.getElementById('filterParadigma');
  sortedParadigms.forEach(p => {
    const btn = document.createElement('button');
    btn.className = 'filter-tag';
    btn.textContent = p;
    btn.setAttribute('data-type', 'paradigma');
    btn.setAttribute('data-value', p);
    btn.addEventListener('click', () => toggleFilter(btn, 'paradigma', p));
    paradigmContainer.appendChild(btn);
  });

  // --- Memory management ---
  const sortedMemoria = MEMORIAS.filter(m => linguagens.some(l => mecanismos(l).includes(m)));
  const memoriaContainer = document.getElementById('filterMemoria');
  sortedMemoria.forEach(m => {
    const btn = document.createElement('button');
    btn.className = 'filter-tag';
    btn.textContent = m;
    btn.setAttribute('data-type', 'memoria');
    btn.setAttribute('data-value', m);
    btn.addEventListener('click', () => toggleFilter(btn, 'memoria', m));
    memoriaContainer.appendChild(btn);
  });

  // --- Targets ---
  const targetKeys = ['JVM', 'JavaScript', 'EVM', 'BEAM', '.NET', 'HHVM'];
  const targetContainer = document.getElementById('filterTarget');
  targetKeys.forEach(t => {
    const btn = document.createElement('button');
    btn.className = 'filter-tag';
    btn.textContent = t;
    btn.setAttribute('data-type', 'target');
    btn.setAttribute('data-value', t);
    btn.addEventListener('click', () => toggleFilter(btn, 'target', t));
    targetContainer.appendChild(btn);
  });
}

function toggleFilter(btn, type, value) {
  if (activeFilters[type].has(value)) {
    activeFilters[type].delete(value);
    btn.classList.remove('active');
  } else {
    activeFilters[type].add(value);
    btn.classList.add('active');
  }
  applyFilters();
}

function applyFilters() {
  const filtered = linguagens.filter(l => {
    // Paradigm filter (OR within paradigm, AND between filter groups)
    if (activeFilters.paradigma.size > 0) {
      const langParadigms = (l.paradigma || []).map(p => p);
      if (!langParadigms.some(p => activeFilters.paradigma.has(p))) return false;
    }
    // Memory filter
    if (activeFilters.memoria.size > 0) {
      if (!mecanismos(l).some(m => activeFilters.memoria.has(m))) return false;
    }
    // Target filter
    if (activeFilters.target.size > 0) {
      if (!(l.plataformas || []).some(p => activeFilters.target.has(p))) return false;
    }
    return true;
  });

  // Update result count
  const totalActive = activeFilters.paradigma.size + activeFilters.memoria.size + activeFilters.target.size;
  document.getElementById('filterResultCount').textContent =
    `Exibindo ${filtered.length} de ${linguagens.length} linguagens`;

  // Update badge
  const badge = document.getElementById('filterBadge');
  if (totalActive > 0) {
    badge.textContent = totalActive;
    badge.classList.add('visible');
  } else {
    badge.classList.remove('visible');
  }

  // Update clear button
  document.getElementById('filterClearBtn').disabled = totalActive === 0;

  // Update summary
  const summaryEl = document.getElementById('filterSummary');
  if (totalActive > 0) {
    const parts = [];
    if (activeFilters.paradigma.size) parts.push(`${activeFilters.paradigma.size} paradigma(s)`);
    if (activeFilters.memoria.size) parts.push(`${activeFilters.memoria.size} memória`);
    if (activeFilters.target.size) parts.push(`${activeFilters.target.size} target(s)`);
    summaryEl.innerHTML = `<strong>${totalActive}</strong> filtro(s) ativo(s): ${parts.join(', ')}`;
  } else {
    summaryEl.innerHTML = '';
  }

  // Render filtered cards (only if cards area is visible and no command result is showing)
  if (!resultados.innerHTML || resultados.children.length === 0) {
    renderCards(filtered);
  }
}

window.limparFiltros = function() {
  activeFilters.paradigma.clear();
  activeFilters.memoria.clear();
  activeFilters.target.clear();
  document.querySelectorAll('.filter-tag.active').forEach(btn => btn.classList.remove('active'));
  applyFilters();
};

window.toggleFilterPanel = function() {
  const body = document.getElementById('filterBody');
  const arrow = document.getElementById('filterArrow');
  body.classList.toggle('open');
  arrow.classList.toggle('open');
};

function renderFilteredCards() {
  const filtered = linguagens.filter(l => {
    if (activeFilters.paradigma.size > 0) {
      const langParadigms = (l.paradigma || []);
      if (!langParadigms.some(p => activeFilters.paradigma.has(p))) return false;
    }
    if (activeFilters.memoria.size > 0) {
      if (!mecanismos(l).some(m => activeFilters.memoria.has(m))) return false;
    }
    if (activeFilters.target.size > 0) {
      if (!(l.plataformas || []).some(p => activeFilters.target.has(p))) return false;
    }
    return true;
  });
  document.getElementById('filterResultCount').textContent =
    `Exibindo ${filtered.length} de ${linguagens.length} linguagens`;
  renderCards(filtered);
}


// =============================================================
// V2 FEATURE 2: STATISTICS DASHBOARD
// =============================================================

function buildStatsDashboard() {
  // Total
  document.getElementById('statTotal').textContent = linguagens.length;

  // Unique paradigms
  const allParadigms = new Set();
  linguagens.forEach(l => (l.paradigma || []).forEach(p => allParadigms.add(p)));
  document.getElementById('statParadigmas').textContent = allParadigms.size;

  // Memory management
  let gcCount = 0, manualCount = 0;
  linguagens.forEach(l => {
    if (mecanismos(l).includes('GC')) gcCount++;  // inclui quem combina GC com contagem de referências
    if (mecanismos(l).includes('Manual')) manualCount++;
  });
  document.getElementById('statGC').textContent = gcCount;
  document.getElementById('statManual').textContent = manualCount;

  // Targets
  const targetMap = { JVM: 0, JavaScript: 0, EVM: 0, BEAM: 0, '.NET': 0, HHVM: 0 };
  linguagens.forEach(l => {
    (l.plataformas || []).forEach(p => { if (p in targetMap) targetMap[p]++; });
  });
  document.getElementById('statJVM').textContent = targetMap.JVM;
  document.getElementById('statJS').textContent = targetMap.JavaScript;
  document.getElementById('statEVM').textContent = targetMap.EVM;
  document.getElementById('statBEAM').textContent = targetMap.BEAM;
  document.getElementById('statCLR').textContent = targetMap['.NET'];
  document.getElementById('statHHVM').textContent = targetMap.HHVM;
}
