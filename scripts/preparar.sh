#!/bin/bash
# Prepara esta máquina para a etapa de edição: instala em estudio/.ferramentas o que o Motion Studio
# usa para gravar cena, transcrever e revisar. Pode rodar de novo: o que já existe é pulado.
#
#   bash scripts/preparar.sh
#
# É a parte do estudio/instalar.sh que esta esteira usa. Fica de fora, de propósito:
#   - ligar skills em ~/.claude/skills (aqui elas são do projeto, em .claude/skills);
#   - nada de voz local: quem fala é o avatar do HeyGen.
set -e
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
for d in "$HOME"/.nvm/versions/node/*/bin; do [ -d "$d" ] && PATH="$PATH:$d"; done
cd -P "$(dirname "$0")/.."; cd estudio; E="$PWD"   # -P: chamado de empresas/<id>/, instala na máquina, não na empresa
ok() { echo "  ok    $1"; }; falta() { echo "  FALTA $1"; FALTOU=1; }
FALTOU=0

echo "Ferramentas do sistema:"
PY=""; for c in python3 python; do "$c" -c "import sys; assert sys.version_info >= (3, 9)" 2>/dev/null && { PY=$c; break; }; done
[ -n "$PY" ] && ok "python ($($PY -V 2>&1))" || falta "python 3.9+ (macOS: brew install python · Linux: apt-get install -y python3 python3-venv)"
command -v node >/dev/null && ok "node ($(node -v))" || falta "node 18+ (macOS: brew install node · Linux: apt-get install -y nodejs npm)"
command -v ffmpeg >/dev/null && ok "ffmpeg" || falta "ffmpeg (macOS: brew install ffmpeg · Linux: apt-get install -y ffmpeg)"
command -v ffprobe >/dev/null && ok "ffprobe" || falta "ffprobe (vem com o ffmpeg)"
[ "$FALTOU" = 1 ] && { echo "Instale o que falta e rode de novo."; exit 1; }

# atalhos que o CLAUDE.md do estúdio usa (vêm no Git; recria se faltarem)
for par in motion-design:skill edicao-video:skill-edicao revisao-video:skill-revisao \
           orquestrador-video:skill-orquestrador direcao-de-arte:skill-arte hierarquia-visual:skill-hierarquia; do
  ln -sfn "skills/${par%%:*}" "${par##*:}"
done

echo "Node (gravação das cenas):"
mkdir -p .ferramentas
[ -f .ferramentas/package.json ] || echo '{"private":true,"dependencies":{"hyperframes":"0.8.140","playwright-core":"^1.63.0","puppeteer-core":"^23.11.1"}}' > .ferramentas/package.json
(cd .ferramentas && npm install --silent --no-audit --no-fund) && ok "hyperframes, playwright-core, puppeteer-core" || falta "pacotes do Node (confira a internet e rode de novo)"
[ -d .ferramentas/node_modules/world-atlas ] || (cd .ferramentas && npm install --silent --no-audit --no-fund d3-geo@3.1.1 topojson-client@3.1.0 world-atlas@2.0.2)

echo "Navegador:"
CHROME_ACHADO="${CHROME:-}"
for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" /usr/bin/google-chrome /usr/bin/chromium /usr/bin/chromium-browser; do
  [ -z "$CHROME_ACHADO" ] && [ -x "$c" ] && CHROME_ACHADO="$c"
done
if [ -z "$CHROME_ACHADO" ]; then
  # máquina sem Chrome (o Claude na nuvem, por exemplo): baixa o Chromium do Playwright dentro de .ferramentas
  echo "  Chrome não encontrado; baixando o Chromium do Playwright…"
  PLAYWRIGHT_BROWSERS_PATH="$E/.ferramentas/navegadores" node .ferramentas/node_modules/playwright-core/cli.js install chromium >/dev/null 2>&1 || true
  CHROME_ACHADO="$(find "$E/.ferramentas/navegadores" -type f \( -name chrome -o -name 'Chromium' -o -name 'Google Chrome for Testing' \) 2>/dev/null | head -1)"
fi
if [ -n "$CHROME_ACHADO" ]; then
  ok "$CHROME_ACHADO"; echo "$CHROME_ACHADO" > .ferramentas/chrome.txt
else
  echo "  FALTA Chrome ou Chromium. Instale um e, se ficar fora do lugar padrão, defina CHROME=/caminho."; FALTOU=1
fi

echo "Python (transcrição e revisão):"
V=.ferramentas/.venv/bin/python
[ -x "$V" ] || $PY -m venv .ferramentas/.venv
# av 19 tirou o metadata_errors que o faster-whisper 1.2 passa ao abrir o áudio: fica abaixo do 17 (mesma trava do instalar.sh)
"$V" -m pip install -q --disable-pip-version-check faster-whisper "av<17" numpy opencv-python-headless pillow && ok "faster-whisper, numpy, opencv, pillow" || falta "pacotes do Python (confira a internet e rode de novo)"

echo "Recorte de pessoa (palavra atrás da cabeça):"
# --no-deps: o mediapipe puxaria outro OpenCV por cima do que já está instalado
MOD=.ferramentas/modelos/selfie_multiclass_256x256.tflite; mkdir -p .ferramentas/modelos
if { "$V" -c "import mediapipe" 2>/dev/null || { "$V" -m pip install -q --disable-pip-version-check absl-py flatbuffers matplotlib sounddevice certifi && "$V" -m pip install -q --disable-pip-version-check --no-deps mediapipe; }; } \
  && { [ -s "$MOD" ] || { curl -sSfL -o "$MOD.parte" https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite && mv "$MOD.parte" "$MOD"; }; }; then ok "mediapipe e modelo"
else echo "  aviso: não instalei; no Palco 3D use cenas \"sobre\" no lugar de \"atras\" (não trava a edição)"; fi

echo "Limpeza de ruído (DeepFilterNet):"
DFV=0.5.6; DFB=.ferramentas/deepfilter/deep-filter
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) DFA=aarch64-apple-darwin ;; Darwin-x86_64) DFA=x86_64-apple-darwin ;;
  Linux-x86_64) DFA=x86_64-unknown-linux-musl ;; Linux-aarch64) DFA=aarch64-unknown-linux-gnu ;; *) DFA= ;;
esac
if [ -x "$DFB" ]; then ok "já instalada"
elif [ -n "$DFA" ] && mkdir -p .ferramentas/deepfilter && curl -sSfL -o "$DFB" "https://github.com/Rikorose/DeepFilterNet/releases/download/v$DFV/deep-filter-$DFV-$DFA" && chmod +x "$DFB"; then ok "instalada"
else rm -f "$DFB"; echo "  aviso: não instalei; os renders saem sem limpeza de ruído (não trava a edição)"; fi

[ "$FALTOU" = 1 ] && { echo "Preparado com pendência (veja FALTA acima)."; exit 1; }
if [ -f .ferramentas/chrome.txt ] && ! grep -q "^/Applications/Google Chrome.app\|^/usr/bin/google-chrome$\|^/usr/bin/chromium$" .ferramentas/chrome.txt; then
  echo "Nesta máquina, rode os gravadores com: CHROME=\"$(cat .ferramentas/chrome.txt)\""
fi
echo "Pronto: a edição pode rodar nesta máquina."
