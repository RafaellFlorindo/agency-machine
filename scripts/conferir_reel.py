#!/usr/bin/env python3
"""Mede o vídeo pronto contra o avatar: formato, volume, duração e sincronia da voz. Cerca de 10 segundos.

  python3 scripts/conferir_reel.py <id da produção>

Sai com código 1 se algo reprovar. Roda sozinho no Python do estúdio (precisa de numpy).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PY = REPO / "estudio" / ".ferramentas" / ".venv" / "bin" / "python"
try:
    import numpy as np
except ImportError:
    if not PY.exists() or os.environ.get("CONFERIR_REEL"):
        sys.exit("falta numpy: rode bash scripts/preparar.sh")
    os.environ["CONFERIR_REEL"] = "1"
    os.execv(str(PY), [str(PY), *sys.argv])
sys.path.insert(0, str(REPO))
from maquina import RAIZ  # noqa: E402
HZ = 8000


def som(arq):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(arq), "-vn", "-ac", "1", "-ar", str(HZ), "-f", "f32le", "-"], capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.float32)
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-9) if len(x) else x


def atraso(a, b):
    """Quantos ms b está atrasado em relação a a (até 1 s)."""
    n = min(len(a), len(b)); m = 1 << (2 * n - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(b[:n], m) * np.conj(np.fft.rfft(a[:n], m)), m)
    c = np.concatenate([c[-HZ:], c[:HZ + 1]])
    i = int(np.argmax(c))
    return (i - HZ) * 1000 / HZ, float(c[i] / n)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    p = RAIZ / "producoes" / sys.argv[1]; final, avatar = p / "final.mp4", p / "avatar" / "avatar.mp4"
    for f in (final, avatar, p / "estado.json"):
        if not f.is_file():
            sys.exit(f"falta {f}")
    alvo = (1080, 1920) if json.loads((p / "estado.json").read_text(encoding="utf-8"))["formato"] == "reel" else (1920, 1080)
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(final)], capture_output=True, text=True, check=True).stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video"); tem_som = any(s["codec_type"] == "audio" for s in info["streams"])
    dur = float(info["format"]["duration"]); ruim = 0

    def diz(ok, txt):
        nonlocal ruim
        ruim += not ok
        print(("ok      " if ok else "REPROVA ") + txt)
    num, den = map(int, v["r_frame_rate"].split("/"))
    diz((v["width"], v["height"]) == alvo, f"{v['width']}x{v['height']} (pedido {alvo[0]}x{alvo[1]})")
    diz(round(num / den) == 30, f"{num / den:.2f} fps")
    diz(tem_som, "tem som" if tem_som else "sem som")
    if tem_som:
        err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(final), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr.split("Summary:")[-1]
        lufs = float(err.split("I:")[1].split()[0])
        diz(-15.5 <= lufs <= -12.5, f"{lufs:.1f} LUFS (alvo -14)")
        a, b = som(avatar), som(final)
        ms, forca = atraso(a, b)
        meio = min(len(a), len(b)) // 2
        ms2, forca2 = atraso(a[meio:], b[meio:])
        # um quadro a 30 fps são 33 ms; medir de novo na segunda metade pega voz que escorrega aos poucos
        diz(forca > .5 and abs(ms) <= 40 and forca2 > .5 and abs(ms2) <= 40, f"voz a {ms:+.0f} ms do avatar, {ms2:+.0f} ms na segunda metade" + ("" if min(forca, forca2) > .5 else " (a voz não bate: corte ou outra fala; confira com --edl no revisar.py)"))
    print(f"        {dur:.1f} s, {int(info['format']['bit_rate']) / 1e6:.1f} Mb/s")
    return 1 if ruim else 0


if __name__ == "__main__":
    sys.exit(main())
