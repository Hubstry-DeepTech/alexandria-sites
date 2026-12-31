# Bases externas

Código e fatos sobre linguagens, vindos de três projetos públicos, para pesquisa. Ficam numa camada separada, `alexandria_importado`: não alteram as fichas nem aparecem nos sites.

| Fonte | O que entra | Quantidade |
|---|---|---|
| [GitHub Linguist](https://github.com/github-linguist/linguist) | Amostras de código (`samples/`) | 3.523 arquivos, 799 linguagens |
| [PLDB](https://github.com/breck7/pldb) | Conceitos e fatos sobre linguagens | 5.327 conceitos, 64.633 fatos |
| [Apollo 11](https://github.com/chrislgarry/Apollo-11) | Código do computador de voo | 175 arquivos |

Os commits estão em `fontes.json`; as contagens e os SHA-256, em `manifesto.json`. **O código importado não fica neste repositório.** Cada registro guarda origem, commit, caminho, licença, data da coleta e SHA-256.

## Onde os dados ficam

São três bancos na Oracle Cloud. O HeatWave não é um quarto banco: é o motor analítico do MySQL.

| Banco | Papel |
|---|---|
| Oracle Autonomous, transacional | Catálogo: arquivos, conceitos, fatos e ligações |
| Oracle Autonomous, JSON | Um documento por arquivo, com o código |
| MySQL, com HeatWave | Tudo; o HeatWave recebe as tabelas sem o texto dos códigos |

O GitHub continua sendo a fonte de verdade. Cada banco é uma cópia que pode ser refeita e conferida.

## Licenças

`licenca_repositorio` é a licença declarada pelo projeto. `licenca_arquivo` é a encontrada no próprio arquivo. Uma não substitui a outra.

| `licenca_estado` | Significado | Arquivos |
|---|---|---:|
| `explicita` | Há uma licença escrita no arquivo | 797 |
| `herdada` | O arquivo não diz nada; só vale a do repositório | 2.681 |
| `conflitante` | O arquivo cita mais de uma licença. Não quer dizer que sejam incompatíveis | 18 |
| `indeterminada` | Há aviso de copyright, sem licença aberta | 202 |

**Conteúdo excluído: 229 arquivos.** Deles fica só o registro, com o motivo em `motivo_exclusao`: 149 com copyright sem licença, 53 com direitos reservados, 18 com mais de uma licença, à espera de revisão individual, e 9 de uso restrito (não comercial ou sem derivados). Os outros 3.469 entram com o código.

`reclassificados.json` relaciona, arquivo por arquivo, os 18 conflitantes e os que mudaram de classificação desde a primeira versão deste importador ou passaram a ter o código incluído ou excluído desde a carga de 31/12/2026. Traz SHA-256, classificação anterior e atual, e a linha em que está o aviso de licença.

Do PLDB entram só as linhas de primeiro nível. As 104.933 linhas aninhadas, com exemplos e dados de terceiros, ficam de fora.

## Limitações

- **A classificação é busca de texto, não parecer jurídico.** Ela erra quando um arquivo só menciona uma licença ou usa uma que não está na lista. Um caso assim, lido por uma pessoa, está em `REVISADOS`, no importador. Nenhum estado autoriza publicar o código: isso exige revisão humana.
- **As amostras do Linguist não são representativas.** Foram reunidas para treinar o reconhecimento de linguagens. Não servem para medir uso, qualidade ou popularidade.
- **Os anos do PLDB dizem o que o PLDB catalogou.** Não foram conferidos em fonte primária e não substituem os das fichas.
- **As 191 ligações com as fichas são candidatas.** O critério é nome igual, e todas entram com `situacao = candidato`. Nada no programa as homologa.

## Como usar

```bash
python3 -m venv .venv && .venv/bin/pip install --require-hashes -r ferramentas/requisitos-externas.txt
.venv/bin/python ferramentas/externas.py coletar PASTA
.venv/bin/python ferramentas/externas.py conferir PASTA
.venv/bin/python ferramentas/carregar_bancos.py externas mysql PASTA
```

As variáveis de conexão estão no início de `ferramentas/carregar_bancos.py`. O programa não cria servidores nem muda rede ou listas de acesso: quem abre e fecha o acesso é o fundador, fora dele. **Dentro do banco, ele cria o que faltar para a camada:** no MySQL, o esquema; no Oracle, um usuário sem senha, que não consegue entrar e só serve de dono das tabelas, com cota no espaço padrão.

Antes de abrir a conexão, o carregador refaz as contas do pacote recebido: SHA-256, tamanho e licença de cada código, e o manifesto inteiro. Se algo diferir de `manifesto.json`, ele para.

## O que acontece se a carga falhar

MySQL e Oracle confirmam na hora a criação, a troca de nome e a retirada de tabelas, e `rollback` não as desfaz. Por isso as garantias são diferentes:

| Operação | Se falhar |
|---|---|
| Carga normal, com as tabelas já criadas | O conteúdo volta ao que estava, por `rollback` |
| Primeira carga | Podem ficar tabelas vazias ou só parte delas. Não havia dados a perder. Repita com `--recriar` |
| Recriação (`--recriar`), só da camada importada | A camada nova é montada e conferida ao lado, e só então os nomes são trocados. Se algo falhar antes da confirmação, a anterior volta; depois dela, vale a nova, já conferida |
| Queda do processo ou da conexão na recriação | Nada se perde, mas os nomes podem ficar trocados até rodar `carregar_bancos.py recuperar MOTOR`. A próxima carga dessa camada também faz isso, antes de começar |

Durante a recriação, as duas versões ocupam espaço ao mesmo tempo, e há um instante, na troca dos nomes, em que uma consulta pode não encontrar a tabela. No HeatWave, a recriação exige rodar `carregar_bancos.py heatwave` em seguida. Isso não substitui uma cópia de segurança: a perda do próprio banco se resolve com nova coleta e nova carga.

A carga é separada da publicação dos sites. O fluxo `externas.yml` só testa, em bancos descartáveis.

## O que está provado

- **A cada mudança no importador:** coleta nos commits fixos igual ao manifesto; recusa de pacote adulterado ou antigo; duas cargas iguais em MySQL e Oracle; volta ao estado anterior se a carga falhar; recriação interrompida em cada passo, com e sem queda do processo, sem perda; fichas intactas.
- **Não coberto pelo teste:** o Oracle de teste é a edição gratuita em contêiner, não o Autonomous, e o HeatWave só existe na nuvem. A troca de nomes de tabelas já carregadas no HeatWave é permitida pela documentação, mas não foi testada aqui.
- **Carga real de 31/12/2026:** feita com a versão anterior do importador, com conferência de SHA-256. No Autonomous ela rodou uma vez; no MySQL, duas. Aquela versão incluía os conflitantes e errava em alguns arquivos, relacionados em `reclassificados.json`. Também não separava os quatro estados de licença e deixava 11 conceitos sem ano. Os bancos só recebem este formato numa nova carga, com `--recriar`, que refaz apenas a camada importada.
