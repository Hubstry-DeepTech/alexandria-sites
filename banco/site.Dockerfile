# Um site por imagem: docker compose usa geral por padrão; SITE=dev gera o Alexandria Dev
FROM nginxinc/nginx-unprivileged:stable-alpine@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03
# A imagem oficial demora a incorporar correções de segurança; elas entram aqui, na montagem
USER root
RUN apk upgrade --no-cache
USER 101
ARG SITE=geral
COPY sites/${SITE} /usr/share/nginx/html
