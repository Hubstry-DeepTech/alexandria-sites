FROM postgres:17-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325
# A imagem oficial demora a incorporar correções de segurança; elas entram aqui, na montagem
RUN apk upgrade --no-cache
