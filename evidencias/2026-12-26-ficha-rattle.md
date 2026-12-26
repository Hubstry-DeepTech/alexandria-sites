# Ficha da Rattle

Linguagem publicada pela Anthropic em 17/12/2026. A ficha foi escrita a partir do [repositório oficial](https://github.com/anthropics/rattle), no commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`.

| Campo | Valor | Fonte no repositório |
|---|---|---|
| Data | 17/12/2026, publicação do código | Commit "Initial release", o único do histórico em 26/12/2026 |
| Autoria | Equipe da Anthropic | `README.md`, licença |
| Propósito | Programação de sistemas com verificação formal da MIR (representação intermediária do compilador) até o executável; prévia de pesquisa. A tradução do código-fonte para a MIR é aceita sem prova | `README.md`, abertura, visão geral e considerações de segurança |
| Memória | Ownership e tipos lineares | `rattle/docs/GUIDE.md`, "Types are linear unless they implement Drop" |
| Compila para | Código de máquina x86-64 | `README.md`, visão geral |
| Plataforma | Linux x86-64 | `rattle/README.md`, "Limitations" |
| Exemplo e condicional | Função `max` | `rattle/docs/GUIDE.md`, "Contracts" |
| Repetição | `for` sobre uma lista | `rattle/docs/REFERENCE.md`, exemplo `count_above` |
| Bibliotecas | `core`, `alloc`, `std` | `rattle/README.md`, "Layout" |

O histórico do Git traz Sujay Jayakar como autor do commit inicial. Isso não comprova a autoria da linguagem, por isso a ficha cita a equipe.

A classificação em "Sistemas e baixo nível" é editorial: o README a descreve como linguagem para programação de sistemas. O assistente de provas AnTT, publicado junto, não ganhou ficha própria.

O exemplo foi copiado da documentação oficial e não foi compilado aqui, porque montar o compilador leva de quatro a seis horas em 12 núcleos.
