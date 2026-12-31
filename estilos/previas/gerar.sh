#!/bin/bash
# Refaz as prévias que o painel mostra (3 vídeos de ~8 a 12 s, 540×960, sem som). Cerca de 1 minuto.
cd "$(dirname "$0")"; R="$(cd ../.. && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
PY="$R/estudio/.ferramentas/.venv/bin/python"; G="$R/estudio/skills/motion-design/kit/gravar.mjs"; PE="$R/estilos/painel-editorial"
export NODE_PATH="$R/estudio/.ferramentas/node_modules"
leve() { ffmpeg -v error -y ${3:-} -i "$1" -an -vf scale=540:960 -c:v libx264 -crf 27 -pix_fmt yuv420p -movflags +faststart "$2"; }
( node "$G" "$T/p.mp4" --html palco3d.html --fps 30 --trabalhos 2 >/dev/null && leve "$T/p.mp4" palco3d.mp4 ) & a=$!
( echo "Você não perde venda no preço. Perde no segundo dia sem retorno, quando o cliente já falou com outro." > "$T/f.txt"; echo '{"modos":[[0,"cheio"]]}' > "$T/m.json"
  "$PY" "$PE/plano.py" --texto "$T/f.txt" "$T/m.json" limpo-plano.js && node "$G" "$T/l.mov" --html limpo.html --fps 30 --prores --trabalhos 2 >/dev/null && "$PY" figura.py "$T/fl.mp4" 14 &&
  "$PY" "$PE/compor.py" "$T/fl.mp4" "$T/l.mov" limpo-plano.js "$T/l.mp4" --zoom 6 >/dev/null && leve "$T/l.mp4" limpo.mp4 ) & b=$!
( "$PY" "$PE/plano.py" --texto "$PE/exemplo/fala.txt" "$PE/exemplo/modos.json" "$PE/exemplo/plano.js" && node "$G" "$T/e.mov" --html "$PE/exemplo/cena.html" --fps 30 --prores --trabalhos 4 >/dev/null && "$PY" figura.py "$T/fe.mp4" 36 &&
  "$PY" "$PE/compor.py" "$T/fe.mp4" "$T/e.mov" "$PE/exemplo/plano.js" "$PE/exemplo/exemplo-final.mp4" >/dev/null && leve "$PE/exemplo/exemplo-final.mp4" painel-editorial.mp4 "-ss 3 -t 17" ) & c=$!
f=0; for p in $a $b $c; do wait $p || f=1; done; [ $f = 0 ] && ls -la *.mp4 || { echo "alguma prévia falhou"; exit 1; }
