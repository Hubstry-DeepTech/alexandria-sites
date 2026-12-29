// Escapa texto dos dados antes de inserir na página
function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

// Idioma da interface. O conteúdo das fichas está em português
const DIC = {
  'Programar': ['Programming', 'Programar'], 'Dados e IA': ['Data and AI', 'Datos e IA'], 'Operar': ['Operations', 'Operar'],
  'Linguagens': ['Languages', 'Lenguajes'], 'IDEs e editores': ['IDEs and editors', 'IDE y editores'], 'Bibliotecas': ['Libraries', 'Bibliotecas'], 'Frameworks': ['Frameworks', 'Frameworks'],
  'Execução': ['Runtimes', 'Ejecución'], 'Bancos de dados': ['Databases', 'Bases de datos'], 'Dados e análise': ['Data and analytics', 'Datos y análisis'], 'IA e modelos': ['AI and models', 'IA y modelos'],
  'DevOps': ['DevOps', 'DevOps'], 'Observabilidade': ['Observability', 'Observabilidad'], 'Todos': ['All', 'Todos'],
  'Propósito geral': ['General purpose', 'Propósito general'], 'Funcionais e lógicas': ['Functional and logic', 'Funcionales y lógicos'], 'Integração e entrega contínuas': ['Continuous integration and delivery', 'Integración y entrega continuas'],
  'Full stack e sites': ['Full stack and sites', 'Full stack y sitios'], 'Ambientes completos': ['Full environments', 'Entornos completos'], 'Sistemas e baixo nível': ['Systems and low level', 'Sistemas y bajo nivel'],
  'Científicas e matemáticas': ['Scientific and mathematical', 'Científicos y matemáticos'], 'Front-end': ['Front end', 'Front-end'], 'Back-end': ['Back end', 'Back-end'], 'Borda e serverless': ['Edge and serverless', 'Borde y serverless'],
  'Dados, consulta e configuração': ['Data, query and configuration', 'Datos, consulta y configuración'], 'Interface e web': ['Interface and web', 'Interfaz y web'], 'Infraestrutura e configuração': ['Infrastructure and configuration', 'Infraestructura y configuración'],
  'Sistemas, rede e banco': ['Systems, network and database', 'Sistemas, red y base de datos'], 'Scripts e automação': ['Scripting and automation', 'Scripts y automatización'], 'NoSQL': ['NoSQL', 'NoSQL'], 'Relacionais': ['Relational', 'Relacionales'],
  'Históricas': ['Historical', 'Históricos'], 'Editores': ['Editors', 'Editores'], 'Runtimes': ['Runtimes', 'Runtimes'], 'Rastreamento': ['Tracing', 'Trazas'], 'Plataformas completas': ['Full platforms', 'Plataformas completas'],
  'Quânticas': ['Quantum', 'Cuánticos'], 'Kits quânticos': ['Quantum kits', 'Kits cuánticos'], 'Contratos inteligentes': ['Smart contracts', 'Contratos inteligentes'], 'Prova formal': ['Formal proof', 'Prueba formal'],
  'Dados e cálculo': ['Data and computing', 'Datos y cálculo'], 'Aprendizado de máquina': ['Machine learning', 'Aprendizaje automático'], 'Mobile': ['Mobile', 'Móvil'], 'Gestão de conteúdo': ['Content management', 'Gestión de contenido'],
  'Contêineres': ['Containers', 'Contenedores'], 'Métricas e painéis': ['Metrics and dashboards', 'Métricas y paneles'], 'Logs': ['Logs', 'Registros'], 'Plataformas': ['Platforms', 'Plataformas'], 'Negócios': ['Business', 'Negocios'],
  'Documentos e conhecimento': ['Documents and knowledge', 'Documentos y conocimiento'], 'Hardware': ['Hardware', 'Hardware'], 'Ciência de dados': ['Data science', 'Ciencia de datos'],
  'Processamento e análise': ['Processing and analytics', 'Procesamiento y análisis'], 'Orquestração e transformação': ['Orchestration and transformation', 'Orquestación y transformación'], 'Formatos abertos': ['Open formats', 'Formatos abiertos'],
  'Início do projeto': ['Project start', 'Inicio del proyecto'], 'Primeiro commit': ['First commit', 'Primer commit'], 'Primeiro artigo': ['First paper', 'Primer artículo'], 'Anúncio público': ['Public announcement', 'Anuncio público'],
  'Primeira versão': ['First release', 'Primera versión'], 'Versão 1.0': ['Version 1.0', 'Versión 1.0'], 'Disponibilidade geral': ['General availability', 'Disponibilidad general'], 'Abertura do código': ['Code opened', 'Apertura del código'],
  'Especificação ou norma': ['Specification or standard', 'Especificación o norma'], 'Fundação da organização': ['Organization founded', 'Fundación de la organización'], 'Adoção do nome atual': ['Current name adopted', 'Adopción del nombre actual'], 'Outro marco': ['Other milestone', 'Otro hito'],
  'Os anos marcam fatos diferentes': ['The years mark different events', 'Los años marcan hechos diferentes'], 'Outras distribuições': ['Other distributions', 'Otras distribuciones'],
  'Motor de processamento distribuído': ['Distributed processing engine', 'Motor de procesamiento distribuido'], 'Orquestrador de fluxos de trabalho': ['Workflow orchestrator', 'Orquestador de flujos de trabajo'], 'Ferramenta de transformação de dados': ['Data transformation tool', 'Herramienta de transformación de datos'],
  'Banco de dados analítico embarcado': ['Embedded analytical database', 'Base de datos analítica embebida'], 'Serviço gerenciado de análise de dados': ['Managed data analytics service', 'Servicio gestionado de análisis de datos'],
  'Formato aberto de tabela': ['Open table format', 'Formato abierto de tabla'], 'Formato aberto de arquivo': ['Open file format', 'Formato abierto de archivo'], 'Formato aberto de modelo': ['Open model format', 'Formato abierto de modelo'],
  'Plataforma de operação de modelos (MLOps)': ['Model operations platform (MLOps)', 'Plataforma de operación de modelos (MLOps)'], 'Biblioteca de modelos': ['Model library', 'Biblioteca de modelos'], 'Ambiente de execução de modelos': ['Model runtime', 'Entorno de ejecución de modelos'],
  'Motor de inferência de modelos': ['Model inference engine', 'Motor de inferencia de modelos'], 'Framework de computação distribuída': ['Distributed computing framework', 'Framework de computación distribuida'],
  'Desenvolvimento e ciclo de vida': ['Development and life cycle', 'Desarrollo y ciclo de vida'], 'Execução e inferência': ['Running and inference', 'Ejecución e inferencia'], 'Computação distribuída': ['Distributed computing', 'Computación distribuida'], 'Formatos de modelo': ['Model formats', 'Formatos de modelo'],
  'Nome ou assunto (ex.: Python)': ['Name or topic (e.g. Python)', 'Nombre o tema (ej.: Python)'], 'Nome ou assunto': ['Name or topic', 'Nombre o tema'], 'Primeiro item': ['First item', 'Primer elemento'], 'Segundo item': ['Second item', 'Segundo elemento'],
  'Paradigma (ex: funcional)': ['Paradigm (e.g. funcional)', 'Paradigma (ej.: funcional)'], 'Ficha': ['Entry', 'Ficha'], 'Fechar': ['Close', 'Cerrar'],
  'Linguagem': ['Language', 'Lenguaje'], 'IDE': ['IDE', 'IDE'], 'Biblioteca': ['Library', 'Biblioteca'], 'Framework': ['Framework', 'Framework'], 'Banco de Dados': ['Database', 'Base de datos'],
  'Ano': ['Year', 'Año'], 'fonte': ['source', 'fuente'], 'a confirmar em fonte primária': ['to be confirmed in a primary source', 'por confirmar en fuente primaria'], 'outra fonte indica': ['another source says', 'otra fuente indica'], 'autoria a confirmar': ['authorship to be confirmed', 'autoría por confirmar'],
  'Criação': ['Created by', 'Creación'], 'Organização': ['Organization', 'Organización'], 'Tipo': ['Type', 'Tipo'], 'Uso': ['Use', 'Uso'], 'Paradigmas': ['Paradigms', 'Paradigmas'], 'Memória': ['Memory', 'Memoria'], 'Compila para': ['Compiles to', 'Compila a'],
  'Recursos da linguagem': ['Language features', 'Recursos del lenguaje'], 'Exemplo': ['Example', 'Ejemplo'], 'Condicional': ['Conditional', 'Condicional'], 'Repetição': ['Loop', 'Repetición'], 'Operadores matemáticos': ['Arithmetic operators', 'Operadores matemáticos'],
  'Operadores lógicos': ['Logical operators', 'Operadores lógicos'], 'Ferramentas (exemplos)': ['Tools (examples)', 'Herramientas (ejemplos)'], 'Bibliotecas (exemplos)': ['Libraries (examples)', 'Bibliotecas (ejemplos)'],
  'Documentação de referência': ['Reference documentation', 'Documentación de referencia'], 'Grupo': ['Group', 'Grupo'], 'Sistemas': ['Systems', 'Sistemas'], 'Licença': ['License', 'Licencia'], 'conferida em': ['checked on', 'verificada el'],
  'IDEs com ficha': ['IDEs with an entry', 'IDE con ficha'], 'Bibliotecas com ficha': ['Libraries with an entry', 'Bibliotecas con ficha'], 'Linha do tempo': ['Timeline', 'Línea de tiempo'],
  'Software aberto': ['Open source software', 'Software abierto'], 'Especificação aberta': ['Open specification', 'Especificación abierta'], 'Serviço proprietário': ['Proprietary service', 'Servicio propietario'], 'Software proprietário': ['Proprietary software', 'Software propietario'],
  'Ver ficha': ['View entry', 'Ver ficha'], 'Nenhuma ficha encontrada.': ['No entry found.', 'No se encontró ninguna ficha.'], 'Não encontrada': ['Not found', 'No encontrada'], 'Não encontrada(s)': ['Not found', 'No encontrada(s)'], 'Resultados': ['Results', 'Resultados'],
  'Grupos de categorias': ['Category groups', 'Grupos de categorías'], 'Categorias': ['Categories', 'Categorías'], 'Subgrupos': ['Subgroups', 'Subgrupos'],
  'Compare itens da mesma categoria': ['Compare items from the same category', 'Compare elementos de la misma categoría'], 'Compare formatos com formatos e ferramentas com ferramentas': ['Compare formats with formats and tools with tools', 'Compare formatos con formatos y herramientas con herramientas'],
  'Exemplos de código': ['Code examples', 'Ejemplos de código'], 'Paradigma': ['Paradigm', 'Paradigma'], 'Plataforma de execução': ['Execution platform', 'Plataforma de ejecución'], 'Gerenciamento de memória': ['Memory management', 'Gestión de memoria'], 'Nenhuma': ['None', 'Ninguna'],
  'Roda na JVM': ['Runs on the JVM', 'Se ejecuta en la JVM'], 'Roda no BEAM (Erlang VM)': ['Runs on BEAM (Erlang VM)', 'Se ejecuta en BEAM (Erlang VM)'], 'Roda no .NET': ['Runs on .NET', 'Se ejecuta en .NET'], 'Compila para JavaScript': ['Compiles to JavaScript', 'Compila a JavaScript'],
  'Contratos inteligentes (EVM)': ['Smart contracts (EVM)', 'Contratos inteligentes (EVM)'], 'Computação quântica': ['Quantum computing', 'Computación cuántica'], 'Contagem de referências': ['Reference counting', 'Conteo de referencias'], 'Posse ou tipos lineares': ['Ownership or linear types', 'Propiedad o tipos lineales'], 'Manual': ['Manual', 'Manual'], 'GC': ['GC', 'GC'], 'Outros casos': ['Other cases', 'Otros casos'], 'Sistema de computação matemática': ['Mathematical computing system', 'Sistema de computación matemática']
};
function t(pt) {
  const i = { en: 0, es: 1 }[document.documentElement.lang.slice(0, 2)];
  return i === undefined ? pt : DIC[pt]?.[i] ?? pt;
}

