#!/usr/bin/env python3
"""Os ajustes que o dono pede no vídeo pronto: cada um com o segundo, o que mudar, a resposta e o que se aprendeu.

  python3 scripts/ajustes.py ver <id>                                   # o pedido aberto, com a foto de cada momento
  python3 scripts/ajustes.py responder <id> <n> "o que mudou" --causa <causa> --conferir "o que olhar nos próximos vídeos"
  python3 scripts/ajustes.py responder <id> <n> "por que não deu" --causa <causa> --nao-feito
  python3 scripts/ajustes.py erros                                      # o que o dono já apontou: confira antes de entregar

O dono marca e pede pelo painel. O pedido volta a produção para a etapa de edição; ela só fecha com todos
respondidos e com um final.mp4 novo. A versão anterior fica em producoes/<id>/versoes/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

CAUSAS = {"texto": "texto na tela", "legenda": "legenda", "corte": "corte ou pausa", "ritmo": "ritmo", "som": "som", "visual": "cena ou imagem",
          "sincronia": "fora do tempo da fala", "fala": "o que é falado", "gosto": "preferência do dono"}
ARQUIVO, VERSOES, FINAL = "ajustes.json", "versoes", "final.mp4"
MAX = 60
CABECALHO = "# O que o dono já apontou\n\nLeia antes de editar e confira linha por linha antes de entregar.\n\n| Data | Vídeo | Causa | O que foi apontado | Conferir |\n|---|---|---|---|---|\n"


class Recusado(Exception):
    pass


def ler(pasta: Path) -> dict:
    d = {"versao": 1, "comentarios": [], "pedido": None}
    try:
        lido = json.loads((pasta / ARQUIVO).read_text(encoding="utf-8"))
        if isinstance(lido, dict) and isinstance(lido.get("comentarios"), list):
            d.update(lido)
    except (OSError, ValueError):
        pass
    return d


def gravar(pasta: Path, d: dict) -> None:
    tmp = pasta / (ARQUIVO + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(pasta / ARQUIVO)


def impressao(arq: Path) -> str:
    h = hashlib.sha256()
    with arq.open("rb") as f:
        for p in iter(lambda: f.read(1 << 20), b""):
            h.update(p)
    return h.hexdigest()


def relogio(s: float) -> str:
    return f"{int(s) // 60}:{int(s) % 60:02d}"


def pedidos(d: dict) -> list[dict]:
    return sorted((c for c in d["comentarios"] if c["situacao"] == "pedido"), key=lambda c: c["t"])


def anotar(pasta: Path, t, texto: str) -> dict:
    d, texto = ler(pasta), " ".join(str(texto or "").split())
    if not texto:
        raise Recusado("Escreva o que precisa mudar.")
    if len(texto) > 600:
        raise Recusado("Use até 600 letras em cada ajuste.")
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 <= t <= 7200:
        raise Recusado("Não entendi em que momento do vídeo.")
    if sum(c["situacao"] == "rascunho" for c in d["comentarios"]) >= MAX:
        raise Recusado("Já são muitos ajustes. Peça estes antes de marcar outros.")
    n = max([c["n"] for c in d["comentarios"]] or [0]) + 1
    d["comentarios"].append({"n": n, "t": round(float(t), 1), "texto": texto, "versao": d["versao"], "situacao": "rascunho"})
    gravar(pasta, d)
    return d


def tirar(pasta: Path, n: int) -> dict:
    d = ler(pasta)
    fica = [c for c in d["comentarios"] if not (c["n"] == n and c["situacao"] == "rascunho")]
    if len(fica) == len(d["comentarios"]):
        raise Recusado("Esse ajuste já foi pedido ou não existe.")
    d["comentarios"] = fica
    gravar(pasta, d)
    return d


def pedir(pasta: Path) -> list[str]:
    """Guarda a versão que o dono viu e fecha a lista. Devolve os pedidos em texto, para o estado."""
    d = ler(pasta)
    novos = sorted((c for c in d["comentarios"] if c["situacao"] == "rascunho"), key=lambda c: c["t"])
    if not novos:
        raise Recusado("Marque pelo menos um ajuste no vídeo.")
    guarda = pasta / VERSOES
    guarda.mkdir(exist_ok=True)
    shutil.copy2(pasta / FINAL, guarda / f"final-v{d['versao']}.mp4")
    if (pasta / "06-revisao.md").is_file():  # a revisão era da versão anterior: a nova precisa de outra
        shutil.move(str(pasta / "06-revisao.md"), str(guarda / f"revisao-v{d['versao']}.md"))
    for c in novos:
        c["situacao"] = "pedido"
    d["pedido"] = {"em": datetime.now().astimezone().isoformat(timespec="seconds"), "impressao": impressao(pasta / FINAL)}
    gravar(pasta, d)
    return [f"{relogio(c['t'])}: {c['texto']}" for c in novos]


def responder(pasta: Path, n: int, texto: str, causa: str, conferir: str = "", feito: bool = True) -> dict:
    d = ler(pasta)
    c = next((c for c in d["comentarios"] if c["n"] == n and c["situacao"] in ("pedido", "feito", "nao_feito") and c["versao"] == d["versao"]), None)
    if not c or not d["pedido"]:
        raise Recusado(f"O ajuste {n} não está no pedido aberto.")
    texto, conferir = " ".join(texto.split()), " ".join(conferir.split())
    if not texto:
        raise Recusado("Escreva o que foi feito.")
    if causa not in CAUSAS:
        raise Recusado("Causas: " + ", ".join(CAUSAS))
    if feito and not conferir:
        raise Recusado('Diga em --conferir o que olhar nos próximos vídeos para isto não voltar.')
    c.update(situacao="feito" if feito else "nao_feito", resposta=texto, causa=causa, conferir=conferir)
    gravar(pasta, d)
    return d


def faltas(pasta: Path) -> list[str]:
    """O que impede a edição de fechar, quando ela voltou por pedido do dono."""
    d = ler(pasta)
    if not d["pedido"]:
        return []
    abertos = pedidos(d)
    if abertos:
        return ["resposta aos ajustes " + ", ".join(map(str, sorted(c["n"] for c in abertos))) + " (python3 scripts/ajustes.py ver " + pasta.name + ")"]
    mudou = any(c["situacao"] == "feito" and c["versao"] == d["versao"] for c in d["comentarios"])
    if mudou and (pasta / FINAL).is_file() and impressao(pasta / FINAL) == d["pedido"]["impressao"]:
        return [f"{FINAL} novo: o que está aqui ainda é a versão que o dono viu"]
    return []


def fechar(pasta: Path, raiz: Path, titulo: str) -> None:
    """A versão nova saiu: anota o que se aprendeu e deixa o vídeo pronto para outra rodada."""
    d = ler(pasta)
    if not d["pedido"]:
        return
    cel = lambda t: str(t).replace("|", "/").replace("\n", " ")
    linhas = [f"| {datetime.now():%Y-%m-%d} | {cel(titulo)} | {CAUSAS[c['causa']]} | {cel(c['texto'])} | {cel(c['conferir'])} |\n"
              for c in d["comentarios"] if c["versao"] == d["versao"] and c["situacao"] == "feito"]
    if linhas:
        arq = raiz / "estudio" / "aprendizado" / "erros.md"
        arq.parent.mkdir(parents=True, exist_ok=True)
        antes = arq.read_text(encoding="utf-8") if arq.is_file() else CABECALHO
        arq.write_text(antes.rstrip("\n") + "\n" + "".join(linhas), encoding="utf-8")
    d["versao"], d["pedido"] = d["versao"] + 1, None
    gravar(pasta, d)


def main(argv=None) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import maquina
    ap = argparse.ArgumentParser(description="Ajustes que o dono pediu no vídeo pronto")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ver").add_argument("id")
    r = sub.add_parser("responder"); r.add_argument("id"); r.add_argument("n", type=int); r.add_argument("texto")
    r.add_argument("--causa", required=True); r.add_argument("--conferir", default=""); r.add_argument("--nao-feito", action="store_true")
    sub.add_parser("erros")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "erros":
            arq = maquina.RAIZ / "estudio" / "aprendizado" / "erros.md"
            print(arq.read_text(encoding="utf-8") if arq.is_file() else "O dono ainda não apontou nada.")
            return 0
        pasta, _ = maquina.escolher(a.id)
        if a.cmd == "responder":
            with maquina.trava():
                d = responder(pasta, a.n, a.texto, a.causa, a.conferir, not a.nao_feito)
            print(f"anotado. Faltam {len(pedidos(d))}.")
            return 0
        d = ler(pasta)
        atuais = [c for c in d["comentarios"] if c["versao"] == d["versao"] and c["situacao"] != "rascunho"]
        if not d["pedido"] or not atuais:
            print("Nenhum pedido aberto.")
            return 0
        fotos, antiga = pasta / VERSOES / "quadros", pasta / VERSOES / f"final-v{d['versao']}.mp4"
        fotos.mkdir(parents=True, exist_ok=True)
        print(f"versão {d['versao']}: {antiga.relative_to(maquina.RAIZ)}")
        for c in atuais:
            foto = fotos / f"v{d['versao']}-ajuste-{c['n']}.jpg"
            if not foto.is_file():
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(c["t"]), "-i", str(antiga), "-frames:v", "1", "-vf", "scale=-2:960", str(foto)], capture_output=True, timeout=60)
            print(f"\n{c['n']}. em {c['t']} s ({relogio(c['t'])}): {c['texto']}\n   situação: {c['situacao']}" + (f"  foto: {foto.relative_to(maquina.RAIZ)}" if foto.is_file() else ""))
        print("\ncausas: " + ", ".join(f"{k} ({v})" for k, v in CAUSAS.items()))
    except (Recusado, maquina.Erro, OSError, subprocess.SubprocessError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
