#!/usr/bin/env python3
"""Os vídeos que mais deram certo, de um assunto ou de contas escolhidas: acha, guarda a fala e prepara as ideias.

  python3 scripts/concorrentes.py nova --tema "…" [--periodo mes|ano|sempre] [--outras] [--formato reel|longo] [--quantos 10|20|30]   # virais de um assunto
  python3 scripts/concorrentes.py nova --perfil <link ou @> [--perfil …] [--formato …] [--quantos …]                                  # o que deu certo nessas contas
  python3 scripts/concorrentes.py coletar <id>                    # YouTube: sem chave e sem custo
  python3 scripts/concorrentes.py outras <id> [<arq>]             # assunto no Instagram e no TikTok: pede a busca; com arquivo, guarda o que o vidIQ devolveu
  python3 scripts/concorrentes.py tirar <id> <vídeo> [<vídeo> …]  # não é do assunto: sai, e entra o próximo da fila
  python3 scripts/concorrentes.py instagram <id> <conta> <arq>    # guarda a lista de reels que o vidIQ devolveu, como veio
  python3 scripts/concorrentes.py ver <id>                        # o que foi achado, em texto
  python3 scripts/concorrentes.py ideias <id>                     # confere o ideias.json da IA e libera no painel
  python3 scripts/concorrentes.py conferir <id da produção>       # a copy repete frase da referência?

Nota = visualizações do vídeo ÷ mediana dos vídeos recentes da mesma conta. 3× quer dizer três vezes o normal dela.
Tudo fica em pesquisas/<id>/, só nesta máquina: são textos de terceiros. Só biblioteca padrão. Python 3.9+.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import maquina  # noqa: E402
from maquina import Erro  # noqa: E402

PESQUISAS = maquina.RAIZ / "pesquisas"
FERRAMENTAS = REPO / "estudio" / ".ferramentas"
RECENTES = 60       # quantos vídeos de cada conta entram na mediana
NOTA_MINIMA = 1.3   # abaixo disso o vídeo foi só normal
VIEWS_MINIMAS = 1000
NOTA_ESTRANHA = 100  # cem vezes o normal da conta quase sempre é vídeo impulsionado com anúncio
MAX_PERFIS = 5
PERIODOS = {"mes": ("no último mês", 31, 4), "ano": ("no último ano", 366, 5), "sempre": ("desde sempre", 0, 0)}  # nome, dias, código do filtro do YouTube
VAZIAS = set("a o as os um uma uns umas de do da dos das em no na nos nas por pelo pela pelos pelas para pra pro com sem e ou que se como qual quais meu minha seu sua mais menos muito ao aos depois antes sobre ser ter the of to for and in how".split())
NAVEGADOR = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131 Safari/537.36", "Accept-Language": "en-US", "Cookie": "SOCS=CAI"}


# ------------------------------------------------------------------ estado

def pasta(ident: str) -> Path:
    p = PESQUISAS / ident
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}-[a-z0-9-]{1,60}", ident) or not (p / "pesquisa.json").is_file():
        raise Erro(f"A pesquisa '{ident}' não existe.")
    return p


def ler(ident: str) -> dict:
    return json.loads((pasta(ident) / "pesquisa.json").read_text(encoding="utf-8"))


def gravar(d: dict) -> None:
    p = PESQUISAS / d["id"]
    d["atualizado"] = maquina.agora()
    tmp = p / "pesquisa.json.tmp"
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(p / "pesquisa.json")


def mudar(ident: str, **k) -> dict:
    """Relê antes de gravar: o painel e a coleta mexem no mesmo arquivo."""
    with maquina.trava():
        d = ler(ident)
        d.update(k)
        gravar(d)
    return d


def todas() -> list[dict]:
    achadas = []
    for p in PESQUISAS.glob("*/pesquisa.json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            d["id"], d["situacao"], d["atualizado"], d["videos"], d["ideias"]
            achadas.append(d)
        except (ValueError, KeyError, TypeError):
            continue
    return sorted(achadas, key=lambda d: d["atualizado"], reverse=True)


# ------------------------------------------------------------------ perfis

def perfil(texto: str) -> dict:
    """Link ou @ → rede e conta. Um @ solto é do YouTube."""
    t = texto.strip().rstrip("/")
    m = re.match(r"(?:https?://)?(?:www\.|m\.)?instagram\.com/([\w.]{1,30})(?:[/?].*)?$", t, re.I)
    if m and m[1].lower() not in ("p", "reel", "reels", "explore", "stories"):
        return {"rede": "instagram", "conta": m[1], "url": f"https://www.instagram.com/{m[1]}/"}
    m = re.match(r"(?:https?://)?(?:www\.|m\.)?youtube\.com/(@[\w.\-%]+|channel/UC[\w-]{22}|c/[\w.\-%]+|user/[\w.\-%]+)(?:[/?].*)?$", t, re.I)
    if m:
        return {"rede": "youtube", "conta": m[1].split("/")[-1], "url": f"https://www.youtube.com/{m[1]}"}
    if re.fullmatch(r"@[\w.\-]{2,40}", t):
        return {"rede": "youtube", "conta": t, "url": f"https://www.youtube.com/{t}"}
    raise Erro(f"Não reconheci '{texto.strip()[:80]}'. Cole o link do canal do YouTube ou do perfil do Instagram, não o de um vídeo.")


def modo(d: dict) -> str:
    return d.get("modo") or ("perfis" if any(not p.get("achado") for p in d["perfis"]) else "assunto")


def criar(tema: str, perfis: list[str], formato: str, quantos: int, periodo: str = "ano", outras: bool = False) -> dict:
    tema = " ".join((tema or "").split())
    lista = []
    for t in perfis:
        if t.strip():
            p = perfil(t)
            if p["url"].lower() not in [x["url"].lower() for x in lista]:
                lista.append(p)
    if not lista and len(tema) < 4:
        raise Erro("Escreva o assunto ou cole pelo menos um perfil.")
    if len(lista) > MAX_PERFIS:
        raise Erro(f"Use até {MAX_PERFIS} perfis por vez.")
    if formato not in ("reel", "longo"):
        raise Erro("formato é 'reel' ou 'longo'")
    if quantos not in (10, 20, 30):
        raise Erro("Escolha 10, 20 ou 30 vídeos.")
    if formato == "longo" and any(p["rede"] == "instagram" for p in lista):
        raise Erro("O Instagram só tem vídeo curto. Para vídeo longo, use canais do YouTube.")
    if periodo not in PERIODOS:
        raise Erro("período é 'mes', 'ano' ou 'sempre'")
    if not lista and not palavras_do(tema):
        raise Erro("Escreva o assunto com palavras mais específicas.")
    if outras and (lista or formato == "longo"):
        raise Erro("Instagram e TikTok entram só na busca por assunto de vídeo curto.")
    nome = tema or ", ".join(p["conta"] for p in lista)
    base = f"{datetime.now():%Y-%m-%d}-{maquina.slug(nome)}"
    ident, n = base, 2
    while (PESQUISAS / ident).exists():
        ident, n = f"{base}-{n}", n + 1
    (PESQUISAS / ident / "falas").mkdir(parents=True)
    (PESQUISAS / ident / "capas").mkdir()
    d = {"id": ident, "nome": nome[:90], "modo": "perfis" if lista else "assunto", "tema": tema, "periodo": periodo, "outras": bool(outras), "perfis": lista, "formato": formato, "quantos": quantos, "situacao": "nova", "passo": "",
         "erro": "", "avisos": [], "videos": [], "ideias": [], "criado": maquina.agora()}
    gravar(d)
    return d


def falta_vidiq(d: dict) -> list[str]:
    """O que só o Claude lê, pelo conector do vidIQ: perfis do Instagram, ou o assunto no Instagram e no TikTok."""
    if modo(d) == "assunto":
        return ["Instagram", "TikTok"] if d.get("outras") and not d.get("outras_lidas") else []
    return [p["conta"] for p in d["perfis"] if p["rede"] == "instagram" and not p.get("lidos")]


# ------------------------------------------------------------------ yt-dlp

def baixar(url: str, destino: Path | None = None, limite: int = 60) -> bytes:
    if os.environ.get("AGENCY_YTDLP") and not url.startswith("file:"):
        raise OSError("sem internet nos testes")
    with urllib.request.urlopen(urllib.request.Request(url, headers=NAVEGADOR), timeout=limite) as r:
        dado = r.read()
    if destino:
        destino.write_bytes(dado)
    return dado


TRAVA_YTDLP = threading.Lock()


def ytdlp() -> str:
    with TRAVA_YTDLP:  # os canais são lidos ao mesmo tempo: um só baixa ou atualiza
        return _ytdlp()


def _ytdlp() -> str:
    """O programa que lê YouTube e Instagram. Baixa o oficial na primeira vez e confere a assinatura do arquivo."""
    if os.environ.get("AGENCY_YTDLP"):  # os testes usam um de mentira
        return os.environ["AGENCY_YTDLP"]
    prog = FERRAMENTAS / "yt-dlp"
    if prog.is_file():
        if time.time() - prog.stat().st_mtime > 14 * 86400:  # o YouTube muda sempre: versão velha para de ler
            subprocess.run([str(prog), "-U"], capture_output=True, timeout=120)
            prog.touch()
        return str(prog)
    if shutil.which("yt-dlp"):
        return shutil.which("yt-dlp")
    nome = "yt-dlp_macos" if sys.platform == "darwin" else "yt-dlp_linux_aarch64" if platform.machine() in ("aarch64", "arm64") else "yt-dlp_linux"
    base = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/"
    try:
        somas, dado = baixar(base + "SHA2-256SUMS").decode(), baixar(base + nome, limite=180)
    except OSError as e:
        raise Erro(f"Não consegui baixar o leitor de vídeos (yt-dlp). Confira a internet. ({e})") from None
    if f"{hashlib.sha256(dado).hexdigest()}  {nome}\n" not in somas:
        raise Erro("O leitor de vídeos veio diferente do original. Não instalei.")
    FERRAMENTAS.mkdir(parents=True, exist_ok=True)
    tmp = prog.with_suffix(f".{os.getpid()}.parte")
    tmp.write_bytes(dado)
    tmp.chmod(0o755)
    tmp.replace(prog)
    return str(prog)


def yt(*args: str, limite: int = 90) -> dict | None:
    try:
        r = subprocess.run([ytdlp(), "--no-warnings", "-J", *args], capture_output=True, text=True, timeout=limite, stdin=subprocess.DEVNULL)
        return json.loads(r.stdout) if r.stdout.strip() else None
    except (subprocess.SubprocessError, OSError, ValueError):
        return None


def numero(t: str) -> int | None:
    """'48.2K' → 48200"""
    m = re.match(r"([\d.,]+)\s*([KMB]?)", (t or "").strip(), re.I)
    if not m or not re.search(r"\d", m[1]):
        return None
    return round(float(m[1].replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m[2].upper()])


def views_dos_shorts(html: str) -> dict:
    """{id: visualizações}. A lista de Shorts do yt-dlp vem sem esse número desde 12/2026; a página tem."""
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html, re.S)
    achados: dict = {}

    def anda(o):
        if isinstance(o, list):
            for x in o:
                anda(x)
        elif isinstance(o, dict):
            v = o.get("shortsLockupViewModel")
            if v:
                meta = v.get("overlayMetadata") or {}
                textos = [(p.get("text") or {}).get("content") for p in (meta.get("secondRow") or {}).get("metadataParts") or []]
                textos.append((meta.get("secondaryText") or {}).get("content"))
                n = next((numero(t) for t in textos if t and re.search(r"\bviews?\b", t)), None)
                if n is not None:
                    achados[(v.get("entityId") or "").replace("shorts-shelf-item-", "")] = n
            for x in o.values():
                anda(x)
    if m:
        try:
            anda(json.loads(m[1]))
        except ValueError:
            pass
    return achados


def dar_nota(itens: list[dict]) -> float:
    med = statistics.median(v["views"] for v in itens) or 1
    for v in itens:
        v["nota"] = round(v["views"] / med, 1)
    return med


def ler_canal(p: dict, formato: str) -> tuple[dict, list[dict]]:
    p, aba = {k: v for k, v in p.items() if k not in ("erro", "mediana")}, "shorts" if formato == "reel" else "videos"
    info = yt("--flat-playlist", "--playlist-end", str(RECENTES), f"{p['url']}/{aba}")
    entradas = [e for e in (info or {}).get("entries") or [] if e]
    if entradas and any(e.get("view_count") is None for e in entradas) and aba == "shorts":
        views: dict = {}
        for espera in (0, 2, 5):  # de vez em quando a página vem sem os números
            time.sleep(espera)
            try:
                views = views_dos_shorts(baixar(f"{p['url']}/shorts?hl=en", limite=30).decode("utf-8", "replace"))
            except OSError:
                continue
            if views:
                break
        for e in entradas:
            e["view_count"] = views.get(e["id"], e.get("view_count"))
    itens = [{"id": e["id"], "rede": "youtube", "conta": p["conta"], "titulo": e.get("title") or "", "views": e["view_count"], "duracao": e.get("duration"),
              "url": f"https://www.youtube.com/{'shorts/' + e['id'] if aba == 'shorts' else 'watch?v=' + e['id']}"}
             for e in entradas if e.get("view_count") is not None and re.fullmatch(r"[\w-]{11}", e.get("id") or "")]
    p = dict(p, nome=(info or {}).get("channel") or p["conta"], lidos=len(itens))
    if len(itens) < 5:
        p["erro"] = "poucos vídeos para comparar" if itens else "o YouTube não mostrou as visualizações agora; tente de novo" if entradas else f"não achei {'Shorts' if formato == 'reel' else 'vídeos longos'} nesse canal"
        return p, []
    p["mediana"] = dar_nota(itens)
    return p, itens


# ------------------------------------------------------------------ virais de um assunto

def palavras_do(tema: str) -> list[str]:
    """O miolo de cada palavra que importa: 'vender' acha 'venda', 'clínica' acha 'clínicas'."""
    return list(dict.fromkeys(w[:max(4, len(w) - 2)] for w in _palavras(tema) if len(w) > 1 and w not in VAZIAS))


def do_assunto(titulo: str, raizes: list[str]) -> float:
    """De 0 a 1: quanto do assunto aparece no título."""
    t = _palavras(titulo)
    return sum(any(w.startswith(r) for w in t) for r in raizes) / len(raizes)


def buscas(tema: str) -> list[str]:
    """O assunto e o que as pessoas digitam de parecido, pelas sugestões do próprio YouTube."""
    try:
        d = json.loads(baixar("https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=pt&gl=br&q=" + urllib.parse.quote(tema), limite=15).decode("utf-8", "replace"))
        extra = [x for x in d[1] if isinstance(x, str)]
    except (OSError, ValueError, IndexError, TypeError):
        extra = []
    raizes = palavras_do(tema)
    return list(dict.fromkeys([tema.lower()] + [x.lower() for x in extra if do_assunto(x, raizes) >= .5]))[:5]


def filtro(tipo: int, data: int = 0, duracao: int = 0, ordem: int = 0) -> str:
    """O parâmetro sp da busca do YouTube. tipo 1 vídeo, 9 Shorts; duracao 2 acima de 20 min, 3 de 4 a 20; ordem 3 mais vistos."""
    f = (bytes([8, data]) if data else b"") + bytes([16, tipo]) + (bytes([24, duracao]) if duracao else b"")
    return urllib.parse.quote(base64.b64encode((bytes([8, ordem]) if ordem else b"") + bytes([18, len(f)]) + f).decode())


def views_br(t: str) -> int | None:
    """'138 mil visualizações' → 138000"""
    m = re.search(r"([\d.,]+)\s*(mil|mi|bi)?\b[^\d]*visualiza", t.replace("\xa0", " "), re.I)
    if not m:
        return None
    return round(float(m[1].replace(".", "").replace(",", ".")) * {"": 1, "mil": 1e3, "mi": 1e6, "bi": 1e9}[(m[2] or "").lower()])


def cabe(idade: str, periodo: str) -> bool:
    """'há 2 anos' não entra em 'último ano'. O filtro do YouTube deixa passar."""
    m = re.search(r"há (\d+) (m[eê]s|meses|anos?)", idade)
    return not m or periodo == "sempre" or (not m[2].startswith("ano") and periodo == "ano")


def shorts_da_busca(o) -> tuple[list[dict], str]:
    """Os Shorts de uma página de resultado e a chave da próxima."""
    achados, chave = [], ""

    def anda(x):
        nonlocal chave
        if isinstance(x, list):
            for y in x:
                anda(y)
        elif isinstance(x, dict):
            v = x.get("shortsLockupViewModel")
            if v:
                m = v.get("overlayMetadata") or {}
                meta = " · ".join([(p.get("text") or {}).get("content") or "" for p in (m.get("secondRow") or {}).get("metadataParts") or []] + [(m.get("secondaryText") or {}).get("content") or ""])
                ident = (v.get("entityId") or "").replace("shorts-shelf-item-", "")
                if re.fullmatch(r"[\w-]{11}", ident) and views_br(meta) is not None:
                    achados.append({"id": ident, "titulo": (m.get("primaryText") or {}).get("content") or "", "views": views_br(meta), "idade": meta})
            if "continuationItemRenderer" in x:
                chave = ((x["continuationItemRenderer"].get("continuationEndpoint") or {}).get("continuationCommand") or {}).get("token") or chave
            for y in x.values():
                anda(y)
    anda(o)
    return achados, chave


def buscar_shorts(q: str, data: int, paginas: int = 4) -> list[dict]:
    """A busca só de Shorts. O YouTube não ordena Shorts por visualização: lemos várias páginas e ordenamos aqui."""
    saida: list[dict] = []
    try:
        html = baixar(f"https://www.youtube.com/results?hl=pt&gl=BR&search_query={urllib.parse.quote(q)}&sp={filtro(9, data)}", limite=30).decode("utf-8", "replace")
        m, versao = re.search(r"var ytInitialData = (\{.*?\});</script>", html, re.S), re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', html)
        achados, chave = shorts_da_busca(json.loads(m[1])) if m else ([], "")
        saida += achados
        while chave and versao and paginas > 1:
            paginas -= 1
            corpo = {"context": {"client": {"clientName": "WEB", "clientVersion": versao[1], "hl": "pt", "gl": "BR"}}, "continuation": chave}
            pede = urllib.request.Request("https://www.youtube.com/youtubei/v1/search?prettyPrint=false", json.dumps(corpo).encode(), {**NAVEGADOR, "Content-Type": "application/json"})
            with urllib.request.urlopen(pede, timeout=30) as r:
                achados, chave = shorts_da_busca(json.loads(r.read()))
            saida += achados
    except (OSError, ValueError, KeyError):
        pass
    return saida


def dono(v: dict) -> dict:
    """A busca de Shorts não diz de quem é o vídeo; esta consulta leve diz, e traz o título original."""
    try:
        d = json.loads(baixar(f"https://www.youtube.com/oembed?format=json&url={v['url']}", limite=15))
        conta = urllib.parse.unquote((d.get("author_url") or "").rstrip("/").split("/")[-1])
        return dict(v, conta=conta if conta.startswith("@") else "", autor=d.get("author_name") or "", titulo=d.get("title") or v["titulo"])
    except (OSError, ValueError):
        return v


def virais_do_youtube(d: dict, avisa) -> list[dict]:
    raizes, curto, data = palavras_do(d["tema"]), d["formato"] == "reel", PERIODOS[d.get("periodo") or "ano"][2]
    qs = buscas(d["tema"])
    avisa(f"Procurando em {len(qs)} buscas: " + ", ".join(qs))
    achados: dict = {}
    if curto:
        pedidos = [(q, x) for q in qs for x in dict.fromkeys((0, data))]
        with ThreadPoolExecutor(4) as ex:
            listas = list(ex.map(lambda a: buscar_shorts(*a), pedidos))
        for v in (v for L in listas for v in L if cabe(v["idade"], d.get("periodo") or "ano")):
            achados[v["id"]] = {"id": v["id"], "rede": "youtube", "conta": "", "titulo": v["titulo"], "views": v["views"], "duracao": None, "url": f"https://www.youtube.com/shorts/{v['id']}"}
    else:
        pedidos = [(q, filtro(1, data, dur, ordem)) for n, q in enumerate(qs) for dur, ordem in ((3, 3), (2, 3), (3, 0))[:3 if n == 0 else 1]]
        with ThreadPoolExecutor(3) as ex:
            listas = list(ex.map(lambda a: yt("--flat-playlist", "--playlist-end", "60", "--extractor-args", "youtube:lang=pt", f"https://www.youtube.com/results?search_query={urllib.parse.quote(a[0])}&sp={a[1]}"), pedidos))
        for e in (e for L in listas for e in (L or {}).get("entries") or [] if e):
            if re.fullmatch(r"[\w-]{11}", e.get("id") or ""):
                achados[e["id"]] = {"id": e["id"], "rede": "youtube", "conta": e.get("uploader_id") or "", "autor": e.get("channel") or "", "titulo": e.get("title") or "", "views": e.get("view_count") or 0, "duracao": e.get("duration"),
                                    "url": f"https://www.youtube.com/watch?v={e['id']}"}
    if not achados:
        raise Erro("A busca do YouTube não respondeu ou não tem nada desse assunto. Tente de novo ou use outras palavras.")
    bons = [dict(v, tema=do_assunto(v["titulo"], raizes)) for v in achados.values() if v["views"] >= VIEWS_MINIMAS]
    inteiros = [v for v in bons if v["tema"] == 1]
    bons = sorted(inteiros if len(inteiros) >= d["quantos"] * 1.5 else (v for v in bons if v["tema"] >= .5), key=lambda v: -v["views"] * v["tema"] ** 2)[:d["quantos"] * 2 + 10]
    if curto:
        with ThreadPoolExecutor(6) as ex:
            bons = list(ex.map(dono, bons))
    contas = [c for c in dict.fromkeys(v["conta"] for v in bons) if re.fullmatch(r"@[\w.\-]{2,40}", c)][:24]
    normal: dict = {}
    with ThreadPoolExecutor(4) as ex:
        for i, f in enumerate(as_completed([ex.submit(ler_canal, perfil(c), d["formato"]) for c in contas]), 1):
            p = f.result()[0]
            normal[p["conta"]] = p.get("mediana")
            avisa(f"Achei {len(bons)} vídeos do assunto. Comparando com o normal de cada canal: {i} de {len(contas)}")
    return [dict(v, conta=v["conta"] or v.get("autor") or "canal", nota=round(v["views"] / normal[v["conta"]], 1) if normal.get(v["conta"]) else None) for v in bons]


def ler_outras(texto: str) -> list[dict]:
    """A resposta do vidIQ para a busca por assunto no Instagram e no TikTok."""
    saida: dict = {}
    for bloco in re.split(r"^(?=\*\*@)", texto, flags=re.M):
        conta, link = re.match(r"\*\*@([\w.]{1,40})\*\*\s*(?:[—–-]\s*)?", bloco), re.search(r"https://www\.(?:instagram\.com/(?:reel|p)/([\w-]{5,20})|tiktok\.com/@[\w.]+/video/(\d{8,20}))", bloco)
        n = re.search(r"^\s*([\d.,]+\s*[KMB]?) views(?: \(([\d.,]+)x their median)?(.*)$", bloco, re.M)
        if not (conta and link and n):
            continue
        frase = bloco[conta.end():n.start()].strip().strip('"')
        dur, dia, resumo = re.search(r"\b(\d+)s\b", n[3]), re.search(r"\d{4}-\d{2}-\d{2}", n[3]), re.search(r"\*\*(?:reel|tiktok)_concept\*\*:\s*(.+)", bloco)
        v = {"id": link[1] or link[2], "rede": "instagram" if link[1] else "tiktok", "conta": "@" + conta[1], "titulo": " ".join(frase.split())[:140], "views": numero(n[1]) or 0, "duracao": int(dur[1]) if dur else None,
             "publicado": dia[0] if dia else None, "url": link[0], "nota": float(n[2].replace(",", "")) if n[2] else None, "tema": 1, "resumo": resumo[1].strip()[:400] if resumo else ""}
        v["publi"] = bool(re.search(r"#(publi|publicidade|ad|parceriapaga)\b", bloco, re.I))
        saida[v["id"]] = v
    return list(saida.values())


def so_videos(d: dict) -> dict:
    if modo(d) == "google":
        raise Erro("Esta leitura é dos clientes no Google. Use scripts/clientes.py.")
    return d


def outras(ident: str, arquivo: str | None) -> dict:
    d = ler(ident)
    if modo(d) != "assunto" or d["formato"] != "reel":
        raise Erro("Instagram e TikTok entram só na busca por assunto de vídeo curto.")
    if not arquivo:
        return mudar(ident, outras=True, outras_lidas=False)
    itens = ler_outras(Path(arquivo).read_text(encoding="utf-8"))
    if not itens:
        raise Erro("Não achei vídeos no arquivo. Cada um precisa da linha da conta (**@conta**), da linha das visualizações e do link, como o vidIQ devolveu.")
    guardar_lidos(pasta(ident), itens)
    mudar(ident, outras=True, outras_lidas=True)
    return refazer(ident)


def refazer(ident: str) -> dict:
    mudar(ident, situacao="coletando", erro="", pid=os.getpid())
    try:
        fechar_lista(ident)
    finally:
        d = mudar(ident, situacao="pronta" if ler(ident)["ideias"] else "lida", passo="", pid=None)
    return d


def tirar(ident: str, ids: list[str]) -> dict:
    d = so_videos(ler(ident))
    tem = {v["id"] for v in d["videos"]}
    if any(i not in tem for i in ids):
        raise Erro("Esse vídeo não está na lista.")
    if any(r in ids for i in d["ideias"] for r in i["referencias"]):
        raise Erro("Uma ideia já usa esse vídeo.")
    mudar(ident, fora=list(dict.fromkeys(d.get("fora", []) + ids)))
    return refazer(ident)


def melhores(d: dict, lidos: list[dict]) -> list[dict]:
    """A ordem da lista. Por conta: quem mais passou do normal dela. Por assunto: quem mais foi visto, com bônus para quem passou do normal."""
    def pago(v):
        return bool(v.get("publi")) or (v.get("nota") or 0) >= (NOTA_ESTRANHA if v["rede"] == "youtube" else NOTA_ESTRANHA * 10)  # no Instagram e no TikTok a mesma conta varia muito mais
    lidos = [dict(v, anuncio=pago(v)) for v in lidos if v["views"] >= VIEWS_MINIMAS and v["id"] not in d.get("fora", [])]
    if modo(d) == "perfis":
        return sorted((v for v in lidos if v["nota"] >= NOTA_MINIMA), key=lambda v: (v["anuncio"], -v["nota"]))[:d["quantos"]]
    lidos = [v for v in lidos if v.get("nota") is None or v["nota"] >= 1]
    lidos.sort(key=lambda v: -v["views"] * min(max(v.get("nota") or 1, 1), 30) ** .5 * v.get("tema", .5) ** 2)
    por_conta: dict = {}
    for v in lidos:  # até dois por conta, para uma só não tomar a lista
        v["lugar"] = por_conta[v["conta"]] = por_conta.get(v["conta"], 0) + 1
    lidos, lugar = [v for v in lidos if v["lugar"] <= 2], {}
    for v in lidos:  # uma rede de cada vez: os números do TikTok são maiores e tomariam a lista
        k = (v["rede"], v["anuncio"])
        v["lugar"] = lugar[k] = lugar.get(k, 0) + 1
    return [{k: x for k, x in v.items() if k != "lugar"} for v in sorted(lidos, key=lambda v: (v["anuncio"], v["lugar"]))[:d["quantos"]]]


# ------------------------------------------------------------------ fala

def legenda(info: dict) -> str:
    """A fala no idioma original, pela legenda do próprio YouTube."""
    manual, auto, lingua = info.get("subtitles") or {}, info.get("automatic_captions") or {}, (info.get("language") or "").split("-")[0]
    tentar = [manual.get(k) for k in manual if lingua and k.split("-")[0] == lingua]
    tentar += [auto.get(f"{info.get('language')}-orig"), auto.get(f"{lingua}-orig"), auto.get(info.get("language") or ""), auto.get(lingua)]
    if not lingua:
        tentar += [next(iter(manual.values()), None)]
    for faixa in tentar:
        url = next((f["url"] for f in faixa or [] if f.get("ext") == "json3"), None)
        if not url:
            continue
        try:
            d = json.loads(baixar(url, limite=25))
        except (OSError, ValueError):
            continue
        t = " ".join("".join(s.get("utf8", "") for s in e.get("segs") or []) for e in d.get("events") or [])
        t = re.sub(r"\s+", " ", re.sub(r"\[[^\]]{1,30}\]", " ", t)).strip()
        if len(t) > 40:
            return t
    return ""


def detalhar(v: dict, p: Path) -> dict:
    info = yt("--no-playlist", "--extractor-args", "youtube:lang=pt", v["url"]) or {}
    if info.get("title") and v["rede"] == "youtube":  # a lista vem com o título traduzido para o inglês
        v["titulo"] = info["title"]
    if info.get("upload_date"):
        v["publicado"] = datetime.strptime(info["upload_date"], "%Y%m%d").strftime("%Y-%m-%d")
    for de, para in (("duration", "duracao"), ("like_count", "curtidas"), ("comment_count", "comentarios")):
        if info.get(de) is not None:
            v[para] = info[de]
    if v["rede"] == "youtube" and info:
        t = legenda(info)
        if t:
            (p / "falas" / f"{v['id']}.txt").write_text(t + "\n", encoding="utf-8")
    capa = f"https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg" if v["rede"] == "youtube" else info.get("thumbnail")
    if capa and capa.startswith("https://"):
        try:
            baixar(capa, p / "capas" / f"{v['id']}.jpg", 20)
        except OSError:
            pass
    return v


def ouvir(videos: list[dict], p: Path, avisa) -> None:
    """Sem legenda: baixa só o áudio dos curtos e transcreve nesta máquina, sem custo."""
    faltam = [v for v in videos if not (p / "falas" / f"{v['id']}.txt").is_file() and (v.get("duracao") or 0) <= 240]
    py = FERRAMENTAS / ".venv" / "bin" / "python"
    if not faltam or not py.is_file() or os.environ.get("AGENCY_YTDLP"):
        return
    avisa(f"Ouvindo {len(faltam)} vídeos sem legenda")
    aud = p / "audio"
    aud.mkdir(exist_ok=True)
    try:
        def pega(v):
            subprocess.run([ytdlp(), "-q", "--no-warnings", "-f", "ba/b", "-o", str(aud / f"{v['id']}.%(ext)s"), v["url"]], capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(lambda v: _calado(pega, v), faltam))
        script = ("import sys,pathlib,warnings;warnings.filterwarnings('ignore')\n"
                  "from faster_whisper import WhisperModel\n"
                  "m=WhisperModel('small',compute_type='int8');s=pathlib.Path(sys.argv[1])\n"
                  "for a in sys.argv[2:]:\n"
                  "  try:\n    t=' '.join(x.text.strip() for x in m.transcribe(a,vad_filter=True)[0]).strip()\n"
                  "    if len(t)>20: (s/(pathlib.Path(a).stem+'.txt')).write_text(t+'\\n',encoding='utf-8')\n"
                  "  except Exception as e: print(a,e,file=sys.stderr)\n")
        arqs = [str(a) for a in aud.iterdir() if a.is_file() and not a.name.endswith(".part")]
        if arqs:
            _calado(lambda: subprocess.run([str(py), "-c", script, str(p / "falas"), *arqs], capture_output=True, timeout=900))
    finally:
        shutil.rmtree(aud, ignore_errors=True)


def _calado(f, *a):
    try:
        return f(*a)
    except (subprocess.SubprocessError, OSError):
        return None


# ------------------------------------------------------------------ comandos

def fechar_lista(ident: str) -> dict:
    """Junta o que já foi lido, fica com os melhores e busca a fala deles."""
    d, p = ler(ident), pasta(ident)
    lidos = json.loads((p / "lidos.json").read_text(encoding="utf-8")) if (p / "lidos.json").is_file() else []
    bons = melhores(d, lidos)
    antes = {v["id"]: v for v in d["videos"]}
    citados = {r for i in d["ideias"] for r in i["referencias"]} - {v["id"] for v in bons}
    bons += [antes[r] for r in antes if r in citados]  # uma ideia já aponta para ele: não pode sair
    bons = [{**antes.get(v["id"], {}), **{k: x for k, x in v.items() if x is not None}} for v in bons]
    novos = [v for v in bons if not antes.get(v["id"], {}).get("fala")]
    avisa = lambda t: mudar(ident, passo=t)
    mudar(ident, videos=bons, passo=f"Lendo os {len(bons)} que mais deram certo")
    with ThreadPoolExecutor(3) as ex:  # três por vez: mais que isso o YouTube recusa
        for i, f in enumerate(as_completed([ex.submit(detalhar, v, p) for v in novos]), 1):
            f.result()
            avisa(f"Lendo os que mais deram certo: {i} de {len(novos)}")
    ouvir(bons, p, avisa)
    for v in bons:
        v["fala"], v["capa"] = (p / "falas" / f"{v['id']}.txt").is_file(), (p / "capas" / f"{v['id']}.jpg").is_file()
    return mudar(ident, videos=bons)


def guardar_lidos(p: Path, novos: list[dict]) -> None:
    arq = p / "lidos.json"
    velhos = json.loads(arq.read_text(encoding="utf-8")) if arq.is_file() else []
    ids = {v["id"] for v in novos}
    arq.write_text(json.dumps([v for v in velhos if v["id"] not in ids] + novos, ensure_ascii=False), encoding="utf-8")


def coletar(ident: str) -> dict:
    so_videos(ler(ident))
    d = mudar(ident, situacao="coletando", erro="", avisos=[], pid=os.getpid(), passo="Procurando os mais vistos" if modo(ler(ident)) == "assunto" else "Abrindo os perfis")
    try:
        perfis, avisos = d["perfis"], []
        if modo(d) == "assunto":
            perfis, tudo = [], virais_do_youtube(d, lambda t: mudar(ident, passo=t))
        else:
            do_yt = [p for p in perfis if p["rede"] == "youtube"]
            with ThreadPoolExecutor(3) as ex:
                lidos = dict(zip([p["url"] for p in do_yt], ex.map(lambda p: ler_canal(p, d["formato"]), do_yt)))
            perfis = [lidos[p["url"]][0] if p["url"] in lidos else p for p in perfis]
            tudo = [v for _, itens in lidos.values() for v in itens]
        avisos += [f"{p.get('nome') or p['conta']}: {p['erro']}." for p in perfis if p.get("erro")]
        mudar(ident, perfis=perfis, avisos=avisos)
        guardar_lidos(pasta(ident), tudo)
        d = fechar_lista(ident)
        if not d["videos"] and not falta_vidiq(d):
            raise Erro("Não achei vídeo desse assunto com mais de mil visualizações nesse período. Tente um assunto mais amplo ou um período maior." if modo(d) == "assunto" else "Nenhum vídeo passou do normal nesses perfis. " + " ".join(avisos))
        if modo(d) == "assunto" and len(d["videos"]) < d["quantos"] and not falta_vidiq(d):
            mudar(ident, avisos=[f"Só {len(d['videos'])} vídeos desse assunto passaram de mil visualizações no YouTube nesse período. Um assunto mais amplo ou um período maior traz mais."])
        return mudar(ident, situacao="lida", passo="", pid=None)
    except Erro as e:
        mudar(ident, situacao="parou", passo="", pid=None, erro=str(e))
        raise
    except Exception as e:
        mudar(ident, situacao="parou", passo="", pid=None, erro="A leitura parou no meio. Tente de novo.")
        raise Erro(f"a leitura parou: {type(e).__name__}: {e}") from e


REEL = re.compile(r"^#+\s*([\w-]{5,20})\s+[—–-]\s+([\d.,]+\s*[KMB]?)\s+(?:plays|views)(.*)$((?:\n(?!#).*)*)", re.M | re.I)


def ler_reels(texto: str, conta: str) -> list[dict]:
    saida = []
    for m in REEL.finditer(texto):
        dur, dia = re.search(r"\b(\d+)s\b", m[3]), re.search(r"\d{4}-\d{2}-\d{2}", m[3])
        frase = " ".join(re.sub(r"^\s*(?:>|https?://\S+)\s*", "", x) for x in m[4].split("\n")).strip(' "')
        saida.append({"id": m[1], "rede": "instagram", "conta": conta, "titulo": " ".join(frase.split())[:140], "views": numero(m[2]) or 0, "duracao": int(dur[1]) if dur else None,
                      "publicado": dia[0] if dia else None, "url": f"https://www.instagram.com/reel/{m[1]}/"})
    return list({v["id"]: v for v in saida}.values())


def instagram(ident: str, conta: str, arquivo: str) -> dict:
    d, conta = ler(ident), conta.strip().lstrip("@")
    p = next((x for x in d["perfis"] if x["rede"] == "instagram" and x["conta"].lower() == conta.lower()), None)
    if not p:
        raise Erro(f"'{conta}' não é um perfil do Instagram desta pesquisa.")
    itens = ler_reels(Path(arquivo).read_text(encoding="utf-8"), p["conta"])
    if not itens:
        raise Erro("Não achei reels no arquivo. Grave a resposta do vidIQ como veio (linhas '### código — 48.2K plays, …').")
    p.update(lidos=len(itens), nome=p["conta"])
    if len(itens) >= 5:
        p["mediana"] = dar_nota(itens)
        guardar_lidos(pasta(ident), itens)
    else:
        p["erro"] = f"só {len(itens)} reels públicos, pouco para comparar"
        d["avisos"] = d["avisos"] + [f"{p['conta']}: {p['erro']}."]
    mudar(ident, perfis=d["perfis"], avisos=d["avisos"], situacao="coletando", pid=os.getpid())
    try:
        d = fechar_lista(ident)
    except BaseException as e:
        mudar(ident, situacao="parou", passo="", pid=None, erro=str(e) if isinstance(e, Erro) else "A leitura parou no meio. Tente de novo.")
        raise
    return mudar(ident, situacao="pronta" if d["ideias"] else "lida", passo="", pid=None, erro="")


def ficha(v: dict) -> str:
    return " · ".join([v["rede"], v["conta"]] + ([f"{v['nota']}× o normal da conta"] if v.get("nota") is not None else []) + [f"{v['views']} visualizações"] + ([f"{v['duracao']} s"] if v.get("duracao") else []))


def ver(ident: str) -> str:
    d, p = so_videos(ler(ident)), pasta(ident)
    L = [f"# {d['nome']}", f"{'assunto' if modo(d) == 'assunto' else 'tema'}: {d['tema'] or '(o dos perfis)'} · formato: {d['formato']} · situação: {d['situacao']}", ""]
    L += [f"- {x['rede']} {x.get('nome') or x['conta']}: " + (x.get("erro") or (f"{x['lidos']} lidos, normal de {x['mediana']:.0f} visualizações" if x.get("mediana") else "FALTA LER (vidIQ)")) for x in d["perfis"]]
    if modo(d) == "assunto":
        nome, dias, _ = PERIODOS[d.get("periodo") or "ano"]
        L.append(f"período: {nome}" + (f" (desde {datetime.now() - timedelta(days=dias):%Y-%m-%d})" if dias else "") + (" · FALTA BUSCAR no Instagram e no TikTok (vidIQ)" if falta_vidiq(d) else ""))
    for i, v in enumerate(d["videos"], 1):
        L += ["", f"## {i}. {v['titulo']}" + (" (PROVÁVEL ANÚNCIO PAGO: número não prova que o tema pegou)" if v.get("anuncio") else ""), f"id: {v['id']} · {ficha(v)} · {v.get('publicado') or 'sem data'} · {v['url']}", *([f"resumo do vidIQ: {v['resumo']}"] if v.get("resumo") else []),
              f"fala: {(p / 'falas' / (v['id'] + '.txt')).relative_to(maquina.RAIZ)}" if v.get("fala") else "fala: não deu para ler; use só título e números"]
    return "\n".join(L)


def ideias(ident: str) -> dict:
    d, p = ler(ident), pasta(ident)
    arq = p / "ideias.json"
    try:
        L = json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Erro(f"Não consegui ler pesquisas/{ident}/ideias.json: {e}") from None
    if not (p / "analise.md").is_file():
        raise Erro(f"Falta pesquisas/{ident}/analise.md.")
    if not isinstance(L, list) or not L:
        raise Erro("ideias.json é uma lista com pelo menos uma ideia.")
    ids, saida = {v["id"] for v in d["videos"]}, []
    antigas = {i["titulo"]: i for i in d["ideias"]}
    for n, i in enumerate(L, 1):
        falta = [k for k in ("titulo", "gancho", "porque", "pedido") if not isinstance(i, dict) or not str(i.get(k) or "").strip()]
        if falta:
            raise Erro(f"ideia {n}: falta {', '.join(falta)}")
        refs = i.get("referencias")
        if not isinstance(refs, list) or not refs or any(r not in ids for r in refs):
            raise Erro(f"ideia {n}: 'referencias' precisa trazer ids desta pesquisa")
        saida.append({"n": n, **{k: str(i[k]).strip() for k in ("titulo", "gancho", "porque", "pedido")}, "referencias": refs,
                      "producao": antigas.get(str(i["titulo"]).strip(), {}).get("producao")})
    return mudar(ident, ideias=saida, situacao="pronta")


def material(d: dict, ideia: dict, destino: Path) -> None:
    """Leva para a produção só as referências da ideia. A pasta fica fora do Git."""
    p, por = PESQUISAS / d["id"], {v["id"]: v for v in d["videos"]}
    destino.mkdir(parents=True, exist_ok=True)
    L = [f"# Referências: {ideia['titulo']}", "", f"**Por que funcionou:** {ideia['porque']}", "", f"**Gancho sugerido:** {ideia['gancho']}", "",
         "Servem para estudar tema, gancho, ordem e ritmo. O texto do vídeo é próprio: nenhuma frase daqui, e nenhum número ou caso daqui como se fosse nosso.", ""]
    for r in ideia["referencias"]:
        if r not in por:
            continue
        v, f = por[r], p / "falas" / f"{r}.txt"
        L += [f"## {v['titulo']}", f"{ficha(v)} · {v['url']}", "",
              f.read_text(encoding="utf-8").strip() if f.is_file() else "(sem fala)", ""]
    (destino / "referencias.md").write_text("\n".join(L), encoding="utf-8")


def _palavras(t: str) -> list[str]:
    return re.findall(r"\w+", unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode())


def repetidas(copy: str, ref: str, n: int = 7) -> list[str]:
    """Trechos de n palavras ou mais que estão iguais nos dois textos."""
    a, b = _palavras(copy), _palavras(ref)
    tem, saida, i = {tuple(b[k:k + n]) for k in range(len(b) - n + 1)}, [], 0
    while i <= len(a) - n:
        if tuple(a[i:i + n]) in tem:
            f = i + n
            while f < len(a) and tuple(a[f - n + 1:f + 1]) in tem:
                f += 1
            saida.append(" ".join(a[i:f])); i = f
        else:
            i += 1
    return saida


def conferir(producao: str) -> list[str]:
    p = maquina.escolher(producao)[0]
    ref, copy = p / "material" / "referencias.md", p / "02-copy.md"
    if not ref.is_file():
        return []
    if not copy.is_file():
        raise Erro("A copy ainda não existe.")
    dito = re.split(r"^## (?:Para o dono decidir|Sobrou)", copy.read_text(encoding="utf-8"), flags=re.M)[0]
    return repetidas(re.sub(r"^.*?(?=^## )", "", dito, flags=re.S | re.M), ref.read_text(encoding="utf-8").split("\n## ", 1)[-1])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Os vídeos que mais deram certo, de um assunto ou de contas")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("nova"); n.add_argument("--tema", default=""); n.add_argument("--perfil", action="append", default=[])
    n.add_argument("--formato", default="reel"); n.add_argument("--quantos", type=int, default=10)
    n.add_argument("--periodo", default="ano", choices=list(PERIODOS)); n.add_argument("--outras", action="store_true")
    o = sub.add_parser("outras"); o.add_argument("id"); o.add_argument("arquivo", nargs="?")
    x = sub.add_parser("tirar"); x.add_argument("id"); x.add_argument("videos", nargs="+")
    for c in ("coletar", "ver", "ideias", "conferir"):
        sub.add_parser(c).add_argument("id")
    i = sub.add_parser("instagram"); i.add_argument("id"); i.add_argument("conta"); i.add_argument("arquivo")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "nova":
            print("criada: pesquisas/" + criar(a.tema, a.perfil, a.formato, a.quantos, a.periodo, a.outras)["id"])
        elif a.cmd == "ver":
            print(ver(a.id))
        elif a.cmd == "conferir":
            iguais = conferir(a.id)
            for t in iguais:
                print(f"igual à referência: “{t}”")
            print("reescreva com palavras próprias." if iguais else "ok: nenhuma frase repetida da referência")
            return 1 if iguais else 0
        else:
            d = instagram(a.id, a.conta, a.arquivo) if a.cmd == "instagram" else outras(a.id, a.arquivo) if a.cmd == "outras" else tirar(a.id, a.videos) if a.cmd == "tirar" else {"coletar": coletar, "ideias": ideias}[a.cmd](a.id)
            falta = falta_vidiq(d)
            print(f"{len(d['videos'])} vídeos, {sum(bool(v.get('fala')) for v in d['videos'])} com a fala, {len(d['ideias'])} ideias"
                  + (f". Falta ler pelo vidIQ: {', '.join(falta)}" if falta else ""))
    except (Erro, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
