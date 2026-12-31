# grava todas as cenas (2 por vez, 4 Chromes cada) e exporta os sons. uso: bash fonte/gravar-motions.sh [S5 S7 …]
cd "$(dirname "$0")/.."; mkdir -p motions; L="${@:-S5 S9 S7 S8 S11 S12 S1 S2 S3 S10 S4 O1 S6 S2c S2b S13}"
um(){ e=mp4; [ $1 = O1 ] && e=mov; node ../base/gravar.mjs --html fonte/motions.html --query "c=$1" --eventos motions/$1.json >/dev/null; node ../base/gravar.mjs motions/$1.$e --html fonte/motions.html --query "c=$1" --blur 8 --trabalhos 4 --crf 12 2>&1 | tail -1 | sed "s/^/$1 /"; }
for c in $L; do while [ $(jobs -rp | wc -l) -ge 2 ]; do sleep .3; done; um $c & done; wait; echo fim
