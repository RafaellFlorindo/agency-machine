#!/usr/bin/env python3
"""Estado da esteira da Agency Machine (copy -> roteiro -> avatar -> edição -> revisão).

Cada produção é uma pasta em producoes/<AAAA-MM-DD-slug>/ com um estado.json.
O estado mora no Git: qualquer sessão (Orca, terminal ou Claude na nuvem) lê o
mesmo arquivo e continua de onde a anterior parou.

Uso:
  python3 maquina.py nova "Título do vídeo" [--marca htc] [--formato reel|longo] [--duracao 45] [--pedido "as palavras do dono"]
  python3 maquina.py escolher estilo=palco3d avatar_id=... voice_id=... legenda=sim|nao gancho=1 ia_copy=chatgpt ia_roteiro=claude ia_capa=antigravity [-p ID]
  python3 maquina.py status [--json] [-p ID]
  python3 maquina.py lista
  python3 maquina.py concluir <etapa> [-p ID]
  python3 maquina.py aprovar <etapa> [-p ID]
  python3 maquina.py reprovar <etapa> --motivo "o que mudar" [-p ID]
  python3 maquina.py anotar chave=valor [chave=valor ...] [-p ID]
  python3 maquina.py ajustar [-p ID]      # o dono marcou ajustes no vídeo pronto: volta para a edição
  python3 maquina.py cancelar [-p ID]

Só biblioteca padrão. Python 3.9+.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
import ajustes  # noqa: E402


def raiz() -> Path:
    """Os dados de qual empresa. AGENCY_RAIZ manda; sem ela, vale a pasta em que o comando roda (empresas/<id>/) e, fora dela, a principal."""
    if os.environ.get("AGENCY_RAIZ"):
        return Path(os.environ["AGENCY_RAIZ"])
    aqui, todas_ = Path.cwd(), Path(__file__).resolve().parent / "empresas"
    return todas_ / aqui.relative_to(todas_).parts[0] if todas_ in aqui.parents else todas_.parent


MARCADOR = ".empresa"  # arquivo que só existe na pasta de uma outra empresa: o nome da pasta de cima não basta


def filial(r: Path) -> bool:
    return (r / MARCADOR).is_file()


RAIZ = raiz()
os.environ["PATH"] = os.pathsep.join([os.environ.get("PATH", ""), *(x for x in ("/opt/homebrew/bin", "/usr/local/bin") if x not in os.environ.get("PATH", "").split(os.pathsep))])  # ffmpeg e node do Homebrew
PRODUCOES = RAIZ / "producoes"
CONFIG = RAIZ / "config.json"
MARCAS = (RAIZ if filial(RAIZ) else Path(__file__).resolve().parent) / "estudio" / "marcas"  # cada empresa tem as suas

# etapa -> (papel que executa, arquivos de texto que precisam existir para concluir)
ETAPAS = {
    "briefing": ("agentes/briefing.md", ["01-briefing.md"]),
    "copy": ("agentes/copywriter.md", ["02-copy.md"]),
    "roteiro": ("agentes/roteirista.md", ["03-roteiro.md", "fala.txt"]),
    "avatar": ("agentes/operador-heygen.md", []),
    "edicao": ("agentes/editor.md", []),
    "revisao": ("agentes/revisor.md", ["06-revisao.md"]),
}
ORDEM = list(ETAPAS)
AVATAR = "avatar/avatar.mp4"
FINAL = "final.mp4"
CAPA = "capa.jpg"  # a thumbnail, feita pelo scripts/capa.py
YOUTUBE = "07-youtube.md"  # título, descrição e capítulos: só no vídeo longo
MIN_VIDEO = 50_000  # bytes: abaixo disso o download falhou (página de erro, arquivo cortado)

ESTILOS = Path(__file__).resolve().parent / "estilos" / "estilos.json"
PROPRIOS = RAIZ / "estudio" / "estilos"  # os estilos que esta empresa copiou de um vídeo (scripts/estilo.py)
PADRAO = {"marca_padrao": None, "formato_padrao": "reel", "duracao_padrao_s": 45, "portoes": ["copy"]}

IAS = {"claude": "Claude", "chatgpt": "ChatGPT", "antigravity": "Antigravity"}
# parte que o dono pode entregar a qualquer IA -> etapas dela. O resto (HeyGen, edição, revisão) é sempre do Claude.
PARTES = {"copy": ("briefing", "copy"), "roteiro": ("roteiro",)}
IAS_CAPA = ("antigravity", "chatgpt")  # quem cria imagem; a primeira é o padrão. A capa não é etapa: o scripts/capa.py chama a IA


class Erro(Exception):
    pass


_COM_TRAVA = threading.local()


@contextlib.contextmanager
def trava(raiz: Path | None = None):
    """Um de cada vez: agentes em paralelo e o painel leem, mudam e gravam os mesmos arquivos."""
    try:
        import fcntl
    except ImportError:  # Windows: segue sem trava
        yield
        return
    pasta, minhas = str(raiz or RAIZ), _COM_TRAVA.__dict__.setdefault("pastas", set())
    if pasta in minhas:  # quem já está com a trava desta pasta não espera por si mesmo
        yield
        return
    with open(Path(pasta) / ".trava", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        minhas.add(pasta)
        try:
            yield
        finally:
            minhas.discard(pasta)


def agora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def config() -> dict:
    c = dict(PADRAO)
    if CONFIG.exists():
        c.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    return c


def proprios() -> list[dict]:
    """Os estilos copiados, prontos ou não. Arquivo estragado não derruba os outros."""
    saida = []
    for p in sorted(PROPRIOS.glob("*/estilo.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if d["id"] == p.parent.name and d["situacao"] and d["nome"]:
                saida.append(dict(d, proprio=True))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return saida


def estilos() -> list[dict]:
    casa = json.loads(ESTILOS.read_text(encoding="utf-8"))
    base = {e["id"]: e for e in casa}
    for d in proprios():
        if d["situacao"] == "pronto" and d.get("base") in base:
            casa.append({"id": d["id"], "nome": d["nome"], "descricao": d["descricao"], "bom_para": d["bom_para"], "formatos": [f for f in d["formatos"] if f in base[d["base"]]["formatos"]],
                         "legenda_padrao": bool(d["legenda_padrao"]), "guia": f"estudio/estilos/{d['id']}/ficha.md", "previa": None, "base": d["base"], "cores": d["cores"], "proprio": True})
    return casa


def ia_da_parte(parte: str, ias: dict | None = None) -> str:
    c = config()
    pode, padrao = (IAS_CAPA, IAS_CAPA[0]) if parte == "capa" else (IAS, "claude")
    return next((x for x in ((ias or {}).get(parte), (c.get("ias") or {}).get(parte), c.get("ia")) if x in pode), padrao)


def ia_da_etapa(estado: dict, etapa: str | None) -> str:
    parte = next((p for p, es in PARTES.items() if etapa in es), None)
    return ia_da_parte(parte, estado.get("ias")) if parte else "claude"


def conferir_quem(estado: dict, etapa: str) -> None:
    """O ia.sh diz em AGENCY_IA quem está trabalhando. Sem isso (Claude aberto à mão), não há o que conferir."""
    quem, dona = os.environ.get("AGENCY_IA"), ia_da_etapa(estado, etapa)
    if quem and quem != dona:
        raise Erro(f"A etapa '{etapa}' é do {IAS[dona]}, não do {IAS.get(quem, quem)}. Pare aqui: no painel, o dono clica em \"Continuar no {IAS[dona]}\".")


def escolhas(estado: dict) -> dict:
    """O que vale para este vídeo: a escolha do dono ou, na falta, o padrão."""
    e = dict(estado.get("escolhas") or {})
    if not e.get("estilo"):
        cfg = config().get("estilo_reel") or "palco3d"
        e["estilo"] = cfg if estado["formato"] == "reel" else "palco3d"
    est = next((x for x in estilos() if x["id"] == e["estilo"]), None)
    e["guia_estilo"] = est["guia"] if est else None
    if est and est.get("base"):  # estilo copiado: a ficha manda no visual, o kit da casa grava e monta
        e["base"], e["guia_base"] = est["base"], next(x["guia"] for x in estilos() if x["id"] == est["base"])
    if "legenda" not in e:
        e["legenda"] = bool(est and est["legenda_padrao"])
    return e


def slug(texto: str) -> str:
    s = unicodedata.normalize("NFD", texto)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:40].strip("-") or "video"


def ler(pasta: Path) -> dict:
    return json.loads((pasta / "estado.json").read_text(encoding="utf-8"))


def gravar(pasta: Path, estado: dict, evento: str) -> None:
    estado["atualizado_em"] = agora()
    estado.setdefault("historico", []).append({"quando": estado["atualizado_em"], "evento": evento})
    tmp = pasta / "estado.json.tmp"
    tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(pasta / "estado.json")


def todas() -> list[tuple[Path, dict]]:
    if not PRODUCOES.exists():
        return []
    achadas = []
    for p in sorted(PRODUCOES.glob("*/estado.json")):
        try:
            e = ler(p.parent)
            escolhas(e), etapa_atual(e), e["id"], e["titulo"], e["situacao"], e["marca"], e["duracao_alvo_s"]
            achadas.append((p.parent, e))
        except (ValueError, KeyError, TypeError):
            continue  # um arquivo quebrado (conflito de merge) não derruba os outros; com_problema() conta
    return sorted(achadas, key=lambda x: x[1].get("atualizado_em", ""), reverse=True)


def com_problema() -> list[str]:
    boas = {p for p, _ in todas()}
    return [p.parent.name for p in sorted(PRODUCOES.glob("*/estado.json")) if p.parent not in boas]


def abertas() -> list[tuple[Path, dict]]:
    return [(p, e) for p, e in todas() if e["situacao"] == "em_andamento"]


def escolher(ident: str | None) -> tuple[Path, dict]:
    if ident:
        pasta = PRODUCOES / ident
        if not (pasta / "estado.json").exists():
            raise Erro(f"Produção '{ident}' não existe. Veja: python3 maquina.py lista")
        return pasta, ler(pasta)
    ab = abertas()
    if not ab:
        raise Erro("Nenhuma produção em andamento. Crie uma: python3 maquina.py nova \"Título\"")
    return ab[0]  # a mexida por último


def etapa_atual(estado: dict) -> str | None:
    for nome in ORDEM:
        if estado["etapas"][nome]["status"] != "feito":
            return nome
    return None


def video_ok(caminho: Path) -> bool:
    return caminho.is_file() and caminho.stat().st_size >= MIN_VIDEO


GANCHO = re.compile(r"^\s*(?:[-*]\s+)?\**([1-3])[.)]\**\s+(.+)$", re.M)


def em_aberto(copy: str, gancho: int | None = None) -> list[str]:
    """Os [CONFIRMAR: ...] que estão no texto que vai ser dito (copy, ganchos e chamada), sem as notas do fim. Dos ganchos, só conta o escolhido (ou o recomendado)."""
    dito = re.split(r"^## (?:Para o dono decidir|Sobrou)", copy, flags=re.M)[0]
    sec = re.search(r"^## *gancho.*?(?=^## |\Z)", dito, re.M | re.S | re.I)  # lista numerada dentro da copy não é gancho
    ini, fim = sec.span() if sec else (0, len(dito) if not re.search(r"^## *copy", dito, re.M | re.I) else 0)
    linhas = GANCHO.findall(dito[ini:fim])
    if linhas:
        fica = str(gancho or next((n for n, t in linhas if re.search("recomend", t, re.I)), linhas[0][0]))
        dito = dito[:ini] + GANCHO.sub(lambda m: m[0] if m[1] == fica else "", dito[ini:fim]) + dito[fim:]
    return list(dict.fromkeys(m.strip(" :") for m in re.findall(r"\[CONFIRMAR([^\]]*)\]?", dito)))


CONFERENCIA = ("promessa", "credibilidade", "caminho", "suspense", "enrolação", "fim")  # as seis perguntas do vídeo longo (agentes/youtube.md)
RESUMO = re.compile(r"\b(resumindo|em resumo|recapitulando|para recapitular|pra recapitular|como vimos|o que vimos hoje|chegamos ao fim|antes de terminar|para finalizar|pra finalizar)\b", re.I)
ENROLA = re.compile(r"^\W*(olá|oi|fala|e aí|sejam|seja|bem[- ]vind|bom dia|hoje (?:eu )?vou|neste vídeo|nesse vídeo)\b", re.I)


def _plano(t: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", t.casefold()).split())


def conferir_longo(md: str) -> dict:
    """A conferência do roteiro longo, feita por quem escreveu e checada aqui: trecho citado tem que existir no texto."""
    sec = {m[1].strip().casefold(): m[2] for m in re.finditer(r"^## +(.+?)\n(.*?)(?=^## |\Z)", md, re.M | re.S)}
    corpo = next((c for t, c in sec.items() if t.startswith("copy")), "")
    bloco, itens, faltam = sec.get("conferência", ""), [], []
    for nome in CONFERENCIA:
        m = re.search(rf"^\s*[-*]\s*\**{nome}\**\s*:\**\s*(sim|não|nao)\b[\s,;:.—–-]*(.*)$", bloco, re.M | re.I)
        if not m or not m[2].strip():
            faltam.append(nome)
            continue
        passou, resto = m[1].lower() == "sim", m[2].strip()
        citado = re.search(r"[\"“]([^\"”]{8,})[\"”]", resto)
        if passou and (not citado or _plano(citado[1]) not in _plano(corpo)):
            faltam.append(f"{nome} (o trecho citado não está na copy)")
        itens.append({"item": nome, "passou": passou, "nota": resto})
    avisos = []
    if ENROLA.search(corpo.strip()):
        avisos.append("Abre com saudação ou anúncio do vídeo, em vez de ir ao assunto.")
    fim = corpo.strip()[-max(600, len(corpo) // 6):]
    if RESUMO.search(fim):
        avisos.append(f"O fim avisa que acabou (“{RESUMO.search(fim)[0]}”). Quem percebe o fim sai antes da chamada.")
    return {"itens": itens, "faltam": faltam, "avisos": avisos}


REDES = {"youtube": "YouTube", "instagram": "Instagram", "tiktok": "TikTok"}


def link_certo(u: str) -> str:
    """Um endereço http(s) comum, ou erro."""
    u = (u or "").strip()
    try:
        p = urlsplit(u)
        ok = p.scheme in ("http", "https") and "." in (p.hostname or "") and not re.search(r"[\s<>\"'`\\]", u) and not p.username
    except ValueError:
        ok = False
    if not ok:
        raise Erro("Cole o endereço inteiro, começando com https://")
    return u


def links(estado: dict) -> dict:
    """O link da empresa com a marca deste vídeo: no Google Analytics ou no checkout, cada clique diz de onde veio."""
    try:
        base = urlsplit(link_certo(config().get("link_principal") or ""))
    except Erro:
        return {}
    fica = [(k, v) for k, v in parse_qsl(base.query, keep_blank_values=True) if not k.startswith("utm_")]
    return {r: urlunsplit(base._replace(query=urlencode(fica + [("utm_source", r), ("utm_medium", "video"), ("utm_content", estado["id"])]))) for r in REDES}


def faltas(pasta: Path, estado: dict, etapa: str) -> list[str]:
    """O que falta para a etapa poder ser concluída."""
    f = []
    for arq in ETAPAS[etapa][1]:
        p = pasta / arq
        if not p.is_file() or not p.read_text(encoding="utf-8").strip():
            f.append(f"arquivo {arq} (vazio ou ausente)")
    dados = estado.get("dados", {})
    if etapa == "copy" and estado["formato"] == "longo" and not f:
        ruins = conferir_longo((pasta / "02-copy.md").read_text(encoding="utf-8"))["faltam"]
        if ruins:
            f.append("na seção ## Conferência: " + ", ".join(ruins) + " (agentes/youtube.md)")
    if etapa == "roteiro" and (pasta / "fala.txt").is_file() and "[CONFIRMAR" in (pasta / "fala.txt").read_text(encoding="utf-8"):
        f.append("resposta do dono: fala.txt ainda tem [CONFIRMAR em aberto")
    if etapa == "avatar":
        if not dados.get("heygen_video_id"):
            f.append("dado heygen_video_id (python3 maquina.py anotar heygen_video_id=...)")
        if not video_ok(pasta / AVATAR):
            f.append(f"vídeo {AVATAR}")
    if etapa == "edicao":
        if not dados.get("projeto_estudio"):
            f.append("dado projeto_estudio (pasta do projeto em estudio/projetos/)")
        if not video_ok(pasta / FINAL):
            f.append(f"vídeo {FINAL}")
        f += ajustes.faltas(pasta)
    if etapa == "revisao" and not video_ok(pasta / FINAL):
        f.append(f"vídeo {FINAL}")
    if etapa == "revisao" and estado["formato"] == "longo" and not (pasta / YOUTUBE).is_file():
        f.append(f"arquivo {YOUTUBE} (título, descrição, capítulos e capa)")
    if etapa == "revisao" and estado["formato"] == "longo" and not (pasta / CAPA).is_file():
        f.append(f"a capa {CAPA} (python3 scripts/capa.py gerar {estado['id']})")
    return f


def proxima(pasta: Path, estado: dict) -> dict:
    """A próxima ação, em formato que a skill /comecar lê."""
    if estado["situacao"] != "em_andamento":
        return {"acao": "nenhuma", "motivo": f"produção {estado['situacao']}"}
    etapa = etapa_atual(estado)
    if etapa is None:
        return {"acao": "nenhuma", "motivo": "todas as etapas feitas"}
    info = estado["etapas"][etapa]
    avisos = []
    dados = estado.get("dados", {})
    # vídeo não vai para o Git: em outra máquina o avatar precisa ser baixado de novo pelo id
    if etapa in ("edicao", "revisao") and dados.get("heygen_video_id") and not video_ok(pasta / AVATAR):
        avisos.append(f"{AVATAR} não está nesta máquina: baixe de novo pelo heygen_video_id "
                      f"{dados['heygen_video_id']} (get_video), sem gerar outro vídeo")
    if etapa == "revisao" and not video_ok(pasta / FINAL):
        avisos.append(f"{FINAL} não está nesta máquina: a edição foi feita em outra; revise lá ou remonte aqui")
    if info["status"] == "aguardando_aprovacao":
        return {"acao": "pedir_aprovacao", "etapa": etapa, "arquivos": ETAPAS[etapa][1], "avisos": avisos}
    dona = ia_da_etapa(estado, etapa)
    if os.environ.get("AGENCY_IA") not in (None, "", dona):
        return {"acao": "passar", "etapa": etapa, "ia": dona, "motivo": f"esta etapa é do {IAS[dona]}: pare e avise o dono", "avisos": avisos}
    return {"acao": "executar", "etapa": etapa, "ia": dona, "papel": ETAPAS[etapa][0],
            "correcoes": info.get("correcoes", []), "faltam": faltas(pasta, estado, etapa), "avisos": avisos}


# ---------------------------------------------------------------- comandos

def cmd_nova(a) -> None:
    c = config()
    marca = c["marca_padrao"] if a.marca is None else (a.marca or None)
    formato = a.formato or c["formato_padrao"]
    if formato not in ("reel", "longo"):
        raise Erro("formato é 'reel' (9:16) ou 'longo' (16:9)")
    ident = f"{datetime.now():%Y-%m-%d}-{slug(a.titulo)}"
    pasta, n = PRODUCOES / ident, 2
    while pasta.exists():  # títulos diferentes podem dar a mesma pasta; o mesmo título é pedido repetido
        try:
            igual = ler(pasta)["titulo"] == a.titulo
        except (Erro, OSError, ValueError, KeyError, TypeError):
            igual = False
        if igual:
            raise Erro(f"Já existe: producoes/{pasta.name}. Use outro título ou continue essa.")
        pasta, n = PRODUCOES / f"{ident}-{n}", n + 1
    ident = pasta.name
    (pasta / "avatar").mkdir(parents=True)
    estado = {
        "id": ident,
        "titulo": a.titulo,
        "pedido": getattr(a, "pedido", None) or "",
        "marca": marca,
        "formato": formato,
        "proporcao": "9:16" if formato == "reel" else "16:9",
        "duracao_alvo_s": a.duracao or c["duracao_padrao_s"],
        "situacao": "em_andamento",
        "portoes": list(c["portoes"]),
        "ias": {p: ia_da_parte(p, getattr(a, "ias", None)) for p in (*PARTES, "capa")},
        "criado_em": agora(),
        "etapas": {n: {"status": "pendente"} for n in ORDEM},
        "dados": {},
        "historico": [],
    }
    gravar(pasta, estado, "produção criada")
    print(f"criada: producoes/{ident}")
    if not marca:
        print("aviso: sem marca. Defina com: python3 maquina.py anotar marca=<pasta em estudio/marcas>")


def cmd_status(a) -> None:
    for i in com_problema():
        print(f"aviso: producoes/{i}/estado.json está ilegível (conflito de merge?)", file=sys.stderr)
    if a.producao is None and not abertas():
        resumo = {"producao": None, "abertas": [], "proxima": {"acao": "criar", "motivo": "nenhuma produção em andamento"}}
        print(json.dumps(resumo, ensure_ascii=False, indent=2) if a.json else "Nenhuma produção em andamento.")
        return
    pasta, estado = escolher(a.producao)
    prox = proxima(pasta, estado)
    outras = [e["id"] for _, e in abertas() if e["id"] != estado["id"]]
    if a.json:
        print(json.dumps({"producao": estado["id"], "pasta": str(pasta.relative_to(RAIZ)), "titulo": estado["titulo"],
                          "pedido": estado.get("pedido", ""), "marca": estado["marca"], "formato": estado["formato"], "proporcao": estado["proporcao"],
                          "duracao_alvo_s": estado["duracao_alvo_s"], "situacao": estado["situacao"],
                          "portoes": estado["portoes"], "escolhas": escolhas(estado), "ias": {**{n: ia_da_etapa(estado, n) for n in ORDEM}, "capa": ia_da_parte("capa", estado.get("ias"))}, "tem_capa": (pasta / CAPA).is_file(), "dados": estado.get("dados", {}), "links": links(estado), "publicado": estado.get("publicado", []),
                          "etapas": {n: estado["etapas"][n]["status"] for n in ORDEM},
                          "proxima": prox, "outras_abertas": outras}, ensure_ascii=False, indent=2))
        return
    print(f"{estado['id']}  ·  {estado['titulo']}")
    print(f"marca: {estado['marca'] or '(definir)'}  ·  {estado['formato']} {estado['proporcao']}  ·  "
          f"alvo {estado['duracao_alvo_s']} s  ·  {estado['situacao']}")
    esc = escolhas(estado)
    print(f"edição: {esc['estilo']}  ·  legenda: {'sim' if esc['legenda'] else 'não'}  ·  avatar: {esc.get('avatar_nome') or esc.get('avatar_id') or '(o da marca)'}")
    marcas = {"feito": "[x]", "aguardando_aprovacao": "[?]", "pendente": "[ ]"}
    for n in ORDEM:
        s = estado["etapas"][n]["status"]
        portao = "  (portão: precisa do seu ok)" if n in estado["portoes"] else ""
        print(f"  {marcas[s]} {n:<9} {IAS[ia_da_etapa(estado, n)]}{portao}")
    if prox["acao"] == "executar":
        print(f"próxima: executar '{prox['etapa']}' seguindo {prox['papel']}")
    elif prox["acao"] == "pedir_aprovacao":
        print(f"próxima: esperando a sua aprovação de '{prox['etapa']}'")
    elif prox["acao"] == "passar":
        print(f"próxima: '{prox['etapa']}' é do {IAS[prox['ia']]}. Pare aqui.")
    else:
        print(f"próxima: nada ({prox['motivo']})")
    for av in prox.get("avisos", []):
        print(f"aviso: {av}")
    if outras:
        print("outras em andamento: " + ", ".join(outras))


def cmd_lista(a) -> None:
    for _, e in todas():
        atual = etapa_atual(e) or "pronta"
        print(f"{e['id']:<55} {e['situacao']:<13} {atual:<9} {e['titulo']}")


def exigir_atual(estado: dict, etapa: str) -> None:
    if etapa not in ETAPAS:
        raise Erro(f"Etapa '{etapa}' não existe. Etapas: {', '.join(ORDEM)}")
    if estado["situacao"] != "em_andamento":
        raise Erro(f"Produção {estado['situacao']}: nada a mudar.")
    atual = etapa_atual(estado)
    if etapa != atual:
        raise Erro(f"A etapa da vez é '{atual}', não '{etapa}'. A ordem não pula.")


def fechar_se_acabou(estado: dict) -> str:
    if etapa_atual(estado) is None:
        estado["situacao"] = "concluida"
        return " · produção concluída"
    return ""


def cmd_concluir(a) -> None:
    pasta, estado = escolher(a.producao)
    exigir_atual(estado, a.etapa)
    conferir_quem(estado, a.etapa)
    info = estado["etapas"][a.etapa]
    if info["status"] == "aguardando_aprovacao":
        raise Erro(f"'{a.etapa}' já está esperando aprovação. Use aprovar ou reprovar.")
    falta = faltas(pasta, estado, a.etapa)
    if falta:
        raise Erro(f"Não dá para concluir '{a.etapa}'. Falta: " + "; ".join(falta))
    if a.etapa in estado["portoes"]:
        info["status"] = "aguardando_aprovacao"
        gravar(pasta, estado, f"{a.etapa}: pronta, esperando aprovação do dono")
        print(f"{a.etapa}: pronta. PORTÃO: mostre ao dono e espere o ok antes de seguir.")
        return
    info["status"] = "feito"
    info.pop("correcoes", None)
    fim = fechar_se_acabou(estado)
    if a.etapa == "edicao":
        ajustes.fechar(pasta, RAIZ, estado["titulo"])
    gravar(pasta, estado, f"{a.etapa}: feita")
    print(f"{a.etapa}: feita{fim}")
    seguinte = etapa_atual(estado)
    if seguinte and ia_da_etapa(estado, seguinte) != ia_da_etapa(estado, a.etapa):
        print(f"a próxima etapa ({seguinte}) é do {IAS[ia_da_etapa(estado, seguinte)]}: se você é outra IA, pare aqui e avise o dono.")


def cmd_aprovar(a) -> None:
    pasta, estado = escolher(a.producao)
    exigir_atual(estado, a.etapa)
    info = estado["etapas"][a.etapa]
    if info["status"] != "aguardando_aprovacao":
        raise Erro(f"'{a.etapa}' não está esperando aprovação (status: {info['status']}).")
    if a.etapa == "copy":
        abertos = em_aberto((pasta / "02-copy.md").read_text(encoding="utf-8"), escolhas(estado).get("gancho"))
        if abertos:
            raise Erro("A copy ainda tem dado em aberto: " + "; ".join(abertos) + ". Responda ou tire do texto antes de aprovar.")
    info["status"] = "feito"
    info.pop("correcoes", None)
    fim = fechar_se_acabou(estado)
    gravar(pasta, estado, f"{a.etapa}: aprovada pelo dono")
    print(f"{a.etapa}: aprovada{fim}")


def cmd_reprovar(a) -> None:
    pasta, estado = escolher(a.producao)
    exigir_atual(estado, a.etapa)
    info = estado["etapas"][a.etapa]
    if info["status"] != "aguardando_aprovacao":
        raise Erro(f"'{a.etapa}' não está esperando aprovação (status: {info['status']}).")
    info["status"] = "pendente"
    info.setdefault("correcoes", []).append(a.motivo)
    gravar(pasta, estado, f"{a.etapa}: dono pediu mudança: {a.motivo}")
    print(f"{a.etapa}: voltou para refazer. Pedido anotado.")


ESPERA, FOLGA = ".esperando", 12  # o arquivo que a conversa renova enquanto espera o dono, e quantos segundos ele vale


def quem_espera(pasta: Path) -> str | None:
    """A IA que está com a conversa deste vídeo aberta, esperando a aprovação. Arquivo velho é conversa fechada."""
    arq = pasta / ESPERA
    try:
        return arq.read_text(encoding="utf-8").strip() if time.time() - arq.stat().st_mtime < FOLGA else None
    except OSError:
        return None


def cmd_esperar(a) -> None:
    """Segura a conversa até o dono aprovar ou pedir mudança no painel. Só lê: não pega a trava, senão o painel esperaria por ela."""
    pasta, estado = escolher(a.producao)
    arq, ia, pai, ate = pasta / ESPERA, os.environ.get("AGENCY_IA") or "claude", os.getppid(), time.time() + a.minutos * 60
    try:
        while estado["situacao"] == "em_andamento" and proxima(pasta, estado)["acao"] == "pedir_aprovacao":
            if time.time() > ate or os.getppid() != pai:  # fecharam o Terminal: ninguém mais ouve a resposta
                print("O dono ainda não respondeu. Encerre a vez; ele continua pelo painel.")
                return
            arq.write_text(ia, encoding="utf-8")
            time.sleep(1)
            estado = ler(pasta)
    finally:
        arq.unlink(missing_ok=True)
    print("O dono respondeu. Próxima ação:\n" + json.dumps(proxima(pasta, estado), ensure_ascii=False, indent=2))


CAMPOS_RAIZ = {"marca", "formato", "duracao_alvo_s", "titulo"}


def cmd_anotar(a) -> None:
    pasta, estado = escolher(a.producao)
    for par in a.pares:
        if "=" not in par:
            raise Erro(f"Use chave=valor (veio: {par})")
        k, v = par.split("=", 1)
        k = k.strip()
        if k.startswith("heygen_video_id"):
            conferir_quem(estado, "avatar")
        if k in CAMPOS_RAIZ:
            if k == "duracao_alvo_s":
                if not re.fullmatch(r"\d{1,4}", v.strip()) or not 5 <= int(v) <= 3600:
                    raise Erro("duracao_alvo_s é um número de segundos, de 5 a 3600")
                v = int(v)
            if k == "formato":
                if v not in ("reel", "longo"):
                    raise Erro("formato é 'reel' ou 'longo'")
                estado["proporcao"] = "9:16" if v == "reel" else "16:9"
                est = next((x for x in estilos() if x["id"] == (estado.get("escolhas") or {}).get("estilo")), None)
                if est and v not in est["formatos"]:
                    estado["escolhas"].pop("estilo")
            estado[k] = v
        else:
            estado.setdefault("dados", {})[k] = v
    gravar(pasta, estado, "anotado: " + ", ".join(p.split("=", 1)[0] for p in a.pares))
    print("anotado")


def cmd_escolher(a) -> None:
    pasta, estado = escolher(a.producao)
    if estado["situacao"] != "em_andamento":
        raise Erro(f"Produção {estado['situacao']}: nada a mudar.")
    e = dict(estado.get("escolhas") or {})
    for par in a.pares:
        if "=" not in par:
            raise Erro(f"Use chave=valor (veio: {par})")
        k, v = (x.strip() for x in par.split("=", 1))
        if k.startswith("ia_"):
            parte = k[3:]
            if parte == "capa":
                if v not in IAS_CAPA:
                    raise Erro("A capa é feita pelo Gemini (antigravity) ou pelo ChatGPT.")
                estado.setdefault("ias", {})["capa"] = v
                continue
            if parte not in PARTES:
                raise Erro("Só copy, roteiro e capa trocam de IA. HeyGen, edição e revisão são sempre do Claude.")
            if v not in IAS:
                raise Erro("IA é claude, chatgpt ou antigravity")
            if v == ia_da_etapa(estado, parte):
                continue
            if estado["etapas"][parte]["status"] == "feito":
                raise Erro(f"A etapa '{parte}' já foi feita.")
            estado.setdefault("ias", {})[parte] = v
            continue
        if k not in ("estilo", "avatar_id", "avatar_nome", "voice_id", "legenda", "gancho"):
            raise Erro(f"'{k}' não é uma escolha. Use: estilo, avatar_id, avatar_nome, voice_id, legenda, gancho, ia_copy, ia_roteiro, ia_capa")
        if v == ({True: "sim", False: "nao"}.get(e.get(k)) if k == "legenda" else str(e.get(k, ""))):
            continue
        if k in ("avatar_id", "avatar_nome", "voice_id") and estado.get("dados", {}).get("heygen_video_id"):
            raise Erro("O avatar deste vídeo já foi gerado no HeyGen. Para trocar quem fala, crie outro vídeo.")
        if k in ("estilo", "legenda") and estado["etapas"]["edicao"]["status"] != "pendente":
            raise Erro("A edição deste vídeo já foi feita. Para outra edição, crie outro vídeo.")
        if k == "gancho" and estado["etapas"]["roteiro"]["status"] != "pendente":
            raise Erro("O roteiro já foi escrito com o gancho anterior.")
        if k == "estilo":
            est = next((x for x in estilos() if x["id"] == v), None)
            if not est:
                raise Erro("Edição desconhecida. Opções: " + ", ".join(x["id"] for x in estilos()))
            if estado["formato"] not in est["formatos"]:
                raise Erro(f"'{est['nome']}' não atende vídeo {estado['formato']}.")
        if k == "legenda":
            if v not in ("sim", "nao", "não"):
                raise Erro("legenda é sim ou nao")
            v = v == "sim"
        if k == "gancho":
            if v not in ("1", "2", "3"):
                raise Erro("gancho é 1, 2 ou 3")
            v = int(v)
        if v == "":
            e.pop(k, None)
        else:
            e[k] = v
    estado["escolhas"] = e
    gravar(pasta, estado, "escolhido: " + ", ".join(p.split("=", 1)[0] for p in a.pares))
    print("escolhido")


def cmd_ajustar(a) -> None:
    """O dono viu o vídeo pronto e marcou o que mudar: só edição e revisão voltam. Copy, avatar e crédito ficam como estão."""
    pasta, estado = escolher(a.producao)
    if estado["situacao"] not in ("em_andamento", "concluida") or etapa_atual(estado) not in (None, "revisao") or not video_ok(pasta / FINAL):
        raise Erro("Só dá para pedir ajuste com o vídeo editado nesta máquina.")
    try:
        lista = ajustes.pedir(pasta)
    except ajustes.Recusado as e:
        raise Erro(str(e)) from None
    estado["etapas"]["edicao"] = {"status": "pendente", "correcoes": lista}
    estado["etapas"]["revisao"] = {"status": "pendente"}
    estado["situacao"] = "em_andamento"
    gravar(pasta, estado, f"edicao: dono pediu {len(lista)} ajuste(s)")
    print(f"edicao: voltou com {len(lista)} ajuste(s). Veja: python3 scripts/ajustes.py ver {estado['id']}")


def cmd_cancelar(a) -> None:
    pasta, estado = escolher(a.producao)
    estado["situacao"] = "cancelada"
    gravar(pasta, estado, "produção cancelada")
    print(f"cancelada: {estado['id']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Estado da esteira da Agency Machine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def com_p(p):
        p.add_argument("-p", "--producao", help="id da produção (padrão: a em andamento mexida por último)")
        return p

    n = sub.add_parser("nova"); n.add_argument("titulo"); n.add_argument("--marca"); n.add_argument("--formato")
    n.add_argument("--duracao", type=int); n.add_argument("--pedido"); n.set_defaults(f=cmd_nova)
    s = com_p(sub.add_parser("status")); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_status)
    sub.add_parser("lista").set_defaults(f=cmd_lista)
    for nome, f in (("concluir", cmd_concluir), ("aprovar", cmd_aprovar)):
        p = com_p(sub.add_parser(nome)); p.add_argument("etapa"); p.set_defaults(f=f)
    r = com_p(sub.add_parser("reprovar")); r.add_argument("etapa"); r.add_argument("--motivo", required=True)
    r.set_defaults(f=cmd_reprovar)
    an = com_p(sub.add_parser("anotar")); an.add_argument("pares", nargs="+"); an.set_defaults(f=cmd_anotar)
    es = com_p(sub.add_parser("escolher")); es.add_argument("pares", nargs="+"); es.set_defaults(f=cmd_escolher)
    com_p(sub.add_parser("ajustar")).set_defaults(f=cmd_ajustar)
    com_p(sub.add_parser("cancelar")).set_defaults(f=cmd_cancelar)

    ep = com_p(sub.add_parser("esperar")); ep.add_argument("--minutos", type=float, default=115); ep.set_defaults(f=cmd_esperar)

    a = ap.parse_args(argv)
    try:
        with contextlib.nullcontext() if a.f is cmd_esperar else trava():
            a.f(a)
    except Erro as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