let linguagens = [];
let ultimaAcao = null; // refaz a tela atual quando o idioma muda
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
  'Dados e análise': { bg: '#14463f', border: '#5ff0cf', text: '#5ff0cf', rotulo: 'Dados e análise' },
  'IA e modelos':     { bg: '#4a3214', border: '#ffa95c', text: '#ffa95c', rotulo: 'IA e modelos' },
  'DevOps':          { bg: '#5c1a1a', border: '#ff8080', text: '#ff8080', rotulo: 'DevOps' },
  'Observabilidade': { bg: '#1a4a5c', border: '#4dc8ff', text: '#4dc8ff', rotulo: 'Observabilidade' }
};
// Grupos só de navegação: não mudam os dados
const GRUPOS = {
  'Programar': ['Linguagem', 'Biblioteca', 'Framework', 'IDE'],
  'Dados e IA': ['Banco de Dados', 'Dados e análise', 'IA e modelos'],
  'Operar': ['Execução', 'DevOps', 'Observabilidade']
};
const corGrupo = { bg: '#232d4d', border: '#ffd600', text: '#ffd600' };
// Categorias do contador de autoria conferida
const COM_AUTORIA = ['Linguagem', 'Dados e análise', 'IA e modelos'];
let subgrupoAtivo = '';

