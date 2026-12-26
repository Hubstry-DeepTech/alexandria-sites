# Desligar a Alexandria nas nuvens

Os sites não dependem destes recursos e continuam no ar. O GitHub guarda todos os dados.

## Parar, sem apagar

Retirar as variáveis `ALEXANDRIA_NUVEM` e `ALEXANDRIA_PROVAS` do repositório, com autorização. Aguardar jobs já iniciados. Ainda pode haver armazenamento faturável.

## Eliminar o custo que sobra

Necessário se os créditos não forem renovados. O armazenamento continuaria sendo cobrado, agora no cartão.

| Nuvem | Crédito vence em | Terminar até |
|---|---|---|
| Google Cloud | 21/08/2027 | 21/07/2027, com pelo menos 30 dias completos de antecedência |
| AWS | conforme a página de créditos da conta | pelo menos 30 dias completos antes, sem ultrapassar o prazo do estado compartilhado |

Usar o primeiro prazo aplicável às duas nuvens e ao estado. Iniciar a preparação antes: as datas são para concluir a remoção, não para começar. A trava automática de 01/08/2027 não substitui o desligamento antecipado. Objetos já em soft delete permanecem até a data individual de expiração.

Roda no Cloud Shell, com as entradas nas duas nuvens, e **só com autorização do fundador**. A nuvem é `gcp` ou `aws`, uma de cada vez.

| Passo | Comando | Muda algo? |
|---|---|---|
| 1. Parar | retirar as duas variáveis do repositório | para o fluxo |
| 2. Ver | `bash infra/desligar.sh mostrar <nuvem>` | leitura inicial com todos os recursos presentes; em retomada ir ao passo 3 |
| 3. Planejar | `bash infra/desligar.sh planejar <nuvem>` | lista o plano e o inventário, sem apagar |
| **Aprovação** | revisar plano, objetos, versões, tabelas, histórico e SHA-256 composto | não |
| 4. Remover | `bash infra/desligar.sh destruir <nuvem> <sha>` | se houver workgroup, remove **só o grupo e histórico** e exige repetir 3 e 4 com outra aprovação; nos demais casos esvazia a lista e aplica o plano |
| 5. Planejar estado | `bash infra/desligar.sh planejar-estado` | exige os dois estados vazios; revisar e aprovar outro SHA-256 |
| 6. Estado | `bash infra/desligar.sh estado <sha-do-estado>` | remove as gerações aprovadas e o bucket vazio |

Antes de planejar, aguarde todos os jobs terminarem, suspenda outros escritores e mantenha a janela exclusiva até a conferência final. Abra também o plano legível em `~/.alexandria-5b/fim-<nuvem>/saida.txt`. O resumo vincula lista, commit, identificador da rodada e plano local. O SHA não autentica a pessoa: a aprovação é externa. Não executar duas rodadas em paralelo.

**Se houver interrupção:** descarte o SHA consumido, mesmo se a lista não mudou. Recomece em 3 (ou 5 para o estado). O plano atualizado determina quais recursos ainda exigem inventário; falhas de acesso não equivalem a listas vazias. Não aplicar diretamente um plano antigo. Se o grupo ainda aparecer no plano e a leitura falhar, parar e conferir a atualização de estado. A remoção não é transacional. Se a última resposta se perder, confirmar a ausência do bucket por inventário autorizado, sem repetir a exclusão nem interpretar 403 como ausência.

Se só o Google for desligado, o estado da AWS ainda mora lá. Nesse caso, **não** fazer o passo 6: o bucket de estado tem poucos KB. Mudar o estado de lugar pede um pull request próprio.

Depois, rodar `bash infra/inventario.sh <pasta>` e comparar com o inventário anterior, para mostrar que as outras frentes continuam iguais. No mês seguinte, conferir que o gasto etiquetado é zero.

O passo de remoção desliga soft delete e espera 31 segundos antes das exclusões. Isso não libera objetos já retidos. Verifique a expiração dos anteriores, inclusive no bucket de estado (30 dias), e antecipe a janela se necessário. O inventário mede versões visíveis, não é fatura; os subconjuntos de resultados e versões antigas podem se sobrepor. Verifique separadamente uploads incompletos, retenções e faturamento. A última operação usa [buckets delete](https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/delete) para [remover só o bucket vazio](https://cloud.google.com/storage/docs/deleting-buckets), nunca uma exclusão recursiva.
