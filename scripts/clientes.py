#!/usr/bin/env python3
"""O que os clientes perguntam no Google: os contatos do Local Services viram ideias de vídeo.

  python3 scripts/clientes.py nova --arquivo <arq> [--formato reel|longo]   # contatos em CSV, JSON ou texto
  python3 scripts/clientes.py guardar <id> <arquivo>   # troca os contatos pelos de um arquivo mais novo
  python3 scripts/clientes.py ver <id>                 # o que foi lido, em texto
  python3 scripts/clientes.py ideias <id>              # confere o ideias.json da IA e libera no painel

Nome, telefone, e-mail, endereço e documento saem antes de gravar: fica só o que a pessoa disse, o serviço e a data.
Tudo fica em pesquisas/<id>/, só nesta máquina. Só biblioteca padrão. Python 3.9+.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import concorrentes as c  # noqa: E402
import maquina  # noqa: E402
from maquina import Erro  # noqa: E402

LIMITE = 300
# a ordem importa: "service name" é serviço, não nome de gente. O que não está aqui (telefone, cidade, código) nem é lido
COLUNAS = (("servico", r"servico|service|\bjob\b|categor"),
           ("data", r"\bdata\b|\bdate\b|dateadded|createtime|recebido|received|\bhora\b|\btime\b"),
           ("nome", r"nome|name|cliente|customer|consumer|autor|author"),
           ("texto", r"mensagem|message|comment|comentario|\bnotas?\b|\bnotes?\b|descri|detalhe|detail|pergunta|question|conversa|transcri|\btexto?\b"))
SEM_DADO = re.compile(r"phone|telefone|celular|e-?mail|\bid\b|status|endereco|address|resposta|reply", re.I)


# ------------------------------------------------------------------ tirar o que identifica

def _sem_acento(t: str) -> str:
    return " ".join(c._palavras(t))


VOGAIS = {"a": "aáàâãä", "e": "eéèêë", "i": "iíìîï", "o": "oóòôõö", "u": "uúùûü", "c": "cç", "n": "nñ"}


def frouxo(nome: str) -> str:
    """João na coluna, Joao na mensagem: é a mesma pessoa."""
    puro = "".join(x for x in unicodedata.normalize("NFD", nome.lower()) if unicodedata.category(x) != "Mn")
    return "".join(f"[{VOGAIS[x]}]" if x in VOGAIS else re.escape(x) for x in puro)


def limpar(texto: str, nomes: str = "") -> str:
    """Tira o que identifica a pessoa. 'nomes' é o que estava na coluna de nome, para sair também de dentro da mensagem."""
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[e-mail]", unicodedata.normalize("NFC", texto))
    t = re.sub(r"(?:https?://|www\.)\S+", "[link]", t)
    t = re.sub(r"\b(?i:rua|avenida|av\.?|travessa|alameda|rodovia|estrada)\s+[^,.\n]{2,50}?,?\s*(?:n[ºo°.]*\s*)?\d+\b", "[endereço]", t)
    t = re.sub(r"\b\d{1,6}\s+(?:[A-Z0-9][\w'.]*\s+){1,4}(?i:street|st|avenue|ave|road|rd|boulevard|blvd|drive|dr|lane|ln|court|ct|way|highway|hwy|parkway|pkwy|place|pl|terrace|ter|circle|cir)\b\.?", "[endereço]", t)
    t = re.sub(r"(?<!\w)\+?\(?\d[\d\s().\-]{6,}\d(?!\w)", lambda m: "[número]" if len(re.sub(r"\D", "", m[0])) >= 8 and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", m[0]) else m[0], t)
    t = re.sub(r"\b[A-Za-z]{0,3}\d{7,}\b|\b\d{5}-\d{3}\b", "[número]", t)
    t = re.sub(r"\b((?i:meu nome [ée]|me chamo|aqui [ée] (?:o|a)|my name is|this is))\s+[A-ZÀ-Ý][\w'’-]+(?:\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ý][\w'’-]+){0,3}", r"\1 [nome]", t)
    for n in dict.fromkeys(re.findall(r"[^\W\d_]{3,}", nomes)):
        if _sem_acento(n) not in c.VAZIAS:
            t = re.sub(rf"\b{frouxo(n)}\b", "[nome]", t, flags=re.I)
    t = re.sub(r"\[nome\](?:\s+(?:d[aeo]s?\s+)?\[nome\])+", "[nome]", t)
    return " ".join(t.split())[:1500]


# ------------------------------------------------------------------ ler o arquivo

def decodificar(b: bytes) -> str:
    """O CSV que o Google baixa para o Excel vem em UTF-16."""
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16", "replace")
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252", "replace")


def campo(titulo: str) -> str | None:
    t = _sem_acento(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", titulo)).replace("_", " ")
    if t in ("date added", "create time"):
        return "data"
    return None if SEM_DADO.search(t) else next((k for k, r in COLUNAS if re.search(r, t)), None)


def dia(v) -> str | None:
    m = re.match(r"\d{4}-\d{2}-\d{2}", str(v or ""))
    return m[0] if m else None


def de_json(d) -> list[dict]:
    if isinstance(d, dict):
        d = next((d[k] for k in ("leads", "data", "items") if isinstance(d.get(k), list)), None)
    if not isinstance(d, list):
        return []
    saida = []
    for x in (x for x in d if isinstance(x, dict)):
        r: dict = {}
        for k, v in x.items():
            if isinstance(v, (str, int, float)) and not isinstance(v, bool):
                q = campo(k)
                if q and not r.get(q):
                    r[q] = str(v)
        saida.append(r)
    return saida


def de_tabela(t: str) -> list[dict]:
    """O Google põe linhas de título antes do cabeçalho: procura a linha que tem os nomes das colunas."""
    melhor = None
    for sep in ("\t", ";", ","):
        linhas = [x for x in csv.reader(io.StringIO(t), delimiter=sep) if any(y.strip() for y in x)]
        for n, cab in enumerate(linhas[:12]):
            nomes = [campo(x) for x in cab]
            if len(cab) < 2 or max(map(len, cab)) > 60 or not {"texto", "servico"} & set(nomes):
                continue
            # ganha quem reconhece mais colunas; no empate, quem aparece antes: um ";" no meio de uma mensagem não vira cabeçalho
            pontos = (-len(set(nomes) - {None}), n, -len(cab))
            if melhor and pontos >= melhor[0]:
                continue
            saida = []
            for x in linhas[n + 1:]:
                if re.match(r"total\b", x[0].strip(), re.I):
                    continue
                r: dict = {}
                for k, v in zip(nomes, x):
                    if k and v.strip() and v.strip() not in ("-", "--"):
                        r[k] = f"{r[k]} {v.strip()}" if k in ("texto", "nome") and k in r else r.get(k) or v.strip()
                saida.append(r)
            melhor = (pontos, saida)
    return melhor[1] if melhor else []


def ler_arquivo(t: str) -> list[dict]:
    t = t.lstrip("\ufeff").strip()
    if t[:1] in "[{" and t:
        try:
            return de_json(json.loads(t))
        except ValueError:
            pass
    tabela = de_tabela(t)
    if tabela:
        return tabela
    if re.search(r"\.csv|^sep=", t[:200], re.I) or sum(1 for x in t.splitlines()[:5] if x.count(",") > 3 or x.count(";") > 3 or x.count("\t") > 1) >= 3:
        raise Erro("Não achei no arquivo a coluna da mensagem nem a do serviço. Deixe uma delas com o título 'Mensagem' ou 'Serviço'.")
    return [{"texto": x} for x in re.split(r"\n\s*\n" if re.search(r"\n\s*\n", t) else r"\n", t)]


def fichas(linhas: list[dict]) -> list[dict]:
    """Devolve só o que pode ficar gravado: as mensagens, e cada serviço com quantos contatos pediram."""
    saida, servicos = {}, Counter()
    for x in linhas:
        fala, servico = limpar(x.get("texto", ""), x.get("nome", "")), limpar(x.get("servico", ""), x.get("nome", ""))[:80]
        if servico:
            servicos[servico] += 1
        if len(fala) < 12:
            continue
        ident = f"co-{hashlib.sha1(fala.encode()).hexdigest()[:10]}"
        saida[ident] = {"id": ident, "rede": "contato", "conta": "", "titulo": fala[:110] + ("…" if len(fala) > 110 else ""), "texto": fala, "servico": servico,
                        "publicado": dia(x.get("data")), "url": "", "nota": None, "views": 0, "fala": True}
    itens = sorted(saida.values(), key=lambda v: v["publicado"] or "", reverse=True)[:LIMITE]
    return [{"id": f"se-{hashlib.sha1(s.encode()).hexdigest()[:10]}", "rede": "servico", "conta": "", "titulo": s, "texto": "", "servico": s, "publicado": None, "url": "", "nota": None, "views": n, "fala": False}
            for s, n in servicos.most_common(15)] + itens


# ------------------------------------------------------------------ comandos

def so_google(ident: str) -> dict:
    d = c.ler(ident)
    if c.modo(d) != "google":
        raise Erro("Esta pesquisa é de vídeos. Use scripts/concorrentes.py.")
    return d


def criar(arquivo: str, formato: str) -> dict:
    if not (arquivo or "").strip():
        raise Erro("Traga o arquivo de contatos ou cole as mensagens.")
    if formato not in ("reel", "longo"):
        raise Erro("formato é 'reel' ou 'longo'")
    itens = ler_itens(arquivo)  # antes de criar a pasta: arquivo ruim não deixa pesquisa vazia
    base = f"{datetime.now():%Y-%m-%d}-clientes-no-google"
    ident, n = base, 2
    while (c.PESQUISAS / ident).exists():
        ident, n = f"{base}-{n}", n + 1
    (c.PESQUISAS / ident).mkdir(parents=True)
    c.gravar({"id": ident, "nome": f"Contatos de {datetime.now():%d/%m/%Y}" + (f" ({n - 1})" if n > 2 else ""), "modo": "google", "tema": "", "perfis": [], "formato": formato, "quantos": 0, "situacao": "nova", "passo": "", "erro": "",
              "avisos": [], "videos": [], "ideias": [], "criado": maquina.agora()})
    return juntar(ident, itens)


def ler_itens(texto: str) -> list[dict]:
    itens = fichas(ler_arquivo(texto))
    if not itens:
        raise Erro("Não achei no arquivo nenhuma mensagem nem serviço.")
    return itens


def juntar(ident: str, itens: list[dict]) -> dict:
    """O arquivo novo troca o anterior. O que uma ideia cita não sai."""
    with maquina.trava():
        d = so_google(ident)
        citados, ids = {r for i in d["ideias"] for r in i["referencias"]}, {v["id"] for v in itens}
        videos = sorted([v for v in d["videos"] if v["id"] in citados - ids] + itens, key=lambda v: v["publicado"] or "", reverse=True)
        videos.sort(key=lambda v: (v["rede"] != "servico", -v["views"]))
        return c.mudar(ident, videos=videos, situacao="pronta" if d["ideias"] else "lida")


def guardar(ident: str, arquivo: str) -> dict:
    so_google(ident)
    return juntar(ident, ler_itens(decodificar(Path(arquivo).read_bytes())))


def contagem(d: dict) -> dict:
    n = Counter(v["rede"] for v in d["videos"])
    return {"contatos": n["contato"], "servicos": n["servico"]}


def ficha(v: dict) -> str:
    if v["rede"] == "servico":
        return f"serviço pedido por {v['views']} " + ("contato" if v["views"] == 1 else "contatos")
    return ", ".join(x for x in ("contato do Local Services", v["servico"], v["publicado"] or "") if x)


def ver(ident: str) -> str:
    d = so_google(ident)
    n = contagem(d)
    L = [f"# {d['nome']}", f"formato: {d['formato']} · situação: {d['situacao']}", f"lidos: {n['contatos']} mensagens de contato, {n['servicos']} serviços"]
    for v in d["videos"]:
        L += ["", f"## {v['id']} · {ficha(v)}", v["texto"] or v["titulo"]]
    return "\n".join(L)


def material(d: dict, ideia: dict, destino: Path) -> None:
    """O que vai com o vídeo para a produção. A pasta fica fora do Git."""
    por = {v["id"]: v for v in d["videos"]}
    destino.mkdir(parents=True, exist_ok=True)
    L = [f"# Referências: {ideia['titulo']}", "", f"**De onde saiu:** {ideia['porque']}", "", f"**Gancho sugerido:** {ideia['gancho']}", "",
         "São mensagens de quem procurou esta empresa no Google. Servem para achar o assunto, a dúvida e as palavras que o público usa. "
         "Não viram depoimento nem caso contado: nenhuma frase repetida, nenhum detalhe que identifique alguém. Depoimento só com autorização da pessoa.", ""]
    for v in (por[r] for r in ideia["referencias"] if r in por):
        L += [f"## {ficha(v)}", v["texto"] or v["titulo"], ""]
    (destino / "referencias.md").write_text("\n".join(L), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="O que os clientes dizem no Google vira ideia de vídeo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("nova"); n.add_argument("--arquivo", required=True); n.add_argument("--formato", default="reel")
    g = sub.add_parser("guardar"); g.add_argument("id"); g.add_argument("arquivo")
    for k in ("ver", "ideias"):
        sub.add_parser(k).add_argument("id")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "ver":
            print(ver(a.id))
            return 0
        if a.cmd == "nova":
            d = criar(decodificar(Path(a.arquivo).read_bytes()), a.formato)
            print("criada: pesquisas/" + d["id"])
        elif a.cmd == "guardar":
            d = guardar(a.id, a.arquivo)
        else:
            so_google(a.id)
            d = c.ideias(a.id)
        k = contagem(d)
        print(f"{k['contatos']} mensagens, {k['servicos']} serviços, {len(d['ideias'])} ideias")
    except (Erro, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
