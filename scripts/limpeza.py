#!/usr/bin/env python3
"""Espaço em disco: o que pesa e pode ir para a Lixeira depois que o vídeo foi postado.

  python3 scripts/limpeza.py            # só mostra
  python3 scripts/limpeza.py --fazer    # manda para a Lixeira

Só entra vídeo postado há 3 dias ou mais. Sai o que dá para refazer: o avatar (volta pelo HeyGen), as versões
antigas e os arquivos da montagem. Ficam o final.mp4, a capa, os cortes e todos os textos. Nada é apagado de vez:
o espaço volta quando o dono esvaziar a Lixeira.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
import maquina  # noqa: E402
import resultados  # noqa: E402

PESADOS = {".mp4", ".mov", ".webm", ".mkv", ".wav", ".m4a"}
REFAZ = {"recorte", "fotos", "cenas", "quadros"}


def peso(p: Path) -> int:
    if p.is_symlink():
        return 0
    return p.stat().st_size if p.is_file() else sum(x.stat().st_size for x in p.rglob("*") if x.is_file() and not x.is_symlink())


def do_projeto(e: dict, usados: dict) -> list[Path]:
    """Os arquivos de montagem, só se o projeto for mesmo desta empresa e de um vídeo só."""
    dito = str(e.get("dados", {}).get("projeto_estudio") or "")
    casa = (maquina.RAIZ / "estudio" / "projetos").resolve()
    p = (maquina.RAIZ / dito).resolve()
    if not dito or p.parent != casa or not p.is_dir() or usados.get(str(p), 0) > 1:
        return []
    saida = []
    for base, pastas, arqs in os.walk(p):  # não segue atalho: o que está fora do projeto não é dele
        for d in [d for d in pastas if d in REFAZ]:
            pastas.remove(d)
            if not (Path(base) / d).is_symlink():
                saida.append(Path(base) / d)
        saida += [Path(base) / a for a in arqs if Path(a).suffix.lower() in PESADOS and not (Path(base) / a).is_symlink()]
    return saida


def lista() -> list[dict]:
    todas, usados = maquina.todas(), {}
    for _, e in todas:
        if e.get("dados", {}).get("projeto_estudio"):
            k = str((maquina.RAIZ / e["dados"]["projeto_estudio"]).resolve())
            usados[k] = usados.get(k, 0) + 1
    saida = []
    for pasta, e in todas:
        posts = e.get("publicado", [])
        if e["situacao"] != "concluida" or not posts or max(resultados.dias_no_ar(p) for p in posts) < resultados.DIAS or not maquina.video_ok(pasta / maquina.FINAL):
            continue
        sai = list((pasta / "versoes").glob("final-v*.mp4"))
        if e.get("dados", {}).get("heygen_video_id"):  # sem o id, o avatar não volta
            sai += [x for x in (pasta / "avatar").glob("*") if x.suffix.lower() in PESADOS]
        sai = [x for x in sai + do_projeto(e, usados) if not x.is_symlink()]
        bytes_ = sum(map(peso, sai))
        if bytes_:
            saida.append({"id": e["id"], "titulo": e["titulo"], "bytes": bytes_, "itens": sai})
    return sorted(saida, key=lambda x: -x["bytes"])


def para_lixeira(p: Path) -> None:
    teste = os.environ.get("AGENCY_LIXEIRA")
    if teste:
        destino, n = Path(teste) / p.name, 2
        while destino.exists():
            destino, n = Path(teste) / f"{p.stem} {n}{p.suffix}", n + 1
        shutil.move(str(p), str(destino))
        return
    prog = next((c for c in (["/usr/bin/trash"], ["gio", "trash"]) if shutil.which(c[0])), None)
    if not prog:
        raise maquina.Erro("Não achei a Lixeira deste computador. Não apaguei nada.")
    r = subprocess.run([*prog, str(p)], capture_output=True, text=True, timeout=120)
    if r.returncode or p.exists():
        raise maquina.Erro(f"A Lixeira recusou {p.name}: {(r.stderr or r.stdout).strip()[:200]}")


def fazer() -> int:
    total = 0
    for v in lista():
        for x in v["itens"]:
            n = peso(x)
            para_lixeira(x)
            total += n
    return total


def legivel(n: int) -> str:
    return f"{n / 1e9:.1f} GB".replace(".", ",") if n >= 1e9 else f"{max(1, round(n / 1e6))} MB"


def main() -> int:
    try:
        if "--fazer" in sys.argv:
            with maquina.trava():
                print(f"{legivel(fazer())} na Lixeira.")
            return 0
        l = lista()
        for v in l:
            print(f"{legivel(v['bytes']):>8}  {v['titulo']}")
            for x in v["itens"]:
                print(f"          {x.relative_to(maquina.RAIZ.resolve()) if maquina.RAIZ.resolve() in x.parents else x}")
        print(f"total: {legivel(sum(v['bytes'] for v in l))}" if l else "Nada para limpar: só entra vídeo postado há 3 dias ou mais.")
    except (maquina.Erro, OSError, subprocess.SubprocessError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
