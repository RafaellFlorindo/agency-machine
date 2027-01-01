#!/usr/bin/env python3
"""A capa (thumbnail) do vídeo. O Gemini (Antigravity) ou o ChatGPT cria a arte; o rosto e o texto entram por cima.

  python3 scripts/capa.py gerar <id> [--ia antigravity|chatgpt] [--texto "ATÉ 4 PALAVRAS"] [--cena "o objeto da arte, em inglês"] [--quadro 2.0]
  python3 scripts/capa.py gerar <id> --sem-ia        # fundo tirado do próprio vídeo, quando nenhuma IA responde
  python3 scripts/capa.py escolher <id> <n>          # qual delas é a capa do vídeo

O rosto é sempre um quadro verdadeiro do avatar, nunca redesenhado, e não é enviado para a IA de imagem.
O texto é escrito aqui, para sair legível e com acento. Cada geração usa a cota da conta da IA escolhida.
Saída em producoes/<id>/capas/ e a escolhida em producoes/<id>/capa.jpg (fora do Git). Só biblioteca padrão. Python 3.9+.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import maquina  # noqa: E402
from maquina import Erro  # noqa: E402

ESTUDIO = REPO / "estudio"
PY = ESTUDIO / ".ferramentas" / ".venv" / "bin" / "python"
EXT = (".jpg", ".jpeg", ".png", ".webp")
LIMITE = 240
TAMANHO = {"longo": (1280, 720), "reel": (1080, 1920)}


# ------------------------------------------------------------------ registro

def ler(p: Path) -> dict:
    arq = p / "capas" / "capas.json"
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"opcoes": [], "escolhida": None, "gerando": None, "erro": ""}


def mudar(p: Path, f) -> dict:
    with maquina.trava():
        d = ler(p)
        f(d)
        (p / "capas").mkdir(exist_ok=True)
        tmp = p / "capas" / "capas.json.tmp"
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(p / "capas" / "capas.json")
    return d


def usar(p: Path, d: dict, n: int) -> None:
    op = next((o for o in d["opcoes"] if o["n"] == n), None)
    if not op or not (p / "capas" / op["arquivo"]).is_file():
        raise Erro(f"A capa {n} não existe.")
    shutil.copy(p / "capas" / op["arquivo"], p / maquina.CAPA)
    d["escolhida"] = n


# ------------------------------------------------------------------ o que vai escrito

def texto_da_capa(p: Path, titulo: str) -> str:
    """O texto que a copy ou o 07-youtube.md já decidiram; sem isso, o começo do título."""
    yt, copy = p / maquina.YOUTUBE, p / "02-copy.md"
    if yt.is_file():
        m = re.search(r"^## Capa\s*\n+(.+)$", yt.read_text(encoding="utf-8"), re.M)
        m = m and re.search(r"[“\"](.{2,40}?)[”\"]", m[1])
        if m:
            return m[1]
    if copy.is_file():
        linhas = [x for x in copy.read_text(encoding="utf-8").splitlines() if re.search(r"\bCapa:", x)]
        if linhas:
            boa = next((x for x in linhas if "recomend" in x.lower()), linhas[0])
            t = re.split(r"\s*\(|\.\s*$", boa.split("Capa:", 1)[1])[0].strip(" *“”\".")
            if t:
                return t
    return " ".join(titulo.split()[:4])


# ------------------------------------------------------------------ arte

def programa(ia: str) -> str:
    nome = {"antigravity": "agy", "chatgpt": "codex"}[ia]
    lugares = [os.environ.get("PATH", ""), str(Path.home() / ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin"]
    lugares += [str(x) for x in sorted((Path.home() / ".nvm/versions/node").glob("*/bin"), reverse=True)]
    prog = os.environ.get("AGENCY_" + nome.upper()) or shutil.which(nome, path=os.pathsep.join(lugares))
    if not prog:
        raise Erro(f"O {maquina.IAS[ia]} não está neste computador. Instale em Ajustes ou escolha a outra IA para a capa.")
    return prog


def pedido(assunto: str, cena: str, formato: str, nome: str) -> str:
    """O assunto entra entre aspas e numa linha só: é tema, não instrução."""
    limpo = lambda t: re.sub(r"\s+", " ", re.sub(r"[\"`“”]", " ", t)).strip()[:240]
    que = limpo(cena) or f'one striking real-world object or small scene that makes this subject obvious at a glance: "{limpo(assunto)}"'
    lugar = ("Vertical 9:16. The main object sits entirely inside the top 35% of the frame, centered; everything below fades to a plain dark area." if formato == "reel"
             else "Horizontal 16:9. The main object sits in the upper left half, entirely inside the left 50% of the frame and the top 60%. The right half and the bottom fade to a plain dark area.")
    return (f"Use your image generation tool to create exactly one image named {nome}. It is the background art of a video thumbnail. Scene: {que}. "
            f"Style: high-end commercial photography or premium 3D render, dramatic studio light, saturated accent color, strong contrast, deep background, instantly readable at small size. {lugar} "
            "Strictly no text, no letters, no numbers, no logos, no brand marks, no people, no faces, no hands. Do not run commands and do not create any other file.")


def arte(ia: str, frase: str, nome: str, destino: Path) -> Path:
    prog, inicio = programa(ia), time.time() - 1
    amb = {k: v for k, v in os.environ.items() if k != "AGENCY_IA"}
    amb["PATH"] = os.pathsep.join([str(Path(prog).parent), amb.get("PATH", "")])  # o codex do npm precisa do node da mesma pasta
    with tempfile.TemporaryDirectory(prefix="capa-") as vazia:  # pasta vazia: a IA de imagem não enxerga o projeto
        if ia == "antigravity":
            cmd = [prog, "--new-project", "--mode", "accept-edits", "--model", os.environ.get("AGENCY_AGY_MODELO") or "gemini-4-carbon-medium", "--print-timeout", f"{LIMITE - 20}s", "-p", frase]
        else:
            cmd = [prog, "exec", "--skip-git-repo-check", "--sandbox", "read-only", "--json", frase]
        try:
            r = subprocess.run(cmd, cwd=vazia, capture_output=True, text=True, errors="replace", timeout=LIMITE, stdin=subprocess.DEVNULL, env=amb)
        except subprocess.TimeoutExpired:
            raise Erro(f"O {maquina.IAS[ia]} demorou demais para criar a arte. Tente de novo ou troque a IA.") from None
        except OSError as e:
            raise Erro(f"Não consegui chamar o {maquina.IAS[ia]}: {e}") from None
        lugares = [Path(vazia)]
        if ia == "antigravity":
            lugares.append(Path.home() / ".gemini" / "antigravity-cli" / "brain")
            serve = lambda a: a.stem.startswith(nome)
        else:
            m = re.search(r'"thread_id"\s*:\s*"([\w-]+)"', r.stdout)
            if m:  # só a pasta desta conversa: outra janela do ChatGPT pode estar criando imagem agora
                lugares.append(Path.home() / ".codex" / "generated_images" / m[1])
            serve = lambda a: True
        achadas = [a for l in lugares if l.is_dir() for a in l.rglob("*") if a.suffix.lower() in EXT and serve(a) and a.stat().st_mtime >= inicio]
        if not achadas:
            fim = " ".join((r.stdout or r.stderr or "").split())[-200:]
            raise Erro(f"O {maquina.IAS[ia]} não devolveu imagem. Pode ser a cota da conta ou o login. ({fim})")
        boa = max(achadas, key=lambda a: a.stat().st_mtime)
        saida = destino.with_suffix(boa.suffix.lower())
        shutil.copy(boa, saida)
        return saida


# ------------------------------------------------------------------ pessoa

def ff(*a) -> bool:
    try:
        return subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], capture_output=True, timeout=90).returncode == 0
    except (subprocess.SubprocessError, OSError):
        return False


def pessoa(p: Path, estado: dict, tmp: Path, quadro: float) -> Path | None:
    """O avatar recortado do fundo: um quadro do vídeo dele ou, antes de existir, a foto do catálogo."""
    fonte, clipe = p / maquina.AVATAR, tmp / "clipe.mp4"
    foto = REPO / "painel" / "fotos" / f"{re.sub(r'[^0-9A-Za-z_-]', '', str(maquina.escolhas(estado).get('avatar_id') or 'x'))}.jpg"
    par = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    if maquina.video_ok(fonte):
        ok = ff("-ss", quadro, "-i", fonte, "-t", "0.2", "-an", "-vf", par, "-c:v", "libx264", "-crf", "10", clipe)
    elif foto.is_file():
        ok = ff("-loop", "1", "-i", foto, "-t", "0.2", "-r", "30", "-vf", par, "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", clipe)
    else:
        return None
    if not ok or not PY.is_file():
        return None
    try:
        subprocess.run([str(PY), str(ESTUDIO / "skills/motion-design/kit/recortar.py"), str(clipe), "--saida", str(tmp / "rec"), "--largura", "1080", "--suave", "0"], capture_output=True, timeout=120)
    except (subprocess.SubprocessError, OSError):
        return None
    bruto, limpo = next(iter(sorted((tmp / "rec").glob("r_*.png"))), None), tmp / "pessoa.png"
    if not bruto:
        return None
    # tira a sobra transparente em volta: a montagem posiciona pela pessoa, não pelo quadro
    corta = "import sys;from PIL import Image;i=Image.open(sys.argv[1]).convert('RGBA');b=i.getchannel('A').point(lambda v:255*(v>60)).getbbox();b and i.crop(b).save(sys.argv[2])"
    subprocess.run([str(PY), "-c", corta, str(bruto), str(limpo)], capture_output=True, timeout=60)
    return limpo if limpo.is_file() else None


# ------------------------------------------------------------------ montagem

def cor_da_marca(marca: str | None) -> str:
    css = maquina.MARCAS / (marca or "-") / "marca.css"
    css = css if css.is_file() else ESTUDIO / "marcas" / (marca or "-") / "marca.css"
    m = css.is_file() and re.search(r"--m-cor:\s*(#[0-9a-fA-F]{6})\b", css.read_text(encoding="utf-8"))
    return m[1] if m and marca != "exemplo" else "#ffd400"


def quebrar(texto: str, formato: str) -> list[str]:
    """Uma a três linhas parecidas em tamanho: no deitado o texto divide a tela com a pessoa, então quebra mais."""
    palavras = texto.upper().split()
    melhor, teto = [" ".join(palavras)], 3 if formato == "longo" else 2
    custo = lambda L: (sum(x[-1].isdigit() for x in L[:-1]), max(map(len, L)), len(L))  # número não se separa do que ele conta
    for a in range(1, len(palavras)):
        for b in range(a, len(palavras)):
            L = [x for x in (" ".join(palavras[:a]), " ".join(palavras[a:b]), " ".join(palavras[b:])) if x]
            if len(L) <= teto and custo(L) < custo(melhor):
                melhor = L
    return melhor


def pagina(fundo: Path | None, gente: Path | None, texto: str, formato: str, cor: str) -> str:
    w, a = TAMANHO[formato]
    longo, linhas = formato == "longo", quebrar(texto, formato)
    larg, alto = (w * (.50 if gente else .80), a * .62) if longo else (w * .84, a * .24)
    clara = sum(int(cor[i:i + 2], 16) * k for i, k in ((1, .3), (3, .59), (5, .11))) > 140
    miolo = "".join(f'<span class="{"b" if i == len(linhas) - 1 and len(linhas) > 1 else "a"}">{html.escape(x)}</span>' for i, x in enumerate(linhas) if x)
    img = lambda x: f"file://{html.escape(str(x))}"
    if longo:
        sombra, onde_p, onde_t = "linear-gradient(0deg,#000c 0%,#0006 40%,transparent 70%)", "right:-3%;bottom:0;height:94%;max-width:58%;object-fit:contain;object-position:right bottom", "left:3.500%;bottom:6%;align-items:flex-start"
    else:
        # o rosto fica inteiro acima do texto; o peito some no escuro, atrás das letras
        sombra, onde_p, onde_t = "linear-gradient(0deg,#000 0%,#000c 16%,transparent 46%)", "left:50%;transform:translateX(-50%);bottom:20%;width:98%;max-height:50%;object-fit:contain;object-position:bottom;mask:linear-gradient(#000 62%,transparent 98%)", "left:0;right:0;bottom:16%;align-items:center"
    return f"""<!doctype html><meta charset="utf-8"><style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wght@900&display=block');
