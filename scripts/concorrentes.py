#!/usr/bin/env python3
"""O que deu certo nos concorrentes: lê os perfis, acha os vídeos que passaram do normal e guarda a fala de cada um.

  python3 scripts/concorrentes.py nova --perfil <link ou @> [--perfil …] [--tema "…"] [--formato reel|longo] [--quantos 10|20|30]
  python3 scripts/concorrentes.py coletar <id>                    # YouTube: sem chave e sem custo. Sem perfil, acha os canais pelo tema
  python3 scripts/concorrentes.py instagram <id> <conta> <arq>    # guarda a lista de reels que o vidIQ devolveu, como veio
  python3 scripts/concorrentes.py ver <id>                        # o que foi achado, em texto
  python3 scripts/concorrentes.py ideias <id>                     # confere o ideias.json da IA e libera no painel
  python3 scripts/concorrentes.py conferir <id da produção>       # a copy repete frase da referência?

Nota = visualizações do vídeo ÷ mediana dos vídeos recentes da mesma conta. 3× quer dizer três vezes o normal dela.
Tudo fica em pesquisas/<id>/, só nesta máquina: são textos de terceiros. Só biblioteca padrão. Python 3.9+.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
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


def criar(tema: str, perfis: list[str], formato: str, quantos: int) -> dict:
    tema = " ".join((tema or "").split())
    lista = []
    for t in perfis:
        if t.strip():
            p = perfil(t)
            if p["url"].lower() not in [x["url"].lower() for x in lista]:
                lista.append(p)
    if not lista and len(tema) < 4:
        raise Erro("Cole pelo menos um perfil ou escreva o tema.")
    if len(lista) > MAX_PERFIS:
        raise Erro(f"Use até {MAX_PERFIS} perfis por vez.")
    if formato not in ("reel", "longo"):
        raise Erro("formato é 'reel' ou 'longo'")
    if quantos not in (10, 20, 30):
        raise Erro("Escolha 10, 20 ou 30 vídeos.")
    if formato == "longo" and any(p["rede"] == "instagram" for p in lista):
        raise Erro("O Instagram só tem vídeo curto. Para vídeo longo, use canais do YouTube.")
    nome = tema or ", ".join(p["conta"] for p in lista)
    base = f"{datetime.now():%Y-%m-%d}-{maquina.slug(nome)}"
    ident, n = base, 2
    while (PESQUISAS / ident).exists():
        ident, n = f"{base}-{n}", n + 1
    (PESQUISAS / ident / "falas").mkdir(parents=True)
    (PESQUISAS / ident / "capas").mkdir()
    d = {"id": ident, "nome": nome[:90], "tema": tema, "perfis": lista, "formato": formato, "quantos": quantos, "situacao": "nova", "passo": "",
         "erro": "", "avisos": [], "videos": [], "ideias": [], "criado": maquina.agora()}
    gravar(d)
    return d


def falta_instagram(d: dict) -> list[str]:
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


def ytdlp() -> str:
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
    tmp = prog.with_suffix(".parte")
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


def achar_no_tema(tema: str, formato: str, n: int = 8) -> tuple[list[dict], dict]:
    """Quem tem mais visualização quando alguém busca o tema, e os vídeos que apareceram: esses são do assunto, com certeza."""
    filtros = ("EgIYAQ%3D%3D", "CAMSAhgB") if formato == "reel" else ("EgIYAw%3D%3D", "CAMSAhgD")  # duração; por relevância e por visualização
    with ThreadPoolExecutor(2) as ex:
        achados = list(ex.map(lambda f: yt("--flat-playlist", "--playlist-end", "40", f"https://www.youtube.com/results?search_query={urllib.parse.quote(tema)}&sp={f}"), filtros))
    maior: dict = {}
    hits: dict = {}
    for peso, info in zip((3, 1), achados):  # relevância conta mais: a lista por visualização traz muita coisa de fora
        for e in (info or {}).get("entries") or []:
            conta, v = (e or {}).get("uploader_id") or "", (e or {}).get("view_count") or 0
            if re.fullmatch(r"@[\w.\-]{2,40}", conta) and re.fullmatch(r"[\w-]{11}", e.get("id") or "") and v >= VIEWS_MINIMAS:
                maior[conta] = max(maior.get(conta, 0), v * peso)
                hits.setdefault(conta, {})[e["id"]] = {"id": e["id"], "rede": "youtube", "conta": conta, "titulo": e.get("title") or "", "views": v, "duracao": e.get("duration"), "no_tema": True,
                                                       "url": f"https://www.youtube.com/{'shorts/' if formato == 'reel' else 'watch?v='}{e['id']}"}
    return [perfil(c) for c in sorted(maior, key=lambda c: -maior[c])[:n]], hits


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
    tema = any(x.get("achado") for x in d["perfis"])
    lidos = json.loads((p / "lidos.json").read_text(encoding="utf-8")) if (p / "lidos.json").is_file() else []
    bons = sorted((dict(v, anuncio=v["nota"] >= NOTA_ESTRANHA) for v in lidos if v["nota"] >= NOTA_MINIMA and v["views"] >= VIEWS_MINIMAS), key=lambda v: (v["anuncio"], tema and not v.get("no_tema"), -v["nota"]))[:d["quantos"]]
    antes = {v["id"]: v for v in d["videos"]}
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
    d = mudar(ident, situacao="coletando", erro="", avisos=[], pid=os.getpid(), passo="Abrindo os perfis")
    try:
        perfis, avisos, tudo = [p for p in d["perfis"] if not p.get("achado")], [], []
        if not perfis:
            mudar(ident, passo="Procurando quem fala desse tema")
            achados, hits = achar_no_tema(d["tema"], d["formato"])
            if not achados:
                raise Erro("Não achei canais desse tema no YouTube. Tente outras palavras ou cole os perfis.")
            with ThreadPoolExecutor(3) as ex:
                lidos = [x for x in ex.map(lambda c: ler_canal(c, d["formato"]), achados) if x[1]]
            for p2, itens in lidos:
                perfis.append(dict(p2, achado=True))
                da_busca = [dict(v, nota=round(v["views"] / p2["mediana"], 1)) for v in hits[p2["conta"]].values()]
                tudo += da_busca + [v for v in itens if v["id"] not in hits[p2["conta"]]]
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
        if not d["videos"] and not falta_instagram(d):
            raise Erro("Nenhum vídeo passou do normal nesses perfis. " + " ".join(avisos))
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
    finally:
        mudar(ident, situacao="lida", passo="", pid=None)
    return d


def ver(ident: str) -> str:
    d, p = ler(ident), pasta(ident)
    L = [f"# {d['nome']}", f"tema: {d['tema'] or '(o dos perfis)'} · formato: {d['formato']} · situação: {d['situacao']}", ""]
    L += [f"- {x['rede']} {x.get('nome') or x['conta']}: " + (x.get("erro") or (f"{x['lidos']} lidos, normal de {x['mediana']:.0f} visualizações" if x.get("mediana") else "FALTA LER (vidIQ)")) for x in d["perfis"]]
    for i, v in enumerate(d["videos"], 1):
        L += ["", f"## {i}. {v['titulo']}" + (" (PROVÁVEL ANÚNCIO PAGO: número não prova que o tema pegou)" if v.get("anuncio") else ""), f"id: {v['id']} · {v['conta']} · {v['nota']}× o normal · {v['views']} visualizações · {v.get('duracao')} s · {v.get('publicado')} · {v['url']}",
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
        v, f = por[r], p / "falas" / f"{r}.txt"
        L += [f"## {v['titulo']}", f"{v['conta']} · {v['nota']}× o normal · {v['views']} visualizações · {v.get('duracao')} s · {v['url']}", "",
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
    ap = argparse.ArgumentParser(description="O que deu certo nos concorrentes")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("nova"); n.add_argument("--tema", default=""); n.add_argument("--perfil", action="append", default=[])
    n.add_argument("--formato", default="reel"); n.add_argument("--quantos", type=int, default=10)
    for c in ("coletar", "ver", "ideias", "conferir"):
        sub.add_parser(c).add_argument("id")
    i = sub.add_parser("instagram"); i.add_argument("id"); i.add_argument("conta"); i.add_argument("arquivo")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "nova":
            print("criada: pesquisas/" + criar(a.tema, a.perfil, a.formato, a.quantos)["id"])
        elif a.cmd == "ver":
            print(ver(a.id))
        elif a.cmd == "conferir":
            iguais = conferir(a.id)
            for t in iguais:
                print(f"igual à referência: “{t}”")
            print("reescreva com palavras próprias." if iguais else "ok: nenhuma frase repetida da referência")
            return 1 if iguais else 0
        else:
            d = instagram(a.id, a.conta, a.arquivo) if a.cmd == "instagram" else {"coletar": coletar, "ideias": ideias}[a.cmd](a.id)
            falta = falta_instagram(d)
            print(f"{len(d['videos'])} vídeos, {sum(bool(v.get('fala')) for v in d['videos'])} com a fala, {len(d['ideias'])} ideias"
                  + (f". Falta ler no Instagram: {', '.join(falta)}" if falta else ""))
    except (Erro, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