// Carrega linguagens.json e mostra cards ao abrir
async function carregarLinguagens() {
  try {
    const resp = await fetch('linguagens.json');
    if (!resp.ok) throw new Error('Não foi possível carregar linguagens.json');
    linguagens = await resp.json();
    atualizarSidebarDocs();
    mostrarConferencia();
    filtrarPorCategoria('Linguagem');
  } catch (e) {
    cards.innerHTML = `<div style="color:#ffb300;text-align:center;margin-top:2em;">Erro ao carregar dados: ${e.message}</div>`;
  }
}
carregarLinguagens();

// Mostra quantas fichas têm fonte para o ano, primária ou secundária
function mostrarConferencia() {
  const alvo = document.getElementById('conferencia');
  if (alvo) alvo.textContent = `${linguagens.filter(l => comprovado(l.estado_ano)).length} / ${linguagens.length}`;
  const alvoAutor = document.getElementById('conferencia-autor');
  if (alvoAutor) {
    const base = linguagens.filter(l => COM_AUTORIA.includes(l.categoria));
    alvoAutor.textContent = `${base.filter(l => comprovado(l.estado_autor)).length} / ${base.length}`;
  }
}

// Utilitário para normalizar texto (caixa/acentos)
function normalizar(txt) {
  return (txt || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, "");
}