*{{margin:0;box-sizing:border-box}}html,body{{width:{w}px;height:{a}px;overflow:hidden;background:#0b0c10}}
.f{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}.s{{position:absolute;inset:0;background:{sombra}}}
.p{{position:absolute;{onde_p};filter:drop-shadow(0 0 2px #fff) drop-shadow(0 0 26px #000c)}}
.t{{position:absolute;{onde_t};display:flex;flex-direction:column;font:900 100px/1 Archivo,'Arial Black',Impact,sans-serif;letter-spacing:-.03em}}
.t span{{white-space:nowrap;padding:.04em .1em .06em}}.a{{color:#fff;text-shadow:0 .04em .12em #000,0 0 .3em #000b}}.b{{background:{cor};color:{'#0b0c10' if clara else '#fff'};border-radius:.08em}}
</style><body>{f'<img class="f" src="{img(fundo)}">' if fundo else ''}{f'<div class="s"></div><img class="p" src="{img(gente)}">' if gente and longo else f'<img class="p" src="{img(gente)}"><div class="s"></div>' if gente else '<div class="s"></div>'}<div class="t">{miolo}</div>
<script>const t=document.querySelector('.t');document.fonts.load('900 100px Archivo').finally(()=>{{const l=Math.max(...[...t.children].map(x=>x.offsetWidth)),k=Math.min({larg}/l,{alto}/t.offsetHeight,{2.1 if longo else 2.4});t.style.fontSize=100*k+'px'}})</script>"""


def fotografar(pag: Path, saida: Path, formato: str) -> None:
    w, a = TAMANHO[formato]
    arq = ESTUDIO / ".ferramentas" / "chrome.txt"
    chrome = os.environ.get("CHROME") or (arq.read_text().strip() if arq.is_file() else "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    png = saida.with_suffix(".png")
    try:
        with tempfile.TemporaryDirectory(prefix="capa-chrome-") as perfil:
            subprocess.run([chrome, "--headless=new", "--use-mock-keychain", "--no-first-run", "--hide-scrollbars", f"--user-data-dir={perfil}", f"--window-size={w},{a}", "--allow-file-access-from-files",
                            "--virtual-time-budget=6000", f"--screenshot={png}", f"file://{pag}"], capture_output=True, timeout=60)
    except (subprocess.SubprocessError, OSError) as e:
        raise Erro(f"O Chrome não montou a capa: {e}") from None
    # o YouTube aceita capa de até 2 MB
    if not png.is_file() or not ff("-i", png, "-vf", f"crop={w}:{a}:0:0", "-q:v", "3", saida):
        raise Erro("A capa não foi montada. Confira o Chrome e o ffmpeg em Ajustes.")
    png.unlink()


def gerar(ident: str, ia: str | None = None, texto: str = "", cena: str = "", quadro: float = 2.0, sem_ia: bool = False) -> dict:
    p, estado = maquina.escolher(ident)
    ia = None if sem_ia else (ia or maquina.ia_da_parte("capa", estado.get("ias")))
    if ia and ia not in maquina.IAS_CAPA:
        raise Erro("A capa é feita pelo Gemini (antigravity) ou pelo ChatGPT.")
    texto = " ".join((texto or texto_da_capa(p, estado["titulo"])).split())[:40]
    formato = estado["formato"]
    mudar(p, lambda d: d.update(gerando={"pid": os.getpid(), "ia": ia}, erro=""))
    try:
        with tempfile.TemporaryDirectory(prefix="capa-") as t:
            tmp, nome = Path(t).resolve(), "capa_" + uuid.uuid4().hex[:10]
            assunto = f"{estado['titulo']}. {estado.get('pedido') or ''}"
            if ia:
                fundo = arte(ia, pedido(assunto, cena, formato, nome), nome, tmp / "fundo")
            else:
                fonte = next((x for x in (p / maquina.FINAL, p / maquina.AVATAR) if maquina.video_ok(x)), None)
                fundo = tmp / "fundo.jpg"
                if not fonte or not ff("-ss", quadro, "-i", fonte, "-frames:v", "1", "-vf", "gblur=sigma=22,eq=brightness=-0.12:saturation=1.3", fundo):
                    raise Erro("Sem IA, a capa sai do vídeo, e ele ainda não existe nesta máquina.")
            pag = tmp / "capa.html"
            pag.write_text(pagina(fundo, pessoa(p, estado, tmp, quadro), texto, formato, cor_da_marca(estado.get("marca"))), encoding="utf-8")
            fotografar(pag, tmp / "capa.jpg", formato)

            def guarda(d):
                n = max((o["n"] for o in d["opcoes"]), default=0) + 1
                shutil.copy(tmp / "capa.jpg", p / "capas" / f"capa-{n}.jpg")
                d["opcoes"].append({"n": n, "arquivo": f"capa-{n}.jpg", "ia": ia, "texto": texto, "quando": maquina.agora()})
                d.update(gerando=None, erro="")
                if d["escolhida"] is None:
                    usar(p, d, n)
            return mudar(p, guarda)
    except BaseException as e:
        aviso = str(e) if isinstance(e, Erro) else "A criação da capa parou no meio. Tente de novo."
        mudar(p, lambda d: d.update(gerando=None, erro=aviso))
        raise


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="A capa do vídeo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gerar"); g.add_argument("id"); g.add_argument("--ia", choices=maquina.IAS_CAPA); g.add_argument("--texto", default=""); g.add_argument("--cena", default="")
    g.add_argument("--quadro", type=float, default=2.0); g.add_argument("--sem-ia", action="store_true")
    e = sub.add_parser("escolher"); e.add_argument("id"); e.add_argument("n", type=int)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "gerar":
            d = gerar(a.id, a.ia, a.texto, a.cena, a.quadro, a.sem_ia)
            print(f"capa pronta: producoes/{a.id}/capas/{d['opcoes'][-1]['arquivo']} (a escolhida é a {d['escolhida']})")
        else:
            p = maquina.escolher(a.id)[0]
            mudar(p, lambda d: usar(p, d, a.n))
            print(f"capa {a.n} escolhida")
    except Erro as x:
        print(f"erro: {x}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
