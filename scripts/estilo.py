#!/usr/bin/env python3
"""Copiar o estilo de edição de um vídeo: estuda um minuto dele e guarda como uma edição que o dono escolhe no painel.

  python3 scripts/estilo.py novo <link, ou nome de um arquivo em entrada/> --nome "nome curto" [--de 2:10]
  python3 scripts/estilo.py estudar <id>                 # baixa o minuto, mede cortes e cores, monta as folhas de quadros
  python3 scripts/estilo.py perto <id> --de 3 --ate 4.5  # uma rajada de 12 quadros por segundo, para ver um movimento
  python3 scripts/estilo.py ver <id>
  python3 scripts/estilo.py pronto <id>                  # confere a ficha.md e a proposta.json e libera no painel
  python3 scripts/estilo.py lista | apagar <id>

Tudo em estudio/estilos/<id>/. Copia-se o jeito de editar, nunca o conteúdo: o vídeo estudado fica só nesta máquina.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
import concorrentes  # noqa: E402
import maquina  # noqa: E402
import resultados  # noqa: E402
from maquina import Erro  # noqa: E402

PASTA = maquina.PROPRIOS
TRECHO = 60
VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
SECOES = ("Em uma frase", "Cores", "Letra", "Ritmo", "Movimentos", "Na tela", "Som", "O que não fazer")


def da_casa() -> dict:
    return {e["id"]: e for e in json.loads(maquina.ESTILOS.read_text(encoding="utf-8"))}


def pasta(ident: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,59}", ident or "") or not (PASTA / ident / "estilo.json").is_file():
        raise Erro("Esse estilo não existe.")
    return PASTA / ident


def ler(ident: str) -> dict:
    try:
        return json.loads((pasta(ident) / "estilo.json").read_text(encoding="utf-8"))
    except ValueError:
        raise Erro("O arquivo desse estilo está com erro.") from None


def gravar(d: dict) -> dict:
    p = PASTA / d["id"] / "estilo.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)
    return d


def mudar(ident: str, **k) -> dict:
    with maquina.trava():
        return gravar(dict(ler(ident), **k))


def segundos(t) -> float:
    t = str(t or "0").strip()
    if not re.fullmatch(r"(\d{1,3}:)?\d{1,4}([.,]\d+)?", t):
        raise Erro("Escreva o começo do trecho assim: 2:10")
    *m, s = t.replace(",", ".").split(":")
    return int(m[0]) * 60 + float(s) if m else float(s)


def origem_certa(o: str) -> str:
    o = (o or "").strip()
    if not o:
        raise Erro("Cole o link do vídeo.")
    if re.match(r"https?://", o):
        try:
            resultados.rede_de(o)
        except Erro:
            raise Erro("Cole um link do YouTube, do Instagram ou do TikTok.") from None
        if not urlsplit(o).path.strip("/"):
            raise Erro("Cole o link do vídeo, não o da página inicial.")
        return o
    p = maquina.RAIZ / "entrada" / o
    if "/" in o or "\\" in o or o.startswith(".") or p.is_symlink() or not p.is_file() or p.suffix.lower() not in VIDEO:
        raise Erro("Cole um link do YouTube, do Instagram ou do TikTok, ou o nome de um vídeo que está na pasta entrada.")
    return o


def novo(origem: str, nome: str, de="0") -> dict:
    nome, origem, ini = " ".join(re.sub(r"[<>*`#\[\]|]", "", nome or "").split())[:40], origem_certa(origem), segundos(de)
    if len(nome) < 2:
        raise Erro("Dê um nome curto ao estilo.")
    with maquina.trava():
        if nome.casefold() in [e["nome"].casefold() for e in [*da_casa().values(), *maquina.proprios()]]:
            raise Erro(f"Já existe um estilo chamado {nome}.")
        base = ident = maquina.slug(nome)
        n = 2
        while ident in da_casa() or (PASTA / ident).exists():
            ident, n = f"{base}-{n}", n + 1
        (PASTA / ident).mkdir(parents=True)
        return gravar({"id": ident, "nome": nome, "origem": origem, "de": ini, "situacao": "novo", "passo": "", "erro": "", "pid": None, "criado": maquina.agora()})


def ff(*a, limite=300) -> subprocess.CompletedProcess:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *map(str, a)], capture_output=True, timeout=limite)
    if r.returncode:
        raise Erro("O ffmpeg não conseguiu ler esse vídeo.")
    return r


def medir(arq: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(arq)], capture_output=True, text=True, timeout=60)
    try:
        d = json.loads(r.stdout)
        return {"largura": d["streams"][0]["width"], "altura": d["streams"][0]["height"], "duracao": round(float(d["format"]["duration"]), 2)}
    except (ValueError, KeyError, IndexError):
        raise Erro("Esse arquivo não parece um vídeo.") from None


def cores(arq: Path) -> list[dict]:
    """As cores que mais ocupam a tela e as mais fortes, mesmo pequenas (o destaque costuma ser pouco e vivo)."""
    bruto = ff("-v", "error", "-i", arq, "-vf", "fps=1,scale=64:64", "-f", "rawvideo", "-pix_fmt", "rgb24", "-").stdout
    conta: Counter = Counter()
    soma: dict = {}
    for i in range(0, len(bruto) - 2, 3):
        r, g, b = bruto[i], bruto[i + 1], bruto[i + 2]
        c = (r >> 4, g >> 4, b >> 4)
        conta[c] += 1
        s = soma.setdefault(c, [0, 0, 0])
        s[0] += r; s[1] += g; s[2] += b
    total = sum(conta.values()) or 1
    longe = lambda c, l: all(sum(abs(a - b) for a, b in zip(c, x)) > 5 for x in l)
    fica: list = []
    for c, _ in conta.most_common():
        if len(fica) < 6 and longe(c, fica):
            fica.append(c)
    vivas = sorted((c for c, n in conta.items() if max(c) - min(c) >= 8 and n / total > .001), key=lambda c: -conta[c])
    for c in vivas:
        if len(fica) < 9 and longe(c, fica):
            fica.append(c)
    return [{"hex": "#" + "".join(f"{round(v / conta[c]):02X}" for v in soma[c]), "parte": round(conta[c] / total, 3)} for c in fica]


def folha(video: Path, saida: Path, de: float, ate: float, fps: int, colunas: int = 5, linhas: int = 4) -> None:
    larg = 216 if medir(video)["altura"] > medir(video)["largura"] else 384
    ff("-v", "error", "-ss", de, "-t", max(.1, ate - de), "-i", video, "-vf", f"fps={fps},scale={larg}:-2,tile={colunas}x{linhas}:padding=6:margin=6:color=white", "-frames:v", "1", "-q:v", "3", saida)


def baixar(d: dict, para: Path) -> Path:
    if not re.match(r"https?://", d["origem"]):
        return maquina.RAIZ / "entrada" / origem_certa(d["origem"])
    try:
        subprocess.run([concorrentes.ytdlp(), "-q", "--no-warnings", "--no-playlist", "-f", "bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b", "--download-sections", f"*{d['de']}-{d['de'] + TRECHO}",
                        "--merge-output-format", "mp4", "-o", str(para / "ref.%(ext)s"), "--", d["origem"]], capture_output=True, timeout=420, stdin=subprocess.DEVNULL)
    except (subprocess.SubprocessError, OSError):
        pass
    achou = [p for p in para.iterdir() if p.suffix.lower() in VIDEO and p.stat().st_size > 20_000]
    if not achou:
        raise Erro("Não consegui baixar esse vídeo. A rede pode ter bloqueado: salve o arquivo na pasta entrada e use o nome dele no lugar do link.")
    return achou[0]


def estudar(ident: str) -> dict:
    d, p = ler(ident), pasta(ident)
    if d["situacao"] == "pronto":
        raise Erro("Esse estilo já está pronto.")
    try:
        mudar(ident, situacao="estudando", passo="Baixando o trecho", erro="")
        est = p / "estudo"
        shutil.rmtree(est, ignore_errors=True)
        (est / "folhas").mkdir(parents=True)
        with tempfile.TemporaryDirectory() as t:
            arq = baixar(d, Path(t))
            inteiro, pula = medir(arq)["duracao"], 0 if re.match(r"https?://", d["origem"]) else d["de"]
            if pula >= inteiro - 2:
                raise Erro("O vídeo acaba antes desse ponto.")
            mudar(ident, passo="Medindo cortes e cores")
            ff("-v", "error", "-ss", pula, "-t", TRECHO, "-i", arq, "-vf", "scale='if(gt(iw,ih),-2,720)':'if(gt(iw,ih),720,-2)',fps=30", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", est / "trecho.mp4")
        m = medir(est / "trecho.mp4")
        log = ff("-i", est / "trecho.mp4", "-vf", "select='gt(scene,0.1)',metadata=print:file=-", "-an", "-f", "null", "-").stdout.decode(errors="ignore")
        m["cortes"] = []
        for x in map(float, re.findall(r"pts_time:([\d.]+)", log)):
            if not m["cortes"] or x - m["cortes"][-1] >= .3:  # uma transição conta uma vez
                m["cortes"].append(round(x, 2))
        m["cortes_por_minuto"] = round(len(m["cortes"]) / m["duracao"] * 60, 1)
        m["cores"] = cores(est / "trecho.mp4")
        m["folhas"] = []
        for i, ini in enumerate(range(0, max(1, int(m["duracao"])), 10), 1):
            nome = f"folhas/folha-{i:02d}.jpg"
            folha(est / "trecho.mp4", est / nome, ini, min(ini + 10, m["duracao"]), 2)
            m["folhas"].append({"arquivo": nome, "de": ini, "quadros_por_segundo": 2})
        (est / "medidas.json").write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return mudar(ident, situacao="estudado", passo="", pid=None, formato="reel" if m["altura"] > m["largura"] else "longo")
    except (Erro, OSError, subprocess.SubprocessError) as e:
        mudar(ident, situacao="parou", passo="", pid=None, erro=str(e) if isinstance(e, Erro) else "O estudo parou no meio. Tente de novo.")
        raise Erro(str(e)) from None


def problemas(ident: str) -> tuple[list[str], dict]:
    p, ruins, casa = pasta(ident), [], da_casa()
    ficha = (p / "ficha.md").read_text(encoding="utf-8") if (p / "ficha.md").is_file() else ""
    for s in SECOES:
        m = re.search(rf"^## {s}\s*\n(.*?)(?=^## |\Z)", ficha, re.M | re.S)
        if not m or not m[1].strip():
            ruins.append(f"ficha.md: falta a seção ## {s}")
    try:
        d = json.loads((p / "proposta.json").read_text(encoding="utf-8"))
        assert isinstance(d, dict)
    except (OSError, ValueError, AssertionError):
        return ruins + ["proposta.json: falta ou não é um JSON"], {}
    for k, maxi in (("descricao", 160), ("bom_para", 60)):
        if not isinstance(d.get(k), str) or not 5 <= len(d[k].strip()) <= maxi:
            ruins.append(f"{k}: texto de 5 a {maxi} letras")
    base = casa.get(d.get("base") if isinstance(d.get("base"), str) else "")
    if not base:
        ruins.append("base: " + ", ".join(casa))
    fs = d.get("formatos")
    if not isinstance(fs, list) or not fs or (base and any(f not in base["formatos"] for f in fs)):
        ruins.append("formatos: só os que a base atende" + (f" ({', '.join(base['formatos'])})" if base else ""))
    if not isinstance(d.get("legenda_padrao"), bool):
        ruins.append("legenda_padrao: true ou false")
    cs = d.get("cores")
    if not isinstance(cs, list) or not 3 <= len(cs) <= 6 or not all(isinstance(c, dict) and re.fullmatch(r"#[0-9A-Fa-f]{6}", str(c.get("hex"))) and str(c.get("papel") or "").strip() for c in cs):
        ruins.append('cores: de 3 a 6, cada uma {"hex": "#RRGGBB", "papel": "fundo"}')
    ms = d.get("movimentos")
    if not isinstance(ms, list) or not 1 <= len(ms) <= 3 or not all(isinstance(m, dict) and str(m.get("nome") or "").strip() and str(m.get("oque") or "").strip() for m in ms):
        ruins.append('movimentos: de 1 a 3, cada um {"nome": "…", "oque": "…"}')
    return ruins, d


def pronto(ident: str) -> dict:
    d = ler(ident)
    if d["situacao"] not in ("estudado", "pronto"):
        raise Erro("Estude o vídeo antes: python3 scripts/estilo.py estudar " + ident)
    ruins, p = problemas(ident)
    if ruins:
        raise Erro("Falta acertar:\n  " + "\n  ".join(ruins))
    return mudar(ident, situacao="pronto", **{k: p[k] for k in ("descricao", "bom_para", "base", "formatos", "legenda_padrao", "cores", "movimentos")})


def apagar(ident: str) -> None:
    with maquina.trava():
        p = pasta(ident)
        usa = [e["titulo"] for _, e in maquina.abertas() if maquina.escolhas(e)["estilo"] == ident]
        if usa:
            raise Erro(f"O vídeo “{usa[0]}” usa esse estilo. Troque a edição dele antes.")
        if maquina.config().get("estilo_reel") == ident:
            raise Erro("Esse é o estilo padrão. Escolha outro em Ajustes antes.")
        shutil.rmtree(p)


def ver(ident: str) -> str:
    d, p = ler(ident), pasta(ident)
    s = [f"{d['id']}  {d['nome']}  situação: {d['situacao']}", f"origem: {d['origem']}, a partir de {d['de']} s"]
    med = p / "estudo" / "medidas.json"
    if med.is_file():
        m = json.loads(med.read_text(encoding="utf-8"))
        s += [f"{m['largura']}×{m['altura']}, {m['duracao']} s, {m['cortes_por_minuto']} cortes por minuto", "troca de imagem em (confira nas folhas): " + ", ".join(map(str, m["cortes"])), "cores: " + ", ".join(f"{c['hex']} ({c['parte']:.1%})" for c in m["cores"]),
              "folhas (da esquerda para a direita, de cima para baixo, 2 quadros por segundo):"] + [f"  {(p / 'estudo' / f['arquivo']).relative_to(maquina.RAIZ)}, de {f['de']} s a {f['de'] + 10} s" for f in m["folhas"]]
    if d.get("erro"):
        s.append("erro: " + d["erro"])
    return "\n".join(s)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Copiar o estilo de edição de um vídeo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("novo"); n.add_argument("origem"); n.add_argument("--nome", required=True); n.add_argument("--de", default="0")
    pe = sub.add_parser("perto"); pe.add_argument("id"); pe.add_argument("--de", type=float, required=True); pe.add_argument("--ate", type=float, required=True)
    for c in ("estudar", "ver", "pronto", "apagar"):
        sub.add_parser(c).add_argument("id")
    sub.add_parser("lista")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "novo":
            print(f"criado: estudio/estilos/{novo(a.origem, a.nome, a.de)['id']}")
        elif a.cmd == "estudar":
            estudar(a.id); print(ver(a.id))
        elif a.cmd == "perto":
            v = pasta(a.id) / "estudo" / "trecho.mp4"
            if not v.is_file():
                raise Erro("Estude o vídeo antes.")
            if not 0 <= a.de < a.ate <= a.de + 3:
                raise Erro("Use um pedaço de até 3 segundos.")
            s = v.parent / f"perto-{a.de:g}-{a.ate:g}.jpg"
            folha(v, s, a.de, a.ate, 12, 6, 6)
            print(f"{s.relative_to(maquina.RAIZ)} (12 quadros por segundo)")
        elif a.cmd == "ver":
            print(ver(a.id))
        elif a.cmd == "pronto":
            pronto(a.id); print("pronto: já aparece no painel como opção de edição")
        elif a.cmd == "apagar":
            apagar(a.id); print("apagado")
        else:
            for d in maquina.proprios():
                print(f"{d['id']:<40} {d['situacao']:<10} {d['nome']}")
    except (Erro, OSError, subprocess.SubprocessError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
