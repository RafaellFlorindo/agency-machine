"""Os defeitos que a revisão do Antigravity achou (01/01/2027), um teste para cada."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import test_concorrentes as base

REPO = Path(__file__).resolve().parent.parent
import clientes  # noqa: E402
import concorrentes  # noqa: E402
import maquina  # noqa: E402
import quadro  # noqa: E402


class Textos(unittest.TestCase):
    def test_lista_numerada_na_copy_nao_esconde_dado_em_aberto(self):
        copy = "# Copy\n\n## Ganchos (escolha um)\n1. Um. — recomendo\n2. Dois [CONFIRMAR: outro]\n\n## Copy\nTrês passos:\n1. Ligar.\n2. Pagar [CONFIRMAR: preço].\n3. Ir.\n\n## Chamada para ação\nComente.\n\n## Sobrou\n[CONFIRMAR: nada]\n"
        self.assertEqual(maquina.em_aberto(copy, 1), ["preço"]); self.assertEqual(maquina.em_aberto(copy, 2), ["outro", "preço"])

    def test_ponto_e_virgula_na_mensagem(self):
        t = "Nome,Mensagem,Serviço\nAna Lima,\"Oi; quero orçamento de serviço\",Telhado\nRui Alves,\"Vocês atendem; sábado?\",Calha\n"
        self.assertEqual([x["servico"] for x in clientes.de_tabela(t)], ["Telhado", "Calha"])
        self.assertEqual(len(clientes.de_tabela(t.replace(";", " ").replace(",", ";"))), 2)

    def test_nome_sem_acento_na_mensagem(self):
        for nome, t in (("João Silva", "Oi, aqui e o Joao Silva, quanto custa?"), ("Joao", "Sou o João e quero saber"), ("Conceição", "Conceicao aqui, tem vaga?"), ("", "Meu nome e Carlos Souza, tem vaga?")):
            self.assertNotRegex(clientes.limpar(t, nome), "(?i)jo[aã]o|silva|concei|carlos|souza")
        self.assertEqual(clientes.limpar("Aqui e onde vocês atendem?", "Ana"), "Aqui e onde vocês atendem?")


class Pasta(unittest.TestCase):
    def setUp(self):
        self.r = Path(tempfile.mkdtemp(prefix="revisao-")); self.addCleanup(shutil.rmtree, self.r, True)

    def script(self, *a, **env):
        r = subprocess.run([sys.executable, *(str(REPO / a[0]), *a[1:])], capture_output=True, text=True, env={**os.environ, "AGENCY_RAIZ": str(self.r), **env})
        return r.returncode, r.stdout + r.stderr

    def test_responder_pergunta_na_ultima_linha(self):
        self.script("quadro.py", "novo", "Campanha", "--pedido", "Leia ## Andamento e ## Perguntas ao dono antes")
        p = next((self.r / "trabalhos").iterdir()); arq = p / "trabalho.md"
        self.script("quadro.py", "registrar", p.name, "social-media", "três posts"); t = arq.read_text()
        self.assertIn("> Leia ## Andamento e ## Perguntas ao dono antes\n", t); self.assertGreater(t.index("três posts"), t.index("\n## Andamento"))
        ini, resto = t.split("\n## Perguntas ao dono\n"); dec = resto[resto.index("## Decisões"):]
        for fim in ("", "\n", "\r\n"):
            arq.write_bytes((ini + "\n" + dec.rstrip() + "\n\n## Perguntas ao dono\n- Qual o preço? (social-media)" + fim).encode())
            c, s = self.script("quadro.py", "responder", p.name, "Qual o preço?", "Cem"); self.assertEqual(c, 0, s)
            self.assertEqual(quadro.perguntas(arq.read_text()), []); self.assertEqual(arq.read_text().count("**Dono:** Cem"), 1)

    def test_titulos_parecidos_no_mesmo_dia(self):
        a, b = "Vender um produto para dono de clínica odontológica", "Vender um produto para dono de clínica ortopédica"
        for s, cmd, onde in (("maquina.py", "nova", "producoes"), ("quadro.py", "novo", "trabalhos")):
            self.assertEqual([self.script(s, cmd, x)[0] for x in (a, b, b)], [0, 0, 1], s); self.assertEqual(len(list((self.r / onde).iterdir())), 2)

    def test_arquivo_estragado_e_valores_ruins(self):
        self.script("maquina.py", "nova", "Um vídeo"); p = next((self.r / "producoes").iterdir())
        for v in ("45s", "0", "-3", ""):
            c, s = self.script("maquina.py", "anotar", f"duracao_alvo_s={v}"); self.assertEqual(c, 1); self.assertNotIn("Traceback", s)
        self.script("maquina.py", "escolher", "legenda=sim"); e = json.loads((p / "estado.json").read_text()); e["etapas"]["edicao"]["status"] = "feito"; (p / "estado.json").write_text(json.dumps(e))
        self.assertEqual(self.script("maquina.py", "escolher", "legenda=sim")[0], 0); self.assertEqual(self.script("maquina.py", "escolher", "legenda=nao")[0], 1)
        for ruim in ([], None, {"briefing": "x"}):
            (p / "estado.json").write_text(json.dumps(dict(e, etapas=ruim))); c, s = self.script("quadro.py", "status"); self.assertEqual(c, 0, s); self.assertNotIn("Traceback", s)

    def test_um_so_baixa_o_leitor_de_videos(self):
        vezes = []
        def devagar():
            vezes.append(1); n = len(vezes); time.sleep(.05); self.assertEqual(len(vezes), n); return "x"
        with mock.patch.object(concorrentes, "_ytdlp", devagar):
            ts = [threading.Thread(target=concorrentes.ytdlp) for _ in range(4)]; [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(len(vezes), 4)

    def test_instalar_tudo_segue_depois_de_uma_falha(self):
        """Programas de mentira: o ChatGPT não entra na conta, o resto continua e o fim diz o que faltou."""
        b = self.r / ".local/bin"; b.mkdir(parents=True)
        for nome, corpo in (("claude", '[ "$1 $2" = "mcp get" ] && echo Connected; exit 0'), ("codex", "exit 1"), ("agy", "exit 0"), ("ffmpeg", ""), ("node", "")):
            (b / nome).write_text(f'#!/bin/bash\necho "{nome} $*" >> "$HOME/chamou"\n{corpo}\n'); (b / nome).chmod(0o755)
        s = self.r / "scripts"; s.mkdir(); shutil.copy(REPO / "scripts/ia.sh", s); (s / "preparar.sh").write_text("echo ESTUDIO\n")
        r = subprocess.run(["bash", str(s / "ia.sh"), "tudo", "claude", "chatgpt", "antigravity"], capture_output=True, text=True, env={"HOME": str(self.r), "PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL)
        t = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, t); self.assertIn("Faltou: chatgpt.", t); self.assertIn("Antigravity pronto", t); self.assertIn("ESTUDIO", t); self.assertIn("HeyGen", t); self.assertNotIn("Pode fechar", t)
        (b / "codex").write_text("#!/bin/bash\nexit 0\n"); r = subprocess.run(["bash", str(s / "ia.sh"), "tudo", "claude", "chatgpt"], capture_output=True, text=True, env={"HOME": str(self.r), "PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL)
        self.assertEqual((r.returncode, r.stdout.count("Pode fechar")), (0, 1), r.stdout + r.stderr)


class Tela(base.Painel):
    def test_perfil_apagado_volta_pelo_modelo(self):
        arq = self.raiz / "empresa" / "perfil.md"
        for apaga in (lambda: arq.write_text(""), lambda: shutil.rmtree(arq.parent)):
            apaga(); d = self.pedir("GET", "/api/empresa")[1]
            s, r = self.pedir("POST", "/api/empresa", {"versao": d["versao"], "campos": [{"secao": "Negócio", "nome": "Nome", "valor": "Loja"}]}); self.assertEqual(s, 200, r); self.assertIn("Loja", arq.read_text())

    def test_arquivo_grande_de_contatos(self):
        t = "Mensagem,Serviço\n" + "\n".join(f"Pergunta número {n} sobre o serviço e o preço,Telhado" for n in range(28000)); self.assertGreater(len(t.encode()), 1_500_000)
        self.assertEqual(self.pedir("POST", "/api/clientes", {"arquivo": t})[0], 201)


for nome in [n for n in dir(base.Painel) if n.startswith("test_")]:
    setattr(Tela, nome, None)

if __name__ == "__main__":
    unittest.main()
