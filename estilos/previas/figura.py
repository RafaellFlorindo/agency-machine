"""Apresentador desenhado, para as prévias e os testes (ninguém real aparece). uso: figura.py saida.mp4 segundos [audio.wav]"""
import math, subprocess, sys
import cv2, numpy as np
W, H, FPS = 1080, 1920, 30
saida, dur = sys.argv[1], float(sys.argv[2]); audio = sys.argv[3] if len(sys.argv) > 3 else None
fundo = np.zeros((H, W, 3), np.float32)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
fundo[:] = (92, 84, 74); fundo *= (1.15 - .55 * (yy / H))[..., None]
cv2.rectangle(fundo, (90, 260), (400, 900), (176, 170, 158), -1); cv2.rectangle(fundo, (720, 420), (1010, 450), (60, 78, 104), -1)
for i, c in enumerate([(120, 90, 60), (70, 110, 150), (90, 130, 90), (60, 70, 140)]): cv2.rectangle(fundo, (740 + i * 58, 300), (785 + i * 58, 420), c, -1)
fundo = cv2.GaussianBlur(fundo, (0, 0), 26)
cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
cmd += ["-i", audio] if audio else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono"]
p = subprocess.Popen(cmd + ["-t", str(dur), "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", saida], stdin=subprocess.PIPE)
for n in range(int(dur * FPS)):
    t = n / FPS; q = fundo.copy(); dx, dy = 9 * math.sin(t * 1.3), 7 * math.sin(t * 2.1); L = cv2.LINE_AA
    pt = lambda x, y: (int(x + dx), int(y + dy))
    cv2.ellipse(q, (int(540 + dx * .4), 1760), (430, 640), 0, 180, 360, (66, 52, 44), -1, L)
    cv2.rectangle(q, pt(475, 980), pt(605, 1190), (116, 148, 190), -1)
    cv2.ellipse(q, pt(540, 860), (165, 215), 0, 0, 360, (132, 166, 208), -1, L)
    cv2.ellipse(q, pt(540, 760), (178, 150), 0, 180, 360, (38, 40, 48), -1, L)
    for ex in (478, 602): cv2.ellipse(q, pt(ex, 850), (17, 11 if (t % 3.4) > .12 else 2), 0, 0, 360, (40, 40, 44), -1, L)
    cv2.ellipse(q, pt(540, 975), (46, int(6 + 15 * abs(math.sin(t * 9)) * (.5 + .5 * math.sin(t * 2.3)))), 0, 0, 360, (62, 58, 110), -1, L)
    p.stdin.write(np.clip(q, 0, 255).astype(np.uint8).tobytes())
p.stdin.close(); p.wait()
