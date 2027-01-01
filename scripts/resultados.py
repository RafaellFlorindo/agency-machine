#!/usr/bin/env python3
"""Onde cada vídeo foi postado e quanto rendeu, comparado com o normal da própria conta. Sem custo e sem chave.

  python3 scripts/resultados.py publicado <id> <link do post>
  python3 scripts/resultados.py views <id> youtube|instagram|tiktok <número>   # o Instagram não mostra as visualizações a quem está de fora
  python3 scripts/resultados.py atualizar                                      # lê o que é público no YouTube e no TikTok
  python3 scripts/resultados.py resumo                                         # o que rendeu, para quem vai escrever o próximo

"× o normal" é a visualização dividida pela mediana dos outros vídeos da mesma rede e formato. Só conta vídeo com
3 dias ou mais no ar, e só aparece com pelo menos 4 outros para comparar: antes disso seria palpite.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
import concorrentes  # noqa: E402
import maquina  # noqa: E402
from maquina import Erro  # noqa: E402

DIAS, OUTROS = 3, 4
ANDAMENTO = maquina.RAIZ / ".resultados.json"
CASAS = {"youtube": ("youtube.com", "youtu.be"), "instagram": ("instagram.com",), "tiktok": ("tiktok.com",)}


def rede_de(url: str) -> str:
    casa = (urlsplit(maquina.link_certo(url)).hostname or "").lower()
    rede = next((r for r, cs in CASAS.items() if any(casa == c or casa.endswith("." + c) for c in cs)), None)
    if not rede:
        raise Erro("Cole o link do post no YouTube, no Instagram ou no TikTok.")
    return rede


def publicado(ident: str, url: str) -> dict:
    url, rede = url.strip(), rede_de(url)
    pasta, e = maquina.escolher(ident)
    if e["situacao"] != "concluida":
        raise Erro("Esse vídeo ainda não está pronto.")
    lista = [p for p in e.get("publicado", []) if p["rede"] != rede]
    antes = next((p for p in e.get("publicado", []) if p["rede"] == rede and p["url"] == url), None)
    lista.append(antes or {"rede": rede, "url": url, "em": maquina.agora(), "views": None, "lido": None})
    e["publicado"] = lista
    maquina.gravar(pasta, e, f"publicado no {maquina.REDES[rede]}")
    return e


def tirar(ident: str, rede: str) -> None:
    pasta, e = maquina.escolher(ident)
    fica = [p for p in e.get("publicado", []) if p["rede"] != rede]
    if len(fica) == len(e.get("publicado", [])):
        raise Erro("Esse vídeo não está marcado nessa rede.")
    e["publicado"] = fica
    maquina.gravar(pasta, e, f"desmarcado do {maquina.REDES[rede]}")


def views(ident: str, rede: str, n) -> None:
    if isinstance(n, bool) or not re.fullmatch(r"\d{1,11}", str(n).strip().replace(".", "")):
        raise Erro("Escreva só o número de visualizações.")
    pasta, e = maquina.escolher(ident)
    p = next((p for p in e.get("publicado", []) if p["rede"] == rede), None)
    if not p:
        raise Erro("Cole antes o link do post.")
    p.update(views=int(str(n).strip().replace(".", "")), lido=maquina.agora())
    maquina.gravar(pasta, e, f"visualizações do {maquina.REDES[rede]}")


def situacao() -> dict:
    try:
        d = json.loads(ANDAMENTO.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def marcar(**k) -> None:
    tmp = ANDAMENTO.with_suffix(".tmp")
    tmp.write_text(json.dumps({**situacao(), **k}, ensure_ascii=False), encoding="utf-8")
    tmp.replace(ANDAMENTO)


def atualizar() -> str:
    """A internet demora: lê sem a trava e só grava com ela, para o painel não esperar."""
    alvo = [(e["id"], p["rede"], p["url"]) for _, e in maquina.todas() for p in e.get("publicado", []) if p["rede"] != "instagram"]
    falhou = 0
    for ident, rede, url in alvo:
        d = concorrentes.yt("--no-playlist", "--", url) or {}
        if not isinstance(d.get("view_count"), int):
            falhou += 1
            continue
        with maquina.trava():
            pasta, e = maquina.escolher(ident)
            p = next((p for p in e.get("publicado", []) if p["rede"] == rede and p["url"] == url), None)
            if not p:
                continue
            p.update(views=d["view_count"], lido=maquina.agora())
            if re.fullmatch(r"\d{8}", str(d.get("upload_date") or "")):
                dia = datetime.strptime(d["upload_date"], "%Y%m%d").astimezone()
                if dia < datetime.now().astimezone():
                    p["em"] = dia.isoformat(timespec="seconds")
            maquina.gravar(pasta, e, f"visualizações do {maquina.REDES[rede]}")
    aviso = f"Não consegui ler {falhou} de {len(alvo)}. O link está certo e o vídeo é público?" if falhou else ""
    marcar(pid=None, em=maquina.agora(), aviso=aviso)
    return aviso or f"{len(alvo)} lido(s)."


def dias_no_ar(p: dict) -> float:
    try:
        return (datetime.now().astimezone() - datetime.fromisoformat(p["em"]).astimezone()) / timedelta(days=1)
    except (KeyError, TypeError, ValueError):
        return 0


def tabela() -> list[dict]:
    """Um item por post, do que mais rendeu para o que menos rendeu. Sem base para comparar, a nota fica vazia."""
    posts = [dict(p, id=e["id"], titulo=e["titulo"], formato=e["formato"], estilo=maquina.escolhas(e)["estilo"], duracao=e["duracao_alvo_s"], dias=round(dias_no_ar(p), 1))
             for _, e in maquina.todas() for p in e.get("publicado", [])]
    for p in posts:
        outros = [x["views"] for x in posts if x is not p and (x["rede"], x["formato"]) == (p["rede"], p["formato"]) and x["views"] is not None and x["dias"] >= DIAS]
        normal = median(outros) if len(outros) >= OUTROS else 0
        p["nota"] = round(p["views"] / normal, 1) if normal and p["views"] is not None and p["dias"] >= DIAS else None
    return sorted(posts, key=lambda p: (p["nota"] is not None, p["nota"] or 0, p["views"] or 0), reverse=True)


def gancho(ident: str) -> str:
    pasta, e = maquina.escolher(ident)
    try:
        g = maquina.GANCHO.findall((pasta / "02-copy.md").read_text(encoding="utf-8"))
    except OSError:
        return ""
    n = str(maquina.escolhas(e).get("gancho") or next((n for n, t in g if re.search("recomend", t, re.I)), g[0][0] if g else ""))
    return next((re.split(r"\s+[—–-]\s+", t)[0] for x, t in g if x == n), "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Onde foi postado e quanto rendeu")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("publicado"); p.add_argument("id"); p.add_argument("link")
    v = sub.add_parser("views"); v.add_argument("id"); v.add_argument("rede", choices=list(CASAS)); v.add_argument("n")
    sub.add_parser("atualizar"); sub.add_parser("resumo")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "publicado":
            with maquina.trava():
                publicado(a.id, a.link)
            print("anotado")
        elif a.cmd == "views":
            with maquina.trava():
                views(a.id, a.rede, a.n)
            print("anotado")
        elif a.cmd == "atualizar":
            print(atualizar())
        else:
            t = tabela()
            com = [x for x in t if x["nota"] is not None]
            if not com:
                print(f"Ainda não dá para dizer o que rende: são {len(t)} posts, e a comparação pede 5 da mesma rede e formato, com {DIAS} dias no ar e as visualizações lidas.")
            for x in com:
                print(f"{x['nota']}× o normal  {x['views']} no {maquina.REDES[x['rede']]}, {x['formato']} de {x['duracao']} s, edição {x['estilo']}\n   {x['titulo']}\n   gancho: {gancho(x['id']) or '(sem copy)'}")
    except (Erro, OSError) as e:
        if a.cmd == "atualizar":
            marcar(pid=None, aviso=str(e))
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