// Helper: renderiza campo apenas se existe
function campo(label, valor) {
  if (!valor) return '';
  return `<div><b>${t(label)}:</b> ${esc(valor)}</div>`;
}

// Helper: bloco de código, só quando existe
function campoPre(label, valor) {
  if (!valor) return '';
  return `<div><b>${t(label)}:</b><pre>${esc(valor)}</pre></div>`;
}

// Helper: renderiza campo array apenas se existe e tem itens
function campoArr(label, arr) {
  if (!arr || !arr.length) return '';
  return `<div><b>${t(label)}:</b> ${arr.map(esc).join(", ")}</div>`;
}

// Ano com o fato a que se refere e a fonte primária; sem fonte, avisa
function anoComFonte(lang) {
  const ano = `<b>${t("Ano")}:</b> ${esc(lang.ano_de_lançamento)}`;
  if (!comprovado(lang.estado_ano)) return `<div>${ano} <span class="sem-fonte">${t("a confirmar em fonte primária")}</span></div>`;
  return `<div>${ano} (${esc(eventoTexto(lang.tipo_evento, lang.marco_ano, traduzido(lang, 'marco_ano')))}) · <a href="${esc(lang.fonte_ano)}" target="_blank" rel="noopener" style="color:var(--amarelo)">${t("fonte")}</a>${divergencia(lang.divergencia_ano)}</div>`;
}

// O aviso depende do estado da afirmação, e não da existência de um link
const comprovado = estado => estado === 'confirmada' || estado === 'divergente';
// Fontes que discordam do valor mostrado
const divergencia = outras => (outras || []).map(d => ` · ${t('outra fonte indica')} ${esc(d.valor)}${linkFonte(d.fonte)}`).join('');

// Texto da ficha no idioma da página, quando há tradução
const idioma = () => document.documentElement.lang.slice(0, 2);
const traduzido = (lang, campo) => lang.traducoes?.[idioma()]?.[campo];
const texto = (lang, campo) => traduzido(lang, campo) ?? lang[campo];

// Que fato a data marca. O tipo aparece sempre; a descrição entra se disser algo a mais
const TIPO_EVENTO = {
  inicio_projeto: 'Início do projeto', primeiro_commit: 'Primeiro commit', primeiro_artigo: 'Primeiro artigo', anuncio: 'Anúncio público', primeira_versao: 'Primeira versão', versao_1_0: 'Versão 1.0',
  disponibilidade_geral: 'Disponibilidade geral', abertura_codigo: 'Abertura do código', especificacao: 'Especificação ou norma', fundacao_organizacao: 'Fundação da organização', adocao_nome: 'Adoção do nome atual', outro: 'Outro marco'
};
function eventoTexto(tipo, original, traducao) {
  const rotulo = t(TIPO_EVENTO[tipo] || 'Outro marco'), detalhe = traducao ?? (idioma() === 'pt' || tipo === 'outro' ? original : '');
  if (!detalhe) return rotulo;
  return tipo === 'outro' || normalizar(detalhe).includes(normalizar(rotulo)) ? detalhe : `${rotulo}: ${detalhe}`;
}
function dataTexto(d) {
  if (idioma() !== 'en') return d.split('-').reverse().join('/');
  const [ano, mes, dia] = d.split('-');
  return [dia && Number(dia), mes && ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][mes - 1], ano].filter(Boolean).join(' ');
}

