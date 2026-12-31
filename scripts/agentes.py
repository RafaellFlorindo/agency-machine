#!/usr/bin/env python3
"""Deixa a equipe e as skills visíveis para o ChatGPT (Codex) e o Antigravity.

A fonte é uma só: .claude/agents, .claude/skills e .claude/commands. Aqui se geram os ponteiros que cada
programa sabe ler (.codex/agents, .agents/agents, .agents/skills). Rode depois de criar ou renomear um agente.

  python3 scripts/agentes.py              # gera
  python3 scripts/agentes.py --conferir   # só diz se está em dia (código 1 se não)
"""
import json
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def cabecalho(p: Path) -> dict:
    m = re.match(r"---\n(.*?)\n---", p.read_text(encoding="utf-8"), re.S)
    d = dict(re.findall(r"^(\w[\w-]*):\s*(.+)$", m.group(1), re.M)) if m else {}
    return {k: v.strip().strip('"') for k, v in d.items()}


def esperado() -> dict:
    """caminho -> texto, ou ('link', alvo)."""
    s = {}
    for p in sorted((REPO / ".claude" / "agents").glob("*.md")):
        c = cabecalho(p)
        manda = f"Você é o agente {p.stem} da Agency Machine. Leia .claude/agents/{p.name} inteiro e aja por ele (o que ele mandar ler, leia antes de trabalhar). Responda em português do Brasil."
        s[f".codex/agents/{p.stem}.toml"] = "# Gerado por scripts/agentes.py\n" + "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in
            (("name", p.stem), ("description", c["description"]), ("developer_instructions", manda)))
        s[f".agents/agents/{p.stem}.md"] = f"---\nname: {p.stem}\ndescription: {json.dumps(c['description'], ensure_ascii=False)}\n---\n\n{manda}\n"
    for p in sorted((REPO / ".claude" / "skills").iterdir()):
        if (p / "SKILL.md").exists():
            s[f".agents/skills/{p.name}"] = ("link", f"../../.claude/skills/{p.name}")
    for p in sorted((REPO / ".claude" / "commands").glob("*.md")):
        if p.stem.isascii():  # começar é só outro jeito de escrever comecar
            s[f".agents/skills/{p.stem}/SKILL.md"] = f"---\nname: {p.stem}\ndescription: {json.dumps(cabecalho(p)['description'], ensure_ascii=False)}\n---\n\nLeia .claude/commands/{p.name} e siga. O que o dono escreveu junto do pedido entra no lugar de $ARGUMENTS.\n"
    return s


def em_dia(caminho: str, valor) -> bool:
    p = REPO / caminho
    if isinstance(valor, tuple):
        return p.is_symlink() and os.readlink(p) == valor[1]
    return p.is_file() and p.read_text(encoding="utf-8") == valor


def main() -> int:
    quer = esperado()
    atrasados = [c for c, v in quer.items() if not em_dia(c, v)]
    existentes = [str(p.relative_to(REPO)) for g in (".codex/agents/*.toml", ".agents/agents/*.md") for p in REPO.glob(g)]
    sobram = [c for c in existentes if c not in quer]
    if "--conferir" in sys.argv:
        for c in atrasados + sobram:
            print("fora de dia:", c)
        return 1 if atrasados or sobram else 0
    for c in atrasados:
        p = REPO / c
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(quer[c], tuple):
            if p.is_symlink():
                p.unlink()
            p.symlink_to(quer[c][1])
        else:
            p.write_text(quer[c], encoding="utf-8")
    for c in sobram:
        (REPO / c).unlink()
    print(f"{len(quer)} ponteiros em dia ({len(atrasados)} gravados, {len(sobram)} apagados)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
