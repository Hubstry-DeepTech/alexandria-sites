/* Categorias, subgrupos e fichas novas de IDEs e bibliotecas do site geral. */
(function (raiz) {
  // categoria -> subgrupo -> itens
  const grupos = {
    'Linguagem': {
      'Propósito geral': ['Java', 'Python', 'JavaScript', 'C#', 'Go', 'Swift', 'Kotlin', 'TypeScript', 'PHP', 'Ruby', 'Dart', 'Groovy', 'Crystal', 'Visual Basic', 'Delphi', 'Objective-C', 'Pascal'],
      'Sistemas e baixo nível': ['C', 'C++', 'Rust', 'Zig', 'Nim', 'Ada', 'Assembly', 'Forth'],
      'Funcionais e lógicas': ['Scala', 'Elixir', 'Clojure', 'Haskell', 'F#', 'OCaml', 'Erlang', 'Scheme', 'Lisp', 'Elm', 'PureScript', 'ReasonML', 'Prolog'],
      'Scripts e automação': ['Lua', 'Perl', 'Bash', 'PowerShell'],
      'Científicas e matemáticas': ['R', 'MATLAB', 'Julia', 'Fortran', 'Wolfram Language', 'GNU Octave', 'SageMath', 'Scilab'],
      'Dados, consulta e configuração': ['SQL', 'GraphQL', 'SPARQL', 'Datalog', 'HCL', 'Gherkin'],
      'Negócios': ['COBOL', 'ABAP'],
      'Prova formal': ['Rocq (antigo Coq)', 'Lean', 'Agda'],
      'Contratos inteligentes': ['Solidity', 'Vyper', 'Move'],
      'Quânticas': ['Q#', 'Silq', 'Ket'],
      'Hardware': ['VHDL', 'Verilog'],
      'Documentos e conhecimento': ['LaTeX', 'OWL'],
      'Históricas': ['BASIC', 'ALGOL 60', 'Simula', 'Smalltalk']
    },
    'IDE': {
      'Ambientes completos': ['Visual Studio', 'IntelliJ IDEA', 'PyCharm', 'CLion', 'WebStorm', 'Eclipse', 'NetBeans', 'Xcode', 'Android Studio'],
      'Editores': ['VS Code', 'Vim', 'GNU Emacs', 'Sublime Text'],
      'Ciência de dados': ['RStudio', 'Jupyter']
    },
    'Biblioteca': {
      'Interface e web': ['React', 'Backbone', 'jQuery', 'Lodash', 'D3.js'],
      'Dados e cálculo': ['NumPy', 'Pandas', 'Matplotlib'],
      'Aprendizado de máquina': ['scikit-learn', 'PyTorch', 'TensorFlow'],
      'Sistemas, rede e banco': ['Boost', 'OpenSSL', 'Requests', 'SQLAlchemy', 'Tokio'],
      'Kits quânticos': ['Cirq', 'Qiskit', 'PennyLane']
    },
    'Framework': {
      'Front-end': ['Vue.js', 'Angular', 'Svelte', 'Solid', 'Ember', 'Qwik'],
      'Back-end': ['Express.js', 'Koa', 'Hapi', 'Fastify', 'NestJS', 'AdonisJS'],
      'Full stack e sites': ['RedwoodJS', 'Blitz', 'Next.js', 'Nuxt.js', 'Gatsby', 'Astro', 'Remix', 'SvelteKit', 'SolidStart', 'Fresh'],
      'Gestão de conteúdo': ['Strapi', 'KeystoneJS'],
      'Mobile': ['Flutter', 'React Native']
    },
    'Execução': {
      'Runtimes': ['Node.js', 'Deno', 'Bun'],
      'Borda e serverless': ['Cloudflare Workers', 'Vercel Edge', 'Netlify Functions', 'AWS Lambda', 'Azure Functions', 'Google Cloud Functions']
    },
    'Banco de Dados': {
      'Relacionais': ['PostgreSQL', 'MySQL', 'PlanetScale', 'Neon'],
      'NoSQL': ['MongoDB', 'Redis', 'Cassandra', 'DynamoDB'],
      'Plataformas': ['Firebase', 'Supabase']
    },
    'DevOps': {
      'Contêineres': ['Docker', 'Kubernetes'],
      'Infraestrutura e configuração': ['Terraform', 'Ansible', 'Chef', 'Puppet', 'Salt'],
      'Integração e entrega contínuas': ['Jenkins', 'GitLab CI', 'GitHub Actions', 'CircleCI', 'Travis CI', 'TeamCity', 'Bamboo', 'Azure DevOps', 'AWS CodePipeline', 'Google Cloud Build', 'Spinnaker', 'ArgoCD', 'Flux']
    },
    'Observabilidade': {
      'Métricas e painéis': ['Prometheus', 'Grafana'],
      'Rastreamento': ['Jaeger', 'Zipkin', 'OpenTelemetry'],
      'Logs': ['ELK Stack', 'Splunk'],
      'Plataformas completas': ['Datadog', 'New Relic', 'AppDynamics']
    }
  };

  const I = (nome, ano, empresa, autor, proposito, linguagens, sistemas, licenca, doc) =>
    ({ nome, 'ano_de_lançamento': ano, empresa, autor, 'propósito': proposito, linguagens_relacionadas: linguagens, sistemas, licenca, documentacao_oficial: doc, categoria: 'IDE' });
  const B = (nome, ano, empresa, autor, proposito, linguagens, licenca, doc) =>
    ({ nome, 'ano_de_lançamento': ano, empresa, autor, 'propósito': proposito, linguagens_relacionadas: linguagens, licenca, documentacao_oficial: doc, categoria: 'Biblioteca' });
  const TODOS = ['Windows', 'macOS', 'Linux'];

  const fichas = [
    I('VS Code', 2015, 'Microsoft', 'Equipe da Microsoft', 'Editor extensível para quase todas as linguagens', ['JavaScript', 'TypeScript', 'Python', 'Go', 'Rust', 'C', 'C++', 'C#', 'Java', 'PHP', 'Ruby', 'PowerShell', 'Bash', 'Zig', 'Ket'], TODOS, 'Gratuito; código-base aberto (MIT)', 'https://code.visualstudio.com/docs'),
    I('Visual Studio', 1997, 'Microsoft', 'Equipe da Microsoft', 'Ambiente completo para .NET e C++', ['C#', 'F#', 'Visual Basic', 'C++', 'C'], ['Windows'], 'Proprietária, com edição gratuita', 'https://learn.microsoft.com/visualstudio/'),
    I('IntelliJ IDEA', 2001, 'JetBrains', 'Equipe da JetBrains', 'Ambiente completo para Java e Kotlin', ['Java', 'Kotlin', 'Groovy', 'Scala'], TODOS, 'Comercial, com base aberta (Apache 2.0)', 'https://www.jetbrains.com/help/idea/'),
    I('PyCharm', 2010, 'JetBrains', 'Equipe da JetBrains', 'Ambiente completo para Python', ['Python'], TODOS, 'Comercial, com recursos gratuitos', 'https://www.jetbrains.com/help/pycharm/'),
    I('CLion', 2015, 'JetBrains', 'Equipe da JetBrains', 'Ambiente completo para C e C++', ['C', 'C++'], TODOS, 'Comercial', 'https://www.jetbrains.com/help/clion/'),
    I('WebStorm', 2010, 'JetBrains', 'Equipe da JetBrains', 'Ambiente completo para JavaScript e TypeScript', ['JavaScript', 'TypeScript'], TODOS, 'Comercial', 'https://www.jetbrains.com/help/webstorm/'),
    I('Eclipse', 2001, 'IBM (origem); Eclipse Foundation (mantenedora)', 'Equipe da IBM', 'Ambiente extensível, com foco em Java', ['Java', 'C', 'C++', 'PHP'], TODOS, 'Aberta (EPL)', 'https://help.eclipse.org/'),
    I('NetBeans', 1997, 'Sun e Oracle (antes); Apache Software Foundation (mantenedora)', 'Projeto de estudantes em Praga', 'Ambiente completo para Java', ['Java', 'PHP', 'JavaScript'], TODOS, 'Aberta (Apache 2.0)', 'https://netbeans.apache.org/'),
    I('Xcode', 2003, 'Apple', 'Equipe da Apple', 'Desenvolvimento para sistemas da Apple', ['Swift', 'Objective-C', 'C', 'C++'], ['macOS'], 'Proprietária, gratuita', 'https://developer.apple.com/documentation/xcode'),
    I('Android Studio', 2013, 'Google', 'Google, sobre a base do IntelliJ IDEA', 'Desenvolvimento de aplicativos Android', ['Kotlin', 'Java', 'C++'], TODOS, 'Gratuita; base aberta (Apache 2.0)', 'https://developer.android.com/studio/intro'),
    I('Vim', 1991, 'Comunidade', 'Bram Moolenaar', 'Editor modal de terminal', ['C', 'Python', 'Bash', 'Perl', 'Lua'], TODOS, 'Aberta (licença Vim)', 'https://www.vim.org/docs.php'),
    I('GNU Emacs', 1985, 'GNU Project', 'Richard Stallman', 'Editor extensível, programável em Lisp', ['Lisp', 'Scheme', 'Agda', 'Haskell', 'C'], TODOS, 'Aberta (GPL)', 'https://www.gnu.org/software/emacs/documentation.html'),
    I('Sublime Text', 2008, 'Sublime HQ', 'Jon Skinner', 'Editor leve e rápido', ['JavaScript', 'Python', 'PHP', 'Ruby'], TODOS, 'Proprietária', 'https://www.sublimetext.com/docs/'),
    I('RStudio', 2011, 'Posit (antiga RStudio)', 'J. J. Allaire e equipe', 'Ambiente para análise de dados em R', ['R', 'Python'], TODOS, 'Aberta (AGPL) e comercial', 'https://docs.posit.co/ide/user/'),
    I('Jupyter', 2014, 'Project Jupyter', 'Fernando Pérez e equipe', 'Cadernos interativos com código, texto e gráficos', ['Python', 'Julia', 'R'], ['Navegador'], 'Aberta (BSD)', 'https://docs.jupyter.org/'),
    B('React', 2013, 'Meta (origem); comunidade', 'Jordan Walke', 'Interfaces web por componentes', ['JavaScript', 'TypeScript'], 'MIT', 'https://react.dev/'),
    B('jQuery', 2006, 'OpenJS Foundation', 'John Resig', 'Manipulação de páginas e eventos no navegador', ['JavaScript'], 'MIT', 'https://api.jquery.com/'),
    B('Lodash', 2012, 'Comunidade', 'John-David Dalton', 'Funções utilitárias para listas e objetos', ['JavaScript'], 'MIT', 'https://lodash.com/docs/'),
    B('D3.js', 2011, 'Observable e comunidade', 'Mike Bostock', 'Visualização de dados na web', ['JavaScript'], 'ISC', 'https://d3js.org/'),
    B('NumPy', 2006, 'Comunidade (NumFOCUS)', 'Travis Oliphant', 'Vetores e matrizes multidimensionais', ['Python'], 'BSD', 'https://numpy.org/doc/'),
    B('Pandas', 2008, 'Comunidade (NumFOCUS)', 'Wes McKinney', 'Análise de dados em tabelas', ['Python'], 'BSD', 'https://pandas.pydata.org/docs/'),
    B('Matplotlib', 2003, 'Comunidade (NumFOCUS)', 'John D. Hunter', 'Gráficos científicos', ['Python'], 'Aberta (baseada na PSF)', 'https://matplotlib.org/stable/'),
    B('scikit-learn', 2007, 'Comunidade', 'David Cournapeau e equipe', 'Aprendizado de máquina clássico', ['Python'], 'BSD', 'https://scikit-learn.org/stable/'),
    B('PyTorch', 2016, 'Meta (origem); PyTorch Foundation', 'Adam Paszke, Soumith Chintala e equipe', 'Redes neurais e aprendizado profundo', ['Python', 'C++'], 'BSD', 'https://docs.pytorch.org/docs/stable/'),
    B('TensorFlow', 2015, 'Google', 'Equipe Google Brain', 'Redes neurais e aprendizado profundo', ['Python', 'C++', 'JavaScript'], 'Apache 2.0', 'https://www.tensorflow.org/api_docs'),
    B('Boost', 1999, 'Comunidade', 'Beman Dawes e outros', 'Conjunto de bibliotecas revisadas para C++', ['C++'], 'Boost Software License', 'https://www.boost.org/doc/'),
    B('OpenSSL', 1998, 'Projeto OpenSSL', 'Mark Cox, Ralf Engelschall, Stephen Henson, Ben Laurie e outros', 'Criptografia e conexões seguras (TLS)', ['C'], 'Apache 2.0', 'https://docs.openssl.org/'),
    B('Requests', 2011, 'Python Software Foundation', 'Kenneth Reitz', 'Requisições HTTP', ['Python'], 'Apache 2.0', 'https://requests.readthedocs.io/'),
    B('SQLAlchemy', 2006, 'Comunidade', 'Mike Bayer', 'Acesso a bancos relacionais', ['Python', 'SQL'], 'MIT', 'https://docs.sqlalchemy.org/'),
    B('Tokio', 2016, 'Comunidade', 'Carl Lerche e equipe', 'Execução assíncrona e rede', ['Rust'], 'MIT', 'https://tokio.rs/')
  ];
  const relacoes = { 'Backbone': ['JavaScript'], 'Cirq': ['Python'], 'Qiskit': ['Python'], 'PennyLane': ['Python'] };

  const api = { grupos, fichas, relacoes };
  raiz.ALEX_CATEGORIAS = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
