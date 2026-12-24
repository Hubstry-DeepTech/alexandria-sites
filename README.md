# Alexandria: sites de Programação Comparada

Código e dados dos dois sites Alexandria, da Hubstry Deep Tech.

| Pasta | Site | Escopo |
|---|---|---|
| `sites/geral` | [alexandria.hubstry.dev](https://alexandria.hubstry.dev/) | Linguagens, IDEs, bibliotecas, frameworks, bancos de dados e infraestrutura |
| `sites/dev` | [alexandria-dev.hubstry.dev](https://alexandria-dev.hubstry.dev/) | Somente linguagens de programação |

Os dados de cada site ficam em `linguagens.json`.

## Dados e fontes

- `ano_de_lançamento` vem com `marco_ano`, que diz a que fato o ano se refere, e `fonte_ano`, o link da fonte primária.
- Sem `fonte_ano`, o site mostra "a confirmar em fonte primária". Não preencha a fonte sem abrir a página e encontrar o ano nela.
- `fonte_autor` traz o link que sustenta a autoria das linguagens: a página diz quem criou ou é o texto em que o criador apresenta a linguagem. Sem ela, o site mostra "autoria a confirmar". Nas demais categorias, a autoria ainda não foi conferida.
- A mesma linguagem precisa ter os mesmos dados nos dois sites. O teste confere isso.

## Como publicar

1. Abra um pull request. O GitHub Actions confere os dados, usa as duas páginas num navegador simulado e testa a publicação com uma AWS (Amazon Web Services) de mentira.
2. Faça o merge na `main`. O fluxo guarda a versão que está no ar, publica os dois sites e compara cada arquivo com o repositório.
3. Se o envio ou a comparação falhar, os dois sites voltam sozinhos à versão anterior.

Para desfazer uma mudança já publicada, reverta o commit na `main`.

O acesso do GitHub à AWS não usa senha guardada. Ele foi criado por `infra/aws/criar-acesso-github.sh` e só alcança os arquivos destes dois sites.
