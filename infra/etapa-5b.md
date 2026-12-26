# Etapa 5B: procedimento de provisionamento

Cria os recursos de dados da Alexandria no projeto `innate-gizmo-464917-m6` (Google Cloud) e na conta AWS (Amazon Web Services) da Hubstry. **Nada daqui foi executado ainda.**

O projeto do Google é o que recebe os créditos de startup. A etapa 5A apontava para outro, da conta pessoal, e o roteiro agora recusa qualquer projeto ligado a outra conta de faturamento.

As frentes que já usam esse projeto não são tocadas. O fluxo não vê os dados delas nem os metadados dos seus jobs, e a fase 5 só aceita acréscimos da Alexandria.

## O que será criado

| Onde | Recurso | Nome |
|---|---|---|
| Google Cloud | Bucket do estado do OpenTofu | `innate-gizmo-464917-m6-alexandria-estado` |
| Google Cloud | Bucket de dados, com versões | `innate-gizmo-464917-m6-alexandria-dados` |
| Google Cloud | Conjunto de dados do BigQuery | `alexandria` |
| Google Cloud | Conta de serviço, sem chave | `alexandria-dados` |
| Google Cloud | Federação de identidade com o GitHub | `alexandria-github` |
| Google Cloud | Papel que só cria jobs | `alexandria_jobs` |
| Google Cloud | Alerta mensal bruto | R$ 30 |
| AWS | Bucket de dados, com versões e sem acesso público | `hubstry-alexandria-dados` |
| AWS | Banco no Glue Data Catalog, o catálogo das tabelas | `alexandria` |
| AWS | Grupo de trabalho do Athena, com teto de 1 GB por consulta | `alexandria` |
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

## Etapa 5C: carga e sincronização

1. Rodar `dados.yml` com a ação `publicar`. As duas nuvens recebem, carregam e conferem os dados antes de qualquer troca.
2. Depois da segunda versão, rodar `ativar` com o commit da primeira e, em seguida, com o da segunda. É o ensaio de retorno.
3. Conferir o gasto com a consulta da seção "Gasto real".

**Se a execução cair no meio,** a seguinte conserta antes de fazer qualquer outra coisa. Uma conferência diária também roda sozinha, para o estado incompleto não esperar a próxima mudança nos dados.

| O que a execução encontra | O que faz |
|---|---|
| Diferentes ou ambas atrasadas | O Actions monta o pacote da main e valida antes de ativar; não escolhe por relógio |
| As duas na main | Confere as consultas contra o pacote do GitHub; divergência interrompe e pede revisão |
| Ativação manual | Temporária: a próxima sincronização volta para a main. Para reverter permanentemente, reverta a mudança por PR |
| Falta de conexão ou limite estourado | Para e avisa, sem trocar nada |

## Limites de consumo

| | BigQuery | Athena |
|---|---|---|
| Por consulta | 20 GiB | 1 GB, imposto também pelo grupo de trabalho |
| Por dia | 50 GiB | sem limite próprio |
| Por mês | 500 GiB | 50 GB |

- **Consultas simultâneas:** cada uma reserva o valor máximo antes de começar.
- **Canceladas ou interrompidas:** o programa tenta cancelar se ainda estiver rodando. Usa faturamento do BigQuery ou estimativa conservadora no Athena. Sem prova de envio, em andamento ou sem métrica final, o teto permanece comprometido, inclusive no novo dia e mês. Outras consultas usam a margem restante. Uma métrica final posterior substitui o teto na data UTC da execução. Não há baixa por idade.
- **Margem esgotada:** suspenda novos envios e concilie histórico e vínculos. Consulte os identificadores do último registro. Se a execução existe, recupere sua métrica oficial; não invente um valor. Uma nova passagem do limitador concilia antes de testar saldo. Se necessário, o administrador pode registrar apenas a conciliação com `limitador._atualizar(lambda *_: None)` em contexto de manutenção autorizado. Isso acrescenta uma revisão, sem consulta SQL.
- **Interdição antes do envio:** para reservas com `porta=1` ainda não admitidas, o administrador pode chamar `limitador.impedir_envio(id, motivo)` com referência à decisão. Não há ação no Actions para isso. A mesma criação condicional em `selos/envios/` decide entre interditar e autorizar. Se houve interrupção no meio, repetir com o mesmo motivo. Só a vitória da interdição prova que o cliente não poderá enviar. Mantém o teto no dia e mês da decisão. Se o envio venceu, se o registro é legado ou se não há prova, não liberar; recuperar o histórico do provedor ou manter a margem indisponível. Nunca editar o diário, excluir selos ou restaurar por cima de uma decisão válida.
- **Integridade:** cada gravação de controle tem testemunha em selos/. O Athena associa o identificador devolvido à reserva em controle/execucoes/. Perda simultânea de ambos os prefixos e do histórico não é detectável pelo programa.
- **Respostas do Athena:** elegíveis para expiração após um dia; versões não atuais e uploads incompletos têm regras próprias. Não é remoção instantânea.
- **Versões antigas:** ficam as cinco últimas, a ativa e a anterior. Versões internas têm regras de expiração; soft delete pode prolongar o custo. O inventário de desligamento mede bytes separadamente das cotas de consulta.
- **Tentativa de contorno:** o fluxo não pode mudar o teto, usar outro grupo de trabalho nem apagar ou trocar o registro de consumo.