// Criação com o link da fonte da autoria
function autorComFonte(lang) {
  const base = `<b>${t('Criação')}:</b> ${esc(texto(lang, 'autor'))}`;
  if (comprovado(lang.estado_autor)) return `<div>${base} · <a href="${esc(lang.fonte_autor)}" target="_blank" rel="noopener" style="color:var(--amarelo)">${t("fonte")}</a>${divergencia(lang.divergencia_autor)}</div>`;
  return `<div>${base} <span class="sem-fonte">${t("autoria a confirmar")}</span></div>`;
}

const linkFonte = u => u ? ` · <a href="${esc(u)}" target="_blank" rel="noopener" style="color:var(--amarelo)">${t('fonte')}</a>` : '';

// Datas com sentidos diferentes, cada uma com a sua fonte
function linhaDoTempo(lang) {
  if (!lang.marcos) return '';
  return `<div><b>${t('Linha do tempo')}:</b><ul class="marcos">${lang.marcos.map((m, i) => `<li>${esc(dataTexto(m.data))}: ${esc(eventoTexto(m.tipo, m.marco, traduzido(lang, 'marcos')?.[i]))}${comprovado(m.estado) ? linkFonte(m.fonte) + divergencia((m.divergencia || []).map(d => ({ ...d, valor: dataTexto(d.valor) }))) : ` <span class="sem-fonte">${t('a confirmar em fonte primária')}</span>`}</li>`).join('')}</ul></div>`;
}

// Licença com regime, data da conferência e fonte
function licenca(lang) {
  if (!lang.regime) return campo('Licença', lang.licenca);
  const regime = { software_aberto: 'Software aberto', especificacao_aberta: 'Especificação aberta', servico_proprietario: 'Serviço proprietário', software_proprietario: 'Software proprietário' }[lang.regime];
  const quando = lang.licenca_conferida ? ` (${t('conferida em')} ${esc(dataTexto(lang.licenca_conferida))})` : '';
  return `<div><b>${t('Licença')}:</b> ${t(regime)}. ${esc(texto(lang, 'licenca'))}${quando}${linkFonte(lang.fonte_licenca)}</div>`
    + (lang.nota_licenca ? `<div><b>${t('Outras distribuições')}:</b> ${esc(texto(lang, 'nota_licenca'))}${linkFonte(lang.fonte_nota_licenca)}</div>` : '');
}

// Corpo da ficha, usado no detalhe, na busca e na comparação
function corpoFicha(lang) {
  return `<div style="margin-bottom:0.5em;">${badgeCategoria(lang.categoria)}</div>
    <h2>${esc(lang.nome)}</h2>
    ${anoComFonte(lang)}
    ${autorComFonte(lang)}
    ${campo("Organização", texto(lang, 'empresa'))}
    ${campo("Tipo", t(lang.tipo))}
    ${linhaDoTempo(lang)}
    ${campo("Uso", texto(lang, 'propósito'))}
    ${campoArr("Paradigmas", lang.paradigma)}
    ${campo("Memória", lang.gerenciamento_memoria)}
    ${campo("Compila para", lang.alvo_compilacao)}
    ${campo("Execução", lang.ambiente_execucao)}
    ${campoArr("Recursos da linguagem", lang.formas_sintáticas_principais)}
    ${campoPre("Exemplo", lang.hello_world)}
    ${campoPre("Condicional", lang.estrutura_condicional)}
    ${campoPre("Repetição", lang.estrutura_loop)}
    ${campoArr("Operadores matemáticos", lang.operadores_matemáticos)}
    ${campoArr("Operadores lógicos", lang.operadores_lógicos)}
    ${campoArr("Ferramentas (exemplos)", lang.ides_principais)}
    ${campoArr("Bibliotecas (exemplos)", lang.bibliotecas_principais)}
    ${relacoes(lang)}
    <a href="${esc(lang.documentacao_oficial)}" target="_blank" rel="noopener" class="documentacao-link">${t("Documentação de referência")}</a>`;
}

// Helper: badge de categoria
function badgeCategoria(cat) {
  const c = coresCategoria[cat] || { bg: '#232d4d', border: '#ffd600', text: '#ffd600' };
  return `<span style="background:${c.bg};color:${c.text};border:1px solid ${c.border};padding:0.2em 0.7em;border-radius:12px;font-size:0.78em;font-weight:bold;display:inline-block;">${esc(t(cat))}</span>`;
}

