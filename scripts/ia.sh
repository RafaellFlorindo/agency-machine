#!/bin/bash
# As três IAs que tocam a máquina, num comando só. O painel chama este script; no terminal também funciona.
#   bash scripts/ia.sh abrir    claude|chatgpt|antigravity ["pedido"]   abre a IA nesta pasta (instala e pede login, se faltar)
#   bash scripts/ia.sh instalar claude|chatgpt|antigravity              baixa pelo instalador oficial e faz o login
#   bash scripts/ia.sh heygen   claude                                  liga a sua conta do HeyGen (só o Claude gera avatar)
#   bash scripts/ia.sh ferramentas                                      ffmpeg, Node, Chrome e o estúdio de edição
#   bash scripts/ia.sh tudo     claude [chatgpt] [antigravity]          tudo acima, em ordem, pulando o que já existe
cd "$(dirname "$0")/.." || exit 1
# dentro de empresas/<id>/ tudo trabalha com os dados dessa empresa, e cada IA só ganha as pastas compartilhadas
outra=""
if [ -f .empresa ]; then outra="$PWD"; export AGENCY_RAIZ="$PWD"
elif [ -n "$AGENCY_RAIZ" ] && [ -f "$AGENCY_RAIZ/.empresa" ]; then unset AGENCY_RAIZ; fi   # chamado de uma sessão de outra empresa
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
for d in "$HOME"/.nvm/versions/node/*/bin; do [ -d "$d" ] && PATH="$PATH:$d"; done   # Node instalado pelo nvm
HEYGEN="https://mcp.heygen.com/mcp/v1"
acao="$1"; ia="$2"; pedido="$3"
diz() { printf '\n\033[1m%s\033[0m\n' "$*"; }
morre() { printf '\n%s\n' "$*" >&2; exit 1; }
tem() { command -v "$1" >/dev/null 2>&1; }

case "$ia" in
  claude) bin=claude; nome="Claude"; url="https://claude.ai/install.sh"; sh=bash ;;
  chatgpt) bin=codex; nome="ChatGPT (Codex)"; url="https://chatgpt.com/codex/install.sh"; sh=sh ;;
  antigravity) bin=agy; nome="Antigravity"; url="https://antigravity.google/cli/install.sh"; sh=bash ;;
  "") [ "$acao" = ferramentas ] || { sed -n '2,8p' "$0"; exit 1; } ;;
  *) morre "IA desconhecida: $ia. Use claude, chatgpt ou antigravity." ;;
esac

logada() {
  case "$ia" in
    claude) claude auth status >/dev/null 2>&1 ;;
    chatgpt) codex login status >/dev/null 2>&1 ;;
    antigravity) agy login --status >/dev/null 2>&1 ;;
  esac
}

instalar() {
  if ! tem "$bin"; then
    diz "Baixando $nome pelo instalador oficial ($url)"
    t="$(mktemp)"; curl -fsSL "$url" -o "$t" || { rm -f "$t"; morre "Não consegui baixar o instalador. Confira a internet e tente de novo."; }
    "$sh" "$t"; r=$?; rm -f "$t"; hash -r
    [ $r = 0 ] && tem "$bin" || morre "A instalação do $nome não terminou. Veja a mensagem acima."
  fi
  if [ -z "$IA_SEM_LOGIN" ] && ! logada; then   # IA_SEM_LOGIN: só para testar a instalação
    diz "Entre na sua conta do $nome (abre o navegador)"
    case "$ia" in claude) claude auth login ;; chatgpt) codex login ;; antigravity) agy login ;; esac
    logada || morre "O login do $nome não terminou. Rode de novo quando puder."
  fi
  diz "$nome pronto."
}

heygen() {
  [ "$ia" = claude ] || morre "O HeyGen fica só no Claude: é ele que gera o avatar e edita."
  { tem "$bin" && logada; } || instalar
  diz "Ligando o HeyGen no $nome"
  case "$ia" in
    claude)
      if claude mcp get "claude.ai HeyGen" 2>/dev/null | grep -q Connected; then echo "Já está ligado pelo conector da sua conta do Claude."; return; fi
      claude mcp get heygen >/dev/null 2>&1 || claude mcp add --scope user --transport http heygen "$HEYGEN/"
      claude mcp get heygen 2>/dev/null | grep -q Connected && { echo "Já está ligado."; return; }
      echo "Falta autorizar: o navegador abre na página do HeyGen. Entre e autorize."
      claude mcp login heygen
      claude mcp get heygen 2>/dev/null | grep -q Connected || morre "O HeyGen não ficou ligado. Rode de novo, ou ligue em claude.ai, Ajustes, Conectores. O resto já funciona." ;;
  esac
}

ferramentas() {
  if [ "$(uname)" = Darwin ]; then
    falta=""; tem ffmpeg || falta="$falta ffmpeg"; tem node || falta="$falta node"
    [ -d "/Applications/Google Chrome.app" ] || falta="$falta --cask=google-chrome"
    if [ -n "$falta" ]; then
      if ! tem brew; then
        diz "Instalando o Homebrew, que baixa o resto"
        # só quem é administrador instala. A senha vem antes, em português, para o instalador seguir sem perguntas em inglês
        id -Gn | tr ' ' '\n' | grep -qx admin || morre "Este usuário do Mac não é administrador. Peça a quem é para rodar isto uma vez, ou entre com a conta dele."
        echo "Digite a senha do Mac e aperte Enter. Ela não aparece enquanto você digita."
        sudo -v || morre "Sem a senha do Mac não dá para instalar. Tente de novo."
        t="$(mktemp)"; curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh -o "$t" || { rm -f "$t"; morre "Não consegui baixar o Homebrew. Confira a internet e tente de novo."; }
        NONINTERACTIVE=1 /bin/bash "$t"; r=$?; rm -f "$t"; [ $r = 0 ] || morre "O Homebrew não terminou de instalar."
        hash -r; tem brew || morre "O Homebrew instalou, mas não foi achado. Abra outro terminal e rode de novo."
      fi
      export HOMEBREW_NO_ASK=1 HOMEBREW_NO_ENV_HINTS=1   # sem isto o Homebrew para e pergunta "y/n"
      for p in $falta; do
        diz "Instalando ${p#--cask=}"
        case "$p" in --cask=*) brew install --cask "${p#--cask=}" ;; *) brew install "$p" ;; esac || morre "Não consegui instalar ${p#--cask=}."
      done
    fi
  fi
  diz "Estúdio de edição"; bash scripts/preparar.sh
}

case "$acao" in
  instalar) instalar ;;
  heygen) heygen ;;
  ferramentas) ferramentas ;;
  tudo)   # cada parte roda à parte: uma que falha não impede as outras, e o aviso do fim diz o que faltou
    pendente=""; shift
    for x in "$@"; do IA_NO_MEIO=1 bash scripts/ia.sh instalar "$x" || pendente="$pendente, $x"; done
    (ferramentas) || pendente="$pendente, ferramentas de edição"
    [ "$ia" != claude ] || ! tem claude || ! logada || (heygen) || pendente="$pendente, HeyGen"
    [ -z "$pendente" ] || morre "Faltou: ${pendente#, }. O resto já funciona. Veja a mensagem acima e clique de novo em Instalar o que falta." ;;
  abrir)
    { tem "$bin" && logada; } || instalar
    export AGENCY_IA="$ia"   # o maquina.py usa para não deixar uma IA fazer a etapa de outra
    mais=()
    if [ -n "$outra" ]; then
      python3 scripts/empresas.py arrumar || morre "Não consegui preparar a pasta desta empresa."
      R="$(cd -P scripts/.. && pwd)"
      case "$ia" in
        claude) mais=(--add-dir "$R/estudio" "$R/agentes" "$R/equipe" "$R/estilos" "$R/scripts" "$R/painel" "$R/.claude") ;;
        *) for d in estudio agentes equipe estilos scripts painel .claude; do mais+=(--add-dir "$R/$d"); done ;;
      esac
    fi
    # cada uma pergunta antes do que sai do combinado; nenhuma roda sem freio
    case "$ia" in
      claude) exec claude ${pedido:+"$pedido"} "${mais[@]+"${mais[@]}"}" ;;
      chatgpt) exec codex --sandbox workspace-write --ask-for-approval on-request "${mais[@]+"${mais[@]}"}" ${pedido:+"$pedido"} ;;
      antigravity) exec agy --settings .agents/settings.json --mode accept-edits "${mais[@]+"${mais[@]}"}" ${pedido:+--prompt-interactive "$pedido"} ;;
    esac ;;
  *) sed -n '2,8p' "$0"; exit 1 ;;
esac
r=$?
[ $r = 0 ] && [ -z "$IA_NO_MEIO" ] && diz "Pronto. Pode fechar esta janela e voltar ao painel."
exit $r
