# imagem + mix -> entrega (1080p30, 18 Mb/s constante, AAC 320k, -14 LUFS). uso: bash fonte/exportar.sh
cd "$(dirname "$0")/.."; S=$(python -X utf8 - <<'P'
import sys; sys.path.insert(0,'../../../skills/edicao-video/scripts'); import padrao as p
f=p.loudnorm('fonte/mix.wav'); print(f); print(' '.join(p.V_FINAL)); print(' '.join(p.A_FINAL))
P
); L=$(sed -n 1p <<<"$S" | tr -d '\r'); VF=$(sed -n 2p <<<"$S" | tr -d '\r'); AF=$(sed -n 3p <<<"$S" | tr -d '\r'); echo "$L"
ffmpeg -v error -stats -y -i partes/imagem.mp4 -i fonte/mix.wav -map 0:v -map 1:a -af "$L,alimiter=limit=0.84:level=false:attack=2:release=60,aresample=48000" $VF $AF -shortest -movflags +faststart demo-editada.mp4 2>&1 | tail -c 200
