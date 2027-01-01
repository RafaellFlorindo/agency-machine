#!/usr/bin/env python3
"""Vídeo longo no HeyGen: divide a fala no tamanho que ele aceita e junta os vídeos na ordem.

  python3 scripts/partes.py dividir <id>   # avatar/parte-01.txt, parte-02.txt… (sempre entre parágrafos)
  python3 scripts/partes.py juntar  <id>   # avatar/avatar-01.mp4, avatar-02.mp4… viram avatar/avatar.mp4

O HeyGen aceita até 5.000 caracteres de fala por geração, perto de 5 minutos e meio.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from maquina import RAIZ  # noqa: E402
LIMITE = 4800


def dividir(fala: str, limite: int = LIMITE) -> list:
    """Partes de tamanho parecido: uma última parte de duas frases ficaria com outra energia."""
    pars = [p.strip() for p in re.split(r"\n\s*\n", fala) if p.strip()]
    grande = next((p for p in pars if len(p) > limite), None)
    if grande:
        raise SystemExit(f"há um parágrafo com {len(grande)} caracteres (máximo {limite}): quebre em dois no fala.txt")
    total = len("\n\n".join(pars))
    if total <= limite:
        return ["\n\n".join(pars)]
    n = -(-total // limite)
    while True:
        alvo, partes = total / n, [[]]
        for p in pars:
            cheio = len("\n\n".join(partes[-1] + [p]))
            if partes[-1] and (cheio > limite or (len(partes) < n and cheio - len(p) / 2 > alvo)):
                partes.append([])
            partes[-1].append(p)
        if len(partes) <= n:
            return ["\n\n".join(p) for p in partes]
        n += 1


def duracao(arq: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(arq)], capture_output=True, text=True, check=True).stdout)


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ("dividir", "juntar"):
        sys.exit(__doc__)
    pasta = RAIZ / "producoes" / sys.argv[2]; av = pasta / "avatar"
    if not (pasta / "fala.txt").is_file():
        sys.exit(f"falta {pasta / 'fala.txt'}")
    if sys.argv[1] == "dividir":
        av.mkdir(exist_ok=True)
        for velho in av.glob("parte-*.txt"):
            velho.unlink()
        for i, t in enumerate(dividir((pasta / "fala.txt").read_text(encoding="utf-8")), 1):
            (av / f"parte-{i:02d}.txt").write_text(t + "\n", encoding="utf-8")
            print(f"avatar/parte-{i:02d}.txt  {len(t)} caracteres, cerca de {len(t.split()) / 2.5 / 60:.1f} min")
        return 0
    n = len(list(av.glob("parte-*.txt"))); videos = [av / f"avatar-{i:02d}.mp4" for i in range(1, n + 1)]
    falta = [v.name for v in videos if not v.is_file()]
    if not n or falta:
        sys.exit("falta baixar: " + (", ".join(falta) or "nenhuma parte dividida ainda"))
    # reencoda uma vez: colar os arquivos direto acumula alguns ms de atraso na voz a cada emenda
    entradas = [x for v in videos for x in ("-i", str(v))]
    normal = "".join(f"[{i}:v]fps=30,setsar=1[v{i}];[{i}:a]aresample=48000[a{i}];" for i in range(n))
    filtro = normal + "".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *entradas, "-filter_complex", filtro, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(av / "avatar.mp4")], check=True)
    soma, final = sum(map(duracao, videos)), duracao(av / "avatar.mp4")
    print(f"avatar/avatar.mp4: {n} partes, {final:.1f} s (soma das partes: {soma:.1f} s)")
    return 0 if abs(soma - final) < .5 else 1


if __name__ == "__main__":
    sys.exit(main())