// Abas por categoria e botões de subgrupo
function botaoFiltro(texto, ativo, cor, acao) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'filtro';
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
  const linha = nome => {
    const d = document.createElement('div');
    d.setAttribute('role', 'group'); d.setAttribute('aria-label', t(nome)); d.className = 'linha-filtro';
    container.append(d);
    return d;
  };
  const contar = cat => linguagens.filter(l => l.categoria === cat).length;
  const grupoAtivo = Object.keys(GRUPOS).find(g => GRUPOS[g].includes(categoriaAtiva));
  const grupos = linha('Grupos de categorias');
  Object.entries(GRUPOS).forEach(([g, cats]) => {
    const n = cats.reduce((s, c) => s + contar(c), 0);
    grupos.append(botaoFiltro(`${t(g)} (${n})`, g === grupoAtivo, corGrupo, () => filtrarPorCategoria(cats.find(contar))));
  });
  if (!grupoAtivo) return;
  const abas = linha('Categorias');
  GRUPOS[grupoAtivo].filter(contar).forEach(cat => {
    const c = coresCategoria[cat];
    abas.append(botaoFiltro(`${t(c.rotulo)} (${contar(cat)})`, cat === categoriaAtiva, c, () => filtrarPorCategoria(cat)));
  });
  const cor = coresCategoria[categoriaAtiva], subs = linha('Subgrupos');
  const itens = linguagens.filter(l => l.categoria === categoriaAtiva);
  const nomes = [...new Set(itens.map(l => l.subgrupo).filter(Boolean))].sort((a, b) => t(a).localeCompare(t(b)));
  subs.append(botaoFiltro(t('Todos'), !subgrupoAtivo, cor, () => filtrarPorCategoria(categoriaAtiva)));
  nomes.forEach(s => subs.append(botaoFiltro(`${t(s)} (${itens.filter(l => l.subgrupo === s).length})`, s === subgrupoAtivo, cor, () => filtrarPorCategoria(categoriaAtiva, s))));
}

window.filtrarPorCategoria = function(cat, sub = '') {
  // Quem navega por teclado continua no mesmo botão depois que a lista é refeita
  const container = document.getElementById('contadoresCategoria'), foco = document.activeElement;
  const lugar = container?.contains(foco) ? [[...container.children].indexOf(foco.parentNode), [...foco.parentNode.children].indexOf(foco)] : null;
  categoriaAtiva = cat;
  subgrupoAtivo = sub;
  ultimaAcao = () => filtrarPorCategoria(cat, sub);
  resultados.innerHTML = "";
  renderCards(linguagens.filter(l => (cat === 'Tudo' || l.categoria === cat) && (!sub || l.subgrupo === sub)));
  atualizarContadores();
  if (lugar) container.children[lugar[0]]?.children[lugar[1]]?.focus();
};

// Fichas ligadas: linguagem mostra suas IDEs e bibliotecas, e vice-versa
function relacoes(item) {
  const ligar = nomes => nomes.map(n => `<a href="#" data-ficha="${esc(n)}" style="color:var(--amarelo);text-decoration:underline">${esc(n)}</a>`).join(', ');
  const linha = (rotulo, nomes) => nomes.length ? `<div style="margin:0.3em 0;"><b>${t(rotulo)}:</b> ${ligar(nomes)}</div>` : '';
  const daCategoria = cat => linguagens.filter(l => l.categoria === cat && (l.linguagens_relacionadas || []).includes(item.nome)).map(l => l.nome);
  return campo('Grupo', t(item.subgrupo)) + campoArr('Sistemas', item.sistemas) + licenca(item)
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
      a.rel = 'noopener';
      a.innerHTML = `<span style="color:${c.text};font-size:0.75em;">[${esc(t(cat))}]</span> ${esc(lang.nome)}`;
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
    cards.innerHTML = '<div style="text-align:center;color:#ffe066;font-size:1.13em;margin-top:2em;">' + t('Nenhuma ficha encontrada.') + '</div>';
    return;
  }

  lista.forEach(lang => {
    const card = document.createElement('div');
    card.className = "card";

    card.innerHTML = `
      <div style="margin-bottom:0.5em;">${badgeCategoria(lang.categoria)}</div>
      <h2>${esc(lang.nome)}</h2>
      <div class="meta-info">${esc(texto(lang, 'empresa'))}</div>
      ${anoComFonte(lang)}
      <div class="paradigmas">${(lang.paradigma || []).map(p => `<span class="paradigma-badge">${esc(p)}</span>`).join(' ')}</div>
      <div style="font-size:0.98em;color:#ffe066;margin:0.6em 0;">${esc(texto(lang, 'propósito'))}</div>
      <button class="detalhes-btn" data-ficha="${esc(lang.nome)}">${t('Ver ficha')}</button>
      <a href="${esc(lang.documentacao_oficial)}" target="_blank" rel="noopener" class="documentacao-link">${t("Documentação de referência")}</a>
    `;
    cards.appendChild(card);
  });
}

