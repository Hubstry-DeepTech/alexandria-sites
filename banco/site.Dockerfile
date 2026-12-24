# Um site por imagem: docker compose usa geral por padrão; SITE=dev gera o Alexandria Dev
FROM nginxinc/nginx-unprivileged:stable-alpine
ARG SITE=geral
COPY sites/${SITE} /usr/share/nginx/html
