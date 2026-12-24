#!/usr/bin/env bash
# Baixa ferramentas de teste para a máquina do GitHub Actions, com versão e SHA-256 fixos. Uso: instalar.sh NOME...
set -euo pipefail
D=/tmp/ferramentas; mkdir -p "$D"; [ -z "${GITHUB_PATH:-}" ] || echo "$D" >> "$GITHUB_PATH"
for n in "$@"; do
  case "$n" in
    tofu) U=opentofu/opentofu/releases/download/v1.13.13/tofu_1.13.13_linux_amd64.zip; H=fd5382d25a14f19fd03c6190407bd1e940492b81cbf72c00a6d0743a0eba7068 ;;
    fake-gcs-server) U=fsouza/fake-gcs-server/releases/download/v1.56.1/fake-gcs-server_1.56.1_Linux_amd64.tar.gz; H=0f2f9f6884417acd5cc27126a9aa237ccc627372a4aa5008b399641de6db9469 ;;
    grype) U=anchore/grype/releases/download/v0.124.0/grype_0.124.0_linux_amd64.tar.gz; H=eac3d7bfde660dcf286c32da3e470e1dd957fe5fe31bf4b32967587b35fb28fe ;;
    *) echo "ferramenta desconhecida: $n"; exit 1 ;;
  esac
  A="$D/$(basename "$U")"; curl -fsSL --retry 3 -o "$A" "https://github.com/$U"
  echo "$H  $A" | sha256sum -c --quiet
  case "$A" in *.zip) unzip -qo "$A" "$n" -d "$D" ;; *) tar -xzf "$A" -C "$D" "$n" ;; esac
done
