# Alexandria: sites de Programação Comparada

Código e dados dos dois sites Alexandria, da Hubstry Deep Tech.

| Pasta | Site | Escopo |
|---|---|---|
| `sites/geral` | [alexandria.hubstry.dev](https://alexandria.hubstry.dev/) | Linguagens, IDEs, bibliotecas, frameworks, bancos de dados e infraestrutura |
| `sites/dev` | [alexandria-dev.hubstry.dev](https://alexandria-dev.hubstry.dev/) | Somente linguagens de programação |

Os dados de cada site ficam em `linguagens.json`.

## Como publicar

1. Abra um pull request. O GitHub Actions roda `testes/verificar.js`.
2. Faça o merge na `main`. Os dois sites são atualizados na AWS (Amazon Web Services), e o fluxo confere se o que está no ar é igual ao repositório.

Para desfazer, reverta o commit na `main`.

O acesso do GitHub à AWS não usa senha guardada. Ele foi criado por `infra/aws/criar-acesso-github.sh` e só alcança os arquivos destes dois sites.
