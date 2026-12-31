#!/bin/bash
# Prepara um reel vertical em Palco 3D no projeto do estúdio: copia o kit e transcreve o avatar com o texto aprovado.
#   bash estilos/palco3d/iniciar.sh estudio/projetos/<projeto>
# Precisa de v1/bruto.mp4 (o avatar) e v1/fonte/roteiro.txt (a fala.txt). Não sobrescreve o que já existe.
set -e
R="$(cd "$(dirname "$0")/../.." && pwd)"; P="$(cd "${1:?diga a pasta do projeto}" && pwd)"; F="$P/v1/fonte"; K="$R/estilos/palco3d"
for f in "$P/v1/bruto.mp4" "$F/roteiro.txt" "$P/base/palco3d.js"; do [ -f "$f" ] || { echo "falta $f"; exit 1; }; done
PY="$R/estudio/.ferramentas/.venv/bin/python"
for f in montar.py exportar.sh cena.html cenas.js; do [ -f "$F/$f" ] || cp "$K/$f" "$F/$f"; done
[ -f "$F/palavras.json" ] || "$PY" "$R/estudio/skill/scripts/transcrever.py" "$P/v1/bruto.mp4" "$F/palavras.json" --roteiro "$F/roteiro.txt"
"$PY" - "$F" "$P/v1/bruto.mp4" <<'FIM'
import json, sys, pathlib
F = pathlib.Path(sys.argv[1]); sys.path.insert(0, str(F)); import montar
L = json.loads((F / "palavras.json").read_text(encoding="utf-8")); n = int(montar.duracao(sys.argv[2]) * 30 + .01)
(F / "palavras.js").write_text("window.PAL = " + json.dumps(L, ensure_ascii=False) + f";\nwindow.DURACAO = {n / 30};\n", encoding="utf-8")
print("\n".join(f"{p['t']:6.2f}  {p['w']}" for p in L)); print(f"o avatar tem {n / 30:.2f} s")
FIM
echo "pronto: divida a fala em $F/cenas.js, desenhe em cena.html e veja com: bash $F/exportar.sh foto S1:1"
