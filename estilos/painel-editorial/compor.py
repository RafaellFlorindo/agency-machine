#!/usr/bin/env python3
"""Junta o apresentador com a camada do Painel Editorial e entrega o reel 1080x1920.

  python compor.py avatar.mp4 camada.mov plano.js final.mp4 [--cor "#c9b37a"] [--mbps 16] [--ate 12.5] [--zoom 6]

- avatar.mp4: o vídeo do apresentador (HeyGen), qualquer tamanho; é cortado para preencher 9:16.
- camada.mov: a cena gravada com fundo transparente (ProRes 4444):
    node gravar.mjs camada.mov --html cena.html --fps 30 --prores
- plano.js:   o mesmo arquivo que a cena carrega (window.PE_PLANO = {...}). Daqui saem `modos`
              ([[segundo, "cheio"|"painel"], ...]), `trans` e `cartao` (onde o apresentador fica no modo painel).

No modo cheio o apresentador ocupa a tela e a camada vai por cima. No modo painel a camada cobre a tela
e o apresentador encolhe para o cartão do canto, com borda na cor de destaque (--cor).
--zoom N: no modo cheio, aproxima o apresentador até N% ao longo de cada frase e volta no começo da seguinte.
--foto S: em vez do vídeo, grava em final (.jpg) o quadro do segundo S já composto; a camada pode ser "-".
O áudio é o do avatar, normalizado para -14 LUFS. Precisa de ffmpeg, numpy e opencv (estudio/.ferramentas/.venv).
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

W, H, FPS = 1080, 1920, 30
CARTAO = {"x": 740, "y": 985, "w": 295, "h": 515, "r": 26, "borda": 3}


def opcao(args, nome, padrao=None):
    return args[args.index(nome) + 1] if nome in args else padrao


def ler_plano(caminho):
    txt = Path(caminho).read_text(encoding="utf-8")
    m = re.search(r"window\.PE_PLANO\s*=\s*(\{.*\})\s*;?\s*$", txt, re.S)
    if not m:
        sys.exit(f"erro: {caminho} não tem 'window.PE_PLANO = {{...}}'")
    return json.loads(m.group(1))


def suave(x):  # mesma curva (eio) do comum.js
    x = min(1.0, max(0.0, x))
    return 4 * x * x * x if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def k_painel(t, modos, trans):
    """0 = apresentador em tela cheia, 1 = no cartão. Igual ao kPainel do painel.js."""
    k = 0.0
    for i, (a, modo) in enumerate(modos):
        if t < a:
            break
        alvo = 1.0 if modo == "painel" else 0.0
        ant = (1.0 if modos[i - 1][1] == "painel" else 0.0) if i else alvo
        k = ant + (alvo - ant) * suave((t - a) / trans)
    return k


def frases(palavras):
    """[(inicio, fim)] de cada bloco de fala: fecha no ponto final, com pelo menos 2,5 s."""
    blocos, ini = [], 0.0
    for i, (w, _, b) in enumerate(palavras):
        prox = palavras[i + 1][1] if i + 1 < len(palavras) else None
        if prox is not None and re.search(r"[.!?…]$", w) and prox - ini >= 2.5:
            blocos.append((ini, prox - 0.05)); ini = prox - 0.05
    blocos.append((ini, 1e9 if not palavras else palavras[-1][2] + 1.5))
    return blocos


def duracao(arq):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", arq],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def leitor(arq, filtro, pix, canais):
    cmd = ["ffmpeg", "-v", "error", "-i", arq, "-vf", filtro, "-r", str(FPS), "-f", "rawvideo", "-pix_fmt", pix, "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    tam = W * H * canais

    def proximo():
        buf = proc.stdout.read(tam)
        return None if len(buf) < tam else np.frombuffer(buf, np.uint8).reshape(H, W, canais)

    return proc, proximo


def mascara(w, h, r):
    m = np.zeros((h, w), np.uint8)
    r = int(max(0, min(r, w // 2, h // 2)))
    if r == 0:
        m[:] = 255
        return m
    cv2.rectangle(m, (r, 0), (w - r, h), 255, -1)
    cv2.rectangle(m, (0, r), (w, h - r), 255, -1)
    for cx, cy in ((r, r), (w - r - 1, r), (r, h - r - 1), (w - r - 1, h - r - 1)):
        cv2.circle(m, (cx, cy), r, 255, -1, cv2.LINE_AA)
    return m


def camada_foto(plano_arq, s):
    """Fotografa a cena no segundo s, com fundo transparente, e devolve um vídeo de 1 quadro."""
    fonte = Path(plano_arq).resolve().parent
    base = fonte.parent.parent / "base" / "gravar.mjs"
    alvo = Path(tempfile.mkdtemp()) / "f.mov"
    subprocess.run(["node", str(base), str(alvo), "--html", str(fonte / "cena.html"), "--prores", "--so", str(s)], check=True, stdout=subprocess.DEVNULL)
    return str(next(alvo.parent.glob("*")))


def main():
    a = sys.argv[1:]
    if len(a) < 4:
        sys.exit(__doc__)
    avatar, camada, plano_arq, saida = a[:4]
    plano = ler_plano(plano_arq)
    modos = plano.get("modos") or [[0, "cheio"]]
    trans = float(plano.get("trans", 0.42))
    c = {**CARTAO, **plano.get("cartao", {})}
    cor_hex = opcao(a, "--cor", plano.get("corBorda", "#d8c79a")).lstrip("#")
    cor = np.array([int(cor_hex[i:i + 2], 16) for i in (0, 2, 4)], np.float32)
    mbps = opcao(a, "--mbps", "16")
    foto = float(opcao(a, "--foto", "-1"))
    if foto >= 0:
        camada = camada_foto(plano_arq, foto)
    dur = 1 / FPS if foto >= 0 else min(duracao(avatar), duracao(camada), float(opcao(a, "--ate", "1e9")))
    total = int(dur * FPS)

    cobre = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    pa, prox_a = leitor(avatar, (f"trim=start={foto},setpts=PTS-STARTPTS," if foto >= 0 else "") + cobre, "rgb24", 3)
    pc, prox_c = leitor(camada, f"scale={W}:{H},setsar=1", "rgba", 4)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-i", "-", "-frames:v", "1", "-q:v", "3", saida]
                           if foto >= 0 else
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", avatar, "-map", "0:v", "-map", "1:a?", "-t", f"{total / FPS:.3f}",
         "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-b:v", f"{mbps}M", "-maxrate", f"{float(mbps) * 1.25}M",
         "-bufsize", f"{float(mbps) * 2}M", "-preset", "medium", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "320k", "-ac", "2", "-ar", "48000", "-movflags", "+faststart", saida],
        stdin=subprocess.PIPE)

    zoom = float(opcao(a, "--zoom", "0")) / 100
    blocos = frases(plano.get("palavras") or []) if zoom else []
    cache = {}
    for n in range(total):
        fa, fc = prox_a(), prox_c()
        if fa is None or fc is None:
            break
        t = max(foto, 0) + n / FPS
        if zoom and k_painel(t, modos, trans) < 0.001:
            ini, fim = next(((i, f) for i, f in blocos if i <= t < f), (t, t + 1))
            s = 1 + zoom * min(1.0, (t - ini) / max(fim - ini, 0.1))
            # âncora no rosto (38% da altura), com subpixel para não tremer
            m = np.float32([[s, 0, W / 2 * (1 - s)], [0, s, H * 0.38 * (1 - s)]])
            fa = cv2.warpAffine(fa, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        alfa = fc[:, :, 3:4].astype(np.float32) / 255.0
        quadro = fa.astype(np.float32) * (1 - alfa) + fc[:, :, :3].astype(np.float32) * alfa
        k = k_painel(n / FPS, modos, trans)
        if k > 0.001:
            x = int(round(c["x"] * k)); y = int(round(c["y"] * k))
            w = int(round(W + (c["w"] - W) * k)); h = int(round(H + (c["h"] - H) * k))
            w, h = max(2, min(w, W - x)), max(2, min(h, H - y))
            # corta o apresentador na proporção do cartão (pelo centro) antes de encolher
            alvo = w / h
            if alvo < W / H:
                lw = int(H * alvo); x0 = (W - lw) // 2; rec = fa[:, x0:x0 + lw]
            else:
                lh = int(W / alvo); y0 = (H - lh) // 2; rec = fa[y0:y0 + lh]
            mini = cv2.resize(rec, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
            chave = (w, h) if k > 0.999 else None
            if chave and chave in cache:
                m, anel = cache[chave]
            else:
                r = c["r"] * k
                m = mascara(w, h, r).astype(np.float32)[:, :, None] / 255.0
                dentro = np.zeros((h, w), np.uint8)
                b = c["borda"]
                dentro[b:h - b, b:w - b] = mascara(w - 2 * b, h - 2 * b, max(0, r - b))
                anel = np.clip(m - dentro.astype(np.float32)[:, :, None] / 255.0, 0, 1) * k
                if chave:
                    cache[chave] = (m, anel)
            # sombra do cartão
            if k > 0.5:
                sx, sy, pad = x - 30, y - 10, 30
                x1, y1, x2, y2 = max(0, sx), max(0, sy), min(W, x + w + pad), min(H, y + h + pad + 20)
                quadro[y1:y2, x1:x2] *= 1 - 0.16 * (k - 0.5) * 2
            area = quadro[y:y + h, x:x + w]
            area[:] = area * (1 - m) + (mini * (1 - anel) + cor * anel) * m
        enc.stdin.write(np.clip(quadro, 0, 255).astype(np.uint8).tobytes())
        if n % 150 == 0:
            print(f"  {n / FPS:5.1f} s de {dur:.1f} s", flush=True)
    enc.stdin.close(); enc.wait(); pa.kill(); pc.kill()
    print(f"pronto: {saida}")


if __name__ == "__main__":
    main()
