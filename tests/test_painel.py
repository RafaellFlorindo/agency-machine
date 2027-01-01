"""O painel de ponta a ponta por HTTP, numa pasta temporária. python3 -m unittest discover -s tests"""
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
COPY = """# Copy: Teste

**Ângulo:** demora perde venda

## Ganchos (escolha um)
1. O cliente chamou às nove. — recomendo: abre numa cena
2. Quanto custa responder amanhã?
3. Olha a hora desta mensagem.

## Copy
O cliente chamou às nove. Você respondeu às três.

## Chamada para ação
Comente AGENDA.

## Para o dono decidir
- [CONFIRMAR: nota do fim não trava]

## Sobrou
- outro vídeo
"""


class Painel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raiz = Path(tempfile.mkdtemp())
        (cls.raiz / "empresa").mkdir()
        shutil.copy(REPO / "equipe" / "modelo" / "perfil.md", cls.raiz / "empresa" / "perfil.md")
        (cls.raiz / "config.json").write_text('{"estilo_reel": "limpo", "outra": 1}')
        cls.abriu = cls.raiz / "abriu.txt"
        falso = cls.raiz / "abrir.py"
        falso.write_text(f"import sys; open({str(cls.abriu)!r}, 'w').write(sys.argv[1])")
        amb = dict(os.environ, AGENCY_RAIZ=str(cls.raiz), AGENCY_ABRIR=f"{sys.executable} '{falso}'")
        cls.proc = subprocess.Popen([sys.executable, str(REPO / "painel" / "servidor.py"), "--porta", "0", "--sem-abrir"], env=amb, stdout=subprocess.PIPE, text=True)
        cls.porta = int(re.search(r":(\d+)", cls.proc.stdout.readline()).group(1))

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); cls.proc.wait(); cls.proc.stdout.close()
        shutil.rmtree(cls.raiz)

    def pedir(self, metodo, caminho, corpo=None, **cab):
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=20)
        h = {"X-Painel": "1"} if metodo == "POST" else {}
        h.update({k.replace("_", "-"): v for k, v in cab.items()})
        c.request(metodo, caminho, None if corpo is None else (corpo if isinstance(corpo, bytes) else json.dumps(corpo)), {k: v for k, v in h.items() if v is not None})
        r = c.getresponse(); dado = r.read(); c.close()
        return r.status, (json.loads(dado) if r.getheader("Content-Type", "").startswith("application/json") else dado), r

    def novo(self, pedido, **k):
        s, d, _ = self.pedir("POST", "/api/videos", dict({"pedido": pedido}, **k))
        self.assertEqual(s, 201, d)
        return d["id"]

    def maquina(self, *a):
        return subprocess.run([sys.executable, str(REPO / "maquina.py"), *a], env=dict(os.environ, AGENCY_RAIZ=str(self.raiz)), capture_output=True, text=True)

    def ate_copy(self, i, texto=COPY):
        p = self.raiz / "producoes" / i
        (p / "01-briefing.md").write_text("b"); (p / "02-copy.md").write_text(texto)
        for e in ("briefing", "copy"):
            self.assertEqual(self.maquina("concluir", e, "-p", i).returncode, 0)
        return p

    def test_copy_do_pedido_a_aprovacao(self):
        i = self.novo("Faz um vídeo sobre demora no atendimento. Fim.", formato="reel", duracao=30, estilo="painel-editorial", legenda=False)
        est = json.loads((self.raiz / "producoes" / i / "estado.json").read_text())
        self.assertEqual(est["titulo"], "Vídeo sobre demora no atendimento")
        self.assertIn("Fim.", est["pedido"])
        self.assertEqual((est["escolhas"]["estilo"], est["escolhas"]["legenda"]), ("painel-editorial", False))
        p = self.ate_copy(i)
        _, v, _ = self.pedir("GET", f"/api/videos/{i}")
        self.assertEqual([g["recomendado"] for g in v["copy"]["ganchos"]], [True, False, False])
        self.assertEqual(v["copy"]["ganchos"][0]["motivo"], "abre numa cena")
        velha = v["copy"]["versao"]
        # dado em aberto trava; título no meio do texto não cria seção
        s, v, _ = self.pedir("POST", f"/api/videos/{i}/copy", {"versao": velha, "texto": "Custa [CONFIRMAR: preço].\n## Oi", "chamada": "Comente JÁ."})
        self.assertEqual((s, v["copy"]["abertos"], v["copy"]["chamada"]), (200, ["preço"], "Comente JÁ."))
        self.assertIn("## Sobrou", (p / "02-copy.md").read_text())
        s, d, _ = self.pedir("POST", f"/api/videos/{i}/aprovar", {"versao": v["copy"]["versao"], "gancho": 2})
        self.assertEqual(s, 400); self.assertIn("preço", d["erro"])
        self.assertEqual(self.maquina("aprovar", "copy", "-p", i).returncode, 1)
        self.assertEqual(self.pedir("POST", f"/api/videos/{i}/copy", {"versao": velha, "texto": "x"})[0], 409)
        _, v, _ = self.pedir("POST", f"/api/videos/{i}/copy", {"versao": v["copy"]["versao"], "texto": "Custa pouco."})
        self.assertEqual(self.pedir("POST", f"/api/videos/{i}/aprovar", {"versao": velha})[0], 409)
        s, v, _ = self.pedir("POST", f"/api/videos/{i}/aprovar", {"versao": v["copy"]["versao"], "gancho": 2})
        self.assertEqual((s, v["etapa"], v["escolhas"]["gancho"]), (200, "roteiro", 2))
        self.assertEqual(self.pedir("POST", f"/api/videos/{i}/copy", {"versao": v["copy"]["versao"], "texto": "x"})[0], 409)

    def test_reprovar(self):
        i = self.novo("Outro vídeo para reprovar"); self.ate_copy(i)
        self.assertEqual(self.pedir("POST", f"/api/videos/{i}/reprovar", {"motivo": " "})[0], 400)
        s, v, _ = self.pedir("POST", f"/api/videos/{i}/reprovar", {"motivo": "gancho fraco"})
        self.assertEqual((s, v["correcoes"], v["etapas"]["copy"]), (200, ["gancho fraco"], "pendente"))

    def test_escolha_invalida_nao_deixa_resto(self):
        antes = len(list((self.raiz / "producoes").glob("*"))) if (self.raiz / "producoes").exists() else 0
        for ruim in ({"avatar_id": "nao-existe"}, {"estilo": "limpo", "formato": "longo"}, {"duracao": "abc"}, {"marca": "../x"}, {"voice_id": "zzz"}):
            s, d, _ = self.pedir("POST", "/api/videos", dict({"pedido": "um pedido que não vale"}, **ruim))
            self.assertEqual(s, 400, ruim); self.assertTrue(d["erro"])
        depois = len(list((self.raiz / "producoes").glob("*"))) if (self.raiz / "producoes").exists() else 0
        self.assertEqual(antes, depois)

    def test_avatar_leva_nome_e_voz(self):
        arq = REPO / "painel" / "fotos" / "avatares.json"
        cat = json.loads(arq.read_text())["avatares"] if arq.exists() else []
        if not cat:
            self.skipTest("sem catálogo")
        i = self.novo("Vídeo com avatar escolhido", avatar_id=cat[0]["id"])
        e = self.pedir("GET", f"/api/videos/{i}")[1]["escolhas"]
        self.assertEqual((e["avatar_nome"], e["voice_id"]), (cat[0]["nome"], cat[0]["voz_padrao"]))
        self.maquina("anotar", "heygen_video_id=abc", "-p", i)
        self.assertEqual(self.pedir("POST", f"/api/videos/{i}/escolher", {"avatar_id": cat[-1]["id"]})[0], 400)

    def test_so_esta_maquina(self):
        self.assertEqual(self.pedir("GET", "/api/tudo", Host="site-ruim.com")[0], 403)
        self.assertEqual(self.pedir("GET", "/api/tudo", Origin="https://site-ruim.com")[0], 403)
        self.assertEqual(self.pedir("POST", "/api/config", {}, X_Painel=None)[0], 403)
        self.assertEqual(self.pedir("POST", "/api/config", b"[1]")[0], 400)
        self.assertEqual(self.pedir("POST", "/api/config", {}, Content_Length="99999999")[0], 413)
        for c in ("/../config.json", "/midia/foto/../avatares.json", "/midia/foto/%2e%2e%2favatares.json", "/midia/video/2026-01-01-x/estado.mp4", "/api/videos/2026-01-01-nada", "/.env"):
            self.assertEqual(self.pedir("GET", c)[0], 404, c)

    def test_video_em_pedacos(self):
        s, corpo, r = self.pedir("GET", "/midia/previa/limpo.mp4", Range="bytes=0-99")
        self.assertEqual((s, len(corpo)), (206, 100))
        tam = int(r.getheader("Content-Range").split("/")[1])
        self.assertEqual(len(self.pedir("GET", "/midia/previa/limpo.mp4", Range="bytes=-50")[1]), 50)
        self.assertEqual(self.pedir("GET", "/midia/previa/limpo.mp4", Range=f"bytes={tam}-")[0], 416)
        self.assertEqual(len(self.pedir("GET", "/midia/previa/limpo.mp4")[1]), tam)

    def test_abrir_so_comando_conhecido(self):
        i = self.novo("Vídeo para abrir no Claude")
        s, d, _ = self.pedir("POST", "/api/abrir", {"oque": "video", "id": i})
        self.assertTrue(d["aberto"]); self.assertTrue(self.abriu.read_text().endswith(f"bash scripts/ia.sh abrir claude '/comecar {i}'"))
        self.pedir("POST", "/api/abrir", {"oque": "ia-instalar", "ia": "chatgpt"}); self.assertTrue(self.abriu.read_text().endswith("ia.sh instalar chatgpt"))
        self.assertEqual(self.pedir("POST", "/api/abrir", {"oque": "ia-instalar", "ia": "x; ls"})[0], 400)
        self.abriu.unlink()
        for ruim in ({"oque": "video", "id": "x; rm -rf ~"}, {"oque": "video", "id": "../" + i}, {"oque": "trabalho", "id": "$(id)"}, {"oque": "ls"}):
            self.assertIn(self.pedir("POST", "/api/abrir", ruim)[0], (400, 404), ruim)
        self.assertFalse(self.abriu.exists())
        self.assertFalse(self.pedir("POST", "/api/abrir", {"oque": "instalar", "so_comando": True})[1]["aberto"])

    def test_perfil_ida_e_volta(self):
        _, p, _ = self.pedir("GET", "/api/empresa")
        original = (self.raiz / "empresa" / "perfil.md").read_text()
        campos = [{"secao": "Negócio", "nome": "Nome", "valor": "Padaria Aurora"}, {"secao": "Oferta", "nome": "Oferta principal", "valor": "linha 1\n\n## linha 2"},
                  {"secao": "Não pode", "nome": "", "valor": "prometer cura"}]
        s, n, _ = self.pedir("POST", "/api/empresa", {"versao": p["versao"], "campos": campos})
        self.assertEqual(s, 200, n)
        achar = lambda d, sec, nome: next(c for x in d["secoes"] if x["titulo"] == sec for c in x["campos"] if c["nome"] == nome)
        self.assertEqual(achar(n, "Negócio", "Nome")["valor"], "Padaria Aurora")
        self.assertEqual(achar(n, "Oferta", "Oferta principal")["valor"], "linha 1\nlinha 2")
        self.assertEqual(achar(n, "Não pode", "")["valor"], "prometer cura")
        self.assertTrue(achar(p, "Canais e contas", "")["pendente"]); self.assertFalse(achar(n, "Negócio", "Nome")["pendente"])
        self.assertEqual([x["titulo"] for x in n["secoes"]], [x["titulo"] for x in p["secoes"]])
        self.assertEqual(self.pedir("POST", "/api/empresa", {"versao": p["versao"], "campos": campos})[0], 409)
        volta = [dict(c, valor="", dica=achar(p, c["secao"], c["nome"])["dica"]) for c in campos]
        self.assertEqual(self.pedir("POST", "/api/empresa", {"versao": n["versao"], "campos": volta})[0], 200)
        self.assertEqual((self.raiz / "empresa" / "perfil.md").read_text(), original)

    def test_trabalho_e_resposta(self):
        s, d, _ = self.pedir("POST", "/api/trabalhos", {"pedido": "Preparar a campanha da mentoria"})
        q = lambda *a: subprocess.run([sys.executable, str(REPO / "quadro.py"), *a], env=dict(os.environ, AGENCY_RAIZ=str(self.raiz)), check=True, capture_output=True)
        q("perguntar", d["id"], "copywriter-de-anuncios", "Qual o preço?")
        t = self.pedir("GET", f"/api/trabalhos/{d['id']}")[1]
        s, t, _ = self.pedir("POST", f"/api/trabalhos/{d['id']}/responder", {"pergunta": t["perguntas"][0], "resposta": "R$ 90\n## por mês"})
        self.assertEqual((s, t["perguntas"]), (200, []))
        self.assertIn("**Dono:** R$ 90 ## por mês", t["corpo"].split("## Decisões deste trabalho")[1])

    def test_agentes_em_paralelo_nao_se_apagam(self):
        i = self.pedir("POST", "/api/trabalhos", {"pedido": "Trabalho com muita gente junto"})[1]["id"]
        amb = dict(os.environ, AGENCY_RAIZ=str(self.raiz))
        ps = [subprocess.Popen([sys.executable, str(REPO / "quadro.py"), "registrar", i, f"agente{n}", f"entrega {n}."], env=amb, stdout=subprocess.DEVNULL) for n in range(12)]
        self.assertEqual([p.wait() for p in ps], [0] * 12)
        corpo = self.pedir("GET", f"/api/trabalhos/{i}")[1]["corpo"]
        self.assertEqual([n for n in range(12) if f"entrega {n}." not in corpo], [])

    def test_pagina_do_trabalho_abre_isolada(self):
        i = self.pedir("POST", "/api/trabalhos", {"pedido": "Página para abrir no painel"})[1]["id"]
        (self.raiz / "trabalhos" / i / "pagina.html").write_text("<p>oi</p>")
        s, corpo, r = self.pedir("GET", f"/midia/trabalho/{i}/pagina.html")
        self.assertEqual((s, corpo), (200, b"<p>oi</p>")); self.assertTrue(r.getheader("Content-Security-Policy").startswith("sandbox"))
        self.assertNotIn("same-origin", r.getheader("Content-Security-Policy"))
        self.assertEqual(self.pedir("GET", "/api/tudo", Origin="null")[0], 403)
        self.assertEqual(self.pedir("GET", f"/midia/trabalho/{i}/trabalho.md")[0], 404)

    def test_outro_site_nao_esconde_pedido_no_corpo(self):
        escondido = b'{"pedido": "trabalho criado por outro site"}'
        dentro = (f"POST /api/trabalhos HTTP/1.1\r\nHost: localhost:{self.porta}\r\nX-Painel: 1\r\nContent-Length: {len(escondido)}\r\n\r\n").encode() + escondido
        for cab in ("Origin: http://site-ruim.com\r\n", ""):
            for metodo in ("POST", "GET", "PUT"):
                s = socket.create_connection(("127.0.0.1", self.porta), 5)
                s.sendall(f"{metodo} / HTTP/1.1\r\nHost: localhost:{self.porta}\r\n{cab}Content-Length: {len(dentro)}\r\n\r\n".encode() + dentro)
                resposta = b""
                try:
                    while True:
                        b = s.recv(65536)
                        if not b:
                            break
                        resposta += b
                except ConnectionResetError:
                    pass
                s.close()
                self.assertEqual(resposta.count(b"HTTP/1."), 1, (metodo, cab))
        self.assertFalse(list((self.raiz / "trabalhos").glob("*outro-site*")) if (self.raiz / "trabalhos").exists() else [])

    def test_arquivo_quebrado_nao_derruba_o_painel(self):
        i = self.novo("Vídeo que fica legível no painel")
        p = self.raiz / "producoes" / "2026-01-01-quebrado"; p.mkdir(); (p / "estado.json").write_text("<<<<<<< HEAD")
        t = self.raiz / "trabalhos" / "2026-01-01-quebrado"; t.mkdir(parents=True); (t / "trabalho.md").write_text("sem cabeçalho")
        try:
            s, d, _ = self.pedir("GET", "/api/tudo")
            self.assertEqual(s, 200); self.assertIn(i, [v["id"] for v in d["videos"]]); self.assertEqual(len(d["problemas"]), 2)
            self.assertEqual(self.maquina("status").returncode, 0)
        finally:
            shutil.rmtree(p); shutil.rmtree(t)

    def test_copy_fora_do_formato_e_gancho_em_aberto(self):
        i = self.novo("Vídeo com título diferente na copy", marca="")
        self.ate_copy(i, COPY.replace("## Copy\n", "## Copy (45 s)\n").replace("2. Quanto custa responder amanhã?", "**2.** Custa [CONFIRMAR: preço]?"))
        _, v, _ = self.pedir("GET", f"/api/videos/{i}")
        self.assertTrue(v["copy"]["texto"].startswith("O cliente")); self.assertEqual(len(v["copy"]["ganchos"]), 3); self.assertEqual(v["copy"]["abertos"], [])
        url = f"/api/videos/{i}/aprovar"
        self.assertEqual(self.pedir("POST", url, {"versao": v["copy"]["versao"], "gancho": 2})[0], 400)
        s, v, _ = self.pedir("POST", f"/api/videos/{i}/copy", {"versao": v["copy"]["versao"], "texto": "Texto #marca\n#tag", "gancho": 2, "ganchos": [{"n": 2, "texto": "Custa noventa?"}]})
        self.assertEqual((s, v["copy"]["ganchos"][1]["texto"], v["escolhas"]["gancho"], v["copy"]["texto"]), (200, "Custa noventa?", 2, "Texto #marca\n#tag"))
        self.assertEqual(self.pedir("POST", url, {"versao": v["copy"]["versao"], "gancho": 2})[0], 200)
        j = self.novo("Vídeo com copy sem a seção certa"); self.ate_copy(j, "# Só um texto solto\n\noi")
        _, v, _ = self.pedir("GET", f"/api/videos/{j}"); self.assertIn("texto solto", v["copy"]["bruto"])
        self.assertEqual(self.pedir("POST", f"/api/videos/{j}/aprovar", {"versao": v["copy"]["versao"]})[0], 400)

    def test_config_preserva_o_resto(self):
        s, _, _ = self.pedir("POST", "/api/config", {"duracao_padrao_s": "60", "marca_padrao": ""})
        self.assertEqual(s, 200)
        c = json.loads((self.raiz / "config.json").read_text())
        self.assertEqual((c["duracao_padrao_s"], c["marca_padrao"], c["outra"]), (60, None, 1))
        self.assertEqual(self.pedir("POST", "/api/config", {"estilo_reel": "nada"})[0], 400)
        for ruim in ({"copy": "gemini"}, {"avatar": "chatgpt"}, {"edicao": "chatgpt"}, {"capa": "claude"}, "chatgpt"):
            self.assertEqual(self.pedir("POST", "/api/config", {"ias": ruim})[0], 400, ruim)
        self.pedir("POST", "/api/config", {"ias": {"equipe": "chatgpt"}})
        self.assertEqual(self.pedir("GET", "/api/tudo")[1]["partes"], {"copy": "claude", "roteiro": "claude", "capa": "antigravity", "equipe": "chatgpt", "pesquisa": "claude"})
        self.pedir("POST", "/api/abrir", {"oque": "ia-tudo"}); self.assertTrue(self.abriu.read_text().endswith("ia.sh tudo claude antigravity chatgpt"))
        self.pedir("POST", "/api/config", {"ias": {"equipe": "claude"}})

    def test_cada_etapa_abre_a_sua_ia(self):
        self.assertEqual(self.pedir("POST", "/api/videos", {"pedido": "vídeo com IA proibida", "ias": {"avatar": "chatgpt"}})[0], 400)
        i = self.novo("Vídeo escrito por duas IAs", ias={"copy": "chatgpt", "roteiro": "antigravity"})
        abre = lambda: self.pedir("POST", "/api/abrir", {"oque": "video", "id": i, "ia": "claude"})[1]["ia"]
        self.assertEqual(abre(), "chatgpt"); self.assertIn("ia.sh abrir chatgpt 'Leia AGENTS.md", self.abriu.read_text())
        p = self.ate_copy(i); v = self.pedir("GET", f"/api/videos/{i}")[1]
        self.assertEqual(self.pedir("POST", f"/api/videos/{i}/aprovar", {"versao": v["copy"]["versao"]})[0], 200)
        self.assertEqual(abre(), "antigravity")
        self.assertEqual(self.pedir("POST", f"/api/videos/{i}/escolher", {"ias": {"copy": "claude"}})[0], 400)  # já feita
        self.assertEqual(self.pedir("POST", f"/api/videos/{i}/escolher", {"ias": {"roteiro": "chatgpt"}})[1]["ias"]["roteiro"], "chatgpt")
        (p / "03-roteiro.md").write_text("r"); (p / "fala.txt").write_text("oi")
        self.assertEqual(self.maquina("concluir", "roteiro", "-p", i).returncode, 0)
        self.assertEqual(abre(), "claude")

    def test_outras_ias_enxergam_a_equipe(self):
        r = subprocess.run([sys.executable, str(REPO / "scripts" / "agentes.py"), "--conferir"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


class Ligado(Painel):
    """O vídeo nasce ligado à ideia ou a outro vídeo, e a aprovação chega na conversa que já está aberta."""
    def pesquisa(self):
        p = self.raiz / "pesquisas/2027-01-01-x"; p.mkdir(parents=True)
        v = {"id": "abcdefghijk", "rede": "youtube", "conta": "@c", "titulo": "Um", "views": 9, "nota": 3, "anuncio": False, "duracao": 40, "url": "https://youtu.be/a", "fala": False, "capa": False}
        i = {"n": 1, "titulo": "Ideia boa", "gancho": "Olha isto.", "porque": "abre numa cena", "pedido": "Mostrar a cena e pedir comentário.", "referencias": [v["id"]], "producao": None}
        (p / "pesquisa.json").write_text(json.dumps({"id": p.name, "nome": "x", "tema": "x", "modo": "assunto", "perfis": [], "formato": "reel", "quantos": 10, "situacao": "pronta", "passo": "", "erro": "", "avisos": [], "videos": [v], "ideias": [i, dict(i, n=2, titulo="Outra")], "criado": "", "atualizado": ""}))
        return p

    def test_ideia_entra_no_video_novo_e_fica_usada(self):
        p = self.pesquisa(); livres = lambda: [i["n"] for i in self.pedir("GET", "/api/tudo")[1]["pesquisas"][0]["livres"]]
        quantos = lambda: len(list((self.raiz / "producoes").glob("*/estado.json")))
        self.assertEqual(livres(), [1, 2])
        i = self.novo("Mostrar a cena do jeito da empresa", ideia={"pesquisa": p.name, "n": 1}, titulo="Meu título ligado"); tem = quantos()
        v = self.pedir("GET", f"/api/videos/{i}")[1]; self.assertEqual((v["titulo"], v["dados"]["pesquisa"], v["referencias"]), ("Meu título ligado", p.name, True)); self.assertEqual(livres(), [2])
        for ruim in ({"pesquisa": p.name, "n": 1}, {"pesquisa": p.name, "n": 9}, {"pesquisa": "../x", "n": 1}, "x"):
            s, d, _ = self.pedir("POST", "/api/videos", {"pedido": "um pedido qualquer", "ideia": ruim}); self.assertIn(s, (400, 404, 409), d)
        self.assertEqual(quantos(), tem)

    def test_parte_de_outro_video(self):
        a = self.novo("O primeiro vídeo de todos"); b = self.novo("O segundo parte do primeiro", origem=a)
        self.assertEqual(self.pedir("GET", f"/api/videos/{b}")[1]["dados"]["origem"], a)
        for ruim in ("../config", "2027-01-01-nao-existe"):
            self.assertEqual(self.pedir("POST", "/api/videos", {"pedido": "um pedido qualquer", "origem": ruim})[0], 400)

    def espera(self, i, ia="claude", *mais):
        p = subprocess.Popen([sys.executable, str(REPO / "maquina.py"), "esperar", "-p", i, *mais], env={**os.environ, "AGENCY_RAIZ": str(self.raiz), "AGENCY_IA": ia}, stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.kill); return p

    def na_copy(self, t):
        i = self.novo(t); p = self.raiz / "producoes" / i; e = json.loads((p / "estado.json").read_text())
        e["etapas"]["briefing"]["status"] = "feito"; e["etapas"]["copy"]["status"] = "aguardando_aprovacao"; (p / "estado.json").write_text(json.dumps(e))
        (p / "02-copy.md").write_text("# Copy\n\n## Ganchos (escolha um)\n1. Oi. — recomendo\n\n## Copy\nOi. Texto.\n\n## Chamada para ação\nComente.\n"); return i, p

    def test_conversa_aberta_recebe_a_resposta(self):
        for acao, corpo, etapa in (("aprovar", {}, "roteiro"), ("reprovar", {"motivo": "mais curto"}, "copy")):
            i, p = self.na_copy(f"Espera e {acao} o texto"); c = self.espera(i)
            for _ in range(100):
                if (p / ".esperando").exists():
                    break
                time.sleep(.05)
            v = self.pedir("GET", f"/api/videos/{i}")[1]; self.assertEqual(v["espera"], "claude")
            s, d, _ = self.pedir("POST", f"/api/videos/{i}/{acao}", {"versao": v["copy"]["versao"], **corpo}); self.assertEqual((s, d["segue"]), (200, True), d)
            dito = c.communicate(timeout=8)[0]; self.assertIn(f'"etapa": "{etapa}"', dito); self.assertFalse((p / ".esperando").exists())
        self.assertIn("mais curto", dito)

    def test_sem_conversa_ou_com_outra_ia_abre_a_certa(self):
        i, p = self.na_copy("Ninguém esperando este texto"); v = self.pedir("GET", f"/api/videos/{i}")[1]; self.assertIsNone(v["espera"])
        (p / ".esperando").write_text("claude"); os.utime(p / ".esperando", (1, 1)); self.assertIsNone(self.pedir("GET", f"/api/videos/{i}")[1]["espera"])  # Terminal fechado faz tempo
        (p / ".esperando").write_text("chatgpt"); self.assertFalse(self.pedir("POST", f"/api/videos/{i}/aprovar", {"versao": v["copy"]["versao"]})[1]["segue"])  # o roteiro é do Claude
        i, p = self.na_copy("Demorou demais para responder"); self.assertIn("ainda não respondeu", self.espera(i, "claude", "--minutos", "0").communicate(timeout=8)[0])


class DepoisDePronto(Painel):
    """Ajustes, postado, cortes, estilos, resultados e disco, pelo painel."""
    def pronto(self, **k):
        i = self.novo(f"Depois de pronto {time.time_ns()}", **k); p = self.raiz / "producoes" / i; e = json.loads((p / "estado.json").read_text())
        for x in e["etapas"].values():
            x["status"] = "feito"
        e["situacao"] = "concluida"; (p / "estado.json").write_text(json.dumps(e)); (p / "final.mp4").write_bytes(b"x" * 60_000)
        return i, p

    def test_ajustes(self):
        i, p = self.pronto(); u = f"/api/videos/{i}/"
        for ruim in ({"t": "x", "texto": "a"}, {"t": 1}, {"t": -4, "texto": "a"}):
            self.assertEqual(self.pedir("POST", u + "ajuste", ruim)[0], 400, ruim)
        self.assertEqual(self.pedir("POST", u + "ajustar", {})[0], 400)
        self.pedir("POST", u + "ajuste", {"t": 2.5, "texto": "<b>Menor</b>"}); d = self.pedir("POST", u + "ajuste", {"t": 1, "texto": "Sai"})[1]
        self.assertEqual(len(self.pedir("POST", u + "tirarajuste", {"n": 2})[1]["ajustes"]["comentarios"]), 1); self.assertEqual(len(d["ajustes"]["comentarios"]), 2)
        s, d, _ = self.pedir("POST", u + "ajustar", {}); self.assertEqual((s, d["etapa"], d["ajustando"], d["versoes"], d["proxima"]["correcoes"]), (200, "edicao", 1, [1], ["0:02: <b>Menor</b>"]))
        self.assertEqual(self.pedir("POST", u + "ajuste", {"t": 1, "texto": "Mais um"})[0], 409)
        self.assertEqual(self.pedir("GET", f"/midia/versao/{i}/1.mp4")[0], 200); self.assertEqual(self.pedir("GET", f"/midia/versao/{i}/2.mp4")[0], 404)
        self.assertEqual(self.pedir("POST", "/api/abrir", {"oque": "video", "id": i, "so_comando": True})[1]["ia"], "claude")

    def test_postado_link_e_resultados(self):
        i, _ = self.pronto(); u = f"/api/videos/{i}/"
        self.assertEqual(self.pedir("POST", "/api/config", {"link_principal": "javascript:alert(1)"})[0], 400)
        self.assertEqual(self.pedir("POST", "/api/config", {"link_principal": "https://loja.com/x"})[1]["link_principal"], "https://loja.com/x")
        self.assertIn("utm_content=" + i, self.pedir("GET", f"/api/videos/{i}")[1]["links"]["tiktok"]); self.assertIsNone(self.pedir("POST", "/api/config", {"link_principal": ""})[1]["link_principal"])
        self.assertEqual(self.pedir("POST", u + "publicado", {"url": "https://golpe.com/a"})[0], 400); self.assertEqual(self.pedir("POST", u + "views", {"rede": "instagram", "n": 5})[0], 400)
        self.assertEqual(self.pedir("POST", u + "publicado", {"url": "https://www.instagram.com/reel/a/"})[1]["publicado"][0]["rede"], "instagram")
        self.assertEqual(self.pedir("POST", u + "views", {"rede": "instagram", "n": "1.200"})[1]["publicado"][0]["views"], 1200); self.assertEqual(self.pedir("POST", u + "views", {"rede": "instagram", "n": "muitas"})[0], 400)
        r = self.pedir("GET", "/api/resultados")[1]; self.assertEqual([(x["views"], x["nota"]) for x in r["posts"] if x["id"] == i], [(1200, None)])
        self.assertEqual(self.pedir("POST", u + "tirarpost", {"rede": "instagram"})[1]["publicado"], [])
        self.assertEqual(self.pedir("GET", "/api/limpeza")[1], {"videos": [], "total": ""})

    def test_cortes(self):
        i, p = self.pronto(formato="longo"); (p / "cortes").mkdir(); (p / "cortes/corte-1.mp4").write_bytes(b"x"); (p / "cortes/prontos.json").write_text(json.dumps([{"n": 1, "titulo": "A", "topo": "b", "motivo": "c", "post": "", "duracao": 31, "fala_confere": 1, "versao": 1}, {"n": 2, "versao": 1}]))
        self.assertEqual([(c["n"], c["velho"]) for c in self.pedir("GET", f"/api/videos/{i}")[1]["cortes"]], [(1, False)]); self.assertEqual(self.pedir("GET", f"/midia/corte/{i}/1.mp4")[0], 200)
        self.assertTrue(self.pedir("POST", "/api/abrir", {"oque": "cortes", "id": i, "so_comando": True})[1]["comando"].endswith(f"abrir claude '/cortes {i}'"))
        self.assertEqual(self.pedir("POST", "/api/abrir", {"oque": "cortes", "id": self.pronto()[0], "so_comando": True})[0], 400)  # curto não tem corte

    def test_estilos(self):
        for ruim in ({}, {"origem": "../config.json", "nome": "ab"}, {"origem": "https://golpe.com/x", "nome": "ab"}, {"origem": "https://youtu.be/a", "nome": ""}, {"origem": "https://youtu.be/a", "nome": "ab", "de": "x"}):
            self.assertEqual(self.pedir("POST", "/api/estilos", ruim)[0], 400, ruim)
        (self.raiz / "entrada").mkdir(exist_ok=True); shutil.copy(REPO / "estilos/previas/limpo.mp4", self.raiz / "entrada/ref.mp4")
        s, d, _ = self.pedir("POST", "/api/estilos", {"origem": "ref.mp4", "nome": "Recorte"}); self.assertEqual((s, d["id"]), (201, "recorte"))
        for _ in range(60):
            e = self.pedir("GET", "/api/tudo")[1]["meus_estilos"][0]
            if e["situacao"] not in ("novo", "estudando"):
                break
            time.sleep(.25)
        self.assertEqual((e["situacao"], e["erro"]), ("estudado", "")); self.assertTrue(self.pedir("POST", "/api/abrir", {"oque": "estilo", "id": "recorte", "so_comando": True})[1]["comando"].endswith("'/estilo recorte'"))
        for x in ("../x", "nao-tem", "x;ls"):
            self.assertEqual(self.pedir("POST", "/api/abrir", {"oque": "estilo", "id": x, "so_comando": True})[0], 400)
        self.assertEqual(self.pedir("POST", "/api/estilos/recorte/apagar", {})[0], 200); self.assertEqual(self.pedir("GET", "/api/tudo")[1]["meus_estilos"], [])


if __name__ == "__main__":
    unittest.main()
