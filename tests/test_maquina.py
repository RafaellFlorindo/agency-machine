"""Testes da máquina de estado. Rode: python3 -m unittest discover -s tests"""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ_REPO = Path(__file__).resolve().parent.parent

LONGA = "## Copy\nO trecho que vale para todas as perguntas.\n\n## Conferência\n" + "".join(f'- {x}: sim, "O trecho que vale para todas"\n' for x in ("Promessa", "Credibilidade", "Caminho", "Suspense", "Enrolação", "Fim"))

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["AGENCY_RAIZ"] = self.tmp.name
        sys.path.insert(0, str(RAIZ_REPO))
        import maquina
        self.m = importlib.reload(maquina)
        Path(self.tmp.name, "config.json").write_text(json.dumps({"marca_padrao": "htc", "portoes": ["copy"]}))

    def tearDown(self):
        os.environ.pop("AGENCY_RAIZ", None)
        self.tmp.cleanup()

    def rodar(self, *args):
        return self.m.main(list(args))

    def pasta(self):
        return self.m.abertas()[0][0] if self.m.abertas() else self.m.todas()[0][0]

    def estado(self):
        return self.m.ler(self.pasta())

    def escrever(self, nome, texto="conteúdo"):
        p = self.pasta() / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")

    def video(self, nome):
        p = self.pasta() / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"0" * (self.m.MIN_VIDEO + 1))


