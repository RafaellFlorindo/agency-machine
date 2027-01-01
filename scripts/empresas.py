#!/usr/bin/env python3
"""Várias empresas na mesma máquina, cada uma com o seu painel. Nada de uma aparece na outra.

  python3 scripts/empresas.py nova "Nome da empresa"   # cria empresas/<nome>/, pronta para o começo guiado
  python3 scripts/empresas.py lista
  python3 scripts/empresas.py arrumar                  # refaz os atalhos (o painel e o ia.sh já fazem isso sozinhos)

A primeira empresa (a "principal") mora na raiz da pasta, como sempre foi. Cada outra é uma pasta de trabalho completa em empresas/<id>/:
perfil, vídeos, trabalhos, pesquisas, marca e projetos de edição são dela; a equipe e as ferramentas são atalhos para as daqui.
A IA abre dentro dessa pasta, então "empresa/perfil.md" é sempre o da empresa certa. O histórico dela fica num Git próprio, só nesta máquina.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import maquina  # noqa: E402
import quadro  # noqa: E402
from maquina import Erro  # noqa: E402

PRINCIPAL = "principal"
PORTA = 4747
# o que é de cada empresa: nunca vira atalho
DELA = {"empresa", "producoes", "trabalhos", "pesquisas", "entrada", "empresas", "config.json", "estudio", "CLAUDE.md", "AGENTS.md", ".gitignore", ".git", ".trava", ".env", ".DS_Store", "tests", "README.md"}
DELA_NO_ESTUDIO = {"marcas", "projetos", "entrada", "aprendizado", ".DS_Store"}
MODELOS = (("marcas", "exemplo"), ("projetos", "2026-12-exemplo-demo-ghl"))
GUARDA = """# só o que é desta empresa; a equipe e as ferramentas são atalhos
/*
!/.gitignore
!/CLAUDE.md
!/config.json
!/empresa/
!/producoes/
!/trabalhos/
!/entrada/
!/estudio/
/estudio/*
!/estudio/marcas/
!/estudio/projetos/
!/estudio/aprendizado/
/estudio/marcas/exemplo
/estudio/projetos/2026-12-exemplo-demo-ghl
.env*
.DS_Store
*.tmp
*.mp4
*.mov
*.webm
*.mkv
*.wav
*.mp3
*.m4a
print_*
quadros/
producoes/*/material/referencias.md
producoes/*/capas/
producoes/*/capa.jpg
"""


def casa(raiz: Path | None = None) -> Path:
    """A pasta que guarda a empresa principal e todas as outras."""
    r = raiz or maquina.RAIZ
    return r.parent.parent if r.parent.name == "empresas" else r


def ident(raiz: Path | None = None) -> str:
    r = raiz or maquina.RAIZ
    return r.name if r.parent.name == "empresas" else PRINCIPAL


def pasta(i: str) -> Path:
    if i == PRINCIPAL:
        return casa()
    p = casa() / "empresas" / i
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,59}", i) or not (p / "config.json").is_file():
        raise Erro("Essa empresa não existe.")
    return p


def ler_config(p: Path) -> dict:
    try:
        d = json.loads((p / "config.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def nome(p: Path) -> str:
    try:
        m = re.search(r"^- \*\*Nome:\*\*[ \t]*(.+)$", (p / "empresa" / "perfil.md").read_text(encoding="utf-8"), re.M)
    except OSError:
        m = None
    if m and "<" not in m[1]:
        return m[1].strip()[:60]
    return ler_config(p).get("empresa") or ("Minha empresa" if p == casa(p) else p.name)


def porta(p: Path) -> int:
    n = ler_config(p).get("porta")
    return n if isinstance(n, int) and 1024 < n < 65536 else PORTA


def esperando(p: Path) -> int:
    """Quantas coisas dessa empresa dependem do dono: copy para aprovar e pergunta da equipe."""
    n = 0
    for arq in (p / "producoes").glob("*/estado.json"):
        try:
            e = json.loads(arq.read_text(encoding="utf-8"))
            n += e["situacao"] == "em_andamento" and e["etapas"]["copy"]["status"] == "aguardando_aprovacao"
        except (OSError, ValueError, KeyError, TypeError):
            continue
    for arq in (p / "trabalhos").glob("*/trabalho.md"):
        try:
            meta, corpo = quadro.ler(arq.parent)
            n += len(quadro.perguntas(corpo)) if meta.get("situacao") in ("em_andamento", "esperando_dono") else 0
        except Exception:  # noqa: BLE001  trabalho quebrado já é avisado no painel da própria empresa
            continue
    return n


def pastas() -> list[Path]:
    outras = [p.parent for p in (casa() / "empresas").glob("*/config.json") if not p.parent.name.startswith(".")]
    return [casa()] + sorted(outras, key=lambda p: nome(p).lower())


def lista() -> list[dict]:
    return [{"id": ident(p), "nome": nome(p), "porta": porta(p), "esperando": esperando(p)} for p in pastas()]


# ------------------------------------------------------------------ pasta

def atalho(de: Path, para: Path) -> None:
    if de.is_symlink():
        if os.readlink(de) == str(para):
            return
        de.unlink()
    elif de.exists():
        return  # é arquivo de verdade, da empresa: não mexe
    de.symlink_to(para)


def gravar(arq: Path, t: str) -> None:
    if not arq.is_file() or arq.read_text(encoding="utf-8") != t:
        arq.write_text(t, encoding="utf-8")


def arrumar(p: Path) -> None:
    """Deixa a pasta igual a uma cópia nova da máquina, sem tocar no que é da empresa. Pode rodar sempre."""
    if p == casa(p):
        return
    for d in ("empresa/relatorios", "producoes", "trabalhos", "entrada", "estudio/marcas", "estudio/projetos", "estudio/entrada"):
        (p / d).mkdir(parents=True, exist_ok=True)
    for onde, fora in ((Path("."), DELA), (Path("estudio"), DELA_NO_ESTUDIO)):
        for velho in (p / onde).iterdir():
            if velho.is_symlink() and not velho.exists():
                velho.unlink()
        for x in (REPO / onde).iterdir():
            if x.name not in fora:
                atalho(p / onde / x.name, REPO / onde / x.name)
    for sub, x in MODELOS:
        if (REPO / "estudio" / sub / x).exists():
            atalho(p / "estudio" / sub / x, REPO / "estudio" / sub / x)
    if not (p / "estudio" / "aprendizado").exists():
        shutil.copytree(REPO / "estudio" / "aprendizado", p / "estudio" / "aprendizado")
    for x in ("perfil.md", "decisoes.md", "aprendizados.md"):
        if not (p / "empresa" / x).exists():
            shutil.copy(REPO / "equipe" / "modelo" / x, p / "empresa" / x)
    aviso = (f"# {nome(p)}\n\nEsta pasta é de uma empresa só: **{nome(p)}**. Todo caminho das instruções (`empresa/`, `producoes/`, `trabalhos/`, `pesquisas/`, `entrada/`, `config.json`, `estudio/marcas/`, `estudio/projetos/`) é o daqui de dentro.\n\n"
             "- Rode os comandos a partir desta pasta. Não leia nem grave os dados da pasta de cima (`../../empresa`, `../../producoes`) nem os de outra empresa em `../`: são de outro negócio.\n"
             "- Os outros itens (`equipe/`, `agentes/`, `.claude/`, `scripts/`, `maquina.py`…) são atalhos compartilhados por todas as empresas: use, não edite. O que só vale para esta vai em `empresa/decisoes.md`.\n"
             "- O Git daqui é próprio e fica só nesta máquina. Salve o ponto com commit, como sempre. Não crie repositório remoto sem o dono pedir.\n")
    gravar(p / "CLAUDE.md", aviso + "\nAs instruções gerais estão no `CLAUDE.md` da máquina, duas pastas acima. Se ele não foi carregado, leia `../../CLAUDE.md`.\n")
    gravar(p / "AGENTS.md", aviso + "\nO `CLAUDE.md` citado abaixo é o da máquina: `../../CLAUDE.md`.\n\n" + (REPO / "AGENTS.md").read_text(encoding="utf-8"))
    gravar(p / ".gitignore", GUARDA)


def criar(nome_: str) -> dict:
    n = " ".join(re.sub(r"[<>*`#\[\]]", "", nome_ or "").split())
    i = maquina.slug(n) if re.search(r"[^\W_]", n) else ""
    if len(n) < 2 or not i:
        raise Erro("Escreva o nome da empresa.")
    if len(n) > 60:
        raise Erro("Use um nome de até 60 letras.")
    with maquina.trava(casa()):
        if i == PRINCIPAL or (casa() / "empresas" / i).exists() or n.lower() in [x["nome"].lower() for x in lista()]:
            raise Erro(f"Já existe uma empresa chamada {n}.")
        base = ler_config(casa())
        conf = {k: base[k] for k in ("formato_padrao", "duracao_padrao_s", "portoes", "estilo_reel", "ias") if k in base}
        conf.update(empresa=n, porta=max([PORTA] + [porta(p) for p in pastas()]) + 1, marca_padrao=None, avatar_padrao=None, voz_padrao=None, comecou=False)
        final = casa() / "empresas" / i
        p = final.with_name(f".{i}.parte")
        shutil.rmtree(p, ignore_errors=True)
        try:
            p.mkdir(parents=True)
            (p / "config.json").write_text(json.dumps(conf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            arrumar(p)
            perfil = p / "empresa" / "perfil.md"
            perfil.write_text(re.sub(r"^- \*\*Nome:\*\*.*$", lambda _: f"- **Nome:** {n}", perfil.read_text(encoding="utf-8"), count=1, flags=re.M), encoding="utf-8")
            arrumar(p)  # de novo: agora o aviso sai com o nome
            p.rename(final)
        except OSError as e:
            shutil.rmtree(p, ignore_errors=True)
            raise Erro(f"Não consegui criar a pasta da empresa: {e}") from None
    for cmd in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", f"empresa: {n}"]):
        try:  # sem Git configurado a empresa funciona do mesmo jeito; só não tem histórico
            subprocess.run(["git", "-C", str(final), *cmd], capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            break
    return {"id": i, "nome": n, "porta": conf["porta"]}


# ------------------------------------------------------------------ painéis

def responde(n: int) -> str | None:
    """De quem é o painel que atende nessa porta."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{n}/api/quem", timeout=2) as r:
            d = json.load(r)
        return d.get("raiz") if d.get("painel") == "agency-machine" else None
    except Exception:  # noqa: BLE001
        return None


