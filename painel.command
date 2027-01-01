#!/bin/bash
# Dois cliques no Finder abrem o painel no navegador. Fechar esta janela fecha o painel.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
# Mac novo não tem Python nem Git: o próprio sistema baixa os dois
if [ "$(uname)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then
  xcode-select --install >/dev/null 2>&1
  echo "O Mac vai baixar as ferramentas básicas. Clique em Instalar na janela que abriu. O painel abre sozinho quando terminar."
  until xcode-select -p >/dev/null 2>&1; do sleep 5; done
fi
echo "Deixe esta janela aberta enquanto usa o painel. Fechar a janela fecha o painel."
python3 painel/servidor.py "$@"; r=$?
[ $r = 0 ] || read -r -p "O painel parou. A mensagem acima diz por quê. Enter fecha." _
exit $r
