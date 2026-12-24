/* Correções de conteúdo dos sites Alexandria (geral e dev).
   Funciona no Node (require) e no navegador (globalThis.ALEX_DADOS). */
(function (raiz) {
  const GC = 'GC', RC = 'Contagem de referências', MAN = 'Manual';
  const MAT = ['+', '-', '*', '/'];

  // Fichas novas, usadas nos dois sites
  const F = (nome, ano, empresa, autor, paradigma, proposito, hello, formas, ides, libs, cond, loop, mat, log, memoria, alvo, ambiente, doc) => ({
    nome, 'ano_de_lançamento': ano, empresa, autor, paradigma, 'propósito': proposito, hello_world: hello,
    'formas_sintáticas_principais': formas, ides_principais: ides, bibliotecas_principais: libs,
    estrutura_condicional: cond, estrutura_loop: loop, 'operadores_matemáticos': mat, 'operadores_lógicos': log,
    gerenciamento_memoria: memoria, alvo_compilacao: alvo, ambiente_execucao: ambiente, documentacao_oficial: doc
  });

  const novas = [
    F('Rust', 2015, 'Mozilla (origem); Rust Foundation (mantenedora)', 'Graydon Hoare', ['Imperativa', 'Funcional', 'Concorrente'],
      'Sistemas, WebAssembly, ferramentas de linha de comando, serviços de alto desempenho',
      'fn main() {\n    println!("Hello, world!");\n}', ['Ownership', 'Traits', 'Pattern matching'], ['VS Code (rust-analyzer)', 'RustRover'], ['serde', 'tokio', 'axum'],
      'if cond { ... } else { ... }', 'for i in 0..n { ... }', [...MAT, '%'], ['&&', '||', '!'], 'Ownership e borrowing', '', 'Código nativo (LLVM)', 'https://doc.rust-lang.org/'),
    F('Swift', 2014, 'Apple', 'Chris Lattner', ['Orientado a Objetos', 'Funcional', 'Orientado a protocolos'],
      'Aplicativos para iOS e macOS, servidores',
      'print("Hello, world!")', ['Optionals', 'Protocols', 'Closures'], ['Xcode', 'VS Code'], ['SwiftUI', 'Foundation', 'Vapor'],
      'if cond { ... } else { ... }', 'for i in 0..<n { ... }', [...MAT, '%'], ['&&', '||', '!'], RC, '', 'Código nativo (LLVM)', 'https://docs.swift.org/'),
    F('PowerShell', 2006, 'Microsoft', 'Jeffrey Snover', ['Imperativa', 'Orientado a Objetos', 'Scripts'],
      'Administração de sistemas, automação',
      'Write-Output "Hello, world!"', ['Cmdlets', 'Pipeline de objetos', 'Módulos'], ['VS Code', 'Windows PowerShell ISE'], ['Pester', 'PSReadLine', 'Az'],
      'if ($cond) { ... } else { ... }', 'for ($i = 0; $i -lt $n; $i++) { ... }', [...MAT, '%'], ['-and', '-or', '-not'], GC, 'CLR', '.NET', 'https://learn.microsoft.com/powershell/'),
    F('BASIC', 1964, 'Dartmouth College', 'John Kemeny, Thomas Kurtz', ['Imperativa', 'Procedural'],
      'Ensino de programação, primeiros microcomputadores',
      '10 PRINT "HELLO, WORLD!"\n20 END', ['Linhas numeradas', 'GOTO', 'GOSUB'], ['QB64', 'FreeBASIC'], [],
      'IF cond THEN ...', 'FOR I = 1 TO N\n...\nNEXT I', [...MAT, '^'], ['AND', 'OR', 'NOT'], 'Automático (varia por dialeto)', '', 'Interpretado ou compilado, conforme o dialeto', 'https://www.dartmouth.edu/basicfifty/'),
    F('Delphi', 1995, 'Borland (origem); Embarcadero (mantenedora)', 'Anders Hejlsberg e equipe da Borland', ['Orientado a Objetos', 'Procedural', 'Event-driven'],
      'Aplicações desktop, sistemas comerciais, acesso a bancos de dados',
      "program Hello;\n{$APPTYPE CONSOLE}\nbegin\n  Writeln('Hello, world!');\nend.", ['Units', 'Properties', 'Componentes visuais'], ['RAD Studio', 'Lazarus (Free Pascal)'], ['VCL', 'FireMonkey', 'FireDAC'],
      'if cond then ... else ...;', 'for i := 1 to n do ...;', ['+', '-', '*', '/', 'div', 'mod'], ['and', 'or', 'not'], MAN, '', 'Código nativo', 'https://docwiki.embarcadero.com/'),
    F('Ket', 2021, 'Universidade Federal de Santa Catarina (UFSC)', 'Evandro Chagas Ribeiro da Rosa, Rafael de Santiago', ['Quântico', 'Imperativa'],
      'Programação quântica embutida em Python; projeto brasileiro',
      'from ket import *\n\np = Process()\na, b = p.alloc(2)\nCNOT(H(a), b)\nprint(dump(a + b).show())', ['Process', 'Portas quânticas', 'Medição'], ['VS Code', 'Jupyter'], ['ket-lang'],
      'if cond:\n    ...', 'for q in qubits:\n    ...', [...MAT, '%'], ['and', 'or', 'not'], 'N/A (Quântico)', '', 'Python; simulador ou computador quântico', 'https://quantumket.org/'),
    F('ALGOL 60', 1960, 'Comitê internacional (ACM e GAMM)', 'Peter Naur (editor do relatório), John Backus e outros', ['Imperativa', 'Procedural', 'Estruturada'],
      'Descrição de algoritmos; referência histórica da estrutura de blocos',
      'begin\n  outstring(1, "Hello, world!")\nend', ['Blocos begin/end', 'Recursão', 'Passagem por nome'], [], [],
      'if cond then ... else ...', 'for i := 1 step 1 until n do ...', [...MAT, '÷', '↑'], ['∧', '∨', '¬'], 'Automático (pilha)', '', 'Compilado', 'https://www.masswerk.at/algol60/report.htm'),
    F('Simula', 1967, 'Norwegian Computing Center', 'Ole-Johan Dahl, Kristen Nygaard', ['Orientado a Objetos', 'Procedural'],
      'Simulação de sistemas; origem de classes e objetos',
      'Begin\n  OutText("Hello, world!");\n  OutImage;\nEnd;', ['Classes', 'Herança', 'Corrotinas'], [], ['Simset', 'Simulation'],
      'If cond Then ... Else ...;', 'For i := 1 Step 1 Until n Do ...;', [...MAT, '//'], ['And', 'Or', 'Not'], GC, '', 'Compilado', 'https://portablesimula.github.io/github.io/'),
    F('Forth', 1970, 'Independente (Charles H. Moore)', 'Charles H. Moore', ['Imperativa', 'Orientado a pilha'],
      'Sistemas embarcados, firmware, controle de instrumentos',
      ': HELLO ." Hello, world!" CR ;\nHELLO', ['Notação pós-fixa', 'Pilha de dados', 'Definição de palavras'], ['Gforth', 'SwiftForth'], [],
      'cond IF ... ELSE ... THEN', 'n 0 DO ... LOOP', [...MAT, 'MOD'], ['AND', 'OR', 'INVERT'], MAN, '', 'Interpretado e compilado incrementalmente', 'https://forth-standard.org/')
  ];

  // Fichas do dev que faltam no geral, com o link oficial
  const doDevParaGeral = {
    'C': 'https://en.cppreference.com/w/c',
    'Lisp': 'https://www.lispworks.com/documentation/HyperSpec/Front/',
    'Visual Basic': 'https://learn.microsoft.com/dotnet/visual-basic/',
    'ABAP': 'https://help.sap.com/doc/abapdocu_latest_index_htm/latest/en-US/index.htm',
    'Objective-C': 'https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/ProgrammingWithObjectiveC/',
    'Smalltalk': 'https://pharo.org/documentation'
  };
  // Fichas do geral que faltam no dev
  const doGeralParaDev = ['COBOL', 'SQL', 'Prolog'];

  // Correções pontuais: site dev
  const dev = {
    'Ada': { hello_world: 'with Ada.Text_IO; use Ada.Text_IO;\nprocedure Hello is\nbegin\n  Put_Line ("Hello, world!");\nend Hello;' },
    'Vyper': { hello_world: '# pragma version ^0.4.0\n\n@external\n@pure\ndef greet() -> String[13]:\n    return "Hello, world!"', paradigma: ['Imperativa', 'Orientado a contratos'], estrutura_loop: 'for i: uint256 in range(10):\n    ...' },
    'Solidity': { paradigma: ['Imperativa', 'Orientado a Objetos', 'Orientado a contratos'] },
    'Objective-C': { empresa: 'Productivity Products International, depois Stepstone (origem)', gerenciamento_memoria: RC },
    'Elm': { empresa: 'Evan Czaplicki (independente)', paradigma: ['Funcional'], 'formas_sintáticas_principais': ['Imutabilidade', 'Pattern matching', 'Arquitetura Elm'], hello_world: 'import Html exposing (text)\n\nmain =\n    text "Hello, world!"' },
    'Logo': { hello_world: 'print [Hello, world!]', autor: 'Seymour Papert, Wally Feurzeig, Cynthia Solomon' },
    'Nim': { estrutura_loop: 'for i in 0..<n:\n  ...', gerenciamento_memoria: RC },
    'Perl': { gerenciamento_memoria: RC },
    'Python': { gerenciamento_memoria: 'Contagem de referências e GC', empresa: 'CWI (origem); Python Software Foundation (mantenedora)' },
    'PHP': { gerenciamento_memoria: 'Contagem de referências e GC' },
    'Visual Basic': { gerenciamento_memoria: RC, 'propósito': 'Desktop, automação, macros do Office (versão clássica; a versão .NET usa coletor de lixo)' },
    'Assembly': { hello_world: '; x86 NASM (Linux)\nsection .data\nmsg db \'Hello, world!\',0xA\nsection .text\nglobal _start\n_start:\nmov edx,14\nmov ecx,msg\nmov ebx,1\nmov eax,4\nint 0x80\nmov eax,1\nxor ebx,ebx\nint 0x80' },
    'Clojure': { empresa: 'Rich Hickey (origem); Cognitect (mantenedora)' },
    'Groovy': { empresa: 'Projeto independente (origem); Apache Software Foundation (mantenedora)' },
    'R': { empresa: 'Universidade de Auckland (origem); R Foundation (mantenedora)' },
    'Julia': { empresa: 'MIT (origem); JuliaHub e comunidade' }
  };

  // Correções pontuais: site geral
  const geral = {
    'Python': { empresa: 'CWI (origem); Python Software Foundation (mantenedora)' },
    'Clojure': { empresa: 'Rich Hickey (origem); Cognitect (mantenedora)' },
    'Groovy': { empresa: 'Projeto independente (origem); Apache Software Foundation (mantenedora)' },
    'R': { empresa: 'Universidade de Auckland (origem); R Foundation (mantenedora)' },
    'Perl': { empresa: 'Larry Wall (origem); The Perl and Raku Foundation (apoio)' },
    'Ruby': { empresa: 'Yukihiro Matsumoto (origem); comunidade Ruby' },
    'Assembly': { autor: 'Kathleen Booth, Maurice Wilkes, David Wheeler, entre outros', hello_world: "; x86 Linux NASM\nsection .data\n    msg db 'Hello, World!', 0xa\n    len equ $ - msg\nsection .text\n    global _start\n_start:\n    mov eax, 4\n    mov ebx, 1\n    mov ecx, msg\n    mov edx, len\n    int 0x80\n    mov eax, 1\n    xor ebx, ebx\n    int 0x80" },
    'Prolog': { autor: 'Alain Colmerauer, Philippe Roussel, com Robert Kowalski' },
    'Elm': { empresa: 'Evan Czaplicki (independente)' },
    'LaTeX': { empresa: 'SRI International (origem); LaTeX Project (mantenedor)' },
    'Coq': { nome: 'Rocq (antigo Coq)', documentacao_oficial: 'https://rocq-prover.org/docs' },
    'Agda': { 'ano_de_lançamento': 2007, 'propósito': 'Verificação formal, pesquisa em tipos dependentes, matemática assistida (Agda 2; a primeira versão é de 1999)', hello_world: 'module hello-world where\n\nopen import Agda.Builtin.IO using (IO)\nopen import Agda.Builtin.Unit using (⊤)\nopen import Agda.Builtin.String using (String)\n\npostulate putStrLn : String → IO ⊤\n{-# FOREIGN GHC import qualified Data.Text as T #-}\n{-# COMPILE GHC putStrLn = putStrLn . T.unpack #-}\n\nmain : IO ⊤\nmain = putStrLn "Hello, World!"' },
    'Lean': { gerenciamento_memoria: RC },
    'Zig': { 'ano_de_lançamento': 2016, hello_world: 'const std = @import("std");\n\npub fn main() void {\n    std.debug.print("Hello, World!\\n", .{});\n}' },
    'Nim': { 'propósito': 'Sistemas de alta performance, web, scripting, sistemas embarcados', gerenciamento_memoria: 'Contagem de referências (ORC); outros modos opcionais', frameworks_principais: ['Jester', 'Prologue'] },
    'PureScript': { 'propósito': 'Frontend funcional com segurança de tipos, compila para JavaScript' },
    'Solidity': { paradigma: ['Imperativo', 'Orientado a Objetos', 'Orientado a contratos'] },
    'Vyper': { paradigma: ['Imperativo', 'Orientado a contratos'], gerenciamento_memoria: 'Manual (memória da EVM)', hello_world: '# pragma version ^0.4.0\n\n@external\n@pure\ndef say_hello() -> String[13]:\n    return "Hello, World!"', estrutura_loop: 'for i: uint256 in range(10):\n    ...' },
    'Move': { paradigma: ['Imperativo', 'Orientado a recursos'], gerenciamento_memoria: 'Tipos lineares (recursos), sem coletor de lixo', hello_world: '// Move na Aptos\nmodule hello::mensagem {\n    use std::string;\n    use aptos_std::debug;\n\n    public entry fun ola() {\n        debug::print(&string::utf8(b"Hello, World!"));\n    }\n}', estrutura_loop: 'let i = 0;\nwhile (i < n) {\n  i = i + 1;\n}' },
    'Cirq': { categoria: 'Framework' },
    'PlanetScale': { autor: 'Jiten Vaidya, Sugu Sougoumarane', 'ano_de_lançamento': 2018 },
    'CircleCI': { autor: 'Paul Biggar, Allen Rohner' },
    'Travis CI': { empresa: 'Travis CI (Idera, desde 2019)' },
    'AppDynamics': { autor: 'Jyoti Bansal' },
    'Strapi': { autor: 'Pierre Burgy, Aurélien Georget, Jim Laurie', 'ano_de_lançamento': 2015 },
    'Astro': { autor: 'Fred K. Schott, Nate Moore, Matthew Phillips', empresa: 'The Astro Technology Company (Cloudflare, desde 2026)', 'ano_de_lançamento': 2021 },
    'Spinnaker': { empresa: 'Netflix (origem); Continuous Delivery Foundation' },
    'Zipkin': { empresa: 'Twitter (origem); OpenZipkin (comunidade)', autor: 'Equipe do Twitter' },
    'React Native': { documentacao_oficial: 'https://reactnative.dev/docs/getting-started' },
    'Cloudflare Workers': { documentacao_oficial: 'https://developers.cloudflare.com/workers/' },
    'Vercel Edge': { documentacao_oficial: 'https://vercel.com/docs/functions' },
    'Netlify Functions': { documentacao_oficial: 'https://docs.netlify.com/functions/overview/' },
    'AWS Lambda': { documentacao_oficial: 'https://docs.aws.amazon.com/lambda/' },
    'Azure Functions': { documentacao_oficial: 'https://learn.microsoft.com/azure/azure-functions/' },
    'Google Cloud Functions': { documentacao_oficial: 'https://cloud.google.com/functions/docs' }
  };

  // Propósito real de cada item que não é linguagem e estava com texto genérico
  const propositos = {
    'Flutter': 'Interfaces multiplataforma com Dart', 'React Native': 'Aplicativos móveis nativos com React', 'Vue.js': 'Interfaces web reativas', 'Angular': 'Aplicações web de grande porte com TypeScript',
    'Svelte': 'Interfaces web compiladas, sem DOM virtual', 'Solid': 'Interfaces web com reatividade granular', 'Ember': 'Aplicações web baseadas em convenções', 'Backbone': 'Biblioteca leve de modelos e visões para a web',
    'Express.js': 'Servidores e APIs web minimalistas em Node.js', 'Koa': 'Servidores web em Node.js com async/await', 'Hapi': 'Servidores e APIs em Node.js guiados por configuração', 'Fastify': 'APIs de alto desempenho em Node.js',
    'NestJS': 'Aplicações de servidor modulares com TypeScript', 'AdonisJS': 'Framework MVC completo para Node.js', 'Strapi': 'Gestão de conteúdo sem interface acoplada (headless)', 'KeystoneJS': 'Gestão de conteúdo e API GraphQL em Node.js',
    'RedwoodJS': 'Aplicações full stack com React e GraphQL', 'Blitz': 'Ferramentas full stack sobre Next.js', 'Next.js': 'Aplicações React com renderização no servidor', 'Nuxt.js': 'Aplicações Vue com renderização no servidor',
    'Gatsby': 'Sites estáticos com React', 'Astro': 'Sites de conteúdo com pouco JavaScript', 'Remix': 'Aplicações React full stack sobre padrões da web', 'SvelteKit': 'Aplicações full stack com Svelte',
    'SolidStart': 'Aplicações full stack com Solid', 'Qwik': 'Aplicações web com carregamento sob demanda', 'Fresh': 'Aplicações web para Deno', 'Deno': 'Execução de JavaScript e TypeScript com permissões explícitas',
    'Bun': 'Execução, empacotamento e testes de JavaScript', 'Node.js': 'Execução de JavaScript no servidor', 'Cloudflare Workers': 'Execução de código na borda da rede', 'Vercel Edge': 'Funções na borda da rede da Vercel',
    'Netlify Functions': 'Funções sob demanda integradas a sites Netlify', 'AWS Lambda': 'Funções sob demanda na AWS', 'Azure Functions': 'Funções sob demanda na Azure', 'Google Cloud Functions': 'Funções sob demanda no Google Cloud',
    'Docker': 'Criação e execução de contêineres', 'Kubernetes': 'Orquestração de contêineres', 'Terraform': 'Infraestrutura como código', 'Ansible': 'Automação de configuração sem agente', 'Chef': 'Gestão de configuração',
    'Puppet': 'Gestão declarativa de configuração', 'Salt': 'Automação e execução remota', 'Jenkins': 'Servidor de automação para integração contínua', 'GitLab CI': 'Integração e entrega contínuas no GitLab', 'GitHub Actions': 'Automação de fluxos no GitHub',
    'CircleCI': 'Integração e entrega contínuas na nuvem', 'Travis CI': 'Integração contínua para repositórios', 'TeamCity': 'Servidor de integração contínua', 'Bamboo': 'Integração e entrega contínuas da Atlassian', 'Azure DevOps': 'Repositórios, pipelines e gestão de projetos',
    'AWS CodePipeline': 'Pipelines de entrega na AWS', 'Google Cloud Build': 'Compilação e testes no Google Cloud', 'Spinnaker': 'Entrega contínua em várias nuvens', 'ArgoCD': 'Entrega contínua por GitOps em Kubernetes', 'Flux': 'Sincronização por GitOps em Kubernetes',
    'Prometheus': 'Coleta de métricas e alertas', 'Grafana': 'Painéis e visualização de dados', 'Jaeger': 'Rastreamento distribuído', 'Zipkin': 'Rastreamento distribuído', 'OpenTelemetry': 'Padrão aberto de métricas, logs e rastros', 'ELK Stack': 'Busca e análise de logs',
    'Splunk': 'Análise de logs e segurança', 'Datadog': 'Monitoramento de infraestrutura e aplicações', 'New Relic': 'Monitoramento de desempenho de aplicações', 'AppDynamics': 'Monitoramento de desempenho de aplicações',
    'MongoDB': 'Banco de documentos', 'PostgreSQL': 'Banco relacional extensível', 'MySQL': 'Banco relacional', 'Redis': 'Armazenamento em memória, cache e filas', 'Cassandra': 'Banco distribuído de colunas largas', 'DynamoDB': 'Banco chave-valor e de documentos gerenciado',
    'Firebase': 'Plataforma de aplicativos com banco em tempo real', 'Supabase': 'Plataforma de aplicativos sobre PostgreSQL', 'PlanetScale': 'Banco MySQL gerenciado sobre Vitess', 'Neon': 'PostgreSQL gerenciado com escala sob demanda'
  };

  // Base da matriz de interoperabilidade do site geral
  const plataformas = {
    'JVM': ['Java', 'Kotlin', 'Scala', 'Groovy', 'Clojure'], 'BEAM': ['Elixir', 'Erlang'], '.NET': ['C#', 'F#', 'PowerShell', 'Visual Basic'],
    'JavaScript': ['TypeScript', 'Elm', 'PureScript', 'ReasonML', 'Dart', 'Nim'], 'EVM': ['Solidity', 'Vyper']
  };
  const memoria = {
    'GC': ['Java', 'JavaScript', 'C#', 'Go', 'Kotlin', 'TypeScript', 'Ruby', 'Scala', 'Elixir', 'Clojure', 'Haskell', 'F#', 'OCaml', 'Erlang', 'Lua', 'PowerShell', 'R', 'MATLAB', 'Julia', 'Dart', 'Groovy', 'Crystal', 'Scheme', 'Elm', 'PureScript', 'ReasonML', 'Agda', 'Rocq (antigo Coq)', 'Lisp', 'Smalltalk', 'ABAP', 'Prolog', 'Simula'],
    'Contagem de referências': ['Python', 'PHP', 'Perl', 'Swift', 'Objective-C', 'Visual Basic', 'Nim', 'Lean'],
    'Manual': ['C', 'C++', 'Fortran', 'Pascal', 'Delphi', 'Ada', 'Zig', 'Assembly', 'Forth'],
    'Posse ou tipos lineares': ['Rust', 'Move']
  };

  const api = { novas, doDevParaGeral, doGeralParaDev, dev, geral, propositos, plataformas, memoria };
  raiz.ALEX_DADOS = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
