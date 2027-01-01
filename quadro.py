#!/usr/bin/env python3
"""Quadro da equipe: todo trabalho aberto, quem mexeu, o que espera o dono.

É a memória comum dos 15 agentes. O Operador abre o trabalho, cada agente registra o que entregou
e qualquer sessão (ou o dono) vê a situação na hora, sem esperar relatório.

  python3 quadro.py novo "Campanha de Dia das Mães" [--area aquisicao]
  python3 quadro.py registrar <id> <agente> "o que entregou" [--arquivo anuncios.md]
  python3 quadro.py perguntar <id> <agente> "o que só o dono sabe"
  python3 quadro.py responder <id> "começo da pergunta" "a resposta do dono"
  python3 quadro.py marcar <id> em_andamento|esperando_dono|concluido|cancelado [--espera "o que o dono precisa decidir"]
  python3 quadro.py status [--json] [--tudo]        # --tudo inclui concluídos e cancelados
  python3 quadro.py ver <id>

<id> pode ser só o começo do nome da pasta. Só biblioteca padrão.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

from maquina import raiz, trava

RAIZ = raiz()
TRABALHOS = RAIZ / "trabalhos"
SITUACOES = ("em_andamento", "esperando_dono", "concluido", "cancelado")
AREAS = ("estrategia", "conteudo", "aquisicao", "vendas", "controle", "varias")
CAMPOS = ("titulo", "situacao", "area", "criado", "atualizado", "espera")


class Erro(Exception):
    pass


def agora() -> str:
    return datetime.now().astimezone().isoformat(timespec="minutes")


def slug(texto: str) -> str:
    s = unicodedata.normalize("NFD", texto)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40].strip("-") or "trabalho"


def ler(pasta: Path) -> tuple[dict, str]:
    txt = (pasta / "trabalho.md").read_text(encoding="utf-8")
    m = re.match(r"\s*---\n(.*?)\n---[ \t]*\n(.*)", txt, re.S)
    if not m:
        raise Erro(f"{pasta.name}/trabalho.md está sem cabeçalho")
    meta = {}
    for linha in m.group(1).splitlines():
        if ":" in linha:
            k, v = linha.split(":", 1)
            meta[k.strip()] = json.loads(v.strip()) if v.strip().startswith('"') else v.strip()
    return meta, m.group(2)


def gravar(pasta: Path, meta: dict, corpo: str) -> None:
    meta["atualizado"] = agora()
    cab = "\n".join(f"{k}: {json.dumps(meta.get(k, ''), ensure_ascii=False)}" for k in CAMPOS)
    tmp = pasta / "trabalho.md.tmp"
    tmp.write_text(f"---\n{cab}\n---\n{corpo}", encoding="utf-8")
    tmp.replace(pasta / "trabalho.md")


def achar(ident: str) -> Path:
    if not TRABALHOS.exists():
        raise Erro("Nenhum trabalho ainda. Abra um: python3 quadro.py novo \"Título\"")
    exato = TRABALHOS / ident
    if (exato / "trabalho.md").exists():
        return exato
    cand = [p.parent for p in TRABALHOS.glob("*/trabalho.md") if ident in p.parent.name]
    if len(cand) == 1:
        return cand[0]
    raise Erro(f"'{ident}' " + ("não bate com nenhum trabalho." if not cand else "bate com mais de um: " + ", ".join(c.name for c in cand)))


def todos() -> list[tuple[Path, dict]]:
    if not TRABALHOS.exists():
        return []
    lista = []
    for p in TRABALHOS.glob("*/trabalho.md"):
        try:
            m = ler(p.parent)[0]
            m["titulo"], m["situacao"]
            lista.append((p.parent, m))
        except (Erro, ValueError, KeyError):
            continue  # cabeçalho quebrado não derruba o quadro; com_problema() conta
    return sorted(lista, key=lambda x: x[1].get("atualizado", ""), reverse=True)


def com_problema() -> list[str]:
    bons = {p for p, _ in todos()}
    return [p.parent.name for p in sorted(TRABALHOS.glob("*/trabalho.md")) if p.parent not in bons]


def producoes() -> list[dict]:
    """Produções da esteira de vídeo (maquina.py), para o quadro mostrar tudo num lugar só."""
    saida = []
    for p in sorted((RAIZ / "producoes").glob("*/estado.json")):
        try:
            e = json.loads(p.read_text(encoding="utf-8"))
            e["id"], e["titulo"], e["situacao"]
            etapa = next((n for n, i in e["etapas"].items() if i["status"] != "feito"), None)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        espera = etapa if etapa and e["etapas"][etapa]["status"] == "aguardando_aprovacao" else ""
        saida.append({"id": e["id"], "titulo": e["titulo"], "situacao": e["situacao"], "etapa": etapa or "pronta",
                      "espera": f"aprovar {espera}" if espera else "", "atualizado": e.get("atualizado_em", "")})
    return saida


MODELO = """
## Pedido
> {pedido}

