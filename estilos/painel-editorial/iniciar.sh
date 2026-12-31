#!/bin/bash
# Prepara um reel no projeto do estúdio: copia o kit, transcreve o avatar com o texto aprovado e gera o plano.
#   bash estilos/painel-editorial/iniciar.sh estudio/projetos/<projeto> painel-editorial|limpo
# Precisa de v1/bruto.mp4 (o avatar) e v1/fonte/roteiro.txt (a fala.txt). Não sobrescreve o que já existe.
set -e
R="$(cd "$(dirname "$0")/../.." && pwd)"; P="$(cd "$1" && pwd)"; E="${2:?diga o estilo: painel-editorial ou limpo}"; F="$P/v1/fonte"; K="$R/estilos/painel-editorial"
[ "$E" = limpo ] || [ "$E" = painel-editorial ] || { echo "estilo é painel-editorial ou limpo"; exit 1; }
for f in "$P/v1/bruto.mp4" "$F/roteiro.txt" "$P/base/gravar.mjs"; do [ -f "$f" ] || { echo "falta $f"; exit 1; }; done
PY="$R/estudio/.ferramentas/.venv/bin/python"
for f in painel.js painel.css plano.py compor.py; do cp -n "$K/$f" "$F/" || true; done
[ -f "$F/cena.html" ] || cp "$R/estilos/$E/cena.html" "$F/cena.html"
[ -f "$F/modos.json" ] || echo '{"modos": [[0, "cheio"]]}' > "$F/modos.json"
[ -f "$F/palavras.json" ] || "$PY" "$R/estudio/skill/scripts/transcrever.py" "$P/v1/bruto.mp4" "$F/palavras.json" --roteiro "$F/roteiro.txt"
"$PY" "$F/plano.py" "$F/palavras.json" "$F/modos.json" "$F/plano.js"
cat > "$F/exportar.sh" <<'FIM'
#!/bin/bash
# Refaz o vídeo a partir das fontes.  bash v1/fonte/exportar.sh             → v1/final.mp4
# Só fotos, já com o apresentador:    bash v1/fonte/exportar.sh foto 1 5.5 12 → v1/fotos/*.jpg
set -e
F="$(cd "$(dirname "$0")" && pwd)"; cd "$F/../.."; R="$(cd ../.. && pwd)"; export NODE_PATH="$R/.ferramentas/node_modules"; PY="$R/.ferramentas/.venv/bin/python"
"$PY" "$F/plano.py" "$F/palavras.json" "$F/modos.json" "$F/plano.js"
if [ "$1" = foto ]; then shift; mkdir -p v1/fotos; for s in "$@"; do "$PY" "$F/compor.py" v1/bruto.mp4 - "$F/plano.js" "v1/fotos/$s.jpg" --foto "$s" ZOOM; done; ls v1/fotos; exit; fi
node base/gravar.mjs v1/camada.mov --html v1/fonte/cena.html --fps 30 --prores --trabalhos "${TRABALHOS:-4}"
"$PY" "$F/compor.py" v1/bruto.mp4 v1/camada.mov "$F/plano.js" v1/final.mp4 ZOOM
FIM
Z=""; [ "$E" = limpo ] && Z="--zoom 6"; "$PY" - "$F/exportar.sh" "$Z" <<'FIM'
import sys; p, z = sys.argv[1:]; t = open(p).read().replace(" ZOOM", " " + z if z else ""); open(p, "w").write(t)
FIM
echo "pronto: escreva $F/cena.html, tire fotos e exporte (veja o começo de exportar.sh)"
