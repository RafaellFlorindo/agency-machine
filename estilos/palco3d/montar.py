#!/usr/bin/env python3
"""Monta o reel vertical em Palco 3D: o apresentador e as cenas de v1/fonte/cena.html, quadro a quadro.

  python montar.py lista                 # as cenas, os quadros de cada uma e a extensão em que são gravadas
  python montar.py foto PASTA S1:1.2 …   # compõe as fotos que o exportar.sh tirou (PASTA/S1-1.2.png|jpg)
  python montar.py recorte [S1 …]        # separa a pessoa do fundo nas cenas "atras" (precisa do mediapipe)
  python montar.py tudo                  # v1/final.mp4

As cenas vêm de fonte/cenas.js, o mesmo arquivo que a página carrega. Nada aqui muda a duração da fala:
o quadro N do final é o quadro N do avatar, e o som é o do avatar com os efeitos por baixo.
"""
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import cv2
import numpy as np

FONTE = Path(__file__).resolve().parent
V1 = FONTE.parent
ESTUDIO = V1.parent.parent.parent
W, H, FPS, SR = 1080, 1920, 30, 48000
BRUTO, CENAS, RECORTE = V1 / "bruto.mp4", V1 / "cenas", V1 / "recorte"
COBRE = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}"
TIPOS = ("sobre", "atras", "palco", "cartao")
CARTAO = (80, 1110, 320, 430)  # onde o apresentador fica no tipo "cartao": x, y, largura, altura


def roda(cmd, **k):
    return subprocess.run([str(c) for c in cmd], check=True, **k)


