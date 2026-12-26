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
| 3. Esvaziar | `bash infra/desligar.sh esvaziar <nuvem> APAGAR-DADOS-ALEXANDRIA` | **apaga sem volta** os dados e as versões |
| 4. Planejar | `bash infra/desligar.sh planejar <nuvem>` | não; mostra a lista e o SHA-256 |
| **Aprovação** | o fundador aprova o plano, pelo SHA-256 | |
| 5. Remover | `bash infra/desligar.sh destruir <nuvem> <sha>` | remove os recursos |
| 6. Estado | `bash infra/desligar.sh estado APAGAR-ESTADO-ALEXANDRIA` | apaga o último bucket, depois das duas nuvens |

Se só o Google for desligado, o estado da AWS ainda mora lá. Nesse caso, **não** fazer o passo 6: o bucket de estado tem poucos KB. Mudar o estado de lugar pede um pull request próprio.

Depois, rodar `bash infra/inventario.sh <pasta>` e comparar com o inventário anterior, para mostrar que as outras frentes continuam iguais. No mês seguinte, conferir que o gasto etiquetado é zero.

O Google guarda por alguns dias o que se apaga e cobra por isso. O passo 3 desliga essa proteção antes de apagar, para nada continuar sendo cobrado.
