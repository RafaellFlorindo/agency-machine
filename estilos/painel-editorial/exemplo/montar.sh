#!/bin/bash
# Remonta o reel de exemplo do Painel Editorial (35 s) com um apresentador de mentira.
#   bash estilos/painel-editorial/exemplo/montar.sh     → exemplo/exemplo-final.mp4
# Precisa do scripts/preparar.sh já rodado. Leva cerca de 2 minutos.
set -e
cd "$(dirname "$0")"; R="$(cd ../../.. && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
PY="$R/estudio/.ferramentas/.venv/bin/python"; export NODE_PATH="$R/estudio/.ferramentas/node_modules"
"$PY" ../plano.py --texto fala.txt modos.json plano.js
node "$R/estudio/skills/motion-design/kit/gravar.mjs" "$T/camada.mov" --html cena.html --fps 30 --prores --trabalhos 4
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$T/camada.mov")
ffmpeg -v error -y -f lavfi -i "gradients=s=1080x1920:c0=0x4a3526:c1=0x0d0a08:x0=540:y0=600:x1=540:y1=1900:d=$DUR:speed=0.004:r=30" \
  -f lavfi -i "anoisesrc=d=$DUR:c=pink:a=0.02" \
  -vf "drawbox=x=330:y=560:w=420:h=420:color=0x2a1d15@0.9:t=fill,drawbox=x=180:y=980:w=720:h=940:color=0x16110e@0.95:t=fill" \
  -t "$DUR" -c:v libx264 -pix_fmt yuv420p -c:a aac "$T/avatar.mp4"
"$PY" ../compor.py "$T/avatar.mp4" "$T/camada.mov" plano.js exemplo-final.mp4
