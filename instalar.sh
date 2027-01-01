#!/bin/bash
# Instala (ou atualiza) a Agency Machine e abre o painel. Cole no Terminal:
#   curl -fsSL https://raw.githubusercontent.com/RafaellFlorindo/agency-machine/main/instalar.sh | bash
# Vai para ~/Agency-Machine. Outro lugar: AGENCY_PASTA=/caminho. Rodar de novo atualiza sem tocar nos seus dados.
instalar_tudo() {
  ORIGEM="${AGENCY_ORIGEM:-https://github.com/RafaellFlorindo/agency-machine.git}"
  PASTA="${AGENCY_PASTA:-$HOME/Agency-Machine}"
  while [ "$PASTA" != "${PASTA%/}" ]; do PASTA="${PASTA%/}"; done   # "/pasta/" e "/pasta" são a mesma
  case "$PASTA" in /?*) ;; *) echo "AGENCY_PASTA precisa ser um caminho completo." >&2; exit 1 ;; esac
  diz() { printf '\n\033[1m%s\033[0m\n' "$*"; }
  morre() { printf '\n%s\n' "$*" >&2; exit 1; }

  case "$(uname)" in
    Darwin)
      if ! xcode-select -p >/dev/null 2>&1; then
        diz "O Mac precisa baixar as ferramentas básicas da Apple"
        echo "Clique em Instalar na janela que abriu. Leva alguns minutos, e isto continua sozinho."
        xcode-select --install >/dev/null 2>&1
        for _ in $(seq 720); do xcode-select -p >/dev/null 2>&1 && break; sleep 5; done
        xcode-select -p >/dev/null 2>&1 || morre "As ferramentas da Apple não terminaram de instalar. Quando terminarem, rode este comando de novo."
      fi ;;
    Linux) for p in git python3; do command -v $p >/dev/null || morre "Falta o $p. Instale e rode de novo."; done ;;
    *) morre "Por enquanto a Agency Machine roda no Mac." ;;
  esac
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || morre "É preciso Python 3.9 ou mais novo. Atualize o macOS e rode de novo."

  if [ -f "$PASTA/scripts/atualizar.py" ] && [ -d "$PASTA/.git" ]; then
    diz "A Agency Machine já está em $PASTA. Procurando versão nova"
    python3 "$PASTA/scripts/atualizar.py" agora || echo "Sigo com a versão que já está aqui."
  else
    if [ -e "$PASTA" ] && [ -n "$(ls -A "$PASTA" 2>/dev/null)" ]; then morre "Já existe uma pasta $PASTA com outra coisa dentro. Mude o nome dela e rode de novo."; fi
    diz "Baixando a Agency Machine para $PASTA"
    PARTE="$PASTA.parte"; rm -rf "$PARTE"   # só ganha o nome certo depois de completa
    git clone -q -o atualizacoes "$ORIGEM" "$PARTE" || morre "Não consegui baixar. Confira a internet e rode de novo."
    # daqui só se recebe: o que você fizer fica neste computador
    git -C "$PARTE" config remote.atualizacoes.pushurl so-recebe
    git -C "$PARTE" branch -q --unset-upstream
    python3 "$PARTE/scripts/atualizar.py" zerar || morre "A instalação não terminou. Rode de novo."
    rmdir "$PASTA" 2>/dev/null; mv "$PARTE" "$PASTA" || morre "Não consegui criar a pasta $PASTA."
  fi

  if [ "$(uname)" = Darwin ] && [ -z "$AGENCY_SEM_ABRIR" ]; then
    ATALHO="$HOME/Desktop/Agency Machine.command"
    printf '#!/bin/bash\nexec bash %q\n' "$PASTA/painel.command" > "$ATALHO" 2>/dev/null && chmod +x "$ATALHO" \
      && echo "Da próxima vez, dois cliques em \"Agency Machine\" na Mesa."
  fi
  diz "Pronto. O painel abre no navegador"
  [ -n "$AGENCY_SEM_ABRIR" ] && return 0
  if [ "$(uname)" = Darwin ]; then open "$PASTA/painel.command"; else exec python3 "$PASTA/painel/servidor.py" < /dev/null; fi
}
instalar_tudo   # tudo numa função: se o download parar no meio, nada roda pela metade
