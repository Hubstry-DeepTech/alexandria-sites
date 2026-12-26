# Desligar a Alexandria nas nuvens

Os sites não dependem destes recursos e continuam no ar. O GitHub guarda todos os dados.

## Parar, sem apagar

Retirar as variáveis `ALEXANDRIA_NUVEM` e `ALEXANDRIA_PROVAS` do repositório. O fluxo não roda mais. Sobra só o armazenamento, de centavos por mês.

## Eliminar o custo que sobra

Necessário se os créditos não forem renovados. O armazenamento continuaria sendo cobrado, agora no cartão.

| Nuvem | Crédito vence em | Terminar até |
|---|---|---|
| Google Cloud | 21/08/2027 | 10/08/2027 |
| AWS | conforme a página de créditos da conta | 20 dias antes |

Roda no Cloud Shell, com as entradas nas duas nuvens, e **só com autorização do fundador**. A nuvem é `gcp` ou `aws`, uma de cada vez.

| Passo | Comando | Muda algo? |
|---|---|---|
| 1. Parar | retirar as duas variáveis do repositório | para o fluxo |
| 2. Ver | `bash infra/desligar.sh mostrar <nuvem>` | não |
| 3. Planejar | `bash infra/desligar.sh planejar <nuvem>` | lista o plano e o inventário, sem apagar |
| **Aprovação** | revisar plano, objetos, versões, tabelas, histórico e SHA-256 composto | não |
| 4. Remover | `bash infra/desligar.sh destruir <nuvem> <sha>` | confere de novo, esvazia só a lista e aplica o plano |
| 5. Planejar estado | `bash infra/desligar.sh planejar-estado` | exige os dois estados vazios; revisar e aprovar outro SHA-256 |
| 6. Estado | `bash infra/desligar.sh estado <sha-do-estado>` | remove as gerações aprovadas e o bucket vazio |

Antes de planejar, aguarde todos os jobs terminarem, suspenda outros escritores e mantenha a janela exclusiva até a conferência final. Abra também o plano legível em `~/.alexandria-5b/fim-<nuvem>/saida.txt`. O resumo vincula lista, commit e plano local. Mudança de inventário exige nova aprovação. O SHA não autentica a pessoa: a aprovação é externa. A operação não é transacional; em falha parcial, interrompa, confira o estado e solicite nova revisão, sem forçar remoções. Não reutilize o plano se o grupo já foi excluído.

Se só o Google for desligado, o estado da AWS ainda mora lá. Nesse caso, **não** fazer o passo 6: o bucket de estado tem poucos KB. Mudar o estado de lugar pede um pull request próprio.

Depois, rodar `bash infra/inventario.sh <pasta>` e comparar com o inventário anterior, para mostrar que as outras frentes continuam iguais. No mês seguinte, conferir que o gasto etiquetado é zero.

O passo de remoção desliga soft delete e espera 31 segundos antes das exclusões. Isso não libera objetos já retidos. Verifique a expiração dos anteriores, inclusive no bucket de estado (30 dias), e antecipe a janela se necessário. O inventário mede versões visíveis, não é fatura; os subconjuntos de resultados e versões antigas podem se sobrepor. Verifique separadamente uploads incompletos, retenções e faturamento.
