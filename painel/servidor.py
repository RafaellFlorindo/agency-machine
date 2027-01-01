#!/usr/bin/env python3
"""Painel da Agency Machine no navegador: criar vídeo, escolher avatar e edição, aprovar a copy, ver a equipe.

  python3 painel/servidor.py [--porta 4747] [--sem-abrir]

Só atende esta máquina (127.0.0.1). Não guarda estado próprio: lê e grava pelos mesmos maquina.py e quadro.py
que o Claude usa, então dá para mexer pelos dois lados. Só biblioteca padrão. Python 3.9+.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import mimetypes
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as NS
from urllib.parse import unquote, urlsplit

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "scripts")]
import ajustes  # noqa: E402
import atualizar  # noqa: E402
import capa  # noqa: E402
import concorrentes  # noqa: E402
import cortes  # noqa: E402
import empresas  # noqa: E402
import estilo  # noqa: E402
import limpeza  # noqa: E402
import maquina  # noqa: E402
import quadro  # noqa: E402
import redacao  # noqa: E402
import resultados  # noqa: E402

RAIZ = maquina.RAIZ
os.environ["AGENCY_RAIZ"] = str(RAIZ)  # o que este painel chamar trabalha na mesma empresa
CASA = RAIZ if empresas.ident() != empresas.PRINCIPAL else REPO  # onde a IA abre
os.environ.pop("AGENCY_IA", None)  # quem mexe por aqui é o dono, não uma IA
WEB = REPO / "painel" / "web"
FOTOS = REPO / "painel" / "fotos"
ID = r"\d{4}-\d{2}-\d{2}-[a-z0-9-]{1,60}"
TRAVA = threading.Lock()  # rodar() desvia a saída padrão do processo inteiro: um pedido por vez
ABRINDO = threading.Lock()
LIMITE = 1_000_000
PRODUTO = RAIZ == REPO  # só o painel principal cuida da versão da máquina
NOVA = {"ha": False}
VEZ = f"{os.getpid()}-{time.time_ns()}"  # muda a cada vez que o painel abre: a tela sabe quando o novo voltou
SERVIDOR: list = []
IAS = [
    {"id": "claude", "nome": "Claude", "bin": "claude", "de": "Anthropic", "login": ["auth", "status"], "aprendizado": "Usa os conectores da sua conta do Claude."},
    {"id": "chatgpt", "nome": "ChatGPT", "bin": "codex", "de": "OpenAI", "login": ["login", "status"], "aprendizado": "Roda pelo Codex, com a sua conta do ChatGPT."},
    {"id": "antigravity", "nome": "Antigravity", "bin": "agy", "de": "Google", "login": ["login", "--status"], "aprendizado": "Roda com a sua conta do Google."},
]
AREAS = ["Estratégia", "Conteúdo", "Aquisição", "Vendas", "Controle"]
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' https://fonts.googleapis.com https://api.fontshare.com; font-src https://fonts.gstatic.com https://cdn.fontshare.com; "
       "img-src 'self'; media-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class Recusa(Exception):
    def __init__(self, texto: str, codigo: int = 400):
        super().__init__(texto)
        self.codigo = codigo


# ------------------------------------------------------------------ leitura

def texto(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def versao(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()[:16]


def dados_ia(ident: str) -> dict:
    return next((i for i in IAS if i["id"] == ident), IAS[0])


TROCAM = (*maquina.PARTES, "capa", "equipe", "pesquisa")


def partes() -> dict:
    """Quem faz cada parte, no padrão. A equipe de marketing também pode ficar com qualquer uma."""
    return {p: maquina.ia_da_parte(p) for p in TROCAM}


def limpar_ias(d, validas) -> dict:
    if not isinstance(d, dict) or any(p not in validas or v not in maquina.IAS for p, v in d.items()):
        raise Recusa("Essa parte não troca de IA. HeyGen e edição são sempre do Claude.")
    if d.get("capa") and d["capa"] not in maquina.IAS_CAPA:
        raise Recusa("A capa é feita pelo Gemini ou pelo ChatGPT.")
    return d


def achar(prog: str) -> str | None:
    """O painel pode ter aberto antes da instalação: procura também onde os instaladores põem os programas.
    O que ele acha aqui os scripts que ele chama também precisam achar, então o lugar entra no PATH do painel."""
    tem = os.environ.get("PATH", "").split(os.pathsep)
    lugares = [str(Path.home() / ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin"]
    lugares += [str(p) for p in sorted((Path.home() / ".nvm/versions/node").glob("*/bin"), reverse=True)]
    os.environ["PATH"] = os.pathsep.join(tem + [x for x in lugares if x not in tem])
    return shutil.which(prog)


def perguntar(prog: str, *args: str) -> tuple[int, str]:
    try:
        # o codex do npm é um script de Node: precisa achar o node da mesma pasta
        amb = dict(os.environ, PATH=os.pathsep.join([str(Path(prog).parent), os.environ.get("PATH", "")]))
        r = subprocess.run([prog, *args], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL, cwd=str(REPO), env=amb)
        return r.returncode, r.stdout
    except (subprocess.SubprocessError, OSError):
        return -1, ""


def heygen_ligado(prog: str) -> bool:
    return any("Connected" in perguntar(prog, "mcp", "get", n)[1] for n in ("claude.ai HeyGen", "heygen"))


def situacao_ia(i: dict) -> dict:
    prog = achar(i["bin"])
    d = {"id": i["id"], "nome": i["nome"], "de": i["de"], "sobre": i["aprendizado"], "instalada": bool(prog), "conectada": False}
    if prog:
        d["conectada"] = perguntar(prog, *i["login"])[0] == 0
    if i["id"] == "claude":
        d["heygen"] = d["conectada"] and heygen_ligado(prog)
    return d


def estudio_pronto(fer: Path) -> bool:
    """O Python do estúdio existe antes dos pacotes: se a internet cair no meio, ainda não está pronto."""
    return any(all((p / x).is_dir() for x in ("faster_whisper", "av", "cv2", "numpy", "PIL")) for p in (fer / ".venv").glob("lib/python*/site-packages"))


def situacao_maquina() -> dict:
    fer = REPO / "estudio" / ".ferramentas"
    chrome = any(Path(c).exists() for c in ("/Applications/Google Chrome.app", "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser")) or bool(os.environ.get("CHROME")) or Path(texto(fer / "chrome.txt").strip() or "/nada").is_file()
    with ThreadPoolExecutor(len(IAS)) as ex:
        ias = list(ex.map(situacao_ia, IAS))
    return {"ias": ias, "ferramentas": [
        {"nome": "FFmpeg", "para": "cortar e juntar vídeo", "ok": bool(achar("ffmpeg"))},
        {"nome": "Node", "para": "gravar as cenas", "ok": bool(achar("node"))},
        {"nome": "Chrome", "para": "desenhar as cenas", "ok": chrome},
        {"nome": "Estúdio de edição", "para": "transcrever, montar e revisar", "ok": all((fer / "node_modules" / x).exists() for x in ("puppeteer-core", "playwright-core", "hyperframes")) and estudio_pronto(fer)}]}


def catalogo() -> dict:
    d = json.loads(texto(FOTOS / "avatares.json") or texto(REPO / "painel" / "avatares.json") or '{"avatares": [], "vozes": []}')
    for a in d["avatares"]:
        a["foto"] = (FOTOS / f"{a['id']}.jpg").is_file()
    for v in d["vozes"]:
        v["amostra"] = (FOTOS / f"{v['id']}.mp3").is_file()
    return d


def marcas() -> list[str]:
    return sorted(p.name for p in maquina.MARCAS.iterdir() if (p / "marca.css").is_file())


def equipe() -> list[dict]:
    saida = []
    for p in sorted((REPO / ".claude" / "agents").glob("*.md")):
        m = re.search(r"^description:\s*(.+?) \((.+?)\) da equipe de marketing\. Use (.+)$", texto(p), re.M)
        if m:
            saida.append({"id": p.stem, "nome": m.group(1).strip("\"' "), "area": m.group(2), "quando": m.group(3).strip("\"' ")})
    return sorted(saida, key=lambda a: AREAS.index(a["area"]) if a["area"] in AREAS else 9)


def secoes(md: str) -> list[list[str]]:
    """[[título, corpo]] de cada '## ' do texto; o que vem antes da primeira fica com título vazio."""
    partes = re.split(r"^## (.+)$", md, flags=re.M)
    return [["", partes[0]]] + [[partes[i].strip(), partes[i + 1]] for i in range(1, len(partes), 2)]


def ler_copy(md: str, escolhido=None) -> dict:
    s = {t.lower(): c for t, c in secoes(md)}
    ganchos = []
    bloco = next((c for t, c in s.items() if t.startswith("gancho")), "")
    for m in maquina.GANCHO.finditer(bloco):
        partes = re.split(r"\s+[—–-]\s+(?=\**recomend)|\s+(?=\(recomend)", m.group(2), maxsplit=1, flags=re.I)
        motivo = re.sub(r"^\W*recomend\w*\W*", "", partes[1], flags=re.I).strip("*) ") if len(partes) > 1 else ""
        ganchos.append({"n": int(m.group(1)), "texto": partes[0].strip(' "“”*'), "recomendado": len(partes) > 1, "motivo": motivo})
    parte = lambda ini: next((c for t, c in s.items() if t.startswith(ini)), "").strip()
    return {"ganchos": ganchos, "texto": parte("copy"), "chamada": parte("chamada"), "bruto": "" if parte("copy") else md,
            "decidir": s.get("para o dono decidir", "").strip(), "sobrou": s.get("sobrou", "").strip(),
            "titulos": parte("título"), "capitulos": parte("capítulo"), "cabecalho": s.get("", "").strip(), "versao": versao(md), "abertos": maquina.em_aberto(md, escolhido)}


def trocar_secao(md: str, titulo: str, corpo: str) -> str:
    partes = secoes(md)
    # um "## " no meio do texto do dono criaria uma seção nova e quebraria a leitura
    corpo = re.sub(r"^#+[ \t]+", "", corpo.replace("\r\n", "\n").strip(), flags=re.M)
    achou = False
    for p in partes:
        if p[0].lower().startswith(titulo.lower().split()[0]):
            p[1], achou = f"\n{corpo}\n\n", True
    if not achou:
        partes.append([titulo, f"\n{corpo}\n"])
    return "".join((f"## {t}" if t else "") + c for t, c in partes).rstrip("\n") + "\n"


def resumo_video(pasta: Path, e: dict) -> dict:
    return {"id": e["id"], "titulo": e["titulo"], "marca": e["marca"], "formato": e["formato"], "duracao": e["duracao_alvo_s"],
            "situacao": e["situacao"], "tem_final": maquina.video_ok(pasta / maquina.FINAL), "etapas": {n: e["etapas"][n]["status"] for n in maquina.ORDEM}, "etapa": maquina.etapa_atual(e),
            "escolhas": maquina.escolhas(e), "ias": {**{n: maquina.ia_da_etapa(e, n) for n in maquina.ORDEM}, "capa": maquina.ia_da_parte("capa", e.get("ias"))}, "espera": maquina.quem_espera(pasta), "tem_capa": (pasta / maquina.CAPA).is_file(), "publicado": e.get("publicado", []), "ajustando": len(ajustes.pedidos(ajustes.ler(pasta))), "atualizado": e.get("atualizado_em", ""), "criado": e.get("criado_em", "")}


def vivo(pid) -> bool:
    """A coleta e a capa rodam à parte: se o processo morreu, a tela não pode ficar esperando."""
    try:
        os.kill(int(pid), 0)
        return True
    except (TypeError, ValueError, OSError):
        return False


def resumo_pesquisa(d: dict) -> dict:
    if d["situacao"] == "coletando" and not vivo(d.get("pid")):
        d = dict(d, situacao="parou", erro="A leitura parou no meio. Tente de novo.")
    return dict(d, modo=concorrentes.modo(d), falta_vidiq=concorrentes.falta_vidiq(d))


def pesquisa(ident: str) -> dict:
    d = resumo_pesquisa(concorrentes.ler(ident))
    existe = {e["id"] for _, e in maquina.todas()}
    for i in d["ideias"]:
        i["producao"] = i.get("producao") if i.get("producao") in existe else None
    return dict(d, analise=texto(concorrentes.PESQUISAS / ident / "analise.md"))


def a_parte(script: str, *args: str) -> int:
    """Roda um script sem segurar o painel. O resultado aparece no arquivo que a tela acompanha."""
    p = subprocess.Popen([sys.executable, str(REPO / "scripts" / script), *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(REPO), start_new_session=True)
    threading.Thread(target=p.wait, daemon=True).start()
    return p.pid


def meus_estilos() -> list[dict]:
    saida = []
    for d in maquina.proprios():
        d = {k: d.get(k) for k in ("id", "nome", "origem", "situacao", "passo", "erro", "pid", "descricao", "bom_para", "base", "formatos", "cores", "movimentos", "criado")}
        if d["situacao"] in ("novo", "estudando") and not vivo(d.pop("pid")):
            d.update(situacao="parou", erro="O estudo parou no meio. Tente de novo.")
        d.pop("pid", None)
        saida.append(d)
    return saida


def ver_resultados() -> dict:
    s = resultados.situacao()
    return {"posts": resultados.tabela(), "lendo": vivo(s.get("pid")), "aviso": s.get("aviso") or "", "em": s.get("em"), "dias": resultados.DIAS, "outros": resultados.OUTROS}


def ver_limpeza() -> dict:
    l = [{"id": v["id"], "titulo": v["titulo"], "tamanho": limpeza.legivel(v["bytes"])} for v in limpeza.lista()]
    return {"videos": l, "total": limpeza.legivel(sum(v["bytes"] for v in limpeza.lista())) if l else ""}


def capas(pasta: Path) -> dict:
    d = capa.ler(pasta)
    if d["gerando"] and not vivo(d["gerando"].get("pid")):
        d.update(gerando=None, erro="A criação da capa parou no meio. Tente de novo.")
    return d


def tudo() -> dict:
    trabalhos = []
    for p, m in quadro.todos():
        trabalhos.append(dict(m, id=p.name, perguntas=quadro.perguntas(quadro.ler(p)[1])))
    return {"empresa": {"id": empresas.ident(), "nome": empresas.nome(RAIZ)}, "empresas": empresas.lista(), "videos": [resumo_video(p, e) for p, e in maquina.todas()], "trabalhos": trabalhos, "config": maquina.config(),
            "estilos": maquina.estilos(), "meus_estilos": meus_estilos(), "heygen": catalogo(), "marcas": marcas(), "equipe": equipe(),
            "empresa_faltam": sum(1 for s in perfil()["secoes"] for c in s["campos"] if c["pendente"]),
            "problemas": [f"producoes/{i}/estado.json" for i in maquina.com_problema()] + [f"trabalhos/{i}/trabalho.md" for i in quadro.com_problema()],
            "pesquisas": [{k: d.get(k) for k in ("id", "nome", "formato", "quantos", "situacao", "atualizado", "modo", "falta_vidiq")} | {"videos": len(d["videos"]), "ideias": len(d["ideias"]), "livres": [{k: i.get(k) for k in ("n", "titulo", "gancho", "pedido")} for i in d["ideias"] if not i.get("producao")]} for d in map(resumo_pesquisa, concorrentes.todas()) if d["modo"] != "google"],
            "partes": partes(), "ias": [{"id": i["id"], "nome": i["nome"]} for i in IAS],
            "abre_claude": bool(comando_abrir()), "versao_nova": NOVA["ha"]}


def video(ident: str) -> dict:
    pasta, e = maquina.escolher(ident)
    d = resumo_video(pasta, e)
    copy = texto(pasta / "02-copy.md")
    fala = texto(pasta / "fala.txt")
    d.update(pedido=e.get("pedido", ""), dados=e.get("dados", {}), proxima=maquina.proxima(pasta, e), pasta=str(pasta.relative_to(RAIZ)),
             historico=e.get("historico", [])[-30:], portoes=e["portoes"],
             correcoes=e["etapas"]["copy"].get("correcoes", []),
             textos={"briefing": texto(pasta / "01-briefing.md"), "roteiro": texto(pasta / "03-roteiro.md"), "fala": fala, "revisao": texto(pasta / "06-revisao.md"), "youtube": texto(pasta / maquina.YOUTUBE)},
             copy=ler_copy(copy, d["escolhas"].get("gancho")) if copy.strip() else None,
             tem_avatar=maquina.video_ok(pasta / maquina.AVATAR), tem_final=maquina.video_ok(pasta / maquina.FINAL), capas=capas(pasta), texto_capa=capa.texto_da_capa(pasta, e["titulo"]), referencias=(pasta / "material" / "referencias.md").is_file())
    d.update(ajustes=ajustes.ler(pasta), links=maquina.links(e), cortes=cortes.prontos(pasta) if e["formato"] == "longo" else [], versoes=sorted(int(p.stem[7:]) for p in (pasta / ajustes.VERSOES).glob("final-v*.mp4") if p.stem[7:].isdigit()))
    if d["copy"] and e["formato"] == "longo":
        d["copy"]["longo"] = maquina.conferir_longo(copy)
    if d["copy"]:
        d["copy"]["conferencia"] = conferir_copy(d["copy"]["texto"], e["duracao_alvo_s"])
    if fala.strip():
        d["conferencia_fala"] = redacao.conferir(fala, True, e["duracao_alvo_s"])
    return d


def conferir_copy(t: str, alvo: int) -> dict:
    r = redacao.conferir(t)
    r["segundos"] = round(r["palavras"] / redacao.RITMO)
    r["alvo"] = alvo
    return r


def trabalho(ident: str) -> dict:
    pasta = quadro.TRABALHOS / ident
    if not (pasta / "trabalho.md").is_file():
        raise Recusa("Esse trabalho não existe.", 404)
    meta, corpo = quadro.ler(pasta)
    arquivos = [{"nome": p.name, "texto": texto(p) if p.suffix in (".md", ".txt") and p.stat().st_size < 400_000 else None}
                for p in sorted(pasta.iterdir()) if p.is_file() and not p.is_symlink() and p.name != "trabalho.md" and not p.name.startswith(".")]
    return dict(meta, id=ident, corpo=re.sub(r"<!--.*?-->\n?", "", corpo, flags=re.S), perguntas=quadro.perguntas(corpo), arquivos=arquivos)


# ------------------------------------------------------------------ perfil da empresa

CAMPO = re.compile(r"^- \*\*(.+?):\*\*[ \t]*(.*(?:\n[ \t]+\S.*)*)", re.M)


def perfil() -> dict:
    md = texto(RAIZ / "empresa" / "perfil.md") or texto(REPO / "equipe" / "modelo" / "perfil.md")
    saida = []
    for titulo, corpo in secoes(md)[1:]:
        achados = CAMPO.findall(corpo)
        if not achados:
            achados = [("", corpo.strip())]
        campos = []
        for nome, valor in achados:
            valor = re.sub(r"\n[ \t]+", "\n", valor).strip()
            vazio = re.fullmatch(r"<[^>]*>", valor, re.S)
            dica = valor[1:-1] if vazio else ""
            campos.append({"nome": nome, "valor": "" if vazio else valor, "dica": dica, "pendente": bool(vazio or not valor or re.search(r"<[^<>\n]+>", valor))})
        saida.append({"titulo": titulo, "campos": campos})
    return {"secoes": saida, "versao": versao(md)}


def salvar_perfil(d: dict) -> None:
    arq = RAIZ / "empresa" / "perfil.md"
    arq.parent.mkdir(parents=True, exist_ok=True)
    md = texto(arq) or texto(REPO / "equipe" / "modelo" / "perfil.md")
    if versao(md) != d.get("versao"):
        raise Recusa("O perfil mudou enquanto você editava (o Claude pode ter gravado). Copie o que escreveu e recarregue a página.", 409)
    mudancas = d.get("campos")
    if not isinstance(mudancas, list):
        raise Recusa("Nada para salvar.")
    partes = secoes(md)
    for m in mudancas:
        sec = next((p for p in partes[1:] if p[0] == m.get("secao")), None)
        if not sec:
            raise Recusa(f"A seção '{m.get('secao')}' não existe no perfil.")
        valor = re.sub(r"^#+[ \t]+", "", str(m.get("valor", "")).replace("\r\n", "\n").strip(), flags=re.M)
        if m.get("nome"):
            linhas = [x.strip() for x in valor.split("\n") if x.strip()]
            novo = "\n  ".join(linhas) or f"<{m.get('dica') or m['nome'].lower()}>"
            achou = next((c for c in CAMPO.finditer(sec[1]) if c.group(1) == m["nome"]), None)
            if not achou:
                raise Recusa(f"O campo '{m['nome']}' não existe no perfil.")
            sec[1] = sec[1][:achou.start(2)] + novo + sec[1][achou.end(2):]
        else:
            sec[1] = f"\n{valor or '<' + (m.get('dica') or 'a preencher') + '>'}\n\n"
    gravar_texto(arq, "".join((f"## {t}" if t else "") + c for t, c in partes).rstrip("\n") + "\n")


def gravar_texto(arq: Path, t: str) -> None:
    tmp = arq.with_name(arq.name + ".tmp")
    tmp.write_text(t, encoding="utf-8")
    tmp.replace(arq)


# ------------------------------------------------------------------ ações

def rodar(f, **k) -> str:
    """Chama um comando do maquina.py ou do quadro.py e devolve o que ele escreveu."""
    s = io.StringIO()
    with contextlib.redirect_stdout(s):
        f(NS(**k))
    return s.getvalue().strip()


def limpar_escolhas(d: dict, formato: str) -> list[str]:
    """Só passa o que existe no catálogo. Trocar o avatar leva junto o nome e a voz padrão dele."""
    cat, pares = catalogo(), []
    if d.get("avatar_id"):
        a = next((x for x in cat["avatares"] if x["id"] == d["avatar_id"]), None)
        if not a:
            raise Recusa("Esse avatar não está na lista. Atualize os avatares e escolha de novo.")
        voz = d.get("voice_id") or a.get("voz_padrao") or ""
        pares += [f"avatar_id={a['id']}", f"avatar_nome={a['nome']}", f"voice_id={voz}"]
    elif "voice_id" in d:
        pares.append(f"voice_id={d['voice_id']}")
    if d.get("voice_id") and not any(v["id"] == d["voice_id"] for v in cat["vozes"]):
        raise Recusa("Essa voz não está na lista.")
    if d.get("estilo"):
        est = next((x for x in maquina.estilos() if x["id"] == d["estilo"]), None)
        if not est or formato not in est["formatos"]:
            raise Recusa("Essa edição não atende o formato escolhido.")
        pares.append(f"estilo={d['estilo']}")
    if isinstance(d.get("legenda"), bool):
        pares.append(f"legenda={'sim' if d['legenda'] else 'nao'}")
    if d.get("gancho"):
        pares.append(f"gancho={d['gancho']}")
    return pares


def inteiro(v, minimo: int, maximo: int, nome: str) -> int:
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise Recusa(f"{nome}: escreva um número.") from None
    if not minimo <= n <= maximo:
        raise Recusa(f"{nome}: use entre {minimo} e {maximo}.")
    return n


def criar_video(d: dict) -> dict:
    pedido = str(d.get("pedido") or "").strip()
    if len(pedido) < 8:
        raise Recusa("Conte em uma frase o que o vídeo precisa dizer.")
    titulo = " ".join(str(d.get("titulo") or "").split()) or titulo_de(pedido)
    formato = d.get("formato") if d.get("formato") in ("reel", "longo") else maquina.config()["formato_padrao"]
    marca = d.get("marca")  # "" é "decidir com o Claude"; ausente é o padrão
    if marca and marca not in marcas():
        raise Recusa("Essa marca não existe em estudio/marcas.")
    dur = inteiro(d.get("duracao") or maquina.config()["duracao_padrao_s"], 5, 3600, "Duração")
    pares = limpar_escolhas(d, formato)
    ias = limpar_ias(d.get("ias") or {}, (*maquina.PARTES, "capa"))
    p = i = None
    if d.get("ideia"):  # {"pesquisa": id, "n": número}: a ideia fica marcada como usada e as referências vão junto
        quem = d["ideia"] if isinstance(d["ideia"], dict) else {}
        p = resumo_pesquisa(concorrentes.ler(str(quem.get("pesquisa") or "")))
        i = next((x for x in pesquisa(p["id"])["ideias"] if x["n"] == quem.get("n")), None)
        if not i or i["producao"]:
            raise Recusa("Essa ideia já virou vídeo." if i else "Essa ideia não existe mais.", 409)
    origem = str(d.get("origem") or "")
    if origem and not (re.fullmatch(ID, origem) and (maquina.PRODUCOES / origem / "estado.json").is_file()):
        raise Recusa("O vídeo de onde este parte não existe mais.")
    ident = rodar(maquina.cmd_nova, ias=ias, titulo=titulo[:90], marca=marca, formato=formato, duracao=dur, pedido=pedido).splitlines()[0].split("producoes/")[1]
    try:
        if pares:
            rodar(maquina.cmd_escolher, producao=ident, pares=pares)
        if origem:
            rodar(maquina.cmd_anotar, producao=ident, pares=[f"origem={origem}"])
        if i:
            rodar(maquina.cmd_anotar, producao=ident, pares=[f"pesquisa={p['id']}"])
            concorrentes.material(p, i, maquina.PRODUCOES / ident / "material")
            concorrentes.mudar(p["id"], ideias=[dict(x, producao=ident if x["n"] == i["n"] else x.get("producao")) for x in concorrentes.ler(p["id"])["ideias"]])
    except Exception:
        shutil.rmtree(maquina.PRODUCOES / ident)  # acabou de nascer aqui: não deixa produção pela metade
        raise
    return {"id": ident}


def titulo_de(pedido: str) -> str:
    frase = re.split(r"[.\n!?;:]", re.sub(r"^\s*(?:faz|faça|quero|cria|crie|preciso de)\s+(?:um|uma)?\s*", "", pedido, flags=re.I))[0]
    t = " ".join(frase.split()[:8]).strip(" ,") or "vídeo"
    return t[0].upper() + t[1:]


def acao_video(ident: str, acao: str, d: dict) -> dict:
    pasta, e = maquina.escolher(ident)
    espera = maquina.quem_espera(pasta) if acao in ("aprovar", "reprovar") else None
    if acao == "escolher":
        pares = limpar_escolhas(d, e["formato"]) + [f"ia_{p}={v}" for p, v in limpar_ias(d.get("ias") or {}, (*maquina.PARTES, "capa")).items()]
        if not pares:
            raise Recusa("Nada para mudar.")
        rodar(maquina.cmd_escolher, producao=ident, pares=pares)
    elif acao == "aprovar":
        if d.get("versao") != versao(texto(pasta / "02-copy.md")):
            raise Recusa("A copy mudou desde que você abriu a página. Leia a versão nova antes de aprovar.", 409)
        if maquina.etapa_atual(e) != "copy" or e["etapas"]["copy"]["status"] != "aguardando_aprovacao":
            raise Recusa("Esta copy não está esperando aprovação.", 409)
        lida = ler_copy(texto(pasta / "02-copy.md"))
        if not lida["texto"]:
            raise Recusa("Não achei o texto do vídeo na copy. Peça a mudança para o Claude reescrever no formato certo.")
        abertos = maquina.em_aberto(texto(pasta / "02-copy.md"), d.get("gancho") or maquina.escolhas(e).get("gancho"))
        if abertos:
            raise Recusa("Falta preencher: " + "; ".join(abertos) + ".")
        if d.get("gancho"):
            rodar(maquina.cmd_escolher, producao=ident, pares=[f"gancho={d['gancho']}"])
        rodar(maquina.cmd_aprovar, producao=ident, etapa="copy")
    elif acao == "reprovar":
        motivo = str(d.get("motivo") or "").strip()
        if not motivo:
            raise Recusa("Escreva o que precisa mudar.")
        rodar(maquina.cmd_reprovar, producao=ident, etapa="copy", motivo=motivo)
    elif acao == "copy":
        md = texto(pasta / "02-copy.md")
        if e["etapas"]["copy"]["status"] == "feito":
            raise Recusa("Esta copy já foi aprovada.", 409)
        if d.get("versao") != versao(md):
            raise Recusa("A copy mudou enquanto você editava. Copie o seu texto e recarregue a página.", 409)
        if not str(d.get("texto") or "").strip():
            raise Recusa("A copy não pode ficar vazia.")
        md = trocar_secao(md, "Copy", str(d["texto"]))
        if "chamada" in d:
            md = trocar_secao(md, "Chamada para ação", str(d["chamada"]))
        for g in d.get("ganchos") or []:
            novo_g, n = " ".join(str(g.get("texto") or "").split()), str(g.get("n"))
            antigo = next((x["texto"] for x in ler_copy(md)["ganchos"] if str(x["n"]) == n), None)
            if novo_g and antigo and novo_g != antigo:
                md = maquina.GANCHO.sub(lambda m: m[0].replace(antigo, novo_g, 1) if m[1] == n else m[0], md)
        if d.get("gancho"):
            rodar(maquina.cmd_escolher, producao=ident, pares=[f"gancho={d['gancho']}"])
            e = maquina.ler(pasta)
        gravar_texto(pasta / "02-copy.md", md)
        maquina.gravar(pasta, e, "copy: editada pelo dono no painel")
    elif acao == "capa":
        if capas(pasta)["gerando"]:
            raise Recusa("Já tem uma capa sendo criada.", 409)
        ia = limpar_ias({"capa": d.get("ia") or maquina.ia_da_parte("capa", e.get("ias"))}, ("capa",))["capa"]
        frase = " ".join(str(d.get("texto") or "").split())[:40]
        if not frase:
            raise Recusa("Escreva o texto da capa.")
        pid = a_parte("capa.py", "gerar", ident, "--ia", ia, f"--texto={frase}")
        capa.mudar(pasta, lambda c: c.update(gerando={"pid": pid, "ia": ia}, erro=""))
    elif acao == "usarcapa":
        n = inteiro(d.get("n"), 1, 999, "Capa")
        capa.mudar(pasta, lambda c: capa.usar(pasta, c, n))
    elif acao == "ajuste":
        if e["situacao"] == "cancelada" or maquina.etapa_atual(e) not in (None, "revisao") or not maquina.video_ok(pasta / maquina.FINAL):
            raise Recusa("Espere a versão nova ficar pronta para marcar outros ajustes.", 409)
        ajustes.anotar(pasta, d.get("t"), d.get("texto"))
    elif acao == "tirarajuste":
        ajustes.tirar(pasta, inteiro(d.get("n"), 1, 9999, "Ajuste"))
    elif acao == "ajustar":
        rodar(maquina.cmd_ajustar, producao=ident)
    elif acao == "publicado":
        resultados.publicado(ident, str(d.get("url") or ""))
    elif acao == "tirarpost":
        resultados.tirar(ident, str(d.get("rede") or ""))
    elif acao == "views":
        resultados.views(ident, str(d.get("rede") or ""), d.get("n"))
    elif acao == "cancelar":
        rodar(maquina.cmd_cancelar, producao=ident)
    else:
        raise Recusa("Ação desconhecida.", 404)
    v = video(ident)
    # a conversa que esperava a resposta segue sozinha; se a próxima etapa é de outra IA, a tela abre a certa
    return dict(v, segue=bool(espera) and espera == v["ias"].get(v["etapa"]))


def salvar_config(d: dict) -> dict:
    c = json.loads(texto(maquina.CONFIG) or "{}")
    if "estilo_reel" in d:
        if not any(x["id"] == d["estilo_reel"] and "reel" in x["formatos"] for x in maquina.estilos()):
            raise Recusa("Essa edição não existe.")
        c["estilo_reel"] = d["estilo_reel"]
    if "formato_padrao" in d:
        if d["formato_padrao"] not in ("reel", "longo"):
            raise Recusa("Formato é reel ou longo.")
        c["formato_padrao"] = d["formato_padrao"]
    if "duracao_padrao_s" in d:
        c["duracao_padrao_s"] = inteiro(d["duracao_padrao_s"], 5, 3600, "Duração")
    if "ias" in d:
        c["ias"] = {**partes(), **limpar_ias(d["ias"], TROCAM)}
        c.pop("ia", None)
    if "avatar_padrao" in d:
        cat = catalogo()
        if d["avatar_padrao"] and not any(a["id"] == d["avatar_padrao"] for a in cat["avatares"]):
            raise Recusa("Esse avatar não está na lista.")
        if d.get("voz_padrao") and not any(v["id"] == d["voz_padrao"] for v in cat["vozes"]):
            raise Recusa("Essa voz não está na lista.")
        c["avatar_padrao"], c["voz_padrao"] = d["avatar_padrao"] or None, d.get("voz_padrao") or None
    if "comecou" in d:
        c["comecou"] = bool(d["comecou"])
    if "link_principal" in d:
        c["link_principal"] = maquina.link_certo(str(d["link_principal"])) if str(d["link_principal"] or "").strip() else None
    if "marca_padrao" in d:
        if d["marca_padrao"] and d["marca_padrao"] not in marcas():
            raise Recusa("Essa marca não existe em estudio/marcas.")
        c["marca_padrao"] = d["marca_padrao"] or None
    gravar_texto(maquina.CONFIG, json.dumps(c, ensure_ascii=False, indent=2) + "\n")
    return maquina.config()


def comando_abrir():
    """Como abrir um terminal. AGENCY_ABRIR troca o programa (os testes usam isso)."""
    if os.environ.get("AGENCY_ABRIR"):
        return shlex.split(os.environ["AGENCY_ABRIR"])
    if sys.platform == "darwin":
        return ["osascript"]
    return None


def abrir(d: dict) -> dict:
    """Abre um terminal já com o comando. Só frases montadas aqui: nada do navegador vira comando."""
    oque, ident = d.get("oque"), str(d.get("id") or "")
    if d.get("ia") and d["ia"] not in maquina.IAS:
        raise Recusa("Essa IA não está na lista.")
    # quem abre sai do trabalho, não do pedido: cada etapa tem dona, e avatar e edição são do Claude
    if oque == "video":
        e = maquina.escolher(ident if re.fullmatch(ID, ident) else "-")[1]
        quem = maquina.ia_da_etapa(e, maquina.etapa_atual(e))
    elif oque == "cortes":
        cortes.onde(ident if re.fullmatch(ID, ident) else "-")
        quem = "claude"
    elif oque == "estilo":
        estilo.ler(ident)
        quem = "claude"
    elif oque == "pesquisa":
        # Instagram e TikTok são lidos pelo vidIQ, que está ligado no Claude
        p = concorrentes.ler(ident)
        quem = "claude" if concorrentes.falta_vidiq(p) else maquina.ia_da_parte("pesquisa")
    elif oque in ("trabalho", "instalar", "relatorio"):
        quem = maquina.ia_da_parte("equipe")
    else:
        quem = d["ia"] if oque == "ia-instalar" and d.get("ia") else "claude"
    ia = dados_ia(quem)
    claude, frase, acao = ia["id"] == "claude", None, None
    if oque == "video":
        frase = f"/comecar {ident}" if claude else f"Leia AGENTS.md e siga .claude/skills/comecar/SKILL.md para a produção {ident}, fazendo só as etapas que são suas. Quando a próxima for de outra IA, pare e avise. Quando esperar o dono, siga a seção Portão."
    elif oque == "trabalho":
        if not re.fullmatch(ID, ident) or not (quadro.TRABALHOS / ident).is_dir():
            raise Recusa("Esse trabalho não existe.", 404)
        frase = ("" if claude else "Leia AGENTS.md. ") + f"Continue o trabalho trabalhos/{ident}"
    elif oque == "pesquisa":
        frase = f"/concorrentes {ident}" if claude else f"Leia AGENTS.md e siga .claude/commands/concorrentes.md para a pesquisa {ident}."
    elif oque in ("cortes", "estilo"):
        frase = f"/{oque} {ident}"
    elif oque in ("instalar", "avatares", "relatorio"):
        frase = f"/{oque}" if claude else f"Leia AGENTS.md e siga .claude/commands/{oque}.md."
    elif oque in ("ia-instalar", "ia-heygen", "ia-tudo", "ia-ferramentas"):
        acao = oque[3:]
    else:
        raise Recusa("Não sei abrir isso.")
    resto = f"abrir {ia['id']} {shlex.quote(frase)}" if frase else "ferramentas" if acao == "ferramentas" else f"{acao} {ia['id']}"
    linha = f"cd {shlex.quote(str(CASA))} && bash scripts/ia.sh {resto}"
    if acao == "tudo":  # as outras IAs em uso só precisam de programa e conta
        linha += "".join(f" {x}" for x in sorted(set(partes().values()) - {"claude"}))
    prog = comando_abrir()
    if not prog or d.get("so_comando"):
        return {"comando": linha, "aberto": False, "ia": ia["id"]}
    if prog == ["osascript"]:
        texto_as = linha.replace("\\", "\\\\").replace('"', '\\"')
        prog = ["osascript", "-e", f'tell application "Terminal" to do script "{texto_as}"', "-e", 'tell application "Terminal" to activate']
    else:
        prog = prog + [linha]
    try:
        subprocess.run(prog, check=True, capture_output=True, timeout=20)
    except (subprocess.SubprocessError, OSError):
        return {"comando": linha, "aberto": False, "ia": ia["id"]}
    return {"comando": linha, "aberto": True, "ia": ia["id"]}


def novo_trabalho(d: dict) -> dict:
    pedido = str(d.get("pedido") or "").strip()
    if len(pedido) < 8:
        raise Recusa("Conte em uma frase o que você precisa.")
    s = rodar(quadro.cmd_novo, titulo=titulo_de(pedido)[:90], area="varias", pedido=pedido)
    return {"id": s.split("trabalhos/")[1]}


def nova_pesquisa(d: dict) -> dict:
    perfis = d.get("perfis") or []
    if not isinstance(perfis, list) or not all(isinstance(x, str) for x in perfis):
        raise Recusa("Não entendi os perfis.")
    r = concorrentes.criar(str(d.get("tema") or "")[:200], perfis, d.get("formato") or "reel", inteiro(d.get("quantos") or 10, 10, 30, "Quantos vídeos"),
                           str(d.get("periodo") or "ano"), d.get("outras") is True)
    acao_pesquisa(r["id"], "coletar", {})
    return {"id": r["id"]}


def acao_pesquisa(ident: str, acao: str, d: dict) -> dict:
    p = resumo_pesquisa(concorrentes.ler(ident))
    if acao == "coletar":
        if p["situacao"] == "coletando":
            raise Recusa("Já estou procurando.", 409)
        pid = a_parte("concorrentes.py", "coletar", ident)
        concorrentes.mudar(ident, situacao="coletando", passo="Abrindo o YouTube", erro="", pid=pid)
    elif acao == "outras":
        concorrentes.outras(ident, None)
    elif acao == "tirar":
        if p["situacao"] == "coletando":
            raise Recusa("Espere a leitura terminar.", 409)
        v = str(d.get("video") or "")
        if v not in [x["id"] for x in p["videos"]]:
            raise Recusa("Esse vídeo não está na lista.")
        if any(v in i["referencias"] for i in p["ideias"]):
            raise Recusa("Uma ideia já usa esse vídeo.")
        pid = a_parte("concorrentes.py", "tirar", "--", ident, v)
        concorrentes.mudar(ident, situacao="coletando", passo="Trocando o vídeo", erro="", pid=pid)
    elif acao == "criar":
        quais = [i for i in pesquisa(ident)["ideias"] if i["n"] in (d.get("ideias") or [])]
        if not quais:
            raise Recusa("Marque pelo menos uma ideia.")
        conf, feitas = maquina.config(), {}
        for i in quais:
            if i["producao"]:
                continue
            dados = {"ideia": {"pesquisa": ident, "n": i["n"]}, "pedido": i["pedido"] + "\n\nGancho sugerido: " + i["gancho"], "titulo": i["titulo"], "formato": p["formato"], "ias": {k: v for k, v in partes().items() if k in (*maquina.PARTES, "capa")}}
            dados["duracao"] = conf["duracao_padrao_s"] if p["formato"] == conf["formato_padrao"] else (480 if p["formato"] == "longo" else 45)
            cat = catalogo()
            if any(a["id"] == conf.get("avatar_padrao") for a in cat["avatares"]):  # voz apagada no HeyGen: fica a do avatar
                dados.update(avatar_id=conf["avatar_padrao"], voice_id=next((v["id"] for v in cat["vozes"] if v["id"] == conf.get("voz_padrao")), ""))
            feitas[i["n"]] = criar_video(dados)["id"]
        return dict(pesquisa(ident), criados=list(feitas.values()))
    else:
        raise Recusa("Ação desconhecida.", 404)
    return pesquisa(ident)


def estudar_estilo(ident: str) -> None:
    d = estilo.ler(ident)
    if d["situacao"] == "pronto" or (d["situacao"] in ("novo", "estudando") and vivo(d.get("pid"))):
        raise Recusa("Esse estilo já foi estudado ou está sendo agora.", 409)
    pid = a_parte("estilo.py", "estudar", ident)
    estilo.mudar(ident, situacao="estudando", passo="Abrindo o vídeo", erro="", pid=pid)


def novo_estilo(d: dict) -> dict:
    e = estilo.novo(str(d.get("origem") or "")[:500], str(d.get("nome") or ""), str(d.get("de") or "0"))
    estudar_estilo(e["id"])
    return {"id": e["id"]}


def ler_resultados() -> dict:
    if vivo(resultados.situacao().get("pid")):
        raise Recusa("Já estou lendo.", 409)
    resultados.marcar(pid=a_parte("resultados.py", "atualizar"), aviso="")
    return ver_resultados()


def acao_trabalho(ident: str, acao: str, d: dict) -> dict:
    trabalho(ident)
    if acao == "responder":
        rodar(quadro.cmd_responder, id=ident, pergunta=str(d.get("pergunta") or "-"), resposta=str(d.get("resposta") or ""))
    elif acao == "marcar":
        if d.get("situacao") not in ("em_andamento", "concluido", "cancelado"):
            raise Recusa("Situação desconhecida.")
        rodar(quadro.cmd_marcar, id=ident, situacao=d["situacao"], espera="")
    else:
        raise Recusa("Ação desconhecida.", 404)
    return trabalho(ident)


# ------------------------------------------------------------------ HTTP

class Pedido(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "painel", ""

    def log_message(self, fmt, *args):
        pass

    def responder(self, codigo: int, corpo: bytes, tipo: str, extra: dict | None = None) -> None:
        self.send_response(codigo)
        cab = {"Content-Type": tipo, "Content-Length": str(len(corpo)), "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
               "Referrer-Policy": "no-referrer", "Content-Security-Policy": CSP, "Cross-Origin-Resource-Policy": "same-origin"}
        cab.update(extra or {})
        if self.close_connection:
            cab["Connection"] = "close"
        for k, v in cab.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def json(self, dado, codigo: int = 200) -> None:
        self.responder(codigo, json.dumps(dado, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def da_casa(self) -> bool:
        """Outro site aberto no navegador não pode ler nem mandar nada para cá (Host trocado ou Origin de fora)."""
        porta = self.server.server_address[1]
        casas = {f"127.0.0.1:{porta}", f"localhost:{porta}"}
        origem = self.headers.get("Origin")
        return self.headers.get("Host") in casas and (origem is None or origem in {f"http://{c}" for c in casas})

    def tratar(self, f) -> None:
        try:
            if not self.da_casa():
                raise Recusa("Endereço não permitido.", 403)
            f()
        except (maquina.Erro, quadro.Erro, ajustes.Recusado) as e:
            self.json({"erro": str(e)}, 400)
        except Recusa as e:
            self.json({"erro": str(e)}, e.codigo)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as e:  # noqa: BLE001
            print(f"erro em {self.command} {self.path}: {type(e).__name__}: {e}", file=sys.stderr)
            self.json({"erro": "Deu erro aqui no painel. O detalhe está no terminal em que ele roda."}, 500)

    def do_HEAD(self):
        self.do_GET()

    def parse_request(self):
        """Pedido com corpo usa a conexão uma vez só: sem isso, o corpo de um pedido recusado seria lido
        como se fosse o pedido seguinte, com o Host e o cabeçalho que o outro site quisesse."""
        ok = super().parse_request()
        if ok and (self.command not in ("GET", "HEAD") or self.headers.get("Content-Length") or self.headers.get("Transfer-Encoding")):
            self.close_connection = True
        return ok

    def do_GET(self):
        self.tratar(self.get)

    def get(self) -> None:
        c = unquote(urlsplit(self.path).path)
        if c == "/":
            return self.arquivo(WEB / "index.html")
        if c in ("/app.js", "/efeitos.js", "/estilo.css", "/icone.svg"):
            return self.arquivo(WEB / c[1:])
        if c == "/api/quem":
            return self.json({"painel": "agency-machine", "raiz": str(RAIZ), "vez": VEZ})
        if c == "/api/tudo":
            return self.json(tudo())
        if c == "/api/empresa":
            return self.json(perfil())
        if c == "/api/maquina":
            return self.json(situacao_maquina())
        if c == "/api/resultados":
            return self.json(ver_resultados())
        if c == "/api/limpeza":
            return self.json(ver_limpeza())
        m = re.fullmatch(rf"/midia/(versao|corte)/({ID})/(\d{{1,3}})\.mp4", c)
        if m:
            return self.arquivo(maquina.PRODUCOES / m[2] / (f"{ajustes.VERSOES}/final-v{m[3]}.mp4" if m[1] == "versao" else f"cortes/corte-{m[3]}.mp4"))
        m = re.fullmatch(rf"/api/pesquisas/({ID})", c)
        if m:
            return self.json(pesquisa(m[1]))
        m = re.fullmatch(rf"/midia/pesquisa/({ID})/([\w-]{{5,20}})\.jpg", c)
        if m:
            return self.arquivo(concorrentes.PESQUISAS / m[1] / "capas" / f"{m[2]}.jpg")
        m = re.fullmatch(rf"/midia/capa/({ID})/(\d{{1,3}})\.jpg", c)
        if m:
            return self.arquivo(maquina.PRODUCOES / m[1] / "capas" / f"capa-{m[2]}.jpg")
        m = re.fullmatch(rf"/api/(videos|trabalhos)/({ID})", c)
        if m:
            if m[1] == "videos" and not (maquina.PRODUCOES / m[2] / "estado.json").is_file():
                raise Recusa("Esse vídeo não existe.", 404)
            return self.json(video(m[2]) if m[1] == "videos" else trabalho(m[2]))
        m = re.fullmatch(r"/midia/previa/([a-z0-9-]+)\.mp4", c)
        if m:
            return self.arquivo(REPO / "estilos" / "previas" / f"{m[1]}.mp4")
        m = re.fullmatch(r"/midia/foto/(\w+\.(?:jpg|mp3))", c)
        if m:
            return self.arquivo(FOTOS / m[1])
        m = re.fullmatch(rf"/midia/trabalho/({ID})/([\w][\w .-]*\.(?:html|png|jpe?g|webp|pdf|mp4))", c)
        if m:
            p = quadro.TRABALHOS / m[1] / m[2]
            if p.is_symlink():
                raise Recusa("Arquivo não encontrado.", 404)
            # página feita por agente abre isolada: sem acesso ao painel nem às ações dele
            # (por estar isolada, ela só carrega as imagens da própria pasta com o "cross-origin")
            return self.arquivo(p, "sandbox allow-scripts allow-popups" if p.suffix != ".pdf" else CSP, "cross-origin" if p.suffix != ".html" else "same-origin")
        m = re.fullmatch(rf"/midia/video/({ID})/(final|avatar)\.mp4", c)
        if m:
            return self.arquivo(maquina.PRODUCOES / m[1] / (maquina.FINAL if m[2] == "final" else maquina.AVATAR))
        raise Recusa("Não achei essa página.", 404)

    def arquivo(self, p: Path, csp: str = CSP, corp: str = "same-origin") -> None:
        if not p.is_file():
            raise Recusa("Arquivo não encontrado.", 404)
        tipo = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        if tipo.startswith("text/") or p.suffix == ".js":
            tipo = ("text/javascript" if p.suffix == ".js" else tipo) + "; charset=utf-8"
        tam = p.stat().st_size
        ini, fim, codigo = 0, tam - 1, 200
        # o Safari só toca vídeo se o servidor aceitar pedaço (Range)
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if m and (m[1] or m[2]) and tam:
            if m[1]:
                ini, fim = int(m[1]), min(int(m[2]), tam - 1) if m[2] else tam - 1
            else:
                ini = max(tam - int(m[2]), 0)
            if ini > fim or ini >= tam:
                return self.responder(416, b"", tipo, {"Content-Range": f"bytes */{tam}"})
            codigo = 206
        self.send_response(codigo)
        for k, v in {"Content-Type": tipo, "Content-Length": str(fim - ini + 1), "Accept-Ranges": "bytes", "Cache-Control": "no-cache",
                     "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Content-Security-Policy": csp,
                     "Cross-Origin-Resource-Policy": corp}.items():
            self.send_header(k, v)
        if codigo == 206:
            self.send_header("Content-Range", f"bytes {ini}-{fim}/{tam}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with p.open("rb") as f:
            f.seek(ini)
            falta = fim - ini + 1
            while falta > 0:
                pedaco = f.read(min(262_144, falta))
                if not pedaco:
                    self.close_connection = True
                    break
                self.wfile.write(pedaco)
                falta -= len(pedaco)

    def do_POST(self):
        self.tratar(self.post)

    def post(self) -> None:
        if self.headers.get("Transfer-Encoding"):
            raise Recusa("Pedido recusado.", 400)
        try:
            tam = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            tam = -1
        if not 0 <= tam <= LIMITE:
            self.close_connection = True
            raise Recusa("Texto grande demais.", 413)
        bruto = self.rfile.read(tam)
        # formulário de outro site não consegue mandar este cabeçalho sem o navegador perguntar antes
        if self.headers.get("X-Painel") != "1":
            raise Recusa("Pedido recusado.", 403)
        try:
            d = json.loads(bruto or b"{}")
        except ValueError:
            d = None
        if not isinstance(d, dict):
            raise Recusa("Não entendi o pedido.")
        c = urlsplit(self.path).path
        # estes esperam o Mac ou outro painel responder e não gravam nada: não podem segurar os outros
        if c in ("/api/abrir", "/api/empresas/abrir", "/api/empresas", "/api/atualizar"):
            with ABRINDO:
                if c == "/api/atualizar":
                    return self.json(trazer_versao())
                if c == "/api/empresas":  # criar() tem a própria trava
                    nova = empresas.criar(str(d.get("nome") or ""))
                    return self.json(dict(nova, url=empresas.abrir(nova["id"])), 201)
                return self.json(abrir(d) if c == "/api/abrir" else {"url": empresas.abrir(str(d.get("id") or ""))})
        with TRAVA, maquina.trava():
            if c == "/api/videos":
                return self.json(criar_video(d), 201)
            if c == "/api/trabalhos":
                return self.json(novo_trabalho(d), 201)
            if c == "/api/pesquisas":
                return self.json(nova_pesquisa(d), 201)
            if c == "/api/estilos":
                return self.json(novo_estilo(d), 201)
            m = re.fullmatch(r"/api/estilos/([a-z0-9-]{1,60})/(estudar|apagar)", c)
            if m:
                (estudar_estilo if m[2] == "estudar" else estilo.apagar)(m[1])
                return self.json({"ok": True})
            if c == "/api/resultados":
                return self.json(ler_resultados())
            if c == "/api/limpeza":
                return self.json({"foi": limpeza.legivel(limpeza.fazer())})
            m = re.fullmatch(rf"/api/pesquisas/({ID})/([a-z]+)", c)
            if m:
                return self.json(acao_pesquisa(m[1], m[2], d))
            if c == "/api/config":
                return self.json(salvar_config(d))
            if c == "/api/empresa":
                salvar_perfil(d)
                return self.json(perfil())
            m = re.fullmatch(rf"/api/(videos|trabalhos)/({ID})/([a-z]+)", c)
            if m:
                return self.json(acao_video(m[2], m[3], d) if m[1] == "videos" else acao_trabalho(m[2], m[3], d))
        raise Recusa("Não achei essa ação.", 404)


def olhar_versao() -> None:
    """De tempos em tempos pergunta se saiu versão nova. Sem internet, fica quieto."""
    while True:
        with contextlib.suppress(atualizar.Falha, OSError, ValueError):
            NOVA["ha"] = atualizar.ver() > 0
        time.sleep(3 * 3600)


def versao_dos_arquivos() -> str:
    """Os arquivos do painel no disco. Mudaram desde que ele abriu: alguém atualizou por fora."""
    h = hashlib.sha256()
    for p in sorted([*REPO.glob("*.py"), *(REPO / "scripts").glob("*.py"), *(REPO / "painel").glob("*.py")]):
        h.update(p.read_bytes())
    return h.hexdigest()


ABERTO_COM = versao_dos_arquivos()


def trazer_versao() -> dict:
    if not PRODUTO:
        raise Recusa("Atualize pelo painel da empresa principal.")
    try:
        mudou = atualizar.agora() or versao_dos_arquivos() != ABERTO_COM
    except atualizar.Falha as e:
        raise Recusa(str(e), 409) from None
    NOVA["ha"] = False
    if mudou:
        threading.Thread(target=recomecar, daemon=True).start()
    return {"mudou": mudou}


def recomecar() -> None:
    """Abre de novo no mesmo lugar, já com o código novo. Os painéis das outras empresas voltam junto."""
    time.sleep(.6)  # a resposta precisa chegar à tela antes
    for s in SERVIDOR:
        s.shutdown()  # não entra pedido novo
    TRAVA.acquire()  # e o que estava gravando termina
    for p in empresas.FILHOS:
        p.terminate()
    for p in empresas.FILHOS:
        try:
            p.wait(3)
        except subprocess.TimeoutExpired:
            p.kill()
    os.execv(sys.executable, [sys.executable, str(REPO / "painel" / "servidor.py"), "--sem-abrir", "--porta", os.environ["AGENCY_PORTA"]])


def ja_aberto(porta: int) -> bool:
    return empresas.responde(porta) == str(RAIZ)


def seguir(pai: int) -> None:
    """O painel de outra empresa foi aberto por um painel: fecha junto com ele."""
    while vivo(pai):
        time.sleep(1.5)
    os._exit(0)


def abrir_outras() -> None:
    """Com o principal no ar, todas as empresas atendem no endereço de sempre."""
    for volta in (0, 4):  # na segunda volta já fecharam os que eram do painel anterior, se ele acabou de ser reiniciado
        time.sleep(volta)
        for p in empresas.pastas()[1:]:
            try:
                empresas.abrir(empresas.ident(p))
            except (maquina.Erro, OSError) as e:
                print(f"aviso: o painel de {empresas.nome(p)} não abriu: {e}", file=sys.stderr)


def main() -> int:
    ap = argparse.ArgumentParser(description="Painel da Agency Machine")
    ap.add_argument("--porta", type=int, default=empresas.porta(RAIZ))
    ap.add_argument("--sem-abrir", action="store_true", help="não abre o navegador")
    ap.add_argument("--pai", type=int, help=argparse.SUPPRESS)
    a = ap.parse_args()
    empresas.arrumar(RAIZ)
    atualizar.identidade(RAIZ)
    servidor = None
    for porta in ([0] if a.porta == 0 else range(a.porta, a.porta + 10)):
        if porta and ja_aberto(porta):
            print(f"O painel já está aberto em http://localhost:{porta}")
            if not a.sem_abrir:
                webbrowser.open(f"http://localhost:{porta}")
            return 0
        try:
            servidor = ThreadingHTTPServer(("127.0.0.1", porta), Pedido)
            break
        except OSError:
            continue
    if not servidor:
        print(f"erro: as portas {a.porta} a {a.porta + 9} estão ocupadas. Use --porta.", file=sys.stderr)
        return 1
    servidor.daemon_threads = True
    SERVIDOR.append(servidor)
    if a.pai:
        threading.Thread(target=seguir, args=(a.pai,), daemon=True).start()
    elif empresas.ident() == empresas.PRINCIPAL:
        os.environ["AGENCY_PORTA"] = str(servidor.server_address[1])
        threading.Thread(target=abrir_outras, daemon=True).start()
        if PRODUTO:
            threading.Thread(target=olhar_versao, daemon=True).start()
    url = f"http://localhost:{servidor.server_address[1]}"
    print(f"Painel em {url}  (Ctrl+C fecha)", flush=True)
    if not a.sem_abrir:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
        threading.Event().wait()  # só chega aqui ao atualizar: recomecar() troca este processo pelo novo
    except KeyboardInterrupt:
        print("\nPainel fechado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
