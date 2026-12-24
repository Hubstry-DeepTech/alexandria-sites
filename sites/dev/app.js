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
      <h2>${lang.nome}</h2>
      <small>${lang.empresa || ""} &middot; ${lang.ano_de_lançamento || ""}</small>
      <div class="paradigmas">${(lang.paradigma || []).map(p => `<span class="paradigma-badge">${p}</span>`).join(' ')}</div>
      ${runtimeTag ? `<div style="font-size:0.78em;color:#b0bec5;margin:0.2em 0;">Target: <b>${runtimeTag}</b></div>` : ''}
      ${gerTag ? `<div style="font-size:0.78em;color:#b0bec5;margin:0.2em 0;">Memória: <b>${gerTag}</b></div>` : ''}
      <div style="font-size:0.98em;color:#ffe066;margin:0.6em 0 0.3em 0;min-height:2.2em;">
        ${lang.propósito || ""}
      </div>
      <button class="detalhes-btn" data-nome="${lang.nome.replace(/"/g, '&quot;')}">Detalhes</button>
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
    <h2>${lang.nome}</h2>
    <div style="display:flex;flex-wrap:wrap;gap:0.3em 1.2em;">
      ${campo('Empresa', lang.empresa)}
      ${campo('Autor', lang.autor)}
      ${campo('Ano', lang.ano_de_lançamento)}
    </div>
    ${campo('Paradigma(s)', lang.paradigma)}
    ${campo('Memória', lang.gerenciamento_memoria)}
    ${campo('Target', lang.alvo_compilacao)}
    ${campo('Runtime', lang.ambiente_execucao)}
    ${campo('Propósito', lang.propósito)}
    ${campoPre('Hello World', lang.hello_world)}
    ${campo('Formas sintáticas', lang.formas_sintáticas_principais)}
    ${campo('IDEs', lang.ides_principais)}
    ${campo('Bibliotecas', lang.bibliotecas_principais)}
    ${campoPre('Condicional', lang.estrutura_condicional)}
    ${campoPre('Loop', lang.estrutura_loop)}
    ${campo('Operadores matemáticos', lang.operadores_matemáticos)}
    ${campo('Operadores lógicos', lang.operadores_lógicos)}
  `;
  detalheConteudo.innerHTML = html;
  modal.style.display = "flex";
};

window.fecharModal = function() {
  modal.style.display = "none";
};

window.onclick = function(event) {
  if (event.target === modal) fecharModal();
};

// =============================================
// Listar todas as linguagens
// =============================================
window.listarLinguagens = function() {
  resultados.innerHTML = "";
  hideRadarChart();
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
      <h2>${lang.nome}</h2>
      ${campo('Empresa', lang.empresa)}
      ${campo('Autor', lang.autor)}
      ${campo('Ano', lang.ano_de_lançamento)}
      ${campo('Paradigma(s)', lang.paradigma)}
      ${campo('Memória', lang.gerenciamento_memoria)}
      ${campo('Target', lang.alvo_compilacao)}
      ${campo('Runtime', lang.ambiente_execucao)}
      ${campo('Propósito', lang.propósito)}
      ${campoPre('Hello World', lang.hello_world)}
      ${campo('Formas sintáticas', lang.formas_sintáticas_principais)}
      ${campo('IDEs', lang.ides_principais)}
      ${campo('Bibliotecas', lang.bibliotecas_principais)}
      ${campoPre('Condicional', lang.estrutura_condicional)}
      ${campoPre('Loop', lang.estrutura_loop)}
      ${campo('Operadores matemáticos', lang.operadores_matemáticos)}
      ${campo('Operadores lógicos', lang.operadores_lógicos)}
    </div>`
    : `<div style="color:#ffb300;">Não encontrada: ${esc(nome)}</div>`;
  cards.innerHTML = "";
  hideRadarChart();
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
    hideRadarChart();
    return;
  }
  function bloco(lang) {
    return `<div class="card" style="min-width:230px;max-width:370px;">
      <h2>${lang.nome}</h2>
      ${campo('Empresa', lang.empresa)}
      ${campo('Autor', lang.autor)}
      ${campo('Ano', lang.ano_de_lançamento)}
      ${campo('Paradigma(s)', lang.paradigma)}
      ${campo('Memória', lang.gerenciamento_memoria)}
      ${campo('Target', lang.alvo_compilacao)}
      ${campo('Runtime', lang.ambiente_execucao)}
      ${campo('Propósito', lang.propósito)}
      ${campoPre('Hello World', lang.hello_world)}
      ${campo('Formas sintáticas', lang.formas_sintáticas_principais)}
      ${campo('IDEs', lang.ides_principais)}
      ${campo('Bibliotecas', lang.bibliotecas_principais)}
      ${campoPre('Condicional', lang.estrutura_condicional)}
      ${campoPre('Loop', lang.estrutura_loop)}
      ${campo('Operadores matemáticos', lang.operadores_matemáticos)}
      ${campo('Operadores lógicos', lang.operadores_lógicos)}
    </div>`;
  }
  resultados.innerHTML = `
  <div style="display:flex;gap:1.2em;flex-wrap:wrap;justify-content:center;">
    ${bloco(langA)}
    ${bloco(langB)}
  </div>
  `;
  cards.innerHTML = "";

  // Radar desativado: os eixos não tinham medição real por trás
  hideRadarChart();
};

