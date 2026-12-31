#!/bin/bash
# Dois cliques no Finder abrem o painel no navegador. Fechar esta janela fecha o painel.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
# Mac novo não tem Python nem Git: o próprio sistema baixa os dois
if [ "$(uname)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then
  xcode-select --install; echo "O Mac vai baixar as ferramentas básicas. Aceite na janela que abriu e, quando terminar, abra o painel de novo."; read -r -p "Enter fecha." _; exit 1
fi
 exec python3 painel/servidor.py "$@"
