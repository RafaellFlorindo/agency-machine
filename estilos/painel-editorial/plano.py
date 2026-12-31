#!/usr/bin/env python3
"""Gera o plano.js que a cena e o compor.py leem.

  python plano.py palavras.json modos.json plano.js       # produção: tempos reais da voz do avatar
  python plano.py --texto fala.txt modos.json plano.js    # rascunho: tempos estimados (2,6 palavras/s), para desenhar antes do avatar

palavras.json: a transcrição com tempo por palavra do estúdio. Aceita lista de [palavra, inicio, fim],
lista de {"w"|"word"|"palavra", "start"|"inicio"|"a", "end"|"fim"|"e"|"b"} ou {"palavras"|"words": [...]}.
modos.json:    {"modos": [[0, "cheio"], [9.0, "painel"], ...], "cartao": {...opcional}, "corBorda": "#rrggbb"}
"""
import json, re, sys
from pathlib import Path


def normaliza(dado):
    if isinstance(dado, dict):
        dado = next((dado[k] for k in ("palavras", "words", "segmentos") if k in dado), [])
    saida = []
    for x in dado:
        if isinstance(x, (list, tuple)):
            w, a = x[0], float(x[1]); b = float(x[2]) if len(x) > 2 else a + .3
        else:
            w = x.get("w") or x.get("word") or x.get("palavra") or x.get("texto")
            a = float(next(x[k] for k in ("start", "inicio", "a", "t") if k in x))
            b = float(next((x[k] for k in ("end", "fim", "e", "b") if k in x), a + .3))
        saida.append([str(w).strip(), round(a, 3), round(b, 3)])
    return [p for p in saida if p[0]]


def estima(texto, ritmo=2.6):
    t, saida = 0.15, []
    for par in re.split(r"\n\s*\n", texto.strip()):
        for w in par.split():
            d = max(.18, (len(re.sub(r"\W", "", w)) / 5.2) / ritmo + .12)
            saida.append([w, round(t, 3), round(t + d * .86, 3)]); t += d
            if re.search(r"[.!?…:]$", w): t += .32
            elif w.endswith(","): t += .14
        t += .35
    return saida


a = sys.argv[1:]
if len(a) < 3: sys.exit(__doc__)
if a[0] == "--texto":
    palavras, modos_arq, saida = estima(Path(a[1]).read_text(encoding="utf-8")), a[2], a[3]
else:
    palavras, modos_arq, saida = normaliza(json.loads(Path(a[0]).read_text(encoding="utf-8"))), a[1], a[2]
plano = json.loads(Path(modos_arq).read_text(encoding="utf-8"))
plano["palavras"] = palavras
plano.setdefault("trans", .42)
plano.setdefault("dur", round(palavras[-1][2] + 1.2, 2))
Path(saida).write_text("// Gerado por plano.py. Não editar à mão.\nwindow.PE_PLANO = " + json.dumps(plano, ensure_ascii=False) + ";\n", encoding="utf-8")
print(f"{saida}: {len(palavras)} palavras, {plano['dur']} s")
