#!/usr/bin/env python3
"""Versão nova da máquina, sem tocar no que é da empresa. O painel e o instalar.sh chamam este script.

  python3 scripts/atualizar.py ver      # procura versão nova
  python3 scripts/atualizar.py agora    # traz a versão nova
  python3 scripts/atualizar.py zerar    # só na instalação: tira o que veio de quem publicou e deixa a empresa em branco

Quem instalou pelo instalar.sh tem um remoto só de receber, "atualizacoes": dele vem código, nunca vídeo, perfil ou ajuste.
Quem é dono do repositório usa o "origin" e recebe tudo, como num git pull.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import maquina  # noqa: E402
RECEBE = "atualizacoes"
# o que é de quem usa. As pastas de exemplo são da máquina
DADOS = ["config.json", "empresa", "producoes", "trabalhos", "entrada", "painel/avatares.json", "estudio/marcas", "estudio/projetos", "estudio/entrada", "estudio/aprendizado"]
EXEMPLOS = [":(exclude)estudio/marcas/exemplo", ":(exclude)estudio/projetos/2026-12-exemplo-demo-ghl"]


BUSCA = threading.Lock()  # o painel procura versão sozinho: duas buscas juntas brigam pelo mesmo arquivo do Git


class Falha(Exception):
    pass


def git(*args: str, pode: bool = False, prazo: int = 120) -> str:
    """Nunca pergunta senha: sem acesso, falha na hora."""
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(REPO), *args], capture_output=True, text=True, timeout=prazo, stdin=subprocess.DEVNULL,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_EDITOR": "true"})
    except (OSError, subprocess.SubprocessError) as e:
        raise Falha(f"O Git não respondeu: {type(e).__name__}.") from None
    if r.returncode and not pode:
        raise Falha((r.stderr or r.stdout).strip()[-600:] or "O Git recusou.")
    return r.stdout.strip() if not r.returncode else ""


def remoto() -> str:
    if not (REPO / ".git").exists():
        return ""
    todos = git("remote", pode=True).split()
    return next((r for r in (RECEBE, "origin") if r in todos), "")


def identidade(pasta: Path) -> None:
    """Mac novo não tem nome no Git, e sem nome nenhum ponto é salvo. Vale só para esta pasta."""
    try:
        ja = subprocess.run(["git", "-C", str(pasta), "config", "user.email"], capture_output=True, timeout=10).returncode == 0
        if not ja and (pasta / ".git").exists():
            for k, v in (("user.name", "Agency Machine"), ("user.email", "painel@agency-machine.local")):
                subprocess.run(["git", "-C", str(pasta), "config", k, v], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass


def salvar_dados(frase: str) -> None:
    """Guarda num commit o que é da empresa, e só isso: o que mais estiver mexido ou já separado na pasta fica como está."""
    if git("status", "--porcelain", "--", *DADOS, *EXEMPLOS):
        existem = [d for d in DADOS if (REPO / d).exists() or git("ls-files", "--", d)]
        git("add", "-A", "--", *existem, *EXEMPLOS)
        git("commit", "-q", "-m", frase, "--only", "--", *existem, *EXEMPLOS)


def ver() -> int:
    """Quantas mudanças há para trazer."""
    r = remoto()
    if not r:
        return 0
    with BUSCA:
        try:
            git("fetch", "-q", r, "main")
        except Falha:  # o painel aberto pode estar buscando no mesmo instante
            time.sleep(1.5)
            git("fetch", "-q", r, "main")
    return faltam(r)


def faltam(r: str) -> int:
    return int(git("rev-list", "--count", f"HEAD..{r}/main") or 0)


def agora() -> bool:
    """Busca sem segurar ninguém; só a troca dos arquivos espera quem estiver gravando."""
    ver()
    with maquina.trava(REPO):
        return trocar()


def trocar() -> bool:
    r = remoto()
    if not r:
        raise Falha("Esta pasta não veio do instalador, então não sabe de onde se atualizar. Use o comando de instalação do README.")
    if not faltam(r):
        return False
    identidade(REPO)
    if r == "origin":
        try:
            git("pull", "-q", "--rebase", "--autostash", "origin", "main")
        except Falha as e:
            git("rebase", "--abort", pode=True)
            raise Falha(f"Não juntei a versão nova com o que mudou aqui. Nada foi perdido. {e}") from None
        return True
    salvar_dados("ponto salvo antes de atualizar")
    try:
        git("merge", "--no-commit", "--no-ff", f"{r}/main", pode=True)
        if not (REPO / ".git" / "MERGE_HEAD").exists():
            raise Falha("Há arquivos da máquina mexidos neste computador que a versão nova também muda: " + ", ".join(mexidos(r)) + ".")
        # vídeo, perfil e ajuste ficam exatamente como eram aqui, mesmo que tenham vindo outros
        aqui = [d for d in DADOS if git("ls-tree", "-r", "--name-only", "HEAD", "--", d) or git("ls-files", "--", d)]
        git("restore", "--source=HEAD", "--staged", "--worktree", "--", *aqui, *EXEMPLOS)
        brigam = git("diff", "--name-only", "--diff-filter=U").splitlines()
        if brigam:
            raise Falha("Estes arquivos mudaram aqui e na versão nova: " + ", ".join(brigam) + ".")
        git("commit", "-q", "-m", "versão nova da máquina")
    except Falha as e:
        if (REPO / ".git" / "MERGE_HEAD").exists():
            git("merge", "--abort", pode=True)
        raise Falha(f"{e} Nada foi alterado. Peça ao Claude para juntar os dois.") from None
    return True


def mexidos(r: str) -> list[str]:
    novos = set(git("diff", "--name-only", f"HEAD...{r}/main").splitlines())
    aqui = {x[3:].strip('"') for x in git("status", "--porcelain", "-uall").splitlines()} | {x.strip('"') for x in git("diff", "--name-only", "HEAD").splitlines()}
    return sorted(novos & aqui) or ["não consegui dizer quais"]


def zerar() -> None:
    if not remoto() == RECEBE or git("config", "agency.zerada", pode=True):
        raise Falha("Só na instalação: esta pasta já tem dono.")
    for d in (d for d in DADOS if "." not in d):
        (REPO / d).mkdir(parents=True, exist_ok=True)
        for x in (REPO / d).iterdir():
            if x.name not in (".gitkeep", "exemplo", "2026-12-exemplo-demo-ghl"):
                shutil.rmtree(x) if x.is_dir() and not x.is_symlink() else x.unlink()
    (REPO / "empresa" / "relatorios").mkdir()
    (REPO / "empresa" / "relatorios" / ".gitkeep").touch()
    for x, onde in (("perfil.md", "empresa"), ("decisoes.md", "empresa"), ("aprendizados.md", "empresa"), ("reacoes.md", "estudio/aprendizado")):
        shutil.copy(REPO / "equipe" / "modelo" / x, REPO / onde / x)
    c = json.loads((REPO / "config.json").read_text(encoding="utf-8"))
    c.update(marca_padrao=None, avatar_padrao=None, voz_padrao=None, comecou=False, ias={"copy": "claude", "roteiro": "claude", "equipe": "claude", "pesquisa": "claude", "capa": "antigravity"})  # uma conta só já faz o primeiro vídeo
    (REPO / "config.json").write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (REPO / "painel" / "avatares.json").write_text('{"atualizado": "", "avatares": [], "vozes": []}\n', encoding="utf-8")
    identidade(REPO)
    salvar_dados("instalação: empresa em branco")
    git("config", "agency.zerada", "sim")


def reabrir_painel() -> None:
    """Atualizou pelo Terminal com o painel aberto: ele ainda roda o código antigo. Pede para ele abrir de novo."""
    livre = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def quem(n: int) -> dict:
        try:
            with livre.open(f"http://127.0.0.1:{n}/api/quem", timeout=2) as r:
                d = json.load(r)
            return d if d.get("raiz") == str(REPO) else {}
        except Exception:  # noqa: BLE001
            return {}
    porta = next((n for n in range(4747, 4757) if quem(n)), None)
    if not porta:
        return
    antes = quem(porta).get("vez")
    aviso = "O painel aberto é de uma versão antiga. Feche a janela dele e abra de novo."
    try:
        with livre.open(urllib.request.Request(f"http://127.0.0.1:{porta}/api/atualizar", data=b"{}", headers={"X-Painel": "1", "Content-Type": "application/json"}), timeout=150) as r:
            reabre = json.load(r).get("mudou")
    except (OSError, ValueError):
        print(aviso)
        return
    if not antes:
        print(aviso)
    if not reabre or not antes:
        return
    fim = time.time() + 15
    while quem(porta).get("vez") in (antes, None) and time.time() < fim:
        time.sleep(.3)


def main(argv=None) -> int:
    cmd = (argv or sys.argv[1:] or [""])[0]
    try:
        if cmd == "ver":
            n = ver()
            print("Tem versão nova." if n else "Já está na versão mais nova.")
        elif cmd == "agora":
            mudou = agora()
            print("Atualizado." if mudou else "Já está na versão mais nova.")
            if mudou:
                reabrir_painel()
        elif cmd == "zerar":
            zerar()
        else:
            print(__doc__)
            return 1
    except (Falha, OSError, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
