# Alexandria: sites de Programação Comparada

Correções, dados e publicação dos dois sites Alexandria, da Hubstry Deep Tech.

| Site | Escopo |
|---|---|
| [alexandria.hubstry.dev](https://alexandria.hubstry.dev/) | Geral: linguagens, frameworks, bancos de dados, infraestrutura |
| [alexandria-dev.hubstry.dev](https://alexandria-dev.hubstry.dev/) | Somente linguagens de programação |

## Estrutura

- `dados/correcoes.js`: fichas novas e correções, usadas nos dois sites.
- `dados/categorias.js`: oito categorias, subgrupos e fichas de IDEs e bibliotecas do site geral.
- `scripts/corrigir.js`: aplica as correções aos arquivos publicados e aborta se um trecho esperado não existir.
- `scripts/publicar.sh`: roda no AWS CloudShell; faz backup, corrige, verifica, publica e permite desfazer.

O código completo dos sites ainda está só na AWS (Amazon Web Services) e entra em `geral/` e `dev/` depois da primeira publicação.
