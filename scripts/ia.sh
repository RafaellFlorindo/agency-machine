#!/bin/bash
# As três IAs que tocam a máquina, num comando só. O painel chama este script; no terminal também funciona.
#   bash scripts/ia.sh abrir    claude|chatgpt|antigravity ["pedido"]   abre a IA nesta pasta (instala e pede login, se faltar)
#   bash scripts/ia.sh instalar claude|chatgpt|antigravity              baixa pelo instalador oficial e faz o login
#   bash scripts/ia.sh heygen   claude|chatgpt|antigravity              liga a sua conta do HeyGen nessa IA
#   bash scripts/ia.sh ferramentas                                      ffmpeg, Node, Chrome e o estúdio de edição
#   bash scripts/ia.sh tudo     claude|chatgpt|antigravity              tudo acima, em ordem, pulando o que já existe
cd "$(dirname "$0")/.." || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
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
  tem "$bin" || instalar
  diz "Ligando o HeyGen no $nome"
  case "$ia" in
    claude)
      if claude mcp get "claude.ai HeyGen" 2>/dev/null | grep -q Connected; then echo "Já está ligado pelo conector da sua conta do Claude."; return; fi
      claude mcp get heygen >/dev/null 2>&1 || claude mcp add --scope user --transport http heygen "$HEYGEN/"
      echo "Falta autorizar: vai abrir o Claude. Digite /mcp, escolha heygen e Authenticate. Depois feche com /exit."
      [ "$acao" = tudo ] || exec claude ;;
    chatgpt)
      codex mcp get heygen >/dev/null 2>&1 || codex mcp add heygen --url "$HEYGEN"
      codex mcp list --json 2>/dev/null | python3 -c 'import json,sys; sys.exit(0 if any(x["name"]=="heygen" and x.get("auth_status") not in ("not_logged_in","unsupported",None) for x in json.load(sys.stdin)) else 1)' && { echo "Já está ligado."; return; }
      codex mcp login heygen ;;
    antigravity)
      agy mcp list 2>/dev/null | grep -qi heygen || agy mcp add --type http heygen "$HEYGEN"
      echo "Falta autorizar: vai abrir o Antigravity. Digite /mcp, escolha heygen e Authenticate. Depois feche com /exit."
      [ "$acao" = tudo ] || exec agy ;;
  esac
}

ferramentas() {
  if [ "$(uname)" = Darwin ]; then
    falta=""; tem ffmpeg || falta="$falta ffmpeg"; tem node || falta="$falta node"
    [ -d "/Applications/Google Chrome.app" ] || falta="$falta --cask=google-chrome"
    if [ -n "$falta" ]; then
      if ! tem brew; then
        diz "Instalando o Homebrew, que baixa o resto (pede a senha do Mac)"
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" || morre "O Homebrew não terminou de instalar."
        hash -r; tem brew || morre "O Homebrew instalou, mas não foi achado. Abra outro terminal e rode de novo."
      fi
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
  tudo) instalar; ferramentas || morre "As ferramentas de edição não terminaram. O resto já funciona; rode de novo para tentar outra vez."; heygen ;;
  abrir)
    { tem "$bin" && logada; } || instalar
    # cada uma pergunta antes do que sai do combinado; nenhuma roda sem freio
    case "$ia" in
      claude) if [ -n "$pedido" ]; then exec claude "$pedido"; else exec claude; fi ;;
      chatgpt) if [ -n "$pedido" ]; then exec codex --sandbox workspace-write --ask-for-approval on-request "$pedido"; else exec codex --sandbox workspace-write --ask-for-approval on-request; fi ;;
      antigravity) if [ -n "$pedido" ]; then exec agy --settings .agents/settings.json --mode accept-edits --prompt-interactive "$pedido"; else exec agy --settings .agents/settings.json --mode accept-edits; fi ;;
    esac ;;
  *) sed -n '2,8p' "$0"; exit 1 ;;
esac
r=$?
[ $r = 0 ] && diz "Pronto. Pode fechar esta janela e voltar ao painel."
exit $r
