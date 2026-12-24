# Vulnerabilidades sem correção na imagem de Python

Registro de 24/12/2026, feito antes de qualquer execução com acesso às nuvens. A busca usa o Grype 0.124.0, no fluxo `vulnerabilidades.yml`.

## O que foi encontrado

As duas falhas críticas estão no componente `perl-base` 5.40.1-6+deb13u1, que faz parte do sistema Debian da imagem. Nenhuma tem versão corrigida no Debian.

| Identificador | Componente | O que permite | Condição para ser explorada |
|---|---|---|---|
| [CVE-2026-151128](https://security-tracker.debian.org/tracker/CVE-2026-151128) | Módulo Perl `Module::Load` | Executar código | Um programa Perl passar nomes controlados pelo atacante a `load_remote` ou `autoload_remote` |
| [CVE-2026-151129](https://security-tracker.debian.org/tracker/CVE-2026-151129) | Módulo Perl `Module::Load` | Carregar arquivo de fora das pastas previstas | O atacante controlar o nome do módulo e também gravar um arquivo no caminho |

A imagem tem ainda 64 registros graves sem correção do fabricante. Eles não foram analisados um a um.

## Aplicabilidade

**Não aplicáveis ao fluxo atual.** Os programas da Alexandria executados na imagem são em Python, não chamam Perl e não recebem dados de visitantes. A entrada são os arquivos do próprio repositório.

## Exposição a credenciais

**A imagem não recebe credencial de nuvem.** No fluxo `dados.yml`, o trabalho `pacote` usa a imagem e não tem permissão para pedir identidade (`id-token`). Os trabalhos `provas` e `nuvens`, que entram nas nuvens, rodam no Python da máquina do GitHub, sem essa imagem. Eles recebem só o pacote Parquet, conferido pelo SHA-256 do manifesto.

O manifesto nasce no mesmo trabalho que o pacote. Por isso, a conferência detecta alteração no caminho, mas não uma imagem comprometida que gerasse dados errados com manifesto coerente. O dano possível seria nos dados analíticos, não nas credenciais nem nos sites.

## Medidas compensatórias

- Contêiner sem privilégios, com o repositório montado só para leitura e rede interna, sem saída para a internet.
- Bibliotecas Python com versão e SHA-256 fixos, instaladas antes de o fluxo receber credenciais.
- Credenciais temporárias, restritas aos recursos da Alexandria.
- Busca semanal e a cada mudança nas imagens.

## Quando reavaliar

- Se o Debian publicar a correção. O teste passa a reprovar sozinho a partir desse momento.
- Se algum programa em Perl entrar no fluxo, ou se a imagem passar a receber credencial ou dado externo.
- Se surgir nova falha crítica.
- No máximo antes da primeira carga real, na etapa 5C.
