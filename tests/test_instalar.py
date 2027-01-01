"""Instalação do zero e versão nova: pasta pessoal vazia, sem nome no Git, a partir de uma cópia local deste repositório."""
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EU = ["-c", "user.name=Teste", "-c", "user.email=teste@exemplo.com"]


class Instalar(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="instala-")).resolve()
        self.addCleanup(shutil.rmtree, self.base, True)
        self.casa = self.base / "casa com espaço"; self.casa.mkdir()
        self.fonte, self.pasta = self.base / "fonte", self.casa / "Agency-Machine"
        lista = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=REPO, capture_output=True, text=True, check=True).stdout.split("\0")
        for x in filter(None, lista):
            de, para = REPO / x, self.fonte / x
            if de.is_symlink() or de.exists():
                para.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(de, para, follow_symlinks=False)
        self.por("producoes/2026-12-01-do-dono/estado.json", "{}")
        self.por("empresa/perfil.md", "- **Nome:** Empresa do Dono\n"); self.por("empresa/segredo.md", "do dono"); self.por("estudio/aprendizado/reacoes.md", "gosto do dono")
        self.git(self.fonte, "init", "-q", "-b", "main"); self.publicar()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("AGENCY_", "GIT_"))}
        self.env.update(HOME=str(self.casa), GIT_CONFIG_NOSYSTEM="1", AGENCY_ORIGEM=str(self.fonte), AGENCY_SEM_ABRIR="1")

    def por(self, arq, t, onde=None):
        p = (onde or self.fonte) / arq; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(t)

    def git(self, onde, *a):
        return subprocess.run(["git", "-C", str(onde), *EU, *a], capture_output=True, text=True, check=True).stdout.strip()

    def publicar(self):
        self.git(self.fonte, "add", "-A"); self.git(self.fonte, "commit", "-q", "-m", "versão")

    def instalar(self, **env):
        r = subprocess.run(["bash"], input=(REPO / "instalar.sh").read_text(), capture_output=True, text=True, env={**self.env, **env}, cwd=self.casa)  # como no curl | bash
        return r.returncode, r.stdout + r.stderr

    def atualizar(self):
        r = subprocess.run(["python3", "scripts/atualizar.py", "agora"], cwd=self.pasta, env=self.env, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_nasce_em_branco_e_so_recebe(self):
        c, t = self.instalar(); self.assertEqual(c, 0, t)
        self.assertEqual([p.name for p in (self.pasta / "producoes").iterdir()], [".gitkeep"])
        self.assertNotIn("Dono", (self.pasta / "empresa/perfil.md").read_text())
        conf = json.loads((self.pasta / "config.json").read_text())
        self.assertEqual((conf["comecou"], conf["avatar_padrao"], conf["ias"]["copy"]), (False, None, "claude"))
        self.assertFalse((self.pasta / "painel/avatares.json").exists())
        self.assertFalse((self.pasta / "empresa/segredo.md").exists()); self.assertNotIn("gosto do dono", (self.pasta / "estudio/aprendizado/reacoes.md").read_text())
        self.assertEqual(self.git(self.pasta, "status", "--porcelain"), "")
        for cmd in (["pull", "--rebase", "--autostash"], ["push", "-q"]):  # o que a esteira roda a cada etapa: falha na hora, sem trazer nem mandar nada
            r = subprocess.run(["git", *cmd], cwd=self.pasta, env=self.env, capture_output=True, timeout=20, stdin=subprocess.DEVNULL); self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.git(self.fonte, "rev-list", "--count", "--all"), "1")
        r = subprocess.run(["python3", "scripts/atualizar.py", "zerar"], cwd=self.pasta, env=self.env, capture_output=True); self.assertEqual(r.returncode, 1)  # nunca duas vezes
        c, t = self.instalar(); self.assertEqual(c, 0, t); self.assertIn("mais nova", t)

    def test_barra_no_fim_e_caminho_ruim(self):
        c, t = self.instalar(AGENCY_PASTA=f"{self.casa}/outra//"); self.assertEqual(c, 0, t); self.assertTrue((self.casa / "outra/painel.command").exists())
        for ruim in ("/", "solta"):
            self.assertEqual(self.instalar(AGENCY_PASTA=ruim)[0], 1)

    def test_recusa_pasta_ocupada_e_origem_errada(self):
        self.por("foto.txt", "minha", self.pasta)
        c, t = self.instalar(); self.assertEqual(c, 1); self.assertIn("outra coisa", t); self.assertEqual((self.pasta / "foto.txt").read_text(), "minha")
        shutil.rmtree(self.pasta); c, t = self.instalar(AGENCY_ORIGEM=str(self.base / "nada")); self.assertEqual(c, 1); self.assertFalse(self.pasta.exists())

    def test_versao_nova_nao_toca_nos_dados(self):
        self.instalar()
        self.por("empresa/perfil.md", "- **Nome:** Minha Loja\n", self.pasta); self.por("producoes/2026-12-02-meu/estado.json", '{"meu": 1}', self.pasta); self.por("producoes/2026-12-02-meu/final.mp4", "video", self.pasta)
        self.por("config.json", '{"comecou": true}', self.pasta); self.por("estudio/marcas/minha/marca.css", "a{}", self.pasta); self.por("rascunho.txt", "solto", self.pasta); self.por("estudio/aprendizado/reacoes.md", "gosto meu", self.pasta); self.por("estudio/aprendizado/reacoes.md", "gosto novo do dono")
        self.por("agentes/novo.md", "novidade"); self.por("config.json", '{"comecou": false, "x": 1}'); self.por("empresa/perfil.md", "- **Nome:** Outro\n"); self.por("producoes/2026-12-05-alheio/estado.json", "{}"); self.por("estudio/marcas/alheia/marca.css", "b{}")
        self.publicar(); c, t = self.atualizar(); self.assertEqual(c, 0, t)
        p = self.pasta; self.assertEqual((p / "agentes/novo.md").read_text(), "novidade"); self.assertIn("Minha Loja", (p / "empresa/perfil.md").read_text()); self.assertEqual((p / "config.json").read_text(), '{"comecou": true}')
        self.assertEqual((p / "producoes/2026-12-02-meu/final.mp4").read_text(), "video"); self.assertEqual((p / "rascunho.txt").read_text(), "solto"); self.assertEqual((p / "estudio/aprendizado/reacoes.md").read_text(), "gosto meu"); self.assertTrue((p / "estudio/marcas/minha/marca.css").exists())
        for x in ("producoes/2026-12-05-alheio", "producoes/2026-12-01-do-dono", "estudio/marcas/alheia"):
            self.assertFalse((p / x).exists(), x)
        self.assertIn("mais nova", self.atualizar()[1])
        self.por("agentes/novo.md", "novidade 2"); self.publicar(); c, t = self.atualizar(); self.assertEqual(c, 0, t); self.assertEqual((p / "agentes/novo.md").read_text(), "novidade 2")

    def test_arquivo_da_maquina_mexido_dos_dois_lados(self):
        self.instalar(); alvo = "agentes/copywriter.md"
        self.por(alvo, "meu prompt", self.pasta); self.por(alvo, "versão nova"); self.publicar()
        c, t = self.atualizar(); self.assertEqual(c, 1); self.assertIn(alvo, t); self.assertEqual((self.pasta / alvo).read_text(), "meu prompt")
        self.git(self.pasta, "commit", "-qam", "meu"); c, t = self.atualizar(); self.assertEqual(c, 1); self.assertIn(alvo, t)
        self.assertEqual((self.pasta / alvo).read_text(), "meu prompt"); self.assertEqual(self.git(self.pasta, "status", "--porcelain"), "")

    def test_botao_do_painel(self):
        self.instalar(); self.por("painel/web/icone.svg", "<svg/>"); self.publicar()
        sem = {k: v for k, v in self.env.items() if k != "AGENCY_SEM_ABRIR"}
        s = subprocess.Popen(["python3", "painel/servidor.py", "--sem-abrir", "--porta", "0"], cwd=self.pasta, env=sem, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True); self.addCleanup(s.stdout.close); self.addCleanup(s.wait); self.addCleanup(s.kill)
        url = "http://127.0.0.1:" + s.stdout.readline().split("localhost:")[1].split()[0]

        def pedir(c, corpo=None):
            r = urllib.request.Request(url + c, data=None if corpo is None else json.dumps(corpo).encode(), headers={"X-Painel": "1", "Content-Type": "application/json"})
            with urllib.request.urlopen(r, timeout=30) as x:
                return x.read().decode()
        fim = time.time() + 15
        while not json.loads(pedir("/api/tudo"))["versao_nova"] and time.time() < fim:
            time.sleep(.2)
        self.assertTrue(json.loads(pedir("/api/tudo"))["versao_nova"])
        loja = json.loads(pedir("/api/empresas", {"nome": "Loja Dois"})); self.assertIn("http", loja["url"])
        self.assertTrue(json.loads(pedir("/api/atualizar", {}))["mudou"]); time.sleep(1.5)
        fim, volta = time.time() + 20, None
        while volta is None and time.time() < fim:
            try:
                volta = pedir("/icone.svg")
            except (urllib.error.URLError, OSError):
                time.sleep(.2)
        self.assertEqual(volta, "<svg/>"); self.assertFalse(json.loads(pedir("/api/tudo"))["versao_nova"]); self.assertIsNone(s.poll())
        vez = json.loads(pedir("/api/quem"))["vez"]; self.assertFalse(json.loads(pedir("/api/atualizar", {}))["mudou"])  # nada novo: não reabre à toa
        self.assertEqual(json.loads(pedir("/api/quem"))["vez"], vez)
        self.assertIn("http", json.loads(pedir("/api/empresas/abrir", {"id": loja["id"]}))["url"])  # o painel da outra empresa volta
        self.assertNotIn("Teste", self.git(self.pasta / "empresas" / loja["id"], "log", "--format=%an"))

    def test_atualizar_pelo_terminal_reabre_o_painel(self):
        self.instalar()
        s = subprocess.Popen(["python3", "painel/servidor.py", "--sem-abrir", "--porta", "4750"], cwd=self.pasta, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True); self.addCleanup(s.stdout.close); self.addCleanup(s.wait); self.addCleanup(s.kill)
        url = "http://127.0.0.1:" + s.stdout.readline().split("localhost:")[1].split()[0] + "/api/quem"
        vez = lambda: json.loads(urllib.request.urlopen(url, timeout=5).read())["vez"]
        antes = vez(); self.por("painel/nova.py", "x = 1"); self.publicar(); c, t = self.instalar(); self.assertEqual(c, 0, t)
        for _ in range(100):  # computador ocupado: o painel pode levar mais que os 15 s que o atualizar.py espera
            try:
                if vez() != antes:
                    break
            except OSError:
                pass
            time.sleep(.2)
        self.assertNotEqual(vez(), antes); self.assertIsNone(s.poll())
        for muda in (False, True):  # nada novo, ou só texto: não reabre nem fica esperando
            if muda:
                self.por("agentes/novo.md", "x"); self.publicar()
            antes, ini = vez(), time.time(); c, t = self.atualizar(); self.assertEqual(c, 0, t); self.assertLess(time.time() - ini, 6); self.assertEqual(vez(), antes)


if __name__ == "__main__":
    unittest.main()
