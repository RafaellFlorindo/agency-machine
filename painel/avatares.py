#!/usr/bin/env python3
"""Atualiza a lista de avatares e vozes do HeyGen que o painel mostra (painel/fotos/avatares.json).

O HeyGen é ligado na IA, não no painel, então quem busca é ela (comando /avatares):
chama list_avatar_looks e list_voices, com ownership/type "private", e roda:

  python3 painel/avatares.py --da-sessao         # lê as respostas mais recentes na conversa do Claude Code ou do Codex
  python3 painel/avatares.py respostas.json      # ou de um arquivo {"avatares": {...}, "vozes": {...}}

As fotos e as amostras de voz vão para painel/fotos/ (fora do Git: são de pessoas reais e os links vencem).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

AQUI = Path(__file__).resolve().parent
FOTOS = AQUI / "fotos"
SAIDA = FOTOS / "avatares.json"


def respostas(x):
    """Todas as listas {"items": [...]} que houver dentro de uma linha de conversa, em qualquer formato."""
    if isinstance(x, str):
        if 'items' in x and x.lstrip()[:1] in "[{":
            try:
                yield from respostas(json.loads(x))
            except ValueError:
                pass
    elif isinstance(x, dict):
        if isinstance(x.get("items"), list) and x["items"] and isinstance(x["items"][0], dict):
            yield x
        for v in x.values():
            yield from respostas(v)
    elif isinstance(x, list):
        for v in x:
            yield from respostas(v)


def linhas(arq: Path):
    with arq.open(encoding="utf-8", errors="replace") as f:
        yield from f


def da_sessao(casa: Path = Path.home()) -> dict:
    """Procura nas conversas do Claude Code desta pasta e nas do Codex (ChatGPT), da mais nova para a mais antiga."""
    pastas = {str(AQUI.parent), os.environ.get("AGENCY_RAIZ") or os.getcwd()}  # a conversa pode ser a de outra empresa
    arquivos = [a for p in pastas for a in (casa / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", p)).glob("*.jsonl")]
    arquivos += ((Path(os.environ["CODEX_HOME"]) if os.environ.get("CODEX_HOME") and casa == Path.home() else casa / ".codex") / "sessions").glob("*/*/*/*.jsonl")
    achado: dict = {}
    for arq in sorted(arquivos, key=lambda p: p.stat().st_mtime, reverse=True)[:8]:
        deste: dict = {}  # dentro da conversa vale a resposta mais nova; conversa antiga só completa o que falta
        for linha in linhas(arq):
            if "preferred_orientation" not in linha and "voice_id" not in linha:
                continue
            try:
                dado = json.loads(linha)
            except ValueError:
                continue
            for d in respostas(dado):
                if "preferred_orientation" in d["items"][0]:
                    deste["avatares"] = d
                elif "voice_id" in d["items"][0] and "mode" in d["items"][0]:
                    deste["vozes"] = d
        achado = {**deste, **achado}
        if "avatares" in achado and "vozes" in achado:
            break
    return achado


def baixar(url: str | None, destino: Path, foto: bool) -> bool:
    u = urlparse(url or "")
    if u.scheme != "https" or not (u.hostname or "").endswith(".heygen.ai"):
        return destino.exists()
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            dados = r.read(30_000_000)
        with tempfile.TemporaryDirectory() as t:
            bruto = Path(t) / "bruto"
            bruto.write_bytes(dados)
            opcoes = ["-vf", "scale='min(960,iw)':-2", "-frames:v", "1", "-q:v", "4"] if foto else ["-vn", "-b:a", "96k"]
            pronto = Path(t) / destino.name
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(bruto), *opcoes, str(pronto)], check=True)
            shutil.move(str(pronto), destino)
        return True
    except Exception as e:  # rede fora, link vencido: o painel mostra as iniciais
        print(f"  aviso: não baixei {destino.name} ({type(e).__name__})")
        return destino.exists()


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    dado = da_sessao() if sys.argv[1] == "--da-sessao" else json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if not dado.get("avatares"):
        print("erro: não achei a lista de avatares. No Claude, rode /avatares.", file=sys.stderr)
        return 1
    FOTOS.mkdir(exist_ok=True)
    prontos = [a for a in dado["avatares"]["items"] if a.get("status") == "completed" and re.fullmatch(r"\w+", a["id"])]
    vozes = [v for v in (dado.get("vozes") or {}).get("items", []) if v.get("status") == "ACTIVE" and re.fullmatch(r"\w+", v["voice_id"])]
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda a: baixar(a.get("preview_image_url"), FOTOS / f"{a['id']}.jpg", True), prontos))
        list(ex.map(lambda v: baixar(v.get("preview_audio_url"), FOTOS / f"{v['voice_id']}.mp3", False), vozes))

    def nomear(itens, chave):
        """Nomes repetidos ganham número, para dar para distinguir."""
        nomes = [re.sub(r"\s*--\s*\d+$", "", i["name"]).strip() for i in itens]
        cont: dict = {}
        for i, n in zip(itens, nomes):
            cont[n] = cont.get(n, 0) + 1
            yield i[chave], f"{n} {cont[n]}" if nomes.count(n) > 1 else n
    na, nv = dict(nomear(prontos, "id")), dict(nomear(vozes, "voice_id"))
    saida = {
        "atualizado": datetime.now().astimezone().isoformat(timespec="minutes"),
        "avatares": [{"id": a["id"], "nome": na[a["id"]], "tipo": "foto" if a["avatar_type"] == "photo_avatar" else "video",
                      "orientacao": a.get("preferred_orientation") or "", "voz_padrao": a.get("default_voice_id")} for a in prontos],
        "vozes": [{"id": v["voice_id"], "nome": nv[v["voice_id"]], "idioma": v.get("language") or ""} for v in vozes],
    }
    SAIDA.write_text(json.dumps(saida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(prontos)} avatares e {len(vozes)} vozes em painel/fotos/avatares.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
