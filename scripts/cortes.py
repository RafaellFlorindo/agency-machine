#!/usr/bin/env python3
"""Cortes do vídeo longo: os trechos que funcionam sozinhos viram vídeo em pé, com título no alto e legenda.

  python3 scripts/cortes.py ouvir <id>     # a fala com o tempo de cada frase, para escolher os trechos
  python3 scripts/cortes.py conferir <id>  # só confere o cortes.json, sem gravar
  python3 scripts/cortes.py montar <id> [--so 2]

A IA escolhe e escreve producoes/<id>/cortes/cortes.json (formato em .claude/commands/cortes.md). O script recusa o que
começa ou termina no meio da frase, o que é curto demais e o que depende do resto do vídeo. Nada sai desta máquina.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "scripts")]
import ajustes  # noqa: E402
import maquina  # noqa: E402
from maquina import Erro  # noqa: E402

PY = REPO / "estudio" / ".ferramentas" / ".venv" / "bin" / "python"
TRANSCREVER = REPO / "estudio" / "skills" / "motion-design" / "scripts" / "transcrever.py"
FONTE = REPO / "estudio" / "skills" / "motion-design" / "engine" / "fonts" / "Inter-Variable.woff2"
MINIMO, MAXIMO = 30, 90
PENDURADO = {"e", "mas", "entao", "porque", "pois", "ai", "dai", "ele", "ela", "eles", "elas", "isso", "isto", "esse", "essa", "esses", "essas", "aquilo", "tambem", "depois", "ou", "so", "proximo", "segundo", "terceiro"}
FIM = re.compile(r"[.!?…][\"”')]*$")


def simples(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", t)


def onde(ident: str) -> Path:
    pasta, e = maquina.escolher(ident)
    if e["formato"] != "longo":
        raise Erro("Cortes são de vídeo longo.")
    if not maquina.video_ok(pasta / maquina.FINAL):
        raise Erro("O vídeo pronto não está nesta máquina.")
    return pasta


def transcrever(video: Path, saida: Path, roteiro: Path | None = None) -> list[dict]:
    if not PY.is_file():
        raise Erro("Falta o estúdio de edição: bash scripts/preparar.sh")
    r = subprocess.run([str(PY), str(TRANSCREVER), str(video), str(saida), *(["--roteiro", str(roteiro)] if roteiro else [])], capture_output=True, text=True, timeout=3600)
    if r.returncode or not saida.is_file():
        raise Erro("Não consegui ouvir o vídeo: " + r.stderr.strip()[-300:])
    return json.loads(saida.read_text(encoding="utf-8"))


def palavras(pasta: Path) -> list[dict]:
    """A fala do final.mp4 desta versão. Saiu versão nova, ouve de novo."""
    d, v = pasta / "cortes", ajustes.ler(pasta)["versao"]
    d.mkdir(exist_ok=True)
    arq = d / f"palavras-v{v}.json"
    if not arq.is_file():
        for velho in d.glob("palavras-v*"):
            velho.unlink()
        fala, tmp = pasta / "fala.txt", d / "ouvindo.json"
        transcrever(pasta / maquina.FINAL, tmp, fala if fala.is_file() else None)
        tmp.replace(arq)
        (d / "ouvindo.txt").unlink(missing_ok=True)
    return json.loads(arq.read_text(encoding="utf-8"))


def frases(ps: list[dict]) -> list[dict]:
    saida, atual = [], []
    for i, p in enumerate(ps):
        atual.append(p)
        if FIM.search(p["w"]) or i == len(ps) - 1:
            saida.append({"de": atual[0]["t"], "ate": atual[-1]["e"], "texto": " ".join(x["w"] for x in atual)})
            atual = []
    return saida


def acertar(c: dict, ps: list[dict], n: int) -> tuple[list[str], list[list[int]]]:
    """Encaixa cada parte nas palavras. Devolve os problemas e, por parte, a primeira e a última palavra."""
    ruins, partes = [], []
    diz = lambda t: ruins.append(f"corte {n}: {t}")
    for k, maxi in (("titulo", 90), ("topo", 60), ("motivo", 300)):
        if not isinstance(c.get(k), str) or not 3 <= len(c[k].strip()) <= maxi:
            diz(f"{k}: texto de 3 a {maxi} letras")
    if c.get("quadro", "inteiro") not in ("inteiro", "rosto"):
        diz("quadro: inteiro ou rosto")
    ts = c.get("partes")
    if not isinstance(ts, list) or not 1 <= len(ts) <= 4 or not all(isinstance(t, list) and len(t) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in t) and t[0] < t[1] for t in ts):
        diz("partes: de 1 a 4 pares [começo, fim], em segundos")
        return ruins, []
    for de, ate in ts:
        a = min(range(len(ps)), key=lambda i: abs(ps[i]["t"] - de))
        b = min(range(len(ps)), key=lambda i: abs(ps[i]["e"] - ate))
        if abs(ps[a]["t"] - de) > 1 or abs(ps[b]["e"] - ate) > 1 or b < a:
            diz(f"{de} a {ate}: não achei fala nesse ponto")
            continue
        if a and not FIM.search(ps[a - 1]["w"]):
            diz(f"{de}: começa no meio da frase (“… {ps[a - 1]['w']} | {ps[a]['w']} …”)")
        if not FIM.search(ps[b]["w"]):
            diz(f"{ate}: termina no meio da frase (“… {ps[b]['w']} | …”)")
        if any(a <= y and x <= b for x, y in partes):
            diz(f"{de} a {ate}: repete um trecho do mesmo corte")
        partes.append([a, b])
    if len(partes) == len(ts):
        if simples(ps[partes[0][0]]["w"]) in PENDURADO:
            diz(f"abre com “{ps[partes[0][0]]['w']}”, que depende do que veio antes")
        dur = sum(ps[b]["e"] - ps[a]["t"] for a, b in partes)
        if not MINIMO <= dur <= MAXIMO:
            diz(f"tem {dur:.0f} s; use de {MINIMO} a {MAXIMO}")
    return ruins, partes


def escolhidos(pasta: Path, ps: list[dict]) -> list[tuple[int, dict, list]]:
    try:
        cs = json.loads((pasta / "cortes" / "cortes.json").read_text(encoding="utf-8"))
        assert isinstance(cs, list) and all(isinstance(c, dict) for c in cs)
    except (OSError, ValueError, AssertionError):
        raise Erro("Falta o cortes.json, com a lista dos trechos (.claude/commands/cortes.md).") from None
    if len(cs) > 10:
        raise Erro("Até 10 cortes por vídeo. Fique com os mais fortes.")
    ruins, saida = [], []
    for n, c in enumerate(cs, 1):
        r, partes = acertar(c, ps, n)
        ruins += r
        saida.append((n, c, partes))
    if ruins:
        raise Erro("Falta acertar:\n  " + "\n  ".join(ruins))
    return saida


# ------------------------------------------------------------------ montagem

def fonte(tam: int, peso: int):
    from PIL import ImageFont
    f = ImageFont.truetype(str(FONTE), tam)
    f.set_variation_by_axes([peso] if len(f.get_variation_axes()) == 1 else [32, peso])
    return f


def escrever(texto: str, tam: int, peso: int, larg: int, alt: int, saida: Path, caixa: bool) -> None:
    """Texto branco centrado, quebrado para caber. A caixa escura garante leitura sobre qualquer imagem."""
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (larg, alt), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    while True:
        f, linhas, atual = fonte(tam, peso), [], ""
        for p in texto.split():
            tenta = (atual + " " + p).strip()
            if atual and d.textlength(tenta, font=f) > larg - 140:
                linhas.append(atual); atual = p
            else:
                atual = tenta
        linhas.append(atual)
        passo = round(tam * 1.22)
        if (len(linhas) * passo + 30 <= alt and max(d.textlength(x, font=f) for x in linhas) <= larg - 100) or tam <= 30:
            break
        tam -= 4
    y = (alt - len(linhas) * passo) // 2
    for x in linhas:
        w = d.textlength(x, font=f)
        if caixa:
            d.rounded_rectangle([(larg - w) / 2 - 26, y - 4, (larg + w) / 2 + 26, y + passo + 2], 18, fill=(11, 12, 16, 235))
        y += passo
    y = (alt - len(linhas) * passo) // 2
    for x in linhas:
        d.text((larg / 2, y + passo / 2), x, font=f, fill="white", anchor="mm", stroke_width=0 if caixa else 7, stroke_fill=(0, 0, 0, 230))
        y += passo
    img.save(saida)


def blocos(ps: list[dict]) -> list[dict]:
    """A legenda em pedaços curtos, que trocam na pausa ou na pontuação."""
    saida, atual = [], []
    for i, p in enumerate(ps):
        atual.append(p)
        prox = ps[i + 1] if i + 1 < len(ps) else None
        cheio = prox and len(" ".join(x["w"] for x in atual + [prox])) > 24
        if not prox or cheio or re.search(r"[.!?…,;:]$", p["w"]) or prox["t"] - p["e"] > .5:
            saida.append({"de": atual[0]["t"], "ate": p["e"], "texto": " ".join(x["w"] for x in atual)})
            atual = []
    return saida


def montar_um(pasta: Path, n: int, c: dict, partes: list, ps: list[dict], dur_total: float) -> dict:
    saida = pasta / "cortes" / f"corte-{n}.mp4"
    trechos, fala, t0 = [], [], 0.0
    for a, b in partes:
        antes = ps[a - 1]["e"] if a else 0
        depois = ps[b + 1]["t"] if b + 1 < len(ps) else dur_total
        de, ate = max(ps[a]["t"] - .12, (ps[a]["t"] + antes) / 2, 0), min(ps[b]["e"] + .25, (ps[b]["e"] + depois) / 2, dur_total)
        de, ate = round(de * 30) / 30, round(ate * 30) / 30
        fala += [{"w": p["w"], "t": p["t"] - de + t0, "e": p["e"] - de + t0} for p in ps[a:b + 1]]
        trechos.append((de, ate)); t0 += ate - de
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        escrever(c["topo"].strip(), 68, 800, 1080, 340, t / "topo.png", True)
        escrever("", 40, 800, 1080, 220, t / "nada.png", False)
        lista, agora = [], 0.0
        bl = blocos(fala)
        for i, b in enumerate(bl):
            fim = bl[i + 1]["de"] if i + 1 < len(bl) and bl[i + 1]["de"] - b["ate"] < .5 else min(b["ate"] + .15, t0)
            if b["de"] - agora > .02:
                lista.append(("nada.png", b["de"] - agora)); agora = b["de"]
            escrever(b["texto"], 64, 800, 1080, 220, t / f"l{i}.png", False)
            lista.append((f"l{i}.png", max(.04, fim - agora))); agora = max(fim, agora + .04)
        lista.append(("nada.png", max(.1, t0 - agora + .5)))
        (t / "legenda.txt").write_text("ffconcat version 1.0\n" + "".join(f"file {a}\nduration {s:.3f}\n" for a, s in lista) + "file nada.png\n")
        entra = []
        for de, ate in trechos:
            entra += ["-ss", f"{de:.4f}", "-t", f"{ate - de:.4f}", "-i", str(pasta / maquina.FINAL)]
        k = len(trechos)
        f = []
        for i, (de, ate) in enumerate(trechos):
            d = ate - de
            f.append(f"[{i}:v]fps=30,setpts=PTS-STARTPTS,setsar=1[v{i}];[{i}:a]aresample=48000,asetpts=PTS-STARTPTS,afade=t=in:d=0.01,afade=t=out:st={max(0, d - .02):.3f}:d=0.02[a{i}]")
        f.append("".join(f"[v{i}][a{i}]" for i in range(k)) + f"concat=n={k}:v=1:a=1[v][a]")
        if c.get("quadro") == "rosto":
            f.append("[v]scale=-2:1920,crop=1080:1920[base]")
        else:
            f.append("[v]split[x][y];[x]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,gblur=sigma=14,eq=brightness=-0.18,scale=1080:1920[fundo];[y]scale=1080:-2[frente];[fundo][frente]overlay=0:(H-h)/2[base]")
        f.append(f"[{k}:v]format=rgba[topo];[{k + 1}:v]fps=30,format=rgba[leg];[base][topo]overlay=0:230[c1];[c1][leg]overlay=0:1290:eof_action=pass,format=yuv420p[vf];[a]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[af]")
        parte = saida.with_name(f"corte-{n}.parte.mp4")
        r = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", "-y", *entra, "-i", "topo.png", "-f", "concat", "-i", "legenda.txt", "-filter_complex", ";".join(f), "-map", "[vf]", "-map", "[af]", "-t", f"{t0:.3f}",
                            "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(parte)], capture_output=True, text=True, timeout=1800, cwd=tmp)
        if r.returncode:
            parte.unlink(missing_ok=True)
            raise Erro(f"corte {n}: a montagem falhou. {r.stderr.strip()[-300:]}")
        # ouve o que ficou: a emenda pode ter comido uma palavra
        ouvido = [simples(p["w"]) for p in transcrever(parte, t / "ouvido.json")]
        dito = [simples(p["w"]) for p in fala]
        parte.replace(saida)
    igual = difflib.SequenceMatcher(None, dito, ouvido, autojunk=False).ratio()
    return {"n": n, "titulo": c["titulo"].strip(), "topo": c["topo"].strip(), "motivo": c["motivo"].strip(), "post": str(c.get("post") or "").strip()[:600], "duracao": round(t0, 1), "fala_confere": round(igual, 2),
            "versao": ajustes.ler(pasta)["versao"]}


def prontos(pasta: Path) -> list[dict]:
    try:
        l = json.loads((pasta / "cortes" / "prontos.json").read_text(encoding="utf-8"))
        return [dict(c, velho=c.get("versao") != ajustes.ler(pasta)["versao"]) for c in l if (pasta / "cortes" / f"corte-{c['n']}.mp4").is_file()]
    except (OSError, ValueError, TypeError, KeyError):
        return []


def montar(pasta: Path, so: int | None) -> list[dict]:
    ps = palavras(pasta)
    cs = escolhidos(pasta, ps)
    if so and so not in [n for n, _, _ in cs]:
        raise Erro(f"Não há corte {so}.")
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nk=1:nw=1", str(pasta / maquina.FINAL)], capture_output=True, text=True, timeout=60)
    feitos = {c["n"]: {k: v for k, v in c.items() if k != "velho"} for c in prontos(pasta) if c["n"] in [n for n, _, _ in cs]}
    for n, c, partes in cs:
        if so in (None, n):
            feitos[n] = montar_um(pasta, n, c, partes, ps, float(r.stdout))
            print(f"corte {n}: {feitos[n]['duracao']} s, a fala confere em {feitos[n]['fala_confere']:.0%}", flush=True)
    for velho in (pasta / "cortes").glob("corte-*.mp4"):  # o que saiu da lista não pode continuar no painel
        if velho.stem[6:] not in [str(n) for n in feitos]:
            velho.unlink()
    (pasta / "cortes" / "prontos.json").write_text(json.dumps([feitos[n] for n in sorted(feitos)], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return prontos(pasta)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Cortes do vídeo longo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("ouvir", "conferir", "montar"):
        p = sub.add_parser(c); p.add_argument("id")
    p.add_argument("--so", type=int)
    a = ap.parse_args(argv)
    try:
        import PIL  # noqa: F401
    except ImportError:
        if a.cmd == "montar" and PY.is_file() and not os.environ.get("CORTES_PY"):
            os.environ["CORTES_PY"] = "1"
            os.environ["AGENCY_RAIZ"] = str(maquina.RAIZ)
            os.execv(str(PY), [str(PY), str(Path(__file__).resolve()), *(argv or sys.argv[1:])])
    try:
        pasta = onde(a.id)
        if a.cmd == "ouvir":
            for f in frases(palavras(pasta)):
                print(f"[{f['de']:.2f} a {f['ate']:.2f}] {f['texto']}")
        elif a.cmd == "conferir":
            cs = escolhidos(pasta, palavras(pasta))
            print(f"{len(cs)} corte(s) em ordem.")
        else:
            baixos = [c for c in montar(pasta, a.so) if c["fala_confere"] < .85]
            for c in baixos:
                print(f"aviso: ouça o corte {c['n']}: a fala montada não bate bem com a original")
    except (Erro, OSError, subprocess.SubprocessError, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