// =============================================
// Mostra Hello World de todas
// =============================================
window.helloAll = function() {
  resultados.innerHTML = "<h3 style='color:#fffbe6'>Hello World de todas as linguagens:</h3>";
  linguagens.forEach(lang => {
    resultados.innerHTML += `<div style="margin:0.45em 0 0.7em 0;">
    <b>${lang.nome}</b>:
    <pre>${esc(lang.hello_world)}</pre>
    </div>`;
  });
  cards.innerHTML = "";
  hideRadarChart();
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
    ? `<h3 style="color:#fffbe6">Linguagens recomendadas (${paradigma}):</h3>`
    : `<div style="color:#ffb300;">Nenhuma linguagem encontrada para paradigma "${paradigma}".</div>`;
  results.forEach(lang => {
    resultados.innerHTML += `<div class="card" style="max-width:640px;margin-bottom:1.1em;">
      <h2>${lang.nome}</h2>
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
  hideRadarChart();
};

// =============================================
// Recomenda por target/runtime
// =============================================
window.recomendarPorTarget = function() {
  const target = document.getElementById('recomendTarget').value.trim().toLowerCase();
  if (!target) return;
  const results = linguagens.filter(l => {
    const alvo = normalizar(l.alvo_compilacao || '');
    const amb = normalizar(l.ambiente_execucao || '');
    return alvo.includes(target) || amb.includes(target);
  });
  resultados.innerHTML = results.length
    ? `<h3 style="color:#fffbe6">Linguagens com target "${target}":</h3>`
    : `<div style="color:#ffb300;">Nenhuma linguagem encontrada para target "${target}".</div>`;
  results.forEach(lang => {
    resultados.innerHTML += `<div class="card" style="max-width:640px;margin-bottom:1.1em;">
      <h2>${lang.nome}</h2>
      ${campo('Paradigma(s)', lang.paradigma)}
      ${campo('Target', lang.alvo_compilacao)}
      ${campo('Runtime', lang.ambiente_execucao)}
      ${campo('Memória', lang.gerenciamento_memoria)}
      ${campo('Propósito', lang.propósito)}
    </div>`;
  });
  cards.innerHTML = "";
  hideRadarChart();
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
    { label: "Rodam no CLR (.NET)", key: "CLR", nomes: [] },
    { label: "Rodam no HHVM", key: "HHVM", nomes: [] }
  ];
  matrizes.forEach(mat => {
    mat.nomes = linguagens.filter(l => normalizar(l.alvo_compilacao || '') === normalizar(mat.key)).map(l => l.nome);
  });
  resultados.innerHTML = "<h3 style='color:#fffbe6'>Matriz de interoperabilidade (por target):</h3>";
  matrizes.forEach(mat => {
    resultados.innerHTML += `<div style="margin-bottom:0.7em;">
      <b>${mat.label}:</b> ${mat.nomes.join(", ") || "<span style='color:#ffe066'>Nenhuma</span>"}
    </div>`;
  });
  resultados.innerHTML += "<h3 style='color:#fffbe6;margin-top:1.2em;'>Matriz por gerenciamento de memória:</h3>";
  let memGroups = {};
  linguagens.forEach(l => {
    const m = l.gerenciamento_memoria || "N/A";
    if (!memGroups[m]) memGroups[m] = [];
    memGroups[m].push(l.nome);
  });
  Object.keys(memGroups).sort().forEach(m => {
    resultados.innerHTML += `<div style="margin-bottom:0.5em;">
      <b>${m}:</b> ${memGroups[m].join(", ")}
    </div>`;
  });
  cards.innerHTML = "";
  hideRadarChart();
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
  const allMemoria = new Set();
  linguagens.forEach(l => {
    const m = l.gerenciamento_memoria || 'N/A';
    // Group N/A variants
    if (m.startsWith('N/A')) {
      allMemoria.add('N/A');
    } else {
      allMemoria.add(m);
    }
  });
  const sortedMemoria = [...allMemoria].sort();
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
  const targetKeys = ['JVM', 'JavaScript', 'EVM', 'BEAM', 'CLR', 'HHVM'];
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
      const m = l.gerenciamento_memoria || 'N/A';
      const normalized = m.startsWith('N/A') ? 'N/A' : m;
      if (!activeFilters.memoria.has(normalized)) return false;
    }
    // Target filter
    if (activeFilters.target.size > 0) {
      const alvo = normalizar(l.alvo_compilacao || '');
      if (!activeFilters.target.has(l.alvo_compilacao || '') && !activeFilters.target.has(alvo.charAt(0).toUpperCase() + alvo.slice(1))) {
        // Also check normalized form
        const targetMatch = [...activeFilters.target].some(t => alvo === normalizar(t));
        if (!targetMatch) return false;
      }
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
      const m = l.gerenciamento_memoria || 'N/A';
      const normalized = m.startsWith('N/A') ? 'N/A' : m;
      if (!activeFilters.memoria.has(normalized)) return false;
    }
    if (activeFilters.target.size > 0) {
      const alvo = normalizar(l.alvo_compilacao || '');
      const targetMatch = [...activeFilters.target].some(t => alvo === normalizar(t));
      if (!targetMatch) return false;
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
    const m = (l.gerenciamento_memoria || '').toLowerCase();
    if (m === 'gc') gcCount++;
    else if (m === 'manual') manualCount++;
  });
  document.getElementById('statGC').textContent = gcCount;
  document.getElementById('statManual').textContent = manualCount;

  // Targets
  const targetMap = { JVM: 0, JavaScript: 0, EVM: 0, BEAM: 0, CLR: 0, HHVM: 0 };
  linguagens.forEach(l => {
    const alvo = l.alvo_compilacao || '';
    if (targetMap.hasOwnProperty(alvo)) targetMap[alvo]++;
  });
  document.getElementById('statJVM').textContent = targetMap.JVM;
  document.getElementById('statJS').textContent = targetMap.JavaScript;
  document.getElementById('statEVM').textContent = targetMap.EVM;
  document.getElementById('statBEAM').textContent = targetMap.BEAM;
  document.getElementById('statCLR').textContent = targetMap.CLR;
  document.getElementById('statHHVM').textContent = targetMap.HHVM;
}


// =============================================================
// V2 FEATURE 3: RADAR CHART COMPARISON (Canvas API)
// =============================================================

function computeRadarMetrics(lang) {
  // Count of paradigms (1-4 typically, normalize to 0-1)
  const paradigmas = (lang.paradigma || []).length;
  const paradigmaScore = Math.min(paradigmas / 4, 1);

  // Era: inverse of year (older = more legacy, newer = more modern)
  // Range: 1949 (Assembly) to 2019 (V)
  const year = lang.ano_de_lançamento || 2000;
  const eraScore = 1 - ((year - 1949) / (2019 - 1949));

  // Ecosystem: count of libraries + IDEs, normalize to 0-1
  const libs = (lang.bibliotecas_principais || []).length;
  const ides = (lang.ides_principais || []).length;
  const ecoScore = Math.min((libs + ides) / 8, 1);

  // Popularity: heuristic based on year (more recent-ish languages popular) and ecosystem
  // Sweet spot: 1990-2020 languages with big ecosystems
  const ageFactor = 1 - Math.abs(year - 2010) / 50; // peak around 2010
  const popScore = Math.min((ageFactor * 0.4 + ecoScore * 0.6), 1);

  // Complexity: more paradigms + manual memory = more complex
  const memComplexity = (lang.gerenciamento_memoria || '').toLowerCase() === 'manual' ? 0.3 : 0;
  const complexityScore = Math.min(paradigmaScore * 0.5 + memComplexity + (paradigmas >= 3 ? 0.2 : 0), 1);

  // Versatility: paradigms + target presence
  const hasTarget = lang.alvo_compilacao ? 0.2 : 0;
  const versatilidadeScore = Math.min(paradigmaScore * 0.5 + hasTarget + (paradigmas >= 2 ? 0.2 : 0) + ecoScore * 0.1, 1);

  return {
    paradigmas: paradigmaScore,
    era: eraScore,
    ecossistema: ecoScore,
    popularidade: popScore,
    complexidade: complexityScore,
    versatilidade: versatilidadeScore
  };
}

function drawRadarChart(langA, langB) {
  const section = document.getElementById('radarSection');
  section.classList.add('visible');

  const canvas = document.getElementById('radarCanvas');
  const ctx = canvas.getContext('2d');
  const W = canvas.width;
  const H = canvas.height;
  const cx = W / 2;
  const cy = H / 2 + 10;
  const maxR = Math.min(W, H) * 0.36;

  ctx.clearRect(0, 0, W, H);

  const labels = ['Paradigmas', 'Era', 'Ecossistema', 'Popularidade', 'Complexidade', 'Versatilidade'];
  const n = labels.length;
  const angleStep = (2 * Math.PI) / n;
  const startAngle = -Math.PI / 2; // start from top

  // Compute scores
  const scoresA = computeRadarMetrics(langA);
  const scoresB = computeRadarMetrics(langB);
  const valuesA = [scoresA.paradigmas, scoresA.era, scoresA.ecossistema, scoresA.popularidade, scoresA.complexidade, scoresA.versatilidade];
  const valuesB = [scoresB.paradigmas, scoresB.era, scoresB.ecossistema, scoresB.popularidade, scoresB.complexidade, scoresB.versatilidade];

  // Draw grid rings
  for (let ring = 1; ring <= 5; ring++) {
    const r = (ring / 5) * maxR;
    ctx.beginPath();
    for (let i = 0; i < n; i++) {
      const angle = startAngle + i * angleStep;
      const x = cx + Math.cos(angle) * r;
      const y = cy + Math.sin(angle) * r;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.closePath();
    ctx.strokeStyle = ring === 5 ? '#2a4a7a' : '#1a2d55';
    ctx.lineWidth = 1;
    ctx.stroke();
  }

  // Draw axis lines
  for (let i = 0; i < n; i++) {
    const angle = startAngle + i * angleStep;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.cos(angle) * maxR, cy + Math.sin(angle) * maxR);
    ctx.strokeStyle = '#1a2d55';
    ctx.lineWidth = 1;
    ctx.stroke();
  }

  // Draw axis labels
  ctx.font = '600 11px Montserrat, Arial, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  for (let i = 0; i < n; i++) {
    const angle = startAngle + i * angleStep;
    const labelR = maxR + 24;
    const x = cx + Math.cos(angle) * labelR;
    const y = cy + Math.sin(angle) * labelR;
    ctx.fillStyle = '#8899bb';
    ctx.fillText(labels[i], x, y);
  }

  // Draw Language A polygon (gold)
  drawPolygon(ctx, cx, cy, maxR, n, startAngle, angleStep, valuesA, 'rgba(255, 214, 0, 0.25)', 'rgba(255, 214, 0, 0.9)', 2);

  // Draw Language B polygon (cyan)
  drawPolygon(ctx, cx, cy, maxR, n, startAngle, angleStep, valuesB, 'rgba(0, 210, 255, 0.2)', 'rgba(0, 210, 255, 0.85)', 2);

  // Draw data points for A
  drawDataPoints(ctx, cx, cy, maxR, n, startAngle, angleStep, valuesA, '#ffd600');
  // Draw data points for B
  drawDataPoints(ctx, cx, cy, maxR, n, startAngle, angleStep, valuesB, '#00d2ff');

  // Draw scale numbers along one axis
  ctx.font = '500 9px Montserrat, Arial, sans-serif';
  ctx.fillStyle = '#556688';
  ctx.textAlign = 'left';
  for (let ring = 1; ring <= 5; ring++) {
    const r = (ring / 5) * maxR;
    ctx.fillText((ring * 20) + '%', cx + 4, cy - r - 2);
  }

  // Legend
  const legendEl = document.getElementById('radarLegend');
  legendEl.innerHTML = `
    <div class="radar-legend-item">
      <div class="radar-legend-swatch" style="background:#ffd600"></div>
      ${langA.nome}
    </div>
    <div class="radar-legend-item">
      <div class="radar-legend-swatch" style="background:#00d2ff"></div>
      ${langB.nome}
    </div>
  `;
}

function drawPolygon(ctx, cx, cy, maxR, n, startAngle, angleStep, values, fillColor, strokeColor, lineWidth) {
  ctx.beginPath();
  for (let i = 0; i < n; i++) {
    const angle = startAngle + i * angleStep;
    const r = values[i] * maxR;
    const x = cx + Math.cos(angle) * r;
    const y = cy + Math.sin(angle) * r;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.closePath();
  ctx.fillStyle = fillColor;
  ctx.fill();
  ctx.strokeStyle = strokeColor;
  ctx.lineWidth = lineWidth;
  ctx.stroke();
}

function drawDataPoints(ctx, cx, cy, maxR, n, startAngle, angleStep, values, color) {
  for (let i = 0; i < n; i++) {
    const angle = startAngle + i * angleStep;
    const r = values[i] * maxR;
    const x = cx + Math.cos(angle) * r;
    const y = cy + Math.sin(angle) * r;
    ctx.beginPath();
    ctx.arc(x, y, 3.5, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.strokeStyle = '#071742';
    ctx.lineWidth = 1.2;
    ctx.stroke();
  }
}

function hideRadarChart() {
  const section = document.getElementById('radarSection');
  section.classList.remove('visible');
}