// Ficha completa
window.mostrarDetalhes = function(nome) {
  const lang = linguagens.find(l => l.nome === nome);
  if (!lang) return;
  detalheConteudo.innerHTML = corpoFicha(lang);
  fichaAberta = nome;
  if (modal.style.display !== "flex") focoAnterior = document.activeElement;
  modal.style.display = "flex";
  modal.querySelector('.conteudo').scrollTop = 0;  // sem isto, a ficha abre na posição em que a anterior parou
  modal.querySelector('.fechar')?.focus();
};
let fichaAberta = null, focoAnterior = null;

// Teclado: Esc fecha a ficha, Tab fica dentro dela e Enter aciona a busca e a comparação
document.addEventListener('keydown', e => {
  if (modal.style.display === "flex") {
    if (e.key === 'Escape') return fecharModal();
    if (e.key !== 'Tab') return;
    const alvos = [...modal.querySelectorAll('button, a[href]')], primeiro = alvos[0], ultimo = alvos[alvos.length - 1];
    if (e.shiftKey && document.activeElement === primeiro) { e.preventDefault(); ultimo.focus(); }
    else if (!e.shiftKey && document.activeElement === ultimo) { e.preventDefault(); primeiro.focus(); }
    return;
  }
  const acao = { infoNome: 'infoLinguagem', compA: 'compararLinguagens', compB: 'compararLinguagens', recomendParadigma: 'recomendarPorParadigma' }[e.target.id];
  if (e.key === 'Enter' && acao) window[acao]();
});

// Chamado pela página quando o idioma muda
window.aoMudarIdioma = function() {
  document.querySelectorAll('[placeholder], [aria-label]').forEach(e => ['placeholder', 'aria-label'].forEach(a => {
    if (!e.hasAttribute(a) || e.closest('#contadoresCategoria')) return;
    e.dataset[a === 'placeholder' ? 'dica' : 'rotulo'] ??= e.getAttribute(a);
    e.setAttribute(a, t(e.dataset[a === 'placeholder' ? 'dica' : 'rotulo']));
  }));
  if (!linguagens.length) return;
  atualizarSidebarDocs();
  if (ultimaAcao) ultimaAcao();
  atualizarContadores();
  if (fichaAberta) detalheConteudo.innerHTML = corpoFicha(linguagens.find(l => l.nome === fichaAberta));
};

// Fecha modal
window.fecharModal = function() {
  modal.style.display = "none";
  fichaAberta = null;
  focoAnterior?.focus?.();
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

  ultimaAcao = infoLinguagem;
  const termo = normalizar(nome), lang = linguagens.find(l => normalizar(l.nome) === termo);
  if (!lang) {
    // Sem nome exato, procura o termo em todas as categorias
    const achados = linguagens.filter(l => [l.nome, l.tipo, l.categoria, l.subgrupo, l.propósito, l.empresa, l.autor, t(l.tipo), t(l.categoria), t(l.subgrupo), ...Object.values(l.traducoes?.[idioma()] || {}).filter(x => typeof x === 'string')].some(c => normalizar(c).includes(termo)));
    if (achados.length) {
      resultados.innerHTML = `<h3 style="color:#fffbe6">${t('Resultados')}: "${esc(nome)}" (${achados.length})</h3>`;
      renderCards(achados);
      return;
    }
    resultados.innerHTML = `<div style="color:#ffb300;">${t('Não encontrada')}: ${esc(nome)}</div>`;
    cards.innerHTML = "";
    return;
  }

  resultados.innerHTML = `<div class="card" style="max-width:640px;">${corpoFicha(lang)}</div>`;
  cards.innerHTML = "";
};