def aberto(p: Path) -> int | None:
    portas = list(range(porta(p), porta(p) + 10))
    if p == casa(p) and os.environ.get("AGENCY_PORTA", "").isdigit():  # o principal pode ter sido aberto com --porta
        portas.insert(0, int(os.environ["AGENCY_PORTA"]))
    return next((n for n in portas if responde(n) == str(p)), None)


def abrir(i: str, espera: float = 10) -> str:
    """O endereço do painel dessa empresa. Se ele não está no ar, sobe: vive enquanto este painel viver."""
    p = pasta(i)
    n = aberto(p)
    if not n:
        arrumar(p)
        subprocess.Popen([sys.executable, str(REPO / "painel" / "servidor.py"), "--sem-abrir", "--porta", str(porta(p)), "--pai", str(os.getpid())],
                         env=dict(os.environ, AGENCY_RAIZ=str(p)), cwd=str(REPO), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        fim = time.time() + espera
        while not n and time.time() < fim:
            time.sleep(.15)
            n = aberto(p)
    if not n:
        raise Erro("O painel dessa empresa não abriu. Tente de novo.")
    return f"http://localhost:{n}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Várias empresas, cada uma com o seu painel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("nova").add_argument("nome")
    sub.add_parser("lista"); sub.add_parser("arrumar")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "nova":
            d = criar(a.nome)
            print(f"criada: empresas/{d['id']}  (o painel dela fica em http://localhost:{d['porta']} quando o principal está aberto)")
        elif a.cmd == "lista":
            for d in lista():
                print(f"{d['nome']}: {'pasta principal' if d['id'] == PRINCIPAL else 'empresas/' + d['id']}, http://localhost:{d['porta']}" + (f", {d['esperando']} esperando o dono" if d["esperando"] else ""))
        else:
            for p in pastas():
                arrumar(p)
    except (Erro, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
