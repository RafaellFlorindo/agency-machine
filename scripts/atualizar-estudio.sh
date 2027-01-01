#!/bin/bash
# Mostra se o estudio/ daqui está atrás da versão de origem e, se você mandar, traz a versão nova.
#
#   bash scripts/atualizar-estudio.sh            # só compara: diz o commit daqui, o de lá e o que mudou
#   bash scripts/atualizar-estudio.sh --aplicar  # copia a versão de lá para estudio/
#
# A origem é o repositório em REPO (ou em `git config agency.estudio`), branch main.
# Quem só usa a máquina não precisa disto: o estúdio vem junto na atualização.
#
# --aplicar sobrescreve os arquivos do estúdio que mudaram lá. O que só existe aqui fica:
# projetos/, marcas que você criou, heygen.json e copy.md das marcas, ORIGEM.md.
# Confira com `git diff` e faça o commit você mesmo.
set -e
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
REPO="${REPO:-$(git -C "$RAIZ" config agency.estudio || true)}"
[ -n "$REPO" ] || { echo "Diga de onde vem o estúdio: REPO=<endereço> bash scripts/atualizar-estudio.sh"; exit 1; }
BRANCH="${BRANCH:-main}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT

AQUI="$(sed -n 's/^- \*\*Commit:\*\* `\([0-9a-f]*\)`.*/\1/p' "$RAIZ/estudio/ORIGEM.md" | head -1)"
git clone -q --depth 1 --branch "$BRANCH" "$REPO" "$T/origem"
LA="$(git -C "$T/origem" rev-parse HEAD)"
DATA="$(git -C "$T/origem" log -1 --format=%ad --date=short)"
echo "aqui: ${AQUI:-desconhecido}"
echo "lá:   $LA ($BRANCH, $DATA)"

FORA=(--exclude '.git/' --exclude '/projetos/' --exclude '.cache/' --exclude '.ferramentas/'
      --exclude '__pycache__/' --exclude '*.pyc' --exclude '.DS_Store' --exclude 'ORIGEM.md' --exclude 'entrada/'
      --exclude 'heygen.json' --exclude 'copy.md' --exclude '/skill' --exclude '/skill-*')
MUDOU="$(rsync -rcn --out-format='%n' "${FORA[@]}" "$T/origem/" "$RAIZ/estudio/" | grep -v '/$' || true)"
if [ -z "$MUDOU" ]; then echo "Igual: o estúdio daqui está na versão de lá."; exit 0; fi
echo "Arquivos diferentes ou novos lá: $(echo "$MUDOU" | wc -l | tr -d ' ')"
echo "$MUDOU" | head -40
[ "$(echo "$MUDOU" | wc -l)" -gt 40 ] && echo "…"

if [ "$1" != "--aplicar" ]; then echo; echo "Só comparei. Para trazer: bash scripts/atualizar-estudio.sh --aplicar"; exit 0; fi
rsync -rc "${FORA[@]}" "$T/origem/" "$RAIZ/estudio/"
python3 - "$RAIZ/estudio/ORIGEM.md" "$LA" "$BRANCH" "$DATA" <<'PY'
import re, sys, datetime
arq, commit, branch, data = sys.argv[1:]
t = open(arq, encoding="utf-8").read()
t = re.sub(r"^- \*\*Commit:\*\* .*$", f"- **Commit:** `{commit}` ({data})", t, flags=re.M)
t = re.sub(r"^- \*\*Branch:\*\* .*$", f"- **Branch:** `{branch}`", t, flags=re.M)
t = re.sub(r"^- \*\*Trazido em:\*\* .*$", f"- **Trazido em:** {datetime.date.today()}", t, flags=re.M)
open(arq, "w", encoding="utf-8").write(t)
PY
echo "Trazido. Confira com: git -C \"$RAIZ\" status && git -C \"$RAIZ\" diff --stat"
