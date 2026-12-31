#!/usr/bin/env python3
"""Confere um texto pelas regras de equipe/REDACAO.md. Aponta; não corrige.

  python3 scripts/redacao.py arquivo.md [--json]
  python3 scripts/redacao.py fala.txt --fala --segundos 45

Sai com código 1 só quando há algo que impede a entrega: [CONFIRMAR em texto de fala, marcação
em texto de fala ou fala mais longa que o alvo (+15%). O resto é aviso.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

RITMO = 2.5  # palavras por segundo na fala em português
VAZIAS = r"""revolucion\w+ transform(?:a|e|ar|ando|ação) potencializ\w+ alavanc\w+ desbloque\w+ jornada
soluç(?:ão|ões) robust[oa]s? otimiz\w+ descubra imagine inovador\w* incríve(?:l|is) disruptiv\w+ sinergia
empoder\w+ exclusiv[oa]s? diferenciad[oa]s?""".split()
EXPRESSOES = ["no mundo de hoje", "nos dias de hoje", "próximo nível", "de forma prática", "de forma simples", "de uma vez por todas",
              "e muito mais", "você sabia que", "não perca", "venha conferir", "a verdade é que", "em um só lugar", "mudar o jogo", "divisor de águas"]


ENFEITE = r"(?:simples|rápid[oa]|fácil|prátic[oa]|eficiente|eficaz|modern[oa]|segur[oa]|complet[oa]|inteligente|leve|ágil|únic[oa]|acessível|confiável|human[oa]|personalizad[oa])s?"


def conferir(texto: str, fala: bool = False, segundos: int | None = None) -> dict:
    avisos, erros = [], []
    # em .md, título, linha separadora de tabela e comentário não são texto de venda (o que está nas células é)
    limpo = re.sub(r"<!--.*?-->", "", texto, flags=re.S)
    if re.match(r"\s*(?:<!doctype html|<html)", limpo, re.I):
        limpo = re.sub(r"<(script|style|svg|head)\b.*?</\1>", "", limpo, flags=re.S | re.I)
        limpo = re.sub(r"</?(?:p|h\d|li|div|section|button|label|td|th|br|summary|option|legend|figcaption|a)\b[^>]*>", "\n", limpo, flags=re.I)
        limpo = html.unescape(re.sub(r"<[^>]+>", "", limpo))
    linhas = limpo.splitlines()

    def aviso(tipo, trecho, dica, linha=None):
        avisos.append({"tipo": tipo, "linha": linha, "trecho": trecho.strip()[:120], "dica": dica})

    for n, l in enumerate(linhas, 1):
        if not fala and (l.startswith("#") or re.match(r"\s*\|[\s:|-]+\|?\s*$", l)):
            continue
        for v in VAZIAS:
            for m in re.finditer(rf"\b{v}\b", l, re.I):
                aviso("palavra vazia", m.group(0), "troque por um fato, um verbo ou uma coisa concreta", n)
        for x in EXPRESSOES:
            if x in l.lower():
                aviso("frase pronta", x, "corte ou diga o que é", n)
        for m in re.finditer(r"\b[Nn]ão é (?:só |apenas |sobre )?[^.!?\n]{2,50}[.,;:—–-]+\s*(?:é|É)\s[^.!?\n]{2,50}", l):
            aviso("não é X, é Y", m.group(0), "diga logo o Y", n)
        for m in re.finditer(r"\bnão (\w{3,})\b[^.!?\n]{0,60}[.;]\s+\1\b", l, re.I):
            aviso("não é X, é Y", m.group(0), "diga logo o Y", n)
        for m in re.finditer(rf"\b{ENFEITE}, (?:mais )?{ENFEITE},? e (?:mais )?\w+", l, re.I):
            aviso("trio de adjetivos", m.group(0), "fique com o que dá para provar", n)
        if re.search(r"\b(?:mais do que|e não apenas|não só|não apenas)\b", l, re.I):
            aviso("não é X, é Y", l, "diga logo o que importa", n)
        for m in re.finditer(r"(?:^|[.!?]\s+)((?:O|A|E o|E a)\s\w+(?:\s\w+)?\?)\s+[A-ZÀ-Ú]", l):
            aviso("pergunta e resposta", m.group(1), "junte numa frase só", n)
        if re.search(r"\w\s*[—–]\s*\w", l) and not l.lstrip().startswith(("#", "**", "1.", "2.", "3.", "|")):
            aviso("travessão", l, "use ponto ou vírgula", n)
        if l.count("!") > 1 or (l.count("!") and limpo.count("!") > 2):
            aviso("exclamação", l, "uma, no máximo", n)
        cel = l.replace("|", "\n")  # numa tabela, cada célula é uma frase
        texto_l = re.sub(r"[*_`>]", " ", re.sub(r"\[CONFIRMAR[^\]]*\]|\]\(\S+?\)", "", cel))
        for fr in re.split(r"(?<=[.!?…])\s+|\s*\n\s*", texto_l):
            q = len(re.findall(r"\w+", fr))
            if q > (22 if fala else 28):
                aviso("frase comprida", fr, f"{q} palavras; quebre em duas", n)

    secao = re.search(r"^## Copy\b[^\n]*\n(.*?)(?=^## |\Z)", limpo, re.M | re.S)
    medido = secao.group(1) if secao and not fala else limpo
    palavras = len(re.findall(r"[\wÀ-ú]+(?:[-'][\wÀ-ú]+)*", re.sub(r"\[CONFIRMAR[^\]]*\]", "", medido)))
    r = {"palavras": palavras, "confirmar": len(re.findall(r"\[CONFIRMAR", limpo))}
    if secao and not fala:
        r["segundos"] = round(palavras / RITMO)
    if fala:
        r["segundos"] = round(palavras / RITMO)
        if r["confirmar"]:
            erros.append("a fala tem [CONFIRMAR em aberto: o avatar leria isso em voz alta")
        if re.search(r"^\s*(?:#|[-*]\s|\d+\.\s|\|)|\*\*|[\[\]<>]", limpo, re.M):
            erros.append("a fala tem marcação (título, lista, negrito ou colchete): deixe só o que é dito")
        if re.search(r"[\U0001F300-\U0001FAFF☀-➿]", limpo):
            erros.append("a fala tem emoji")
        if segundos and r["segundos"] > segundos * 1.15:
            erros.append(f"a fala dura cerca de {r['segundos']} s e o alvo é {segundos} s: corte umas {round(palavras - segundos * RITMO)} palavras")
        prim = re.split(r"[.!?]", limpo.strip())[0]
        if len(prim.split()) > 14:
            aviso("gancho comprido", prim, "a primeira frase tem que caber em 3 ou 4 segundos", 1)
        for m in re.finditer(r"R\$\s?[\d.,]+|\b\d[\d.,]*%?", limpo):
            aviso("número em algarismo", m.group(0), "escreva por extenso para a voz não errar")
    r.update(avisos=avisos, erros=erros)
    return r


def main() -> int:
    ap = argparse.ArgumentParser(description="Conferidor de redação")
    ap.add_argument("arquivo"); ap.add_argument("--fala", action="store_true"); ap.add_argument("--segundos", type=int)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = conferir(Path(a.arquivo).read_text(encoding="utf-8"), a.fala, a.segundos)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"{r['palavras']} palavras" + (f", cerca de {r['segundos']} s falados" if "segundos" in r else "") + (f", {r['confirmar']} [CONFIRMAR em aberto" if r["confirmar"] else ""))
        for e in r["erros"]:
            print(f"IMPEDE: {e}")
        for v in r["avisos"]:
            print(f"  linha {v['linha'] or '-'}: {v['tipo']}: \"{v['trecho']}\" ({v['dica']})")
        if not r["avisos"] and not r["erros"]:
            print("Nada a apontar. Leia em voz alta mesmo assim.")
    return 1 if r["erros"] else 0


if __name__ == "__main__":
    sys.exit(main())
