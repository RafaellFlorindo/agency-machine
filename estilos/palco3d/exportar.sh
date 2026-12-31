#!/bin/bash
# bash v1/fonte/exportar.sh foto S1:1.2 S2:.8   fotos já com o apresentador, em v1/fotos/pronta-*.jpg (segundos da cena)
# bash v1/fonte/exportar.sh cenas [S2 …]        grava as cenas (todas, ou só as que mudaram)
# bash v1/fonte/exportar.sh montar              v1/final.mp4 com as cenas já gravadas
# bash v1/fonte/exportar.sh                     grava tudo e monta
set -e
F="$(cd "$(dirname "$0")" && pwd)"; cd "$F/../.."; E="$(cd ../.. && pwd)"; export NODE_PATH="$E/.ferramentas/node_modules"; PY="$E/.ferramentas/.venv/bin/python"
O="${1:-tudo}"; [ $# -gt 0 ] && shift; LISTA="$("$PY" "$F/montar.py" lista)"
ext() { echo "$LISTA" | awk -v c="$1" '$1==c{print $2}'; }
# página com erro grava tela em branco sem reclamar: aqui ela para
confere() { if grep -q 'erros: \["' "$1" || ! [ -s "$1" ]; then echo "a cena $2 tem erro:"; cat "$1"; exit 1; fi; }
grava() { local x; x="$(ext "$1")"; [ -n "$x" ] || { echo "não existe a cena $1 em cenas.js"; exit 1; }
  node base/gravar.mjs --html v1/fonte/cena.html --query "c=$1" --eventos "v1/cenas/$1.json" > "v1/cenas/$1.log" 2>&1 || { cat "v1/cenas/$1.log"; exit 1; }
  # --prores: o .mov com transparência padrão do Mac (HEVC) o ffmpeg não lê
  node base/gravar.mjs "v1/cenas/$1.$x" $([ "$x" = mov ] && echo --prores) --html v1/fonte/cena.html --query "c=$1" --fps 30 --blur "${BLUR:-8}" --trabalhos "${TRABALHOS:-3}" --crf 12 > "v1/cenas/$1.log" 2>&1 || { cat "v1/cenas/$1.log"; exit 1; }; confere "v1/cenas/$1.log" "$1"; echo "  $1 gravada"; }
case "$O" in
  foto) mkdir -p v1/fotos; for p in "$@"; do
      while [ "$(jobs -rp | wc -l)" -ge 3 ]; do sleep .2; done
      c="${p%%:*}"; x="$(ext "$c")"; [ -n "$x" ] || { echo "não existe a cena $c em cenas.js"; exit 1; }
      node base/gravar.mjs "v1/fotos/$c-${p##*:}.$x" --html v1/fonte/cena.html --query "c=$c" --so "${p##*:}" > "v1/fotos/$c-${p##*:}.log" 2>&1 & done; wait
    for p in "$@"; do confere "v1/fotos/${p%%:*}-${p##*:}.log" "$p"; done
    "$PY" "$F/montar.py" foto v1/fotos "$@"; ls v1/fotos/pronta-* ;;
  cenas|tudo) mkdir -p v1/cenas; [ $# -gt 0 ] || set -- $(echo "$LISTA" | awk '{print $1}'); for c in "$@"; do grava "$c"; done
    if [ "$O" = tudo ]; then "$PY" "$F/montar.py" tudo; fi ;;
  montar) "$PY" "$F/montar.py" tudo ;;
  *) sed -n 2,5p "$0"; exit 1 ;;
esac
