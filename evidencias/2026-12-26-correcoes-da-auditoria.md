# Correções da auditoria externa de 26/12/2026

A auditoria independente foi feita com o Perplexity, sobre o commit `cfb418b`. Cada achado foi conferido no código, no navegador ou na fonte oficial antes de virar correção.

| Nº | Problema | Correção | Fonte ou prova |
|---|---|---|---|
| 1 | Condicional de Python e condicional e laço de Bash com erro de sintaxe | Quebras de linha no Python; terminadores e aspas no Bash | [Gramática do Python](https://docs.python.org/3/reference/compound_stmts.html); manual do Bash, [if](https://www.gnu.org/software/bash/manual/html_node/Conditional-Constructs.html) e [for](https://www.gnu.org/software/bash/manual/html_node/Looping-Constructs.html); analisadores das duas linguagens |
| 2 | Memória do Q#: a ficha falava em liberação explícita | Qubits liberados no fim do escopo | [Microsoft](https://learn.microsoft.com/en-us/azure/quantum/user-guide/language/statements/quantummemorymanagement) |
| 3 | Gherkin "compila para" definições de passos | Pickles, o formato que o Cucumber executa | [Repositório oficial](https://github.com/cucumber/gherkin) |
| 4 | GraphQL "compila para" resolvers | Campo retirado: o servidor chama as funções para executar a consulta | [GraphQL](https://www.graphql.org/learn/execution/) |
| 5 | Responsáveis desatualizados em Clojure, Solidity e Salt | Origem e responsável atual: Nubank, Argot Collective e Broadcom | [Clojure](https://clojure.org/dev/dev), [Solidity](https://www.soliditylang.org/about/), [Salt](https://docs.saltproject.io/en/latest/topics/about_salt_project.html) |
| 6 | "Anos conferidos em fonte primária" contava também fontes secundárias | "Anos com fonte indicada", nos três idiomas do geral e no Dev | 9 de 191 anos no geral e 11 de 61 no Dev têm fonte secundária |
| 7 | "Com GC" ignorava Python e PHP | Conta toda ficha que cita GC: de 34 para 36 | Dados publicados |
| 8 | Botão de fechar fora da tela no Dev | Ficha com altura limitada, rolagem interna e botão sempre visível | Medição no Chrome |
| 9 | Esc não fechava a ficha do Dev, e a página passava da largura | Esc, foco e Tab como no geral; título, links, filtros e grade se ajustam | Medição no Chrome |
| 10 | No geral, código comprido fazia a ficha inteira rolar de lado | A rolagem fica só no trecho de código | Medição no Chrome |

"Mantenedora" segue o padrão das outras fichas. Na fonte do Salt, a Broadcom aparece como patrocinadora e gestora oficial.

Durante os testes apareceu mais um defeito, da mesma família do item 8: no geral, a ficha abria na posição em que a anterior tinha parado. Foi corrigido.

## O que não mudou

Todos os anos, marcos e fontes dos anos continuam iguais, assim como a ordem e o número de fichas. As fontes dos itens 2, 3 e 4 ficam registradas aqui, porque o modelo de dados ainda não aceita evidência para memória e alvo de compilação.

## Testes que impedem a volta

- `testes/test_modelo.py`: sintaxe dos 30 trechos em Python e Bash e os valores corrigidos.
- `testes/interface.test.js`: rótulo e contagem dos indicadores; Esc e foco no Dev.
- `testes/larguras.js`: todas as 260 fichas em seis telas, de 320 × 740 a 1366 × 768, inclusive celular deitado.
