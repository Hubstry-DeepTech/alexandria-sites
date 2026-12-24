# Etapa 5B: procedimento de provisionamento

Cria os recursos de dados da Alexandria no projeto `hubstry-app` (Google Cloud) e na conta AWS (Amazon Web Services) da Hubstry. **Nada daqui foi executado na etapa 5A.**

## O que será criado

| Onde | Recurso | Nome |
|---|---|---|
| Google Cloud | Bucket do estado do OpenTofu | `hubstry-app-alexandria-estado` |
| Google Cloud | Bucket de dados, com versões | `hubstry-app-alexandria-dados` |
| Google Cloud | Conjunto de dados do BigQuery | `alexandria` |
| Google Cloud | Conta de serviço, sem chave | `alexandria-dados` |
| Google Cloud | Federação de identidade com o GitHub | `alexandria-github` |
| Google Cloud | Papel que só cria e lista jobs | `alexandria_jobs` |
| Google Cloud | Alerta mensal bruto | R$ 30 |
| AWS | Bucket de dados, com versões e sem acesso público | `hubstry-alexandria-dados` |
| AWS | Papel do fluxo de dados | `github-alexandria-dados` |
| AWS | Alerta mensal bruto | US$ 10 |

O OpenTofu é a ferramenta que cria os recursos a partir do código. O "estado" é o registro do que ela criou.

Os alertas avisam; não interrompem gastos. Não há servidor, banco permanente nem serviço ligado o tempo todo.

## Fases

Tudo roda no Cloud Shell do Google, com o repositório clonado na `main`. O fundador só faz duas entradas: a do Google, já aberta no Cloud Shell, e a da AWS, com `aws login --remote`. Esse comando existe a partir da versão 2.32 da ferramenta da AWS. Se o Cloud Shell não a tiver, ela é instalada ali, não no notebook.

| Fase | Comando | Muda algo? | Continua se |
|---|---|---|---|
| 1. Inventário | `bash infra/etapa-5b.sh levantar` | Não | todas as listas responderem |
| 2. Estado | `bash infra/etapa-5b.sh estado` | Cria um bucket | as seis proteções forem confirmadas |
| 3. Planos reais | `bash infra/etapa-5b.sh planejar` | Não | a trava aprovar os dois planos |
| **Aprovação** | o fundador aprova os dois planos, pelo SHA-256 | | |
| 4. Criação | `bash infra/etapa-5b.sh aplicar <sha-gcp> <sha-aws>` | Cria os recursos | o plano for exatamente o aprovado |
| 5. Conferência | `bash infra/etapa-5b.sh conferir` | Não | só houver acréscimos da Alexandria |
| 6. Identidade | variáveis das provas no GitHub, depois `provar-dados.yml` e `dados.yml` com a ação `provas` | Só as variáveis | as recusas e os acessos saírem como esperado |

A fase 2 também depende de autorização.

As provas e o envio de dados têm chaves separadas, em variáveis do repositório que não são segredo:

- **Fase 6, provas:** `ALEXANDRIA_PROVEDOR_GCP`, com o valor mostrado na fase 5, e `ALEXANDRIA_PROVAS=sim`. Nenhum dado é enviado.
- **Etapa 5C, primeira carga:** `ALEXANDRIA_NUVEM=sim`, só depois de nova autorização. A partir daí, cada mudança em `dados/` é publicada sozinha.

## A confirmar com as contas reais

- **APIs do Google.** A fase 1 lista as que estão ativas. São necessárias `bigquery`, `storage`, `iam`, `iamcredentials`, `sts`, `cloudresourcemanager` e `billingbudgets`. Se faltar alguma, a ativação entra no pedido de aprovação, e o inventário inicial é refeito depois dela: basta renomear a pasta `~/.alexandria-5b/antes`.
- **Filtro do alerta na AWS.** A etiqueta `hubstry:alexandria`, com valor `dados`, precisa estar ativa no faturamento. Ela pode levar até 24 horas para aparecer e outras 24 para valer. Até lá, o alerta mostra zero, e isso não significa gasto zero. Ativá-la muda uma configuração da conta e pede autorização própria. A chave é exclusiva da Alexandria. A chave genérica `projeto` não deve ser ativada.
- **Filtro do alerta no Google.** Depois da primeira carga, conferir no relatório de faturamento se o custo aparece com `projeto=alexandria`. Se as consultas não aparecerem com a etiqueta, o alerta cobre só o armazenamento.
- **Moeda.** O alerta de R$ 30 só é aceito se a conta de faturamento for em reais.
- **Registro de consumo.** A ação `provas` confirma que o fluxo não consegue apagá-lo. Se faltar algum arquivo dele, as consultas param até um administrador restaurá-lo pelas versões do bucket, em até 30 dias.
- **BigQuery.** Os testes imitam o serviço. A carga real, na 5C, será a primeira prova do comportamento dele.

## Se algo falhar

- **Antes da fase 4:** só o bucket de estado foi criado. Corrija e repita a fase.
- **No meio da fase 4:** o estado registra o que já existe. Volte a `planejar`; o novo plano traz só o que falta e precisa de nova aprovação.
- **Mudança em recurso já criado:** a trava recusa. É preciso rever o plano e chamar `conferir_plano.py` com `--alterar`.

## Destruição

Não há comando pronto, de propósito. Buckets de dados e conjunto de dados têm `prevent_destroy`, e bucket com conteúdo não é apagado.

1. Desligar o fluxo: apagar as variáveis `ALEXANDRIA_NUVEM` e `ALEXANDRIA_PROVAS`.
2. Abrir um pull request que retira `prevent_destroy`, com o motivo.
3. Gerar `tofu plan -destroy` em cada nuvem e passar por `conferir_plano.py` com `--destruir`, que só aceita os recursos da lista.
4. Com a aprovação do fundador, esvaziar os dois buckets de dados e as tabelas, e aplicar.
5. Rodar `inventario.sh` de novo e conferir que as outras frentes continuam iguais. O bucket de estado sai por último, ou fica.

O GitHub continua com todos os dados; destruir a nuvem não perde nada da Alexandria.