Quem administra as contas pode consultar por fora do fluxo. No BigQuery, isso não entra no registro.

## Gasto real

No Google, a exportação de faturamento já existe no projeto. O resultado `liquido` precisa ser zero enquanto os créditos cobrirem o gasto. Trocar `TABELA_DE_FATURAMENTO` pelo nome da tabela exportada:

```sql
SELECT service.description AS servico, ROUND(SUM(cost), 4) AS bruto,
  ROUND(SUM(cost) + SUM(IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) AS c), 0)), 4) AS liquido
FROM `TABELA_DE_FATURAMENTO`
WHERE EXISTS (SELECT 1 FROM UNNEST(labels) AS l WHERE l.key = 'projeto' AND l.value = 'alexandria')
  AND usage_start_time >= TIMESTAMP_TRUNC(CURRENT_TIMESTAMP(), MONTH)
GROUP BY servico ORDER BY bruto DESC
```

Na AWS, o mesmo aparece no Cost Explorer, com o filtro pela etiqueta `hubstry:alexandria`.

## Validade

A trava automática de **01/08/2027** permanece. O aviso começa 45 dias antes. Sem renovação, concluir o [desligamento](desligar.md) até **21/07/2027** ou antes, se o prazo da AWS exigir, para cobrir 30 dias completos de retenção antes de 21/08/2027. Não espere a trava automática.

## A confirmar com as contas reais

- **Cobertura dos créditos.** Os saldos já foram informados pelo fundador. Falta ver, na página de créditos da AWS, se S3, Athena e Glue constam como serviços cobertos. Na lista pública de exclusões consultada, nenhum dos três aparece.
- **Primeira prova do Athena.** Os testes conferem o SQL num Trino, o motor em que o Athena se baseia, e o formato dos pedidos. Permissões, catálogo e cobrança só se provam na conta real.

- **APIs do Google.** A fase 1 lista as que estão ativas. São necessárias `bigquery`, `storage`, `iam`, `iamcredentials`, `sts`, `cloudresourcemanager` e `billingbudgets`. Se faltar alguma, a ativação entra no pedido de aprovação, e o inventário inicial é refeito depois dela: basta renomear a pasta `~/.alexandria-5b/antes`.
- **Filtro do alerta na AWS.** A etiqueta `hubstry:alexandria`, com valor `dados`, precisa estar ativa no faturamento. Ela pode levar até 24 horas para aparecer e outras 24 para valer. Até lá, o alerta mostra zero, e isso não significa gasto zero. Ativá-la muda uma configuração da conta e pede autorização própria. A chave é exclusiva da Alexandria. A chave genérica `projeto` não deve ser ativada.
- **Filtro do alerta no Google.** Depois da primeira carga, conferir no relatório de faturamento se o custo aparece com `projeto=alexandria`. Se as consultas não aparecerem com a etiqueta, o alerta cobre só o armazenamento.
- **Moeda.** O alerta de R$ 30 só é aceito se a conta de faturamento for em reais.
- **Registro de consumo.** A ação `provas` usa leituras e testes de permissões. A negativa efetiva de DeleteObject, de UpdateWorkGroup e de exclusão condicional no Google é DEPENDENTE DE HOMOLOGAÇÃO REAL. Lacunas, perda da cauda comprovada ou vínculos incompatíveis interrompem a consulta; restaurar apenas a evidência íntegra pela versão original dentro da retenção. A queda antes do último selo permite completar só essa testemunha se o registro ainda existir.
- **BigQuery.** Os testes imitam o serviço. A carga real, na 5C, será a primeira prova do comportamento dele.

## Se algo falhar

- **Antes da fase 4:** só o bucket de estado foi criado. Corrija e repita a fase.
- **No meio da fase 4:** o estado registra o que já existe. Volte a `planejar`; o novo plano traz só o que falta e precisa de nova aprovação.
- **Mudança em recurso já criado:** a trava recusa. É preciso rever o plano e chamar `conferir_plano.py` com `--alterar`.

## Destruição

Ver [`desligar.md`](desligar.md). O GitHub continua com todos os dados; destruir a nuvem não perde nada da Alexandria.