// Comparar duas
window.compararLinguagens = function() {
  const a = document.getElementById('compA').value.trim();
  const b = document.getElementById('compB').value.trim();
  if (!a || !b) return;
  ultimaAcao = compararLinguagens;

  const langA = linguagens.find(l => normalizar(l.nome) === normalizar(a));
  const langB = linguagens.find(l => normalizar(l.nome) === normalizar(b));

  if (!langA || !langB) {
    resultados.innerHTML = `<div style="color:#ffb300;">${t('Não encontrada(s)')}: ${!langA ? esc(a) : ''} ${!langB ? esc(b) : ''}</div>`;
    cards.innerHTML = "";
    return;
  }

  if (langA.categoria !== langB.categoria) {
    resultados.innerHTML = `<div style="color:#ffb300;">${t('Compare itens da mesma categoria')}: ${esc(langA.nome)} (${esc(t(coresCategoria[langA.categoria]?.rotulo))}), ${esc(langB.nome)} (${esc(t(coresCategoria[langB.categoria]?.rotulo))}).</div>`;
    cards.innerHTML = "";
    return;
  }
  const formato = l => /^Formato/.test(l.tipo || '');
  if (formato(langA) !== formato(langB)) {
    resultados.innerHTML = `<div style="color:#ffb300;">${t('Compare formatos com formatos e ferramentas com ferramentas')}: ${esc(langA.nome)} (${esc(t(langA.tipo))}), ${esc(langB.nome)} (${esc(t(langB.tipo))}).</div>`;
    cards.innerHTML = "";
    return;
  }

  const bloco = lang => `<div class="card" style="min-width:230px;max-width:420px;flex:1;">${corpoFicha(lang)}</div>`;

  // Anos de sentidos diferentes não são comparados como se fossem o mesmo fato
  const [ea, eb] = [langA, langB].map(l => TIPO_EVENTO[l.tipo_evento]);
  const aviso = ea && eb && ea !== eb ? `<p class="aviso-anos">${t('Os anos marcam fatos diferentes')}: ${esc(langA.nome)}, ${t(ea)}; ${esc(langB.nome)}, ${t(eb)}.</p>` : '';
  resultados.innerHTML = aviso + `
    <div style="display:flex;gap:1.2em;flex-wrap:wrap;justify-content:center;">
      ${bloco(langA)}
      ${bloco(langB)}
    </div>
  `;
  cards.innerHTML = "";
};

// Hello World de todas
window.helloAll = function() {
  ultimaAcao = helloAll;
  resultados.innerHTML = `<h3 style='color:#fffbe6'>${t('Exemplos de código')}:</h3>`;
  linguagens.filter(l => l.hello_world).forEach(lang => {
    resultados.innerHTML += `<div style="margin:0.45em 0 0.7em 0;">
      <b>${esc(lang.nome)}</b> ${badgeCategoria(lang.categoria || '')}
      <pre>${esc(lang.hello_world)}</pre>
    </div>`;
  });
  cards.innerHTML = "";
};

// Filtrar por paradigma
window.recomendarPorParadigma = function() {
  const termo = document.getElementById('recomendParadigma').value.trim();
  if (!termo) return;
  ultimaAcao = recomendarPorParadigma;
  const achados = linguagens.filter(l => (l.paradigma || []).some(p => normalizar(p).includes(normalizar(termo))));
  resultados.innerHTML = `<h3 style="color:#fffbe6">${t('Paradigma')} "${esc(termo)}": ${achados.length}</h3>`;
  renderCards(achados);
};

// Plataformas e memória: usa os campos plataformas e memoria_grupo dos dados
const mecanismos = l => (l.memoria_grupo || '').split(' e ');  // quem combina dois mecanismos aparece nos dois
window.mostrarMatriz = function() {
  const linha = (rotulo, itens) => `<div style="margin-bottom:0.7em;"><b>${t(rotulo)}:</b> ${itens.map(l => esc(l.nome)).join(", ") || `<span style='color:#ffe066'>${t('Nenhuma')}</span>`}</div>`;
  const plataformas = [["Roda na JVM", "JVM"], ["Roda no BEAM (Erlang VM)", "BEAM"], ["Roda no .NET", ".NET"], ["Compila para JavaScript", "JavaScript"], ["Contratos inteligentes (EVM)", "EVM"]];
  const memorias = ["GC", "Contagem de referências", "Manual", "Posse ou tipos lineares"];
  ultimaAcao = mostrarMatriz;
  resultados.innerHTML = `<h3 style='color:#fffbe6'>${t('Plataforma de execução')}:</h3>`
    + plataformas.map(([r, p]) => linha(r, linguagens.filter(l => (l.plataformas || []).includes(p)))).join("")
    + linha("Computação quântica", linguagens.filter(l => /^(Quânticas|Kits quânticos)$/.test(l.subgrupo)))
    + `<h3 style='color:#fffbe6'>${t('Gerenciamento de memória')}:</h3>`
    + memorias.map(m => linha(m, linguagens.filter(l => mecanismos(l).includes(m)))).join("")
    + linha("Outros casos", linguagens.filter(l => l.gerenciamento_memoria && !l.memoria_grupo).map(l => ({ nome: `${l.nome} (${l.gerenciamento_memoria})` })));
  cards.innerHTML = "";
};

// Função para alternar sidebar
window.toggleSidebar = function() {
  const sidebar = document.getElementById('sidebarDocs');
  sidebar.classList.toggle('collapsed');
};

// O painel de documentação começa recolhido para não cobrir o conteúdo
document.getElementById('sidebarDocs')?.classList.add('collapsed');