class TestEsteira(Base):
    def test_nova_cria_estado_com_padroes(self):
        self.assertEqual(self.rodar("nova", "Promoção de Ano Novo — Loja"), 0)
        e = self.estado()
        self.assertTrue(e["id"].endswith("promocao-de-ano-novo-loja"))
        self.assertEqual((e["marca"], e["formato"], e["proporcao"], e["duracao_alvo_s"]), ("htc", "reel", "9:16", 45))
        self.assertEqual(e["portoes"], ["copy"])

    def test_nao_conclui_sem_o_arquivo(self):
        self.rodar("nova", "x")
        self.assertEqual(self.rodar("concluir", "briefing"), 1)
        self.escrever("01-briefing.md", "   ")  # só espaço não vale
        self.assertEqual(self.rodar("concluir", "briefing"), 1)
        self.escrever("01-briefing.md")
        self.assertEqual(self.rodar("concluir", "briefing"), 0)

    def test_ordem_nao_pula(self):
        self.rodar("nova", "x")
        self.escrever("02-copy.md")
        self.assertEqual(self.rodar("concluir", "copy"), 1)

    def test_portao_da_copy_segura_ate_aprovar(self):
        self.rodar("nova", "x")
        self.escrever("01-briefing.md"); self.rodar("concluir", "briefing")
        self.escrever("02-copy.md"); self.assertEqual(self.rodar("concluir", "copy"), 0)
        self.assertEqual(self.estado()["etapas"]["copy"]["status"], "aguardando_aprovacao")
        prox = self.m.proxima(self.pasta(), self.estado())
        self.assertEqual(prox["acao"], "pedir_aprovacao")
        # roteiro não anda antes do ok
        self.escrever("03-roteiro.md"); self.escrever("fala.txt")
        self.assertEqual(self.rodar("concluir", "roteiro"), 1)
        self.assertEqual(self.rodar("aprovar", "copy"), 0)
        self.assertEqual(self.rodar("concluir", "roteiro"), 0)

    def test_reprovar_volta_com_o_pedido_anotado(self):
        self.rodar("nova", "x")
        self.escrever("01-briefing.md"); self.rodar("concluir", "briefing")
        self.escrever("02-copy.md"); self.rodar("concluir", "copy")
        self.assertEqual(self.rodar("reprovar", "copy", "--motivo", "gancho mais direto"), 0)
        prox = self.m.proxima(self.pasta(), self.estado())
        self.assertEqual((prox["acao"], prox["etapa"], prox["correcoes"]), ("executar", "copy", ["gancho mais direto"]))
        self.rodar("concluir", "copy"); self.rodar("aprovar", "copy")
        self.assertNotIn("correcoes", self.estado()["etapas"]["copy"])

    def test_avatar_exige_id_e_video(self):
        self.rodar("nova", "x")
        for etapa, arqs in (("briefing", ["01-briefing.md"]), ("copy", ["02-copy.md"]), ("roteiro", ["03-roteiro.md", "fala.txt"])):
            for a in arqs:
                self.escrever(a)
            self.rodar("concluir", etapa)
            if etapa == "copy":
                self.rodar("aprovar", "copy")
        self.assertEqual(self.rodar("concluir", "avatar"), 1)
        self.rodar("anotar", "heygen_video_id=abc123")
        self.assertEqual(self.rodar("concluir", "avatar"), 1)  # tem id, falta o arquivo
        self.escrever("avatar/avatar.mp4", "<html>erro</html>")  # download quebrado não passa
        self.assertEqual(self.rodar("concluir", "avatar"), 1)
        self.video("avatar/avatar.mp4")
        self.assertEqual(self.rodar("concluir", "avatar"), 0)

    def test_fluxo_inteiro_fecha_a_producao(self):
        self.rodar("nova", "x", "--formato", "longo", "--duracao", "300")
        self.assertEqual(self.estado()["proporcao"], "16:9")
        self.escrever("01-briefing.md"); self.rodar("concluir", "briefing")
        self.escrever("02-copy.md"); self.assertEqual(self.rodar("concluir", "copy"), 1)  # longo pede a conferência
        self.escrever("02-copy.md", LONGA); self.rodar("concluir", "copy"); self.rodar("aprovar", "copy")
        self.escrever("03-roteiro.md"); self.escrever("fala.txt"); self.rodar("concluir", "roteiro")
        self.rodar("anotar", "heygen_video_id=abc"); self.video("avatar/avatar.mp4"); self.rodar("concluir", "avatar")
        self.assertEqual(self.rodar("concluir", "edicao"), 1)
        self.rodar("anotar", "projeto_estudio=estudio/projetos/2027-01-htc-x"); self.video("final.mp4")
        self.assertEqual(self.rodar("concluir", "edicao"), 0)
        self.escrever("06-revisao.md"); self.escrever("07-youtube.md"); self.assertEqual(self.rodar("concluir", "revisao"), 1)  # longo não fecha sem capa
        self.escrever("capa.jpg"); self.assertEqual(self.rodar("concluir", "revisao"), 0)
        self.assertEqual(self.estado()["situacao"], "concluida")
        self.assertEqual(self.rodar("status", "--json"), 0)  # sem produção aberta não quebra

    def test_outra_maquina_avisa_para_rebaixar_o_avatar(self):
        self.rodar("nova", "x")
        self.escrever("01-briefing.md"); self.rodar("concluir", "briefing")
        self.escrever("02-copy.md"); self.rodar("concluir", "copy"); self.rodar("aprovar", "copy")
        self.escrever("03-roteiro.md"); self.escrever("fala.txt"); self.rodar("concluir", "roteiro")
        self.rodar("anotar", "heygen_video_id=abc"); self.video("avatar/avatar.mp4"); self.rodar("concluir", "avatar")
        (self.pasta() / "avatar/avatar.mp4").unlink()  # o .mp4 não viaja pelo Git
        prox = self.m.proxima(self.pasta(), self.estado())
        self.assertEqual(prox["etapa"], "edicao")
        self.assertTrue(any("sem gerar outro" in a for a in prox["avisos"]))

    def test_sem_portoes_segue_direto(self):
        Path(self.tmp.name, "config.json").write_text(json.dumps({"portoes": []}))
        self.rodar("nova", "x")
        self.escrever("01-briefing.md"); self.rodar("concluir", "briefing")
        self.escrever("02-copy.md"); self.rodar("concluir", "copy")
        self.assertEqual(self.estado()["etapas"]["copy"]["status"], "feito")

    def test_anotar_marca_e_formato(self):
        self.rodar("nova", "x")
        self.rodar("anotar", "marca=crew", "formato=longo")
        e = self.estado()
        self.assertEqual((e["marca"], e["proporcao"]), ("crew", "16:9"))
        self.assertEqual(self.rodar("anotar", "formato=quadrado"), 1)

    def ate_copy_aprovada(self):
        self.escrever("01-briefing.md"); self.rodar("concluir", "briefing")
        self.escrever("02-copy.md"); self.rodar("concluir", "copy"); self.rodar("aprovar", "copy")

    def test_escolhas_tem_padrao_e_mudam(self):
        self.rodar("nova", "x")
        e = self.m.escolhas(self.estado())
        self.assertEqual((e["estilo"], e["legenda"]), ("palco3d", False))
        self.assertEqual(self.rodar("escolher", "estilo=limpo", "avatar_id=a1", "voice_id=v1", "gancho=2"), 0)
        e = self.m.escolhas(self.estado())
        self.assertEqual((e["estilo"], e["legenda"], e["avatar_id"], e["gancho"]), ("limpo", True, "a1", 2))
        self.rodar("escolher", "legenda=nao")
        self.assertFalse(self.m.escolhas(self.estado())["legenda"])
        for ruim in ("estilo=outro", "cor=azul", "gancho=9", "legenda=talvez"):
            self.assertEqual(self.rodar("escolher", ruim), 1)

    def test_estilo_de_reel_nao_entra_no_longo(self):
        self.rodar("nova", "x", "--formato", "longo")
        self.assertEqual(self.rodar("escolher", "estilo=limpo"), 1)
        self.rodar("anotar", "formato=reel"); self.assertEqual(self.rodar("escolher", "estilo=limpo"), 0)
        self.rodar("anotar", "formato=longo")
        self.assertEqual(self.m.escolhas(self.estado())["estilo"], "palco3d")

    def test_avatar_trava_depois_de_gerado(self):
        self.rodar("nova", "x"); self.rodar("escolher", "avatar_id=a1")
        self.rodar("anotar", "heygen_video_id=v")
        self.assertEqual(self.rodar("escolher", "avatar_id=a2"), 1)
        self.assertEqual(self.rodar("escolher", "avatar_id=a1", "estilo=limpo"), 0)  # repetir o mesmo não é troca

    def test_confirmar_em_aberto_trava_o_roteiro(self):
        self.rodar("nova", "x"); self.ate_copy_aprovada()
        self.escrever("03-roteiro.md"); self.escrever("fala.txt", "Custa [CONFIRMAR: preço] por mês.")
        self.assertEqual(self.rodar("concluir", "roteiro"), 1)
        self.escrever("fala.txt", "Custa cem reais por mês."); self.assertEqual(self.rodar("concluir", "roteiro"), 0)

    def test_titulo_repetido_no_mesmo_dia_recusa(self):
        self.assertEqual(self.rodar("nova", "x"), 0)
        self.assertEqual(self.rodar("nova", "x"), 1)


