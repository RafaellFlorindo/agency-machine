"""Concorrentes e capa, sem internet: yt-dlp e IA de imagem de mentira. python3 -m unittest discover -s tests"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import http.client
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import concorrentes as c  # noqa: E402

# 12 vídeos normais (1000) e três que passaram: 9×, 5× e 300× (anúncio)
FALSO = '''#!/usr/bin/env python3
import json, sys, pathlib
url = sys.argv[-1]; aqui = pathlib.Path(__file__).parent
if "results?search_query" in url:
    t = ["Atendimento no WhatsApp que vende", "Receita de bolo", "WhatsApp para atender melhor", "Atendimento no WhatsApp: erros"]
    print(json.dumps({"entries": [{"id": f"busca{n:06d}", "title": x, "view_count": [50000, 900000, 8000, 300][n], "duration": 400, "uploader_id": ["@canal", "@bolo", "@vazio", "@canal"][n], "channel": "C"} for n, x in enumerate(t)]}))
elif "--flat-playlist" in sys.argv:
    v = [1000 + n for n in range(12)] + [9000, 5000, 300000]
    print(json.dumps({"channel": "Canal Teste", "entries": [{"id": f"video{n:06d}", "title": f"Vídeo {n}", "view_count": x, "duration": 400} for n, x in enumerate(v)]}) if "vazio" not in url else "")
else:
    (aqui / "fala.json3").write_text(json.dumps({"events": [{"segs": [{"utf8": "quando o cliente chama e ninguem responde ele compra do vizinho na mesma hora"}]}]}))
    print(json.dumps({"upload_date": "20261201", "duration": 400, "language": "pt", "automatic_captions": {"pt-orig": [{"ext": "json3", "url": (aqui / "fala.json3").as_uri()}]}}))
'''
IMAGEM = '''#!/usr/bin/env python3
import re, subprocess, sys
if {falha}: sys.exit("quota exceeded")
n = re.search(r"capa_[0-9a-f]+", sys.argv[-1])[0]
subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=teal:s=640x360", "-frames:v", "1", n + ".png"], check=True)
'''
CHROME = Path("/Applications/Google Chrome.app").exists() or os.environ.get("CHROME")


class Textos(unittest.TestCase):
    def test_perfis(self):
        self.assertEqual(c.perfil("https://www.youtube.com/@canal/videos?x=1")["url"], "https://www.youtube.com/@canal")
        self.assertEqual(c.perfil("instagram.com/loja.oficial/?hl=pt")["conta"], "loja.oficial")
        self.assertEqual(c.perfil("@canal")["rede"], "youtube")
        for ruim in ("https://www.instagram.com/reel/Dha9/", "https://youtu.be/abc", "https://site.com/@x", "--exec=ls", "@a;ls"):
            with self.assertRaises(c.Erro, msg=ruim):
                c.perfil(ruim)

    def test_reels_do_vidiq(self):
        t = '## @x — 2 reels\n\n### Dha9fHXAW2Y — 48.2K plays, 311 likes, 21 comments, 69s, posted 2026-12-26\nhttps://www.instagram.com/reel/Dha9fHXAW2Y/\n> "Linha um\n\nLinha dois"\n\n### DO1uiR1kisH — 950 plays, 2 likes, 79s, posted 2025-09-20\n'
        r = c.ler_reels(t, "x")
        self.assertEqual([(v["id"], v["views"], v["duracao"], v["publicado"]) for v in r], [("Dha9fHXAW2Y", 48200, 69, "2026-12-26"), ("DO1uiR1kisH", 950, 79, "2025-09-20")])
        self.assertEqual(r[0]["titulo"], "Linha um Linha dois")

    def test_shorts_da_pagina(self):
        d = {"a": [{"shortsLockupViewModel": {"entityId": "shorts-shelf-item-abcdefghijk", "overlayMetadata": {"secondaryText": {"content": "1.2M views"}}}}]}
        self.assertEqual(c.views_dos_shorts(f"<script>var ytInitialData = {json.dumps(d)};</script>"), {"abcdefghijk": 1_200_000})

    def test_assunto(self):
        r = c.palavras_do("Como vender mais pelo WhatsApp"); self.assertEqual(r, ["vend", "whatsa"])
        self.assertEqual([c.do_assunto(t, r) for t in ("Venda no WhatsApp", "3 vendas por dia", "Receita de bolo")], [1, .5, 0])
        self.assertEqual([c.views_br(x) for x in ("138 mil visualizações · há 10 meses", "1,2 mi de visualizações", "1.234 visualizações", "há 2 dias")], [138000, 1_200_000, 1234, None])
        self.assertEqual([c.cabe("há 10 meses", "ano"), c.cabe("há 2 anos", "ano"), c.cabe("há 1 mês", "mes"), c.cabe("há 3 semanas", "mes"), c.cabe("há 9 anos", "sempre")], [True, False, False, True, True])
        self.assertEqual((c.filtro(1, 5, 3, 3), c.filtro(9)), ("CAMSBggFEAEYAw%3D%3D", "EgIQCQ%3D%3D"))
        pagina = {"a": [{"shortsLockupViewModel": {"entityId": "shorts-shelf-item-abcdefghijk", "overlayMetadata": {"primaryText": {"content": "Oi"}, "secondRow": {"metadataParts": [{"text": {"content": "26 mil visualizações · há 3 anos"}}]}}}},
                        {"continuationItemRenderer": {"continuationEndpoint": {"continuationCommand": {"token": "prox"}}}}]}
        achados, chave = c.shorts_da_busca(pagina); self.assertEqual((achados[0]["id"], achados[0]["views"], chave), ("abcdefghijk", 26000, "prox"))

    def test_lista_do_assunto(self):
        v = lambda i, rede, conta, views, **k: dict({"id": i, "rede": rede, "conta": conta, "views": views, "nota": 5, "tema": 1}, **k)
        lidos = [v("t1", "tiktok", "@a", 9_000_000), v("t2", "tiktok", "@b", 8_000_000), v("y1", "youtube", "@c", 50_000), v("y2", "youtube", "@c", 40_000), v("y3", "youtube", "@c", 30_000), v("i1", "instagram", "@d", 700_000, nota=None), v("p", "tiktok", "@e", 57_000_000, publi=True), v("x", "youtube", "@f", 90_000)]
        r = c.melhores({"modo": "assunto", "perfis": [], "quantos": 10, "fora": ["x"]}, lidos)
        self.assertEqual({x["id"] for x in r[:3]}, {"t1", "y1", "i1"}); self.assertEqual(r[-1]["id"], "p"); self.assertEqual({x["id"] for x in r}, {"t1", "t2", "y1", "y2", "i1", "p"})

    def test_frase_repetida(self):
        ref = "quando o cliente chama e ninguém responde ele compra do vizinho"
        self.assertEqual(c.repetidas("Olha: quando o cliente chama e ninguem responde, perdeu.", ref), ["quando o cliente chama e ninguem responde"])
        self.assertEqual(c.repetidas("O cliente chamou às nove e você respondeu às três.", ref), [])


class Painel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raiz = Path(tempfile.mkdtemp()).resolve(); (cls.raiz / "empresa").mkdir(); (cls.raiz / "config.json").write_text("{}")
        for nome, t in (("yt", FALSO), ("agy", IMAGEM.format(falha=False)), ("codex", IMAGEM.format(falha=True))):
            (cls.raiz / nome).write_text(t); (cls.raiz / nome).chmod(0o755)
        cls.amb = dict(os.environ, AGENCY_RAIZ=str(cls.raiz), AGENCY_YTDLP=str(cls.raiz / "yt"), AGENCY_AGY=str(cls.raiz / "agy"), AGENCY_CODEX=str(cls.raiz / "codex"), AGENCY_ABRIR="true")
        cls.proc = subprocess.Popen([sys.executable, str(REPO / "painel" / "servidor.py"), "--porta", "0", "--sem-abrir"], env=cls.amb, stdout=subprocess.PIPE, text=True)
        cls.porta = int(re.search(r":(\d+)", cls.proc.stdout.readline())[1])

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); cls.proc.wait(); cls.proc.stdout.close(); shutil.rmtree(cls.raiz)

    def pedir(self, metodo, caminho, corpo=None):
        h = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=20)
        h.request(metodo, caminho, None if corpo is None else json.dumps(corpo), {"X-Painel": "1"})
        r = h.getresponse(); d = r.read(); h.close()
        return r.status, json.loads(d) if r.getheader("Content-Type", "").startswith("application/json") else d

    def ate(self, caminho, f, limite=45):
        fim = time.time() + limite
        while time.time() < fim:
            d = self.pedir("GET", caminho)[1]
            if f(d):
                return d
            time.sleep(.3)
        self.fail(f"não terminou: {d}")

    def script(self, *a):
        r = subprocess.run([sys.executable, str(REPO / "scripts" / a[0]), *a[1:]], env=self.amb, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def pesquisa(self, **k):
        s, d = self.pedir("POST", "/api/pesquisas", dict({"perfis": ["@canal"], "formato": "longo", "quantos": 10}, **k))
        self.assertEqual(s, 201, d)
        return d["id"]

    def test_da_pesquisa_ao_video(self):
        i = self.pesquisa(); url = f"/api/pesquisas/{i}"
        d = self.ate(url, lambda d: d["situacao"] == "lida")
        self.assertEqual([(v["id"], v["anuncio"]) for v in d["videos"]], [("video000012", False), ("video000013", False), ("video000014", True)])
        self.assertTrue(all(v["fala"] for v in d["videos"]))
        self.assertEqual(self.pedir("POST", url + "/criar", {"ideias": [1]})[0], 400)
        p = self.raiz / "pesquisas" / i; (p / "analise.md").write_text("## O que se repete\n- demora")
        ideia = {"titulo": "Cliente não espera", "gancho": "Ele já comprou.", "porque": "dor do dia a dia", "pedido": "Mostrar que demora perde venda.", "referencias": ["video000012"]}
        (p / "ideias.json").write_text(json.dumps([dict(ideia, referencias=["outro"])])); self.assertEqual(self.script("concorrentes.py", "ideias", i)[0], 1)
        (p / "ideias.json").write_text(json.dumps([ideia, dict(ideia, titulo="Outra ideia")])); self.assertEqual(self.script("concorrentes.py", "ideias", i)[0], 0)
        s, d = self.pedir("POST", url + "/criar", {"ideias": [1]}); self.assertEqual((s, len(d["criados"])), (200, 1), d)
        v = self.pedir("GET", "/api/videos/" + d["criados"][0])[1]
        self.assertEqual((v["formato"], v["dados"]["pesquisa"], v["referencias"], v["duracao"]), ("longo", i, True, 480)); self.assertIn("Ele já comprou.", v["pedido"])
        self.assertEqual(self.pedir("POST", url + "/criar", {"ideias": [1]})[1]["criados"], [])  # a mesma ideia não vira dois vídeos
        prod = self.raiz / "producoes" / v["id"]; self.assertIn("compra do vizinho", (prod / "material" / "referencias.md").read_text())
        (prod / "02-copy.md").write_text("# C\n\n## Copy\nQuando o cliente chama e ninguém responde, ele some.\n"); self.assertEqual(self.script("concorrentes.py", "conferir", v["id"])[0], 1)
        (prod / "02-copy.md").write_text("# C\n\n## Copy\nDemorou, perdeu.\n"); self.assertEqual(self.script("concorrentes.py", "conferir", v["id"])[0], 0)
        self.assertIn(i, [x["id"] for x in self.pedir("GET", "/api/tudo")[1]["pesquisas"]])

    def test_instagram_fica_com_o_claude(self):
        self.pedir("POST", "/api/config", {"ias": {"pesquisa": "chatgpt"}})
        i = self.pesquisa(perfis=["https://www.instagram.com/loja/"], formato="reel")
        d = self.ate(f"/api/pesquisas/{i}", lambda d: d["situacao"] == "lida"); self.assertEqual(d["falta_vidiq"], ["loja"])
        abre = lambda: self.pedir("POST", "/api/abrir", {"oque": "pesquisa", "id": i})[1]
        self.assertEqual(abre()["ia"], "claude")
        arq = self.raiz / "reels.md"; arq.write_text("".join(f"### reel{n:07d} — {v} plays, 1 likes, 30s, posted 2026-12-0{n + 1}\n> \"oi {n}\"\n\n" for n, v in enumerate([1000, 1100, 1200, 900, 8000, 1000])))
        s, t = self.script("concorrentes.py", "instagram", i, "loja", str(arq)); self.assertEqual(s, 0, t)
        d = self.pedir("GET", f"/api/pesquisas/{i}")[1]; self.assertEqual(([v["id"] for v in d["videos"]], d["falta_vidiq"]), (["reel0000004"], []))
        self.assertEqual(abre()["ia"], "chatgpt"); self.pedir("POST", "/api/config", {"ias": {"pesquisa": "claude"}})

    def test_virais_de_um_assunto(self):
        i = self.pesquisa(perfis=[], tema="Atendimento no WhatsApp", periodo="ano"); url = f"/api/pesquisas/{i}"
        d = self.ate(url, lambda d: d["situacao"] == "lida")
        self.assertEqual((d["modo"], [(v["id"], v.get("nota") is None) for v in d["videos"]], d["falta_vidiq"]), ("assunto", [("busca000000", False), ("busca000002", True)], [])); self.assertIn("Só 2 vídeos", d["avisos"][0])
        self.assertEqual(self.pedir("POST", url + "/outras", {})[0], 400)  # vídeo longo não tem Instagram
        self.assertEqual(self.pedir("POST", url + "/tirar", {"video": "--x"})[0], 400)
        s, x = self.pedir("POST", url + "/tirar", {"video": "busca000002"}); self.assertEqual(s, 200, x)
        self.assertEqual(len(self.ate(url, lambda d: d["situacao"] == "lida" and len(d["videos"]) == 1)["videos"]), 1)

    def test_ideia_pronta_sobrevive_a_outra_busca(self):
        i = subprocess.run([sys.executable, str(REPO / "scripts" / "concorrentes.py"), "nova", "--tema", "Atendimento no WhatsApp"], env=self.amb, capture_output=True, text=True).stdout.split("pesquisas/")[1].strip(); url = f"/api/pesquisas/{i}"
        bloco = lambda n, views: f'**@c{n}** — "WhatsApp {n}"\n   {views} views (9.0x their median of 1K) · posted 2026-10-10\n   https://www.instagram.com/reel/reel{n:07d}\n\n'
        arq = self.raiz / "o.md"; arq.write_text(bloco(0, "2K")); self.assertEqual(self.script("concorrentes.py", "outras", i, str(arq))[0], 0)
        p = self.raiz / "pesquisas" / i; (p / "analise.md").write_text("## x"); (p / "ideias.json").write_text(json.dumps([{"titulo": "Uma ideia", "gancho": "g", "porque": "p", "pedido": "Um pedido completo.", "referencias": ["reel0000000"]}])); self.assertEqual(self.script("concorrentes.py", "ideias", i)[0], 0)
        self.assertEqual(self.pedir("POST", url + "/outras", {})[1]["falta_vidiq"], ["Instagram", "TikTok"])
        arq.write_text("".join(bloco(n, f"{n}M") for n in range(1, 13))); s, t = self.script("concorrentes.py", "outras", i, str(arq)); self.assertEqual(s, 0, t)
        d = self.pedir("GET", url)[1]; self.assertIn("reel0000000", [v["id"] for v in d["videos"]]); self.assertEqual((d["situacao"], len(d["videos"])), ("pronta", 11))
        outro = next(v["id"] for v in d["videos"] if v["id"] != "reel0000000"); self.assertEqual(self.pedir("POST", url + "/tirar", {"video": outro})[1]["situacao"], "coletando"); self.assertEqual(self.pedir("POST", url + "/tirar", {"video": outro})[0], 409)
        self.ate(url, lambda d: d["situacao"] == "pronta" and outro not in [v["id"] for v in d["videos"]])
        s, d = self.pedir("POST", url + "/criar", {"ideias": [1]}); self.assertEqual((s, len(d["criados"])), (200, 1), d); self.assertEqual(self.script("concorrentes.py", "ideias", i)[0], 0)

    def test_assunto_no_instagram_e_no_tiktok(self):
        r = subprocess.run([sys.executable, str(REPO / "scripts" / "concorrentes.py"), "nova", "--tema", "Atendimento no WhatsApp", "--outras"], env=self.amb, capture_output=True, text=True); i = r.stdout.split("pesquisas/")[1].strip()
        arq = self.raiz / "outras.md"; arq.write_text('## Instagram\n\n**@loja.boa** — "Responda\n\nrápido"\n   1.4M views (172.0x their median of 8K) · 1.5M followers · posted 2026-10-10\n   https://www.instagram.com/reel/DeUkip3zZcz\n   **reel_concept**: Two owners talk.\n\n## TikTok\n\n**@padaria** — "Cobrar #publi"\n   7.6M views (7.7x their median of 982K) · 26s · posted 2026-11-30\n   https://www.tiktok.com/@padaria/video/7714048031720508693\n')
        self.assertIn("FALTA BUSCAR", self.script("concorrentes.py", "ver", i)[1]); self.assertEqual(self.pedir("POST", "/api/abrir", {"oque": "pesquisa", "id": i})[1]["ia"], "claude")
        s, t = self.script("concorrentes.py", "outras", i, str(arq)); self.assertEqual(s, 0, t)
        d = self.pedir("GET", f"/api/pesquisas/{i}")[1]; self.assertEqual(d["falta_vidiq"], [])
        self.assertEqual([(v["id"], v["rede"], v["titulo"], v["anuncio"]) for v in d["videos"]], [("DeUkip3zZcz", "instagram", "Responda rápido", False), ("7714048031720508693", "tiktok", "Cobrar #publi", True)])

    def test_recusas(self):
        for ruim in ({"perfis": []}, {"perfis": ["nada"]}, {"quantos": 15}, {"perfis": ["@a1", "@b2", "@c3", "@d4", "@e5", "@f6"]}, {"perfis": ["https://www.instagram.com/loja"]}, {"perfis": "x"}, {"perfis": [], "tema": "como para"}, {"perfis": [], "tema": "venda no zap", "periodo": "dia"}, {"perfis": [], "tema": "venda no zap", "outras": True}):
            self.assertEqual(self.pedir("POST", "/api/pesquisas", dict({"perfis": ["@canal"], "formato": "longo", "quantos": 10}, **ruim))[0], 400, ruim)
        for x in ("/api/pesquisas/2026-01-01-nada", "/midia/pesquisa/2026-01-01-nada/..%2f..%2fx.jpg", "/midia/capa/2026-01-01-x/1.jpg"):
            self.assertIn(self.pedir("GET", x)[0], (400, 404), x)
        i = self.pesquisa(perfis=["@vazio"]); self.assertIn("vazio", self.ate(f"/api/pesquisas/{i}", lambda d: d["situacao"] == "parou")["erro"])
        arq = self.raiz / "pesquisas" / i / "pesquisa.json"; d = json.loads(arq.read_text()); d.update(situacao="coletando", pid=999999); arq.write_text(json.dumps(d))
        self.assertEqual(self.pedir("GET", f"/api/pesquisas/{i}")[1]["situacao"], "parou")  # processo morto não deixa a tela esperando

    @unittest.skipUnless(CHROME and shutil.which("ffmpeg"), "sem Chrome ou ffmpeg")
    def test_capa(self):
        i = self.pedir("POST", "/api/videos", {"pedido": "Vídeo que precisa de capa", "formato": "longo"})[1]["id"]; url = f"/api/videos/{i}"
        self.assertEqual(self.pedir("POST", url + "/capa", {"ia": "claude", "texto": "x"})[0], 400)
        for n in (1, 2):
            s, d = self.pedir("POST", url + "/capa", {"texto": "--sem-ia <b>É já</b>"}); self.assertEqual(s, 200, d); self.assertEqual(d["capas"]["gerando"]["ia"], "antigravity")
            self.assertEqual(self.pedir("POST", url + "/capa", {"texto": "x"})[0], 409)
            c2 = self.ate(url, lambda d: not d["capas"]["gerando"])["capas"]; self.assertEqual((len(c2["opcoes"]), c2["escolhida"], c2["erro"]), (n, 1, ""))
        foto = self.raiz / "producoes" / i / "capa.jpg"
        self.assertEqual(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(foto)], capture_output=True, text=True).stdout.strip(), "1280,720")
        self.assertEqual(self.pedir("POST", url + "/usarcapa", {"n": 2})[1]["capas"]["escolhida"], 2); self.assertEqual(self.pedir("POST", url + "/usarcapa", {"n": 9})[0], 400)
        self.pedir("POST", url + "/capa", {"ia": "chatgpt", "texto": "oi"}); self.assertIn("ChatGPT não devolveu", self.ate(url, lambda d: not d["capas"]["gerando"])["capas"]["erro"])
        self.assertEqual(self.pedir("GET", f"/midia/capa/{i}/1.jpg")[1][:2], b"\xff\xd8")


if __name__ == "__main__":
    unittest.main()
