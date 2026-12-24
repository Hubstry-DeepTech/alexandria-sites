# Um site por imagem: docker compose usa geral por padrão; SITE=dev gera o Alexandria Dev
FROM nginxinc/nginx-unprivileged:stable-alpine@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03
# A imagem oficial demora a incorporar correções de segurança; elas entram aqui, na montagem.
# Ela também fixa a versão exata do nginx: o sed solta essa trava.
USER root
RUN wget -qO /etc/apk/keys/nginx_signing.rsa.pub https://nginx.org/keys/nginx_signing.rsa.pub \
  && echo "ff7cf138acc09f2a5029300ab713fe6a1440605fca72e2bab76a4da9206fec87  /etc/apk/keys/nginx_signing.rsa.pub" | sha256sum -c - \
  && sed -i 's/^\(nginx[^=]*\)=.*/\1/' /etc/apk/world \
  && apk upgrade --no-cache -X "https://nginx.org/packages/alpine/v$(grep -oE '^[0-9]+\.[0-9]+' /etc/alpine-release)/main"
USER 101
ARG SITE=geral
COPY sites/${SITE} /usr/share/nginx/html