class QuemFaz(unittest.TestCase):
    """Copy e roteiro trocam de IA; HeyGen e edição não saem do Claude nem se outra IA tentar."""

    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.raiz)
        (self.raiz / "config.json").write_text('{"ia": "chatgpt"}')

    def m(self, *a, ia=None):
        amb = {k: v for k, v in os.environ.items() if k != "AGENCY_IA"}
        amb.update(AGENCY_RAIZ=str(self.raiz), **({"AGENCY_IA": ia} if ia else {}))
        r = subprocess.run([sys.executable, str(RAIZ_REPO / "maquina.py"), *a], env=amb, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_so_a_dona_conclui(self):
        self.m("nova", "Y", "--formato", "longo"); p = next((self.raiz / "producoes").glob("*"))
        self.assertEqual(self.m("escolher", "ia_edicao=chatgpt")[0], 1); self.assertEqual(self.m("escolher", "ia_roteiro=claude")[0], 0)
        for a in ("01-briefing.md", "02-copy.md", "03-roteiro.md", "fala.txt", "06-revisao.md"):
            (p / a).write_text("x")
        (p / "02-copy.md").write_text(LONGA)
        self.assertEqual(self.m("concluir", "briefing", ia="claude")[0], 1)   # config antigo: tudo com o ChatGPT
        for e in ("concluir briefing", "concluir copy", "aprovar copy"):
            self.assertEqual(self.m(*e.split(), ia="chatgpt")[0], 0, e)
        prox = json.loads(self.m("status", "--json", ia="chatgpt")[1])["proxima"]
        self.assertEqual((prox["acao"], prox["ia"]), ("passar", "claude"))
        self.assertEqual(self.m("concluir", "roteiro")[0], 0)
        self.assertEqual(self.m("anotar", "heygen_video_id=1", ia="antigravity")[0], 1)
        self.assertEqual(self.m("anotar", "heygen_video_id=1", "projeto_estudio=x", ia="claude")[0], 0)
        for v in ("avatar/avatar.mp4", "final.mp4"):
            (p / v).write_bytes(b"0" * 60000)
        self.assertEqual([self.m("concluir", e, ia="claude")[0] for e in ("avatar", "edicao")], [0, 0])
        c, s = self.m("concluir", "revisao", ia="claude"); self.assertEqual(c, 1); self.assertIn("07-youtube.md", s)
        (p / "07-youtube.md").write_text("## Título"); self.assertIn("capa.jpg", self.m("concluir", "revisao", ia="claude")[1])
        (p / "capa.jpg").write_bytes(b"x"); self.assertEqual(self.m("concluir", "revisao", ia="claude")[0], 0)


class Partes(unittest.TestCase):
    def test_divide_entre_paragrafos_e_nao_perde_nada(self):
        sys.path.insert(0, str(RAIZ_REPO / "scripts")); import partes
        fala = "\n\n".join(f"Parágrafo {i}. " + "palavra " * 60 for i in range(25))
        ps = partes.dividir(fala)
        self.assertTrue(all(len(p) <= partes.LIMITE for p in ps)); self.assertEqual(len(ps), 3)
        self.assertEqual("\n\n".join(ps).split(), fala.split()); self.assertGreater(min(map(len, ps)), .6 * max(map(len, ps)))
        self.assertEqual(partes.dividir("curta"), ["curta"])
        with self.assertRaises(SystemExit):
            partes.dividir("x" * 6000)


if __name__ == "__main__":
    unittest.main()