## Plano
<!-- Operador: quem faz o quê, em que ordem, e o que depende do dono. -->

## Andamento
<!-- Uma linha por entrega. Quem escreve é o quadro.py registrar. -->

## Perguntas ao dono
<!-- O que falta confirmar. Quem escreve é o quadro.py perguntar. O Operador pergunta tudo de uma vez e apaga a linha respondida. -->

## Decisões deste trabalho
<!-- O que foi decidido e por quê. O que valer para a empresa inteira vai também para empresa/decisoes.md. -->
"""


def cmd_novo(a) -> None:
    if a.area not in AREAS:
        raise Erro("área é uma de: " + ", ".join(AREAS))
    ident = f"{datetime.now():%Y-%m-%d}-{slug(a.titulo)}"
    pasta, n = TRABALHOS / ident, 2
    while pasta.exists():  # títulos diferentes podem dar a mesma pasta; o mesmo título é pedido repetido
        try:
            igual = ler(pasta)[0].get("titulo") == a.titulo
        except (Erro, OSError, ValueError):
            igual = False
        if igual:
            raise Erro(f"Já existe: trabalhos/{pasta.name}")
        pasta, n = TRABALHOS / f"{ident}-{n}", n + 1
    ident = pasta.name
    pasta.mkdir(parents=True)
    meta = {"titulo": a.titulo, "situacao": "em_andamento", "area": a.area, "criado": agora(), "espera": ""}
    gravar(pasta, meta, MODELO.format(pedido=(a.pedido or a.titulo).replace("\n", "\n> ")))
    print(f"aberto: trabalhos/{ident}")


def cmd_registrar(a) -> None:
    pasta = achar(a.id)
    meta, corpo = ler(pasta)
    if a.arquivo and not (pasta / a.arquivo).exists():
        raise Erro(f"O arquivo {a.arquivo} não existe em trabalhos/{pasta.name}/. Salve a entrega antes de registrar.")
    linha = f"- {agora()[:16].replace('T', ' ')} · **{a.agente}** · {' '.join(a.texto.split())}" + (f" · `{a.arquivo}`" if a.arquivo else "")
    gravar(pasta, meta, inserir(corpo, "## Andamento", linha))
    print("registrado")


def titulo(corpo: str, secao: str):
    """Só vale como título no começo da linha: o pedido do dono pode citar "## Andamento" no meio da frase."""
    return re.search(rf"^{re.escape(secao)}(?=[ \t\r]*$)", corpo, re.M)


def inserir(corpo: str, secao: str, linha: str) -> str:
    """Põe a linha no fim da seção (cria a seção se faltar)."""
    achou = titulo(corpo, secao)
    if not achou:
        return corpo.rstrip("\n") + f"\n\n{secao}\n{linha}\n"
    ini, resto = corpo[:achou.start()], corpo[achou.end():]
    m = re.search(r"\n## ", resto)
    dentro, fim = (resto[:m.start()], resto[m.start():]) if m else (resto, "")
    return ini + secao + dentro.rstrip("\n") + "\n" + linha + "\n" + fim


def perguntas(corpo: str) -> list[str]:
    m = re.search(r"^## Perguntas ao dono[ \t]*\r?\n(.*?)(?=^## |\Z)", corpo, re.S | re.M)
    return [q.rstrip() for q in re.findall(r"^- (.+)$", m.group(1), re.M)] if m else []


def cmd_perguntar(a) -> None:
    pasta = achar(a.id)
    meta, corpo = ler(pasta)
    gravar(pasta, meta, inserir(corpo, "## Perguntas ao dono", f"- {' '.join(a.texto.split())} ({a.agente})"))
    print("pergunta anotada")


def cmd_responder(a) -> None:
    """Tira a pergunta da lista e guarda a resposta em "Decisões deste trabalho"."""
    pasta = achar(a.id)
    meta, corpo = ler(pasta)
    cand = [q for q in perguntas(corpo) if q == a.pergunta] or [q for q in perguntas(corpo) if q.startswith(a.pergunta)]
    if len(cand) != 1:
        raise Erro("Não achei essa pergunta em aberto." if not cand else "Mais de uma pergunta começa assim: escreva mais dela.")
    resposta = " ".join(a.resposta.split())
    if not resposta:
        raise Erro("A resposta está vazia.")
    k = titulo(corpo, "## Perguntas ao dono").end()
    corpo = corpo[:k] + re.sub(rf"^- {re.escape(cand[0])}[ \t\r]*(?:\n|\Z)", "", corpo[k:], count=1, flags=re.M)
    gravar(pasta, meta, inserir(corpo, "## Decisões deste trabalho", f"- {cand[0]} **Dono:** {resposta}"))
    print("resposta anotada")


def cmd_marcar(a) -> None:
    if a.situacao not in SITUACOES:
        raise Erro("situação é uma de: " + ", ".join(SITUACOES))
    if a.situacao == "esperando_dono" and not a.espera:
        raise Erro("Diga o que o dono precisa decidir: --espera \"...\"")
    pasta = achar(a.id)
    meta, corpo = ler(pasta)
    meta["situacao"] = a.situacao
    meta["espera"] = a.espera or ""
    gravar(pasta, meta, corpo)
    print(f"{pasta.name}: {a.situacao}")


def cmd_status(a) -> None:
    for i in com_problema():
        print(f"aviso: trabalhos/{i}/trabalho.md está com o cabeçalho quebrado", file=sys.stderr)
    ts = [dict(m, id=p.name, perguntas=perguntas(ler(p)[1])) for p, m in todos()]
    ps = producoes()
    if not a.tudo:
        ts = [t for t in ts if t["situacao"] in ("em_andamento", "esperando_dono")]
        ps = [p for p in ps if p["situacao"] == "em_andamento"]
    if a.json:
        print(json.dumps({"trabalhos": ts, "videos": ps}, ensure_ascii=False, indent=2))
        return
    espera = [t for t in ts if t["situacao"] == "esperando_dono"] + [p for p in ps if p["espera"]]
    if espera:
        print("ESPERANDO VOCÊ")
        for t in espera:
            print(f"  {t['id']}: {t['espera']}")
        print()
    duvidas = [(t["id"], q) for t in ts if t["situacao"] in ("em_andamento", "esperando_dono") for q in t["perguntas"]]
    if duvidas:
        print("PERGUNTAS PARA VOCÊ")
        for ident, q in duvidas:
            print(f"  {ident}: {q}")
        print()
    anda = [t for t in ts if t["situacao"] == "em_andamento"]
    if anda:
        print("EM ANDAMENTO")
        for t in anda:
            print(f"  {t['id']}  [{t['area']}]  {t['titulo']}")
    if ps:
        print("VÍDEOS (esteira)")
        for p in ps:
            print(f"  {p['id']}  etapa: {p['etapa']}  {p['titulo']}")
    if a.tudo:
        fim = [t for t in ts if t["situacao"] in ("concluido", "cancelado")]
        if fim:
            print("ENCERRADOS")
            for t in fim:
                print(f"  {t['id']}  {t['situacao']}  {t['titulo']}")
    if not ts and not ps:
        print("Nada em aberto.")


def cmd_ver(a) -> None:
    pasta = achar(a.id)
    print((pasta / "trabalho.md").read_text(encoding="utf-8"))
    outros = sorted(p.name for p in pasta.iterdir() if p.name != "trabalho.md")
    if outros:
        print("Arquivos: " + ", ".join(outros))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Quadro da equipe de marketing")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("novo"); n.add_argument("titulo"); n.add_argument("--area", default="varias"); n.add_argument("--pedido")
    n.set_defaults(f=cmd_novo)
    r = sub.add_parser("registrar"); r.add_argument("id"); r.add_argument("agente"); r.add_argument("texto"); r.add_argument("--arquivo")
    r.set_defaults(f=cmd_registrar)
    q = sub.add_parser("perguntar"); q.add_argument("id"); q.add_argument("agente"); q.add_argument("texto"); q.set_defaults(f=cmd_perguntar)
    rp = sub.add_parser("responder"); rp.add_argument("id"); rp.add_argument("pergunta"); rp.add_argument("resposta"); rp.set_defaults(f=cmd_responder)
    m = sub.add_parser("marcar"); m.add_argument("id"); m.add_argument("situacao"); m.add_argument("--espera"); m.set_defaults(f=cmd_marcar)
    s = sub.add_parser("status"); s.add_argument("--json", action="store_true"); s.add_argument("--tudo", action="store_true"); s.set_defaults(f=cmd_status)
    v = sub.add_parser("ver"); v.add_argument("id"); v.set_defaults(f=cmd_ver)
    a = ap.parse_args(argv)
    try:
        with trava(RAIZ):
            a.f(a)
    except Erro as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