def duracao(arq):
    return float(roda(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", arq], capture_output=True, text=True).stdout.strip().rstrip(","))


def ler_cenas():
    m = re.search(r"window\.CENAS\s*=\s*(\[.*\])\s*;?\s*$", (FONTE / "cenas.js").read_text(encoding="utf-8"), re.S)
    if not m:
        sys.exit("erro: fonte/cenas.js precisa ser só 'window.CENAS = [ … ]', em JSON (aspas duplas, sem vírgula sobrando)")
    try:
        L = json.loads(m.group(1))
    except ValueError as e:
        sys.exit(f"erro: fonte/cenas.js não é JSON válido: {e}")
    n = int(duracao(BRUTO) * FPS + .01)
    if not L or L[0].get("de") != 0:
        sys.exit("erro: a primeira cena começa em 0")
    if len({c.get("id") for c in L}) != len(L):
        sys.exit("erro: há cena com id repetido")
    for i, c in enumerate(L):
        if c.get("tipo") not in TIPOS:
            sys.exit(f"erro: cena {c.get('id')}: tipo é um destes: {', '.join(TIPOS)}")
        c["a"] = round(c["de"] * FPS)
        c["b"] = round(L[i + 1]["de"] * FPS) if i + 1 < len(L) else n
        if c["b"] - c["a"] < 15 or c["b"] > n:
            sys.exit(f"erro: cena {c['id']} vai do quadro {c['a']} ao {c['b']}: precisa de meio segundo e caber nos {n} quadros do avatar")
        c["alfa"] = c["tipo"] in ("sobre", "atras")
        c["ext"] = "mov" if c["alfa"] else "mp4"
    return L, n


def leitor(arq, canais=3, filtro=None):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(arq), "-vf", filtro or f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgra" if canais == 4 else "bgr24", "-"], stdout=subprocess.PIPE)
    tam = W * H * canais
    try:
        while True:
            b = p.stdout.read(tam)
            if len(b) < tam:
                return
            yield np.frombuffer(b, np.uint8).reshape(H, W, canais)
    finally:
        p.kill()


# ---------- composição
def suave(x):
    x = min(1.0, max(0.0, x))
    return 4 * x ** 3 if x < .5 else 1 - (2 - 2 * x) ** 3 / 2


def enquadra(f, z, dy=0, cy=H * .42):
    """Aproxima z vezes em volta do rosto e desce/sobe dy pixels."""
    if abs(z - 1) < 1e-4 and not dy:
        return f
    m = np.float32([[z, 0, W / 2 * (1 - z)], [0, z, cy * (1 - z) + dy]])
    return cv2.warpAffine(f, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def por_cima(fundo, camada):
    a = camada[..., 3:].astype(np.float32) / 255
    return fundo * (1 - a) + camada[..., :3] * a


def no_cartao(palco, f, k):
    """k = 0: apresentador em tela cheia; 1: no cartão do canto."""
    if k <= 0:
        return f.astype(np.float32)
    x, y, w, h = [int(round(a + (b - a) * k)) for a, b in zip((0, 0, W, H), CARTAO)]
    lw = W + (680 - W) * k; lh = lw * h / w
    cx, cy = (W - lw) / 2, min(max(0, H * .42 - lh / 2) * k, H - lh) if lh < H else 0
    m = np.float32([[w / lw, 0, -cx * w / lw], [0, h / lh, -cy * h / lh]])
    c = cv2.warpAffine(f, m, (w, h), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    r = max(1, int(44 * k)); masc = np.zeros((h, w), np.uint8)
    cv2.rectangle(masc, (r, 0), (w - r - 1, h), 255, -1); cv2.rectangle(masc, (0, r), (w, h - r - 1), 255, -1)
    for p in ((r, r), (w - r - 1, r), (r, h - r - 1), (w - r - 1, h - r - 1)):
        cv2.circle(masc, p, r, 255, -1, cv2.LINE_AA)
    s = np.zeros((H, W), np.uint8); s[y:y + h, x:x + w] = masc
    s = cv2.GaussianBlur(np.roll(s, 16, 0), (0, 0), 20).astype(np.float32)[..., None] / 255 * .4
    o = palco * (1 - s); a = masc[..., None].astype(np.float32) / 255
    o[y:y + h, x:x + w] = o[y:y + h, x:x + w] * (1 - a) + c * a
    return o


LINHAS = np.arange(H, dtype=np.float32)[:, None, None]
ALTO = 1 - .5 * np.clip((1000 - LINHAS) / 420, 0, 1)   # escurece a parede atrás da palavra
PE = 1 - .42 * np.clip((LINHAS - 1080) / 200, 0, 1)    # escurece a base sob o texto


def compoe(c, q, avatar, camada):
    k = (q - c["a"]) / (c["b"] - c["a"])
    if c["tipo"] == "palco":
        return camada
    if c["tipo"] == "cartao":
        vai, volta = suave((q - c["a"]) / 15), 1 - suave((q - (c["b"] - 13)) / 13)
        return no_cartao(camada.astype(np.float32), avatar, min(vai, volta))
    z0, z1 = c.get("zoom", [1, 1.04]); z = z0 + (z1 - z0) * k; dy = c.get("dy", 0)
    e = enquadra(avatar, z, dy).astype(np.float32)
    if c["tipo"] == "atras":
        m = cv2.imread(str(RECORTE / c["id"] / f"m_{q - c['a']:04d}.png"), 0)
        if m is None:
            sys.exit(f"falta o recorte da cena {c['id']}: rode python montar.py recorte {c['id']}")
        m = enquadra(cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR), z, dy).astype(np.float32)[..., None] / 255
        return por_cima(e * ALTO, camada) * (1 - m) + e * m
    return por_cima(e * PE if c.get("base") else e, camada)


# ---------- passos
def recorte(ids):
    L, _ = ler_cenas()
    for c in L:
        if c["tipo"] != "atras" or (ids and c["id"] not in ids):
            continue
        d = RECORTE / c["id"]; d.mkdir(parents=True, exist_ok=True); n = c["b"] - c["a"]; marca = d / "feito.json"
        chave = json.dumps([c["a"], c["b"], BRUTO.stat().st_size])
        if marca.is_file() and marca.read_text() == chave:
            continue
        roda(["ffmpeg", "-v", "error", "-y", "-i", BRUTO, "-vf", f"{COBRE},trim=start_frame={c['a']}:end_frame={c['b']},setpts=PTS-STARTPTS", "-an", "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-g", "1", d / "trecho.mp4"])
        roda([sys.executable, ESTUDIO / "skills/motion-design/kit/recortar.py", d / "trecho.mp4", "--saida", d, "--largura", "720"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if len(list(d.glob("m_*.png"))) < n:
            sys.exit(f"o recorte da cena {c['id']} saiu incompleto")
        marca.write_text(chave)
        print(f"{c['id']}: olhe {d / 'folha.jpg'} antes de seguir")


def foto(pasta, pedidos):
    L, _ = ler_cenas(); por_id = {c["id"]: c for c in L}
    recorte([p.split(":")[0] for p in pedidos])
    for p in pedidos:
        i, t = p.split(":"); c = por_id[i]; q = min(c["b"] - 1, c["a"] + int(float(t) * FPS))
        av = next(leitor(BRUTO, 3, f"{COBRE},trim=start_frame={q},setpts=PTS-STARTPTS"))
        arq = Path(pasta) / f"{i}-{t}.{'png' if c['alfa'] else 'jpg'}"
        cam = cv2.imread(str(arq), cv2.IMREAD_UNCHANGED)
        if cam is None:
            sys.exit(f"falta {arq}")
        if c["alfa"] and cam.shape[2] == 3:
            cam = np.dstack([cam, np.full(cam.shape[:2], 255, np.uint8)])
        cv2.imwrite(str(Path(pasta) / f"pronta-{i}-{t}.jpg"), np.clip(compoe(c, q, av, cam), 0, 255).astype(np.uint8))


def som(L, n):
    """Voz do avatar com os efeitos das cenas 24 dB abaixo."""
    ev = []
    for c in L:
        for e in json.loads((CENAS / f"{c['id']}.json").read_text())["eventos"]:
            if 0 <= e["t"] < (c["b"] - c["a"]) / FPS:
                ev.append({**e, "t": round(e["t"] + c["a"] / FPS, 4)})
        if c["a"] and c["alfa"]:
            ev.append({"t": round(c["a"] / FPS, 4), "tipo": "vento", "g": .26, "pan": 0})
    ev.sort(key=lambda e: e["t"])

    def le(f):
        x = np.frombuffer(roda(["ffmpeg", "-v", "error", "-i", f, "-vn", "-f", "f32le", "-ac", "2", "-ar", SR, "-"], capture_output=True).stdout, np.float32).reshape(-1, 2)
        t = n * SR // FPS
        return np.pad(x, ((0, max(0, t - len(x))), (0, 0)))[:t]

    def nivel(x, p):
        r = 20 * np.log10(np.sqrt((x[:len(x) // 4800 * 4800].reshape(-1, 4800, 2) ** 2).mean((1, 2))) + 1e-9)
        return np.percentile(r[r > r.max() - 35], p)
    x = le(BRUTO)
    if ev:
        (V1 / "eventos.json").write_text(json.dumps({"dur": n / FPS, "pico": -6, "eventos": ev}))
        roda([sys.executable, V1.parent / "base/som.py", V1 / "eventos.json", V1 / "efeitos.wav"], stdout=subprocess.DEVNULL)
        fx = le(V1 / "efeitos.wav")
        if np.abs(fx).max() > 1e-5:
            x = np.clip(x + fx * 10 ** ((nivel(x, 50) - 24 - nivel(fx, 90)) / 20), -1, 1)
    with wave.open(str(V1 / "mix.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype("<i2").tobytes())


def tudo():
    L, n = ler_cenas()
    for c in L:
        for f in (CENAS / f"{c['id']}.{c['ext']}", CENAS / f"{c['id']}.json"):
            if not f.is_file():
                sys.exit(f"falta {f}: grave as cenas com exportar.sh")
    recorte([]); som(L, n)
    sys.path.insert(0, str(ESTUDIO / "skills/edicao-video/scripts"))
    import padrao as P
    volume = P.loudnorm(str(V1 / "mix.wav"))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(V1 / "mix.wav"), "-map", "0:v", "-map", "1:a",
                            "-vf", "scale=out_color_matrix=bt709:out_range=tv", *P.V_FINAL, "-af", volume + ",alimiter=limit=0.84:level=false:attack=2:release=60,aresample=48000", *P.A_FINAL,
                            "-movflags", "+faststart", str(V1 / "final.mp4")], stdin=subprocess.PIPE)
    av = leitor(BRUTO, 3, COBRE)
    for c in L:
        cam = leitor(CENAS / f"{c['id']}.{c['ext']}", 4 if c["alfa"] else 3); ultimo = None
        for q in range(c["a"], c["b"]):
            f = next(av, None); ultimo = next(cam, ultimo)
            if f is None or ultimo is None:
                sys.exit(f"acabaram os quadros na cena {c['id']} (quadro {q})")
            enc.stdin.write(np.clip(compoe(c, q, f, ultimo), 0, 255).astype(np.uint8).tobytes())
        print(f"  {c['id']} montada", flush=True)
    enc.stdin.close()
    if enc.wait():
        sys.exit("o ffmpeg falhou ao gravar o final.mp4")
    print(f"pronto: {V1 / 'final.mp4'} ({n / FPS:.1f} s)")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["lista"]:
        for c in ler_cenas()[0]:
            print(c["id"], c["ext"], c["tipo"], c["a"], c["b"])
    elif a[:1] == ["foto"] and len(a) > 2:
        foto(a[1], a[2:])
    elif a[:1] == ["recorte"]:
        recorte(a[1:])
    elif a == ["tudo"]:
        tudo()
    else:
        sys.exit(__doc__)
