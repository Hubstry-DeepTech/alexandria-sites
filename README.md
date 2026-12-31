# Alexandria: sites de Programação Comparada

Código e dados dos dois sites Alexandria, da Hubstry Deep Tech.

| Pasta | Site | Escopo |
|---|---|---|
| `sites/geral` | [alexandria.hubstry.dev](https://alexandria.hubstry.dev/) | Linguagens, IDEs, bibliotecas, frameworks, bancos de dados e infraestrutura |
| `sites/dev` | [alexandria-dev.hubstry.dev](https://alexandria-dev.hubstry.dev/) | Somente linguagens de programação |

Os dados de cada site ficam em `linguagens.json`.

## Dados e fontes

- `ano_de_lançamento` vem com `marco_ano`, que diz a que fato o ano se refere, e `fonte_ano`, o link da fonte, de preferência primária.
- Enquanto a afirmação do ano está `a_confirmar`, o site mostra "a confirmar em fonte primária". Não preencha a fonte sem abrir a página e encontrar o ano nela.
- `fonte_autor` traz o link que sustenta a autoria das linguagens: a página diz quem criou ou é o texto em que o criador apresenta a linguagem. Enquanto ela está `a_confirmar`, o site mostra "autoria a confirmar", em todas as categorias.
- `estado_ano` e `estado_autor` comandam os avisos; a existência de um link não basta. `divergencia_ano` traz o valor da fonte que discorda, e a ficha mostra os dois.
- A mesma linguagem precisa ter os mesmos dados nos dois sites. O teste confere isso.

## Modelo canônico (pasta `dados/`)

Cada item tem um arquivo em `dados/itens/`, com identificador fixo (`item_id`). A forma é definida em `dados/esquema/` e não depende de banco de dados.

- **Natureza, domínio e área.** `natureza` diz o que o item é; `dominio`, a que campo técnico pertence; `areas_atlas`, onde atua na gestão de TI (Tecnologia da Informação). As categorias dos sites ficam em `publicacao`, só para navegação. Os grupos (Programar, Dados e IA, Operar) existem apenas na tela, em `sites/geral/app.js`.
- **Classificação proposta.** `classificacao: proposta` indica que o autor do Atlas ainda não aprovou a área escolhida.
- **Eventos.** Cada data traz `tipo_evento` e `precisao_temporal`. O primeiro da lista é o ano mostrado na ficha. Se houver mais de um, a ficha ganha uma linha do tempo.
- **Licença.** Nas categorias de dados e IA, `regime` separa software aberto, especificação aberta e serviço proprietário. A licença tem fonte e data de conferência.
- **Afirmações.** Dizem a que campo se referem, o valor, o estado e as evidências. O valor publicado precisa ser igual ao da afirmação com `referencia_editorial`. Fontes que discordam ficam registradas como `divergente`, com o motivo da escolha, e a ficha mostra as duas datas, no ano principal e na linha do tempo.
- **Plataforma e memória.** `plataformas` e `memoria_grupo` ficam em `publicacao.geral` e valem para os dois sites; contadores, filtros e listas usam só esses campos, e não o texto da ficha. Uma linguagem pode compilar para mais de uma plataforma. Quem combina contagem de referências e GC (coletor de lixo) conta nos dois grupos. "Outros casos" reúne as fichas que têm descrição de memória, mas nenhum dos quatro grupos da contagem (GC, contagem de referências, manual, e posse ou tipos lineares): ou o conceito não se aplica, ou o mecanismo é outro, ou a descrição não basta para escolher um grupo. A descrição aparece ao lado do nome.
- **Prova obrigatória.** `validar.py contra origin/main` compara cada item com a versão da main, pelo conteúdo e sem olhar a data declarada. Valor novo ou alterado, inclusive o tipo e a descrição de um evento, precisa de afirmação com evidência e com a localização da prova, que não pode ser a mesma do valor anterior, nem com outra formatação. `a_confirmar` só vale para ano e autoria de item novo. A CI faz essa comparação em toda mudança.
- **Pendências.** `dados/pendencias.json` lista o que já estava no ar sem fonte individual, com o resumo do valor da main. Nada pode ser acrescentado nem trocado: `validar.py baixar` só retira o que ganhou prova. A regra confere que a evidência existe; se ela sustenta o valor é decisão de quem revisa. As traduções e o link da documentação ainda não entram nela.
- **Traduções.** `traducoes` guarda só os textos em inglês e espanhol. Datas, fontes e classificação têm um registro único.
- **Fontes.** `tipo_fonte` separa primária (criador, organização responsável, documento original, norma), secundária (relato de outra instituição ou retrospectivo) e terciária. `classificacao: inferida` avisa que o tipo veio de regra automática, sem revisão. Links só de documentação ficam como `nao_classificada`.
- **Links.** `verificacao_automatica` registra `acessivel`, `nao_verificada` (o site bloqueou o robô), `quebrada` ou `recusada` (endereço barrado por segurança).
- **Três perguntas separadas.** Que tipo de fonte é (`tipo_fonte`), se a página abre (`verificacao_automatica`) e se ela sustenta a informação (`estado` da afirmação). Uma não responde à outra.
- **Taxonomia.** `dados/taxonomia/` guarda uma versão do Atlas de Gestão de TI, com commit e SHA-256. Não edite: corrija no Atlas e rode `ferramentas/importar_atlas.py`.

Para mudar uma ficha, edite o arquivo em `dados/itens/` e rode `python3 ferramentas/validar.py gerar`. Os arquivos `linguagens.json` dos sites são gerados; não os edite.

## Banco de dados em Docker

O PostgreSQL é montado do zero a partir de `dados/`, a cada execução, e descartado no fim. Ele não é fonte de verdade, e os sites não dependem dele.

- `banco/esquema.sql`: tabelas, tipos e regras.
- `ferramentas/banco.py`: cria, importa numa única transação e gera os arquivos a partir do banco.
- `testes/banco-docker.sh`: monta o banco duas vezes, compara os resultados e confere o contêiner dos sites. Roda no GitHub Actions a cada pull request; não é preciso ter Docker no notebook.
- `manifesto.json`, em `saida/`: commit, versões, número de registros por tabela e SHA-256 de cada arquivo. O GitHub Actions o guarda por sete dias, como `manifesto-alexandria`.
- `testes/test_banco.py` apaga tabelas. Por isso, só roda com autorização explícita, num banco local, vazio e com nome terminado em `_teste`.

A senha do banco é sorteada a cada execução, e nenhuma porta dele é publicada.

## Dados nas nuvens

O GitHub continua sendo a fonte de verdade. Quando o envio for ativado, os mesmos arquivos irão, em paralelo, para o S3 (AWS) e o Cloud Storage (Google Cloud). Na AWS, a consulta será pelo Athena; no Google, pelo BigQuery. São duas coisas separadas. **Os sites** já estão no ar na AWS, e cada merge na `main` os publica (veja "Como publicar"). **O envio dos dados** para consulta, descrito nesta seção, ainda não está ativo. O fluxo `dados.yml` tem duas chaves independentes, em variáveis do repositório, e cada uma só vale com o valor `sim`: `ALEXANDRIA_PROVAS` libera só os testes de acesso, iniciados à mão e sem envio de dados; `ALEXANDRIA_NUVEM` libera a publicação dos dados, automática a cada mudança na `main`, a conferência diária e a reativação de uma versão anterior. Uma não depende da outra, e sem elas esse fluxo não faz nada. O provisionamento está em `infra/etapa-5b.md`, e o desligamento, em `infra/desligar.md`.

- **Pacote.** `ferramentas/pacote.py` grava um arquivo Parquet por tabela e um manifesto com commit, versões, contagens e dois SHA-256: o do arquivo e o do conteúdo. O segundo permite comparar o PostgreSQL com cada nuvem linha a linha, com tipos e nulos. Os tipos ficam em `dados/esquema/parquet.json`.
- **Ativação.** `ferramentas/nuvem.py` carrega todas as tabelas com o nome do commit. Só depois de validar as duas nuvens ele troca a versão ativa, que em cada uma é um único registro. A anterior continua disponível.
- **Interrupção.** Se uma execução cair entre as duas trocas, a seguinte percebe e leva as duas nuvens à mesma versão. Uma conferência diária faz isso sozinha.
- **Limites.** `ferramentas/limites.py` recusa, no BigQuery, consultas acima de 20 GiB, 50 GiB por dia ou 500 GiB por mês; no Athena, acima de 1 GB ou 50 GB por mês. São controles deste programa, não cotas das nuvens. No Athena, o teto por consulta também é imposto pelo serviço. O registro de consumo só cresce; se um pedaço sumir, nada é consultado.
- **Retenção.** São duas regras. Ficam guardados os cinco últimos pacotes completos, a versão ativa e a anterior. Já as versões internas de cada objeto, criadas quando algo é apagado ou trocado, duram 30 dias nos buckets.
- **Infraestrutura.** `infra/tofu/` tem um estado para cada nuvem. `conferir_plano.py` reprova qualquer plano que alcance algo fora da Alexandria ou mude quem entra e o que pode fazer.
- **Permissões.** Quem provisiona é o fundador, com entrada temporária. O fluxo de dados usa outra identidade, que não cria nem destrói infraestrutura. O papel que publica os sites não muda.

## Bancos na Oracle Cloud e bases externas

A Alexandria segue uma tese multicloud e multibanco: o acervo não depende de um único banco nem de um único fornecedor. O GitHub guarda a versão oficial, e cada banco é uma cópia que pode ser refeita e conferida.

`ferramentas/carregar_bancos.py` leva as fichas a três bancos: dois Oracle Autonomous (um em tabelas, outro em documentos) e um MySQL, com o HeatWave como motor analítico. Também carrega, em camada separada, código e fatos de projetos públicos. Fontes, licenças e limitações estão em `externas/README.md`. Nada disso altera os sites.

## Como publicar

1. Abra um pull request. O GitHub Actions confere os dados, usa as duas páginas num navegador simulado e testa a publicação com uma AWS (Amazon Web Services) de mentira.
2. Faça o merge na `main`. O fluxo guarda a versão que está no ar, publica os dois sites e compara cada arquivo com o repositório.
3. Se o envio ou a comparação falhar, os dois sites voltam sozinhos à versão anterior.

Para desfazer uma mudança já publicada, reverta o commit na `main`.

O acesso do GitHub à AWS não usa senha guardada. Ele foi criado por `infra/aws/criar-acesso-github.sh` e só alcança os arquivos destes dois sites. A política em `infra/aws/confianca-github.json` libera só o fluxo `publicar.yml`, na `main`; quem a aplica é `infra/aws/restringir-acesso-github.sh`. Mudar o nome desse arquivo exige atualizar a política antes.

Com a restrição ativa, `teste-rollback.yml` deixa de entrar na AWS. O teste real de volta à versão anterior foi aprovado em 24/12/2026, e o registro está em `evidencias/`. Para repeti-lo, é preciso liberar o fluxo na política por um período curto.

## Proteção da `main`

As regras estão em `infra/github/protecao-main.json`. Toda mudança entra por pull request, com os testes `verificar` e `banco` aprovados. Não é exigida a aprovação de outra pessoa. Ficam bloqueados o envio forçado e a exclusão do ramo, também para administradores.

Em emergência, um administrador pode desativar a regra em Settings, Rules, fazer a correção e reativá-la. Registre o motivo no pull request seguinte.
