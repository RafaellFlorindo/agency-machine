#!/usr/bin/env python3
"""O que os clientes da empresa dizem no Google: avaliações do Meu Negócio e contatos do Local Services viram ideias de vídeo.

  python3 scripts/clientes.py nova [--negocio "nome e cidade, ou link do Maps"] [--arquivo <arq>] [--formato reel|longo]
  python3 scripts/clientes.py guardar <id> <arquivo>   # avaliações (JSON, ou CSV com estrelas) ou contatos (CSV, JSON ou texto)
  python3 scripts/clientes.py ver <id>                 # o que foi lido, em texto
  python3 scripts/clientes.py ideias <id>              # confere o ideias.json da IA e libera no painel

Nome, telefone, e-mail, endereço e documento saem antes de gravar: fica só o que a pessoa disse, o serviço, a data e as estrelas.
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
import urllib.parse
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import concorrentes as c  # noqa: E402
import maquina  # noqa: E402
from maquina import Erro  # noqa: E402

LIMITE = {"avaliacao": 200, "contato": 300}
ESTRELAS = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5}
# a ordem importa: "service name" é serviço, não nome de gente. O que não está aqui (telefone, cidade, código) nem é lido
COLUNAS = (("estrelas", r"estrela|\bstars?\b|star ?rating|^rating$|^nota$|avaliacao \(|classificacao"),
           ("servico", r"servico|service|\bjob\b|categor"),
           ("data", r"\bdata\b|\bdate\b|dateadded|createtime|recebido|received|\bhora\b|\btime\b"),
           ("url", r"^(url|link|reviewreplyurl)$"),
           ("nome", r"nome|name|cliente|customer|consumer|autor|author|reviewer"),
           ("texto", r"mensagem|message|comment|comentario|\bnotas?\b|\bnotes?\b|descri|detalhe|detail|pergunta|question|conversa|transcri|\btexto?\b|review"))
SEM_DADO = re.compile(r"phone|telefone|celular|e-?mail|\bid\b|status|endereco|address|resposta|reply", re.I)


# ------------------------------------------------------------------ tirar o que identifica

def _sem_acento(t: str) -> str:
    return " ".join(c._palavras(t))


def limpar(texto: str, nomes: str = "") -> str:
    """Tira o que identifica a pessoa. 'nomes' é o que estava na coluna de nome, para sair também de dentro da mensagem."""
    t = re.sub(r"\(Translated by Google\).*?\(Original\)", " ", texto, flags=re.S)
    t = re.sub(r"\s*\(Translated by Google\).*", "", t, flags=re.S)
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[e-mail]", t)
    t = re.sub(r"(?:https?://|www\.)\S+", "[link]", t)
    t = re.sub(r"\b(?i:rua|avenida|av\.?|travessa|alameda|rodovia|estrada)\s+[^,.\n]{2,50}?,?\s*(?:n[ºo°.]*\s*)?\d+\b", "[endereço]", t)
    t = re.sub(r"\b\d{1,6}\s+(?:[A-Z0-9][\w'.]*\s+){1,4}(?i:street|st|avenue|ave|road|rd|boulevard|blvd|drive|dr|lane|ln|court|ct|way|highway|hwy|parkway|pkwy|place|pl|terrace|ter|circle|cir)\b\.?", "[endereço]", t)
    t = re.sub(r"(?<!\w)\+?\(?\d[\d\s().\-]{6,}\d(?!\w)", lambda m: "[número]" if len(re.sub(r"\D", "", m[0])) >= 8 and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", m[0]) else m[0], t)
    t = re.sub(r"\b[A-Za-z]{0,3}\d{7,}\b|\b\d{5}-\d{3}\b", "[número]", t)
    t = re.sub(r"\b((?i:meu nome é|me chamo|aqui é (?:o|a)|my name is|this is))\s+[A-ZÀ-Ý][\w'’-]+(?:\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ý][\w'’-]+){0,3}", r"\1 [nome]", t)
    for n in dict.fromkeys(re.findall(r"[^\W\d_]{3,}", nomes)):
        if _sem_acento(n) not in c.VAZIAS:
            t = re.sub(rf"\b{re.escape(n)}\b", "[nome]", t, flags=re.I)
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


def estrelas(v) -> int | None:
    v = str(v if v is not None else "").strip().upper()
    if v in ESTRELAS:
        return ESTRELAS[v]
    m = re.match(r"([1-5])(?:[.,]0+)?(?:\s*(?:/\s*5|STARS?|ESTRELAS?))?$", v)
    return int(m[1]) if m else None


def dia(v) -> str | None:
    m = re.match(r"\d{4}-\d{2}-\d{2}", str(v or ""))
    return m[0] if m else None


def de_json(d) -> list[dict]:
    """treg, API do Google, Takeout e GoHighLevel: cada um dá outro nome às mesmas coisas."""
    for k in ("body", "output", "data"):
        if isinstance(d, dict) and isinstance(d.get(k), (dict, list)) and "reviews" not in d:
            d = d[k]
    if isinstance(d, dict):
        d = next((d[k] for k in ("reviews", "leads", "items") if isinstance(d.get(k), list)), None)
    if not isinstance(d, list):
        return []
    saida = []
    for x in (x for x in d if isinstance(x, dict)):
        r: dict = {}
        for k, v in x.items():
            if k in ("author", "reviewer") and isinstance(v, dict):
                r["nome"] = str(v.get("name") or v.get("displayName") or "")
            elif isinstance(v, (str, int, float)) and not isinstance(v, bool):
                q = campo(k)
                if q and not r.get(q):
                    r[q] = str(v)
        saida.append(r)
    return saida


def de_tabela(t: str) -> list[dict]:
    """O Google põe linhas de título antes do cabeçalho: procura a linha que tem os nomes das colunas."""
    for sep in ("\t", ";", ","):
        linhas = [x for x in csv.reader(io.StringIO(t), delimiter=sep) if any(y.strip() for y in x)]
        for n, cab in enumerate(linhas[:12]):
            nomes = [campo(x) for x in cab]
            if len(cab) < 2 or max(map(len, cab)) > 60 or not {"texto", "servico"} & set(nomes):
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
            return saida
    return []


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


def fichas(linhas: list[dict]) -> tuple[str, list[dict]]:
    """Diz se são avaliações ou contatos, e devolve só o que pode ficar gravado."""
    tipo = "avaliacao" if any(estrelas(x.get("estrelas")) for x in linhas) else "contato"
    saida, servicos = {}, Counter()
    for x in linhas:
        fala, servico = limpar(x.get("texto", ""), x.get("nome", "")), limpar(x.get("servico", ""), x.get("nome", ""))[:80]
        if servico and tipo == "contato":
            servicos[servico] += 1
        if len(fala) < 12:
            continue
        ident = f"{tipo[:2]}-{hashlib.sha1(fala.encode()).hexdigest()[:10]}"
        url = x.get("url", "")
        saida[ident] = {"id": ident, "rede": tipo, "conta": "", "titulo": fala[:110] + ("…" if len(fala) > 110 else ""), "texto": fala, "servico": servico, "estrelas": estrelas(x.get("estrelas")),
                        "publicado": dia(x.get("data")), "url": url if tipo == "avaliacao" and re.match(r"https://(www\.)?google\.[a-z.]+/maps/", url) else "", "nota": None, "views": 0, "fala": True}
    itens = sorted(saida.values(), key=lambda v: v["publicado"] or "", reverse=True)[:LIMITE[tipo]]
    itens += [{"id": f"se-{hashlib.sha1(s.encode()).hexdigest()[:10]}", "rede": "servico", "conta": "", "titulo": s, "texto": "", "servico": s, "estrelas": None, "publicado": None, "url": "", "nota": None, "views": n, "fala": False}
              for s, n in servicos.most_common(15)]
    return tipo, itens


# ------------------------------------------------------------------ comandos

def falta_google(d: dict) -> bool:
    return c.modo(d) == "google" and bool(d.get("negocio")) and not d.get("avaliacoes_lidas")


def so_google(ident: str) -> dict:
    d = c.ler(ident)
    if c.modo(d) != "google":
        raise Erro("Esta pesquisa é de vídeos. Use scripts/concorrentes.py.")
    return d


def criar(negocio: str, arquivo: str, formato: str) -> dict:
    negocio = " ".join((negocio or "").split())
    if not negocio and not (arquivo or "").strip():
        raise Erro("Escreva o nome da empresa no Google ou traga os contatos.")
    if negocio and len(negocio) < 4:
        raise Erro("Escreva o nome da empresa e a cidade, ou cole o link do Google Maps.")
    if len(negocio) > 600:
        raise Erro("O nome ou link está grande demais.")
    if formato not in ("reel", "longo"):
        raise Erro("formato é 'reel' ou 'longo'")
    lido = None
    if (arquivo or "").strip():  # antes de criar a pasta: arquivo ruim não deixa pesquisa vazia
        lido = ler_itens(arquivo)
    m = re.search(r"/maps/place/([^/@?]+)", negocio)
    nome = urllib.parse.unquote_plus(m[1]) if m else "Clientes no Google" if not negocio or re.match(r"https?://", negocio) else negocio
    base = f"{datetime.now():%Y-%m-%d}-{maquina.slug('clientes ' + nome)}"
    ident, n = base, 2
    while (c.PESQUISAS / ident).exists():
        ident, n = f"{base}-{n}", n + 1
    (c.PESQUISAS / ident).mkdir(parents=True)
    d = {"id": ident, "nome": nome[:90], "modo": "google", "negocio": negocio, "avaliacoes_lidas": False, "tema": "", "perfis": [], "formato": formato, "quantos": 0, "situacao": "nova", "passo": "", "erro": "",
         "avisos": [], "videos": [], "ideias": [], "criado": maquina.agora()}
    c.gravar(d)
    return juntar(ident, *lido) if lido else d


def ler_itens(texto: str) -> tuple[str, list[dict]]:
    tipo, itens = fichas(ler_arquivo(texto))
    if not itens:
        raise Erro("Não achei no arquivo nenhuma mensagem, serviço ou avaliação com texto.")
    return tipo, itens


def juntar(ident: str, tipo: str, itens: list[dict]) -> dict:
    """Avaliações somam às que já havia; contatos trocam os do arquivo anterior. O que uma ideia cita não sai."""
    with maquina.trava():
        d = so_google(ident)
        citados, ids = {r for i in d["ideias"] for r in i["referencias"]}, {v["id"] for v in itens}
        ficam = [v for v in d["videos"] if v["id"] not in ids and (v["id"] in citados or v["rede"] == "avaliacao" or tipo == "avaliacao")]
        ordem = {"avaliacao": 0, "servico": 1, "contato": 2}
        videos = sorted(ficam + itens, key=lambda v: v["publicado"] or "", reverse=True)
        videos.sort(key=lambda v: (ordem[v["rede"]], -v["views"]))
        return c.mudar(ident, videos=videos, situacao="pronta" if d["ideias"] else "lida", **({"avaliacoes_lidas": True} if tipo == "avaliacao" else {}))


def guardar(ident: str, arquivo: str) -> dict:
    so_google(ident)
    return juntar(ident, *ler_itens(decodificar(Path(arquivo).read_bytes())))


def contagem(d: dict) -> dict:
    n = Counter(v["rede"] for v in d["videos"])
    return {"avaliacoes": n["avaliacao"], "contatos": n["contato"], "servicos": n["servico"]}


def ficha(v: dict) -> str:
    if v["rede"] == "servico":
        return f"serviço pedido por {v['views']} " + ("contato" if v["views"] == 1 else "contatos")
    return ", ".join(x for x in ("avaliação no Google" if v["rede"] == "avaliacao" else "contato do Local Services", f"{v['estrelas']} de 5 estrelas" if v["estrelas"] else "", v["servico"], v["publicado"] or "") if x)


def ver(ident: str) -> str:
    d = so_google(ident)
    n, est = contagem(d), Counter(v["estrelas"] for v in d["videos"] if v["estrelas"])
    L = [f"# {d['nome']}", f"formato: {d['formato']} · situação: {d['situacao']}", f"lidos: {n['avaliacoes']} avaliações com texto, {n['contatos']} mensagens de contato, {n['servicos']} serviços"]
    if est:
        L.append("estrelas: " + ", ".join(f"{k}: {est[k]}" for k in sorted(est, reverse=True)))
    if falta_google(d):
        L.append(f"FALTA LER as avaliações do Google de: {d['negocio']}")
    for v in d["videos"]:
        L += ["", f"## {v['id']} · {ficha(v)}", v["texto"] or v["titulo"]]
    return "\n".join(L)


def material(d: dict, ideia: dict, destino: Path) -> None:
    """O que vai com o vídeo para a produção. A pasta fica fora do Git."""
    por = {v["id"]: v for v in d["videos"]}
    destino.mkdir(parents=True, exist_ok=True)
    L = [f"# Referências: {ideia['titulo']}", "", f"**De onde saiu:** {ideia['porque']}", "", f"**Gancho sugerido:** {ideia['gancho']}", "",
         "São falas de clientes desta empresa no Google. Servem para achar o assunto, a dúvida e as palavras que o público usa. "
         "Não viram depoimento nem caso contado: nenhuma frase repetida, nenhum detalhe que identifique alguém. Depoimento só com autorização da pessoa.", ""]
    for v in (por[r] for r in ideia["referencias"] if r in por):
        L += [f"## {ficha(v)}", v["texto"] or v["titulo"], ""]
    (destino / "referencias.md").write_text("\n".join(L), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="O que os clientes dizem no Google vira ideia de vídeo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("nova"); n.add_argument("--negocio", default=""); n.add_argument("--arquivo"); n.add_argument("--formato", default="reel")
    g = sub.add_parser("guardar"); g.add_argument("id"); g.add_argument("arquivo")
    for k in ("ver", "ideias"):
        sub.add_parser(k).add_argument("id")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "ver":
            print(ver(a.id))
            return 0
        if a.cmd == "nova":
            d = criar(a.negocio, decodificar(Path(a.arquivo).read_bytes()) if a.arquivo else "", a.formato)
            print("criada: pesquisas/" + d["id"])
        elif a.cmd == "guardar":
            d = guardar(a.id, a.arquivo)
        else:
            so_google(a.id)
            d = c.ideias(a.id)
        k = contagem(d)
        print(f"{k['avaliacoes']} avaliações, {k['contatos']} mensagens, {k['servicos']} serviços, {len(d['ideias'])} ideias" + (". Falta ler as avaliações do Google" if falta_google(d) else ""))
    except (Erro, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
