# Alexandria: segurança da publicação

**Data:** 24/12/2026
**Situação:** ciclo encerrado. Os quatro critérios foram atendidos.

| Critério | Resultado | Seção |
|---|---|---|
| Publicação íntegra, com volta automática à versão anterior | Aprovado em produção | 1 |
| Acesso à AWS restrito ao fluxo de publicação | Em vigor, com prova negativa e positiva | 2 |
| Proteção da `main` | Ativa | 3 |
| Evidências guardadas no repositório | Este arquivo | |

Os horários estão em UTC (Tempo Universal Coordenado).

## 1. Teste real de volta à versão anterior

**Auditoria externa:** aprovado pelo ChatGPT em 24/12/2026, com base nestas evidências.

### 1.1 Integração

| Item | Valor |
|---|---|
| Commit auditado | `7397bf74ffb5dfb928c459735a4a3528452334ab` |
| Merge na main | `5e1de835cd08ed86eea486c4952b75f8b5766910` |
| Publicação | [51587996798](https://github.com/Hubstry-DeepTech/alexandria-sites/actions/runs/51587996798), com sucesso; sites iguais ao repositório |
| Teste do banco | [51587996839](https://github.com/Hubstry-DeepTech/alexandria-sites/actions/runs/51587996839), com sucesso |

### 1.2 Execução do teste

Execução: [51588309440](https://github.com/Hubstry-DeepTech/alexandria-sites/actions/runs/51588309440). Horários em UTC (Tempo Universal Coordenado).

| Horário | Passo | Resultado |
|---|---|---|
| 12:48:40 | Guardar e conferir os seis arquivos no ar | Iguais ao repositório |
| 12:48:43 a 12:48:45 | Salvar a cópia no GitHub | Concluído antes de o fluxo entrar na AWS |
| 12:48:45 a 12:48:46 | Entrar na AWS por OIDC (OpenID Connect) | Concluído |
| 12:48:46 a 12:50:36 | Publicar a marca, falhar e restaurar | Aprovado |
| 12:50:36 | Contingência | Não foi necessária |

- **Marca:** `teste-rollback-51588309440-1798116526`, vista no ar nas duas páginas.
- **Publicação, falha e restauração:** 109 segundos. **Total do teste:** 110 segundos.

Trecho do registro de `publicar.sh`:

```
cmp: EOF on 'sites/geral/index.html' after byte 28052, line 830
A publicação falhou. Voltando os dois sites à versão anterior.
Versão anterior restaurada.
```

A primeira linha é a falha provocada: a cópia baixada tinha dois bytes a mais (um caractere e a quebra de linha) no fim. Até o byte 28052, a página no ar era igual à versão marcada.

### 1.3 SHA-256 dos arquivos no ar, iguais antes e depois

```
715c76731e7abd5307ce86cbd49ed3c7f2bedff75da485e3bb73fbe36e27cc72  geral/linguagens.json
016e749ef8901eb722f8ea88a33b3072223c930bd2a6e8d8f0b062bced4fd77a  geral/app.js
167d86216382255e33284bcd606d0d3921243e2a1f27f6676b923aa462fc1305  geral/index.html
8768912e8b877c230adde12603d9c2be22d1b53fdea263f00444f09c3e716e1d  dev/linguagens.json
f8726224f7af704747717dbebb999b58989538d02b93ab33a418963b784f2dc8  dev/app.js
ee1d51b4b15578333e43bdfeae816aae8026a0d26a350ac96ffb8df61445a2aa  dev/index.html
```

Os seis também são iguais ao repositório. O tipo e o cache informados pelos sites não mudaram.

### 1.4 Operações e custo

| Operação | Prevista | Realizada |
|---|---|---|
| Envios ao S3 | 12 | 12, nenhum com erro |
| Invalidações do CloudFront | 4 | 4 |

**Custo estimado:** até US$ 0,00012 pelos envios, com teto adotado de US$ 0,01 por mil. As invalidações não têm custo enquanto a conta não passar de mil caminhos no mês. É uma estimativa, não uma cobrança apurada, e não inclui a transferência de dados.

**Artefatos, guardados até 23/01/2027.** Depois disso, valem os dados deste arquivo e o commit do merge, que contém os seis arquivos:

- [copia-antes-do-teste](https://github.com/Hubstry-DeepTech/alexandria-sites/actions/runs/51588309440/artifacts/17769765086)
- [teste-rollback](https://github.com/Hubstry-DeepTech/alexandria-sites/actions/runs/51588309440/artifacts/17769287428), com `operacoes.log`, `publicar.log` e `resultado.md`

### 1.5 As dez condições

| Condição | Resultado |
|---|---|
| 1. Commit e SHA-256 antes | Atendida |
| 2. Cópia independente e metadados | Atendida para o conteúdo e os cabeçalhos públicos |
| 3. Marca invisível | Atendida |
| 4. Falha controlada após a publicação | Atendida |
| 5. Restauração automática | Atendida |
| 6. Invalidações concluídas e igualdade byte a byte | Atendida |
| 7. Contingência se falhar | Não acionada; comprovada só em simulação |
| 8. Repositório e sites sincronizados | Atendida |
| 9. Duração, hashes, logs e custo | Atendida |
| 10. Sem mudança de IAM ou OIDC | Atendida |

**Limites.** Foram comparados os cabeçalhos HTTP públicos, não todos os metadados do S3. A contingência não foi exercitada em produção. O teste provocou falha na conferência; falha no envio foi testada só em simulação. Os valores acima vêm do registro da execução; não abri os arquivos ZIP dos artefatos.

## 2. Acesso do GitHub à AWS

O GitHub entra na AWS por OIDC (OpenID Connect), sem senha guardada. Antes, qualquer fluxo da `main` podia assumir o papel `github-alexandria-sites`. Agora, só `publicar.yml` pode. As permissões do papel não mudaram.

| Item | Valor |
|---|---|
| Merge | [Pull request 6](https://github.com/Hubstry-DeepTech/alexandria-sites/pull/6), `f8f195dd28aabc2e4cbe20ecc7d5a3751e7ff62e` |
| Publicação após o merge | [51591653952](https://github.com/Hubstry-DeepTech/alexandria-sites/actions/runs/51591653952), com os sites iguais ao repositório |
| Política anterior | Era a esperada, igual a `infra/aws/confianca-github-anterior.json` |
| Cópia da política anterior | `confianca-github-alexandria-sites-20261224T131243Z-u96N.json`, na pasta pessoal do CloudShell; o conteúdo também está no repositório |
| Validação prévia pela AWS | Sem erro nem alerta de segurança |
| Política nova | `infra/aws/confianca-github.json`, aplicada às 13:12:58 e relida ao final das provas |

| Prova | Execução | Resultado |
|---|---|---|
| Negativa: `provar-restricao.yml`, na `main` | [51592331767](https://github.com/Hubstry-DeepTech/alexandria-sites/actions/runs/51592331767) | `AccessDenied` cinco vezes seguidas |
| Positiva: `publicar.yml`, na `main` | [51592335113](https://github.com/Hubstry-DeepTech/alexandria-sites/actions/runs/51592335113) | Entrou, publicou e conferiu os dois sites |

A volta automática da política não foi necessária e só foi provada em simulação. Os tokens não aparecem nos registros.

Para desfazer, no CloudShell: `bash infra/aws/restringir-acesso-github.sh infra/aws/confianca-github-anterior.json`.

## 3. Proteção da `main`

Regra "Proteger a main", número 30426115, ativa desde 13:18:36. Foi importada de `infra/github/protecao-main.json` e conferida pela API do GitHub.

| Regra | Estado |
|---|---|
| Pull request obrigatório | Ativo, sem exigir aprovação de outra pessoa |
| Testes exigidos | `verificar` e `banco`, do GitHub Actions |
| Envio forçado | Bloqueado |
| Exclusão do ramo | Bloqueada |
| Exceções | Nenhuma, nem para administradores |

Além do arquivo, o GitHub ativou por padrão a opção `require_extra_approval_for_unattributed_changes`.

## 4. Riscos que permanecem

- Quem tem permissão de escrita ainda pode aprovar o próprio pull request e, por ele, mudar `publicar.yml`. Os testes reduzem esse risco, mas não o eliminam.
- Um administrador pode desativar a regra. Isso é intencional, para emergências, e deve ser registrado.
- A contingência do teste e a volta automática da política foram provadas só em simulação.
