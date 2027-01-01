"""Várias empresas: pastas separadas, um painel para cada. python3 -m unittest discover -s tests"""
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class Empresas(unittest.TestCase):
    def setUp(self):
        self.casa = Path(tempfile.mkdtemp()).resolve(); (self.casa / "empresa").mkdir()
        shutil.copy(REPO / "equipe" / "modelo" / "perfil.md", self.casa / "empresa" / "perfil.md")
        (self.casa / "config.json").write_text(json.dumps({"avatar_padrao": "segredo", "marca_padrao": "minha", "estilo_reel": "limpo", "ias": {"copy": "claude"}}))
        self.amb = dict(os.environ, AGENCY_RAIZ=str(self.casa), AGENCY_ABRIR="true"); self.proc = None

    def tearDown(self):
        if self.proc:
            self.proc.terminate(); self.proc.wait(); self.proc.stdout.close(); time.sleep(2)
        shutil.rmtree(self.casa)

    def roda(self, *a, onde=REPO, raiz=None):
        amb = dict(self.amb, AGENCY_RAIZ=str(raiz)) if raiz else self.amb
        r = subprocess.run(a, cwd=onde, env=amb, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def nova(self, n):
        return self.roda(sys.executable, "scripts/empresas.py", "nova", n)

    def pedir(self, porta, metodo, caminho, corpo=None):
        h = http.client.HTTPConnection("127.0.0.1", porta, timeout=20)
        h.request(metodo, caminho, None if corpo is None else json.dumps(corpo), {"X-Painel": "1"}); r = h.getresponse(); d = json.loads(r.read()); h.close()
        return r.status, d

    def test_pasta_completa_e_separada(self):
        s, t = self.nova("Clínica Aurora"); self.assertEqual(s, 0, t)
        p = self.casa / "empresas" / "clinica-aurora"
        conf = json.loads((p / "config.json").read_text())
        self.assertEqual((conf["estilo_reel"], conf["ias"], conf["marca_padrao"], conf["avatar_padrao"], conf["comecou"]), ("limpo", {"copy": "claude"}, None, None, False))
        self.assertIn("**Nome:** Clínica Aurora", (p / "empresa" / "perfil.md").read_text()); self.assertIn("Clínica Aurora", (p / "AGENTS.md").read_text())
        for x in ("maquina.py", "equipe/OPERADOR.md", ".claude/commands/instalar.md", "scripts/ia.sh", "estudio/skills/motion-design", "estudio/marcas/exemplo/marca.css"):
            self.assertTrue((p / x).exists(), x)
        for x in ("producoes", "estudio", "estudio/marcas", "estudio/projetos", "empresa"):
            self.assertFalse((p / x).is_symlink(), x)
        for ruim in ("clinica aurora", "", "<>", "Principal", "x" * 61):
            self.assertEqual(self.nova(ruim)[0], 1, ruim)
        # pelo terminal, sem variável nenhuma, a pasta em que se está decide a empresa (aqui dentro do repositório de verdade)
        r = subprocess.run([sys.executable, "-c", "import sys,os,pathlib;sys.path.insert(0,%r);import maquina;R=pathlib.Path(maquina.__file__).resolve().parent\npathlib.Path.cwd=classmethod(lambda c:R/'empresas'/'x'/'estudio');print(maquina.raiz()==R/'empresas'/'x')\npathlib.Path.cwd=classmethod(lambda c:R/'estudio');print(maquina.raiz()==R)" % str(REPO)],
                           env={k: v for k, v in os.environ.items() if k != "AGENCY_RAIZ"}, capture_output=True, text=True)
        self.assertEqual(r.stdout.split(), ["True", "True"], r.stderr)
        # o vídeo criado numa não existe na outra, e o Git dela guarda só o que é dela
        self.assertEqual(self.roda(sys.executable, "maquina.py", "nova", "Vídeo da Aurora", onde=p, raiz=p)[0], 0)
        self.assertEqual(len(list((p / "producoes").glob("*/estado.json"))), 1); self.assertFalse((self.casa / "producoes").exists() and list((self.casa / "producoes").glob("*/estado.json")))
        self.assertEqual(self.roda("bash", "estudio/novo-projeto.sh", "exemplo", "teste", onde=p)[0], 0); self.assertEqual(len([x for x in (p / "estudio" / "projetos").iterdir() if not x.is_symlink()]), 1)
        self.assertEqual(Path(self.roda("git", "rev-parse", "--show-toplevel", onde=p)[1].strip()), p)
        self.roda("git", "add", "-A", onde=p); arqs = self.roda("git", "ls-files", onde=p)[1]
        self.assertIn("empresa/perfil.md", arqs); self.assertIn("producoes/", arqs); self.assertNotIn("maquina.py", arqs); self.assertNotIn("equipe", arqs); self.assertNotIn("marcas/exemplo", arqs)
        # arrumar de novo não toca no que é da empresa e conserta atalho quebrado
        (p / "empresa" / "decisoes.md").write_text("minha decisão"); (p / "equipe").unlink(); self.assertEqual(self.roda(sys.executable, "scripts/empresas.py", "arrumar")[0], 0)
        self.assertEqual((p / "empresa" / "decisoes.md").read_text(), "minha decisão"); self.assertTrue((p / "equipe" / "PROTOCOLO.md").exists())

    def test_ia_abre_na_empresa_certa(self):
        self.nova("Padaria Sol"); p = self.casa / "empresas" / "padaria-sol"; falso = self.casa / "casa" / ".local" / "bin"; falso.mkdir(parents=True)
        for b in ("claude", "codex", "agy"):
            (falso / b).write_text('#!/bin/bash\n[ "$1" = auth ] || [ "$1" = login ] && exit 0\necho "AQUI=$PWD RAIZ=$AGENCY_RAIZ"; printf "<%s>" "$@"; echo\n'); (falso / b).chmod(0o755)
        amb = {k: v for k, v in dict(self.amb, HOME=str(self.casa / "casa")).items() if k != "AGENCY_RAIZ"}
        for ia in ("claude", "chatgpt", "antigravity"):
            r = subprocess.run(["bash", str(p / "scripts" / "ia.sh"), "abrir", ia, "/comecar x y"], env=amb, capture_output=True, text=True); t = r.stdout
            self.assertIn(f"AQUI={p} RAIZ={p}", t, r.stderr); self.assertIn("</comecar x y>", t); self.assertIn(f"<{REPO}/estudio>", t); self.assertNotIn(f"<{REPO}>", t)
            r = subprocess.run(["bash", str(REPO / "scripts" / "ia.sh"), "abrir", ia], env=amb, capture_output=True, text=True); self.assertIn(f"AQUI={REPO} RAIZ=\n", r.stdout); self.assertNotIn("add-dir", r.stdout)

    def test_um_painel_para_cada(self):
        self.proc = subprocess.Popen([sys.executable, str(REPO / "painel" / "servidor.py"), "--porta", "0", "--sem-abrir"], env=self.amb, stdout=subprocess.PIPE, text=True)
        a = int(re.search(r":(\d+)", self.proc.stdout.readline())[1])
        s, d = self.pedir(a, "POST", "/api/empresas", {"nome": "Oficina Norte"}); self.assertEqual(s, 201, d); b = int(d["url"].rsplit(":", 1)[1]); self.assertNotEqual(a, b)
        self.assertEqual(self.pedir(a, "POST", "/api/empresas/abrir", {"id": "oficina-norte"})[1]["url"], d["url"])
        self.assertEqual(self.pedir(b, "POST", "/api/empresas/abrir", {"id": "principal"})[1]["url"], f"http://localhost:{a}")
        for ruim in ("nada", "../x", ""):
            self.assertEqual(self.pedir(a, "POST", "/api/empresas/abrir", {"id": ruim})[0], 400, ruim)
        self.assertEqual(self.pedir(a, "POST", "/api/empresas", {"nome": "oficina norte"})[0], 400)
        v = self.pedir(b, "POST", "/api/videos", {"pedido": "Vídeo só da oficina"})[1]["id"]
        self.assertEqual(self.pedir(a, "GET", f"/api/videos/{v}")[0], 404)
        ta, tb = self.pedir(a, "GET", "/api/tudo")[1], self.pedir(b, "GET", "/api/tudo")[1]
        self.assertEqual((ta["empresa"]["id"], tb["empresa"]), ("principal", {"id": "oficina-norte", "nome": "Oficina Norte"})); self.assertEqual((len(ta["videos"]), len(tb["videos"])), (0, 1))
        self.assertEqual([x["nome"] for x in ta["empresas"]], ["Minha empresa", "Oficina Norte"]); self.assertEqual(tb["marcas"], ["exemplo"])
        c = self.pedir(b, "POST", "/api/abrir", {"oque": "video", "id": v, "so_comando": True})[1]["comando"]; self.assertIn(f"cd {self.casa}/empresas/oficina-norte && bash scripts/ia.sh", c)
        # a copy que espera numa empresa aparece na outra como contador
        e = self.casa / "empresas" / "oficina-norte" / "producoes" / v / "estado.json"; x = json.loads(e.read_text()); x["etapas"]["copy"]["status"] = "aguardando_aprovacao"; e.write_text(json.dumps(x))
        self.assertEqual(self.pedir(a, "GET", "/api/tudo")[1]["empresas"][1]["esperando"], 1)
        # fechou o principal, fecha tudo
        self.proc.terminate(); self.proc.wait(); time.sleep(3)
        with self.assertRaises(OSError):
            self.pedir(b, "GET", "/api/quem")


if __name__ == "__main__":
    unittest.main()
