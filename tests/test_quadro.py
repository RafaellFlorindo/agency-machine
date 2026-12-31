"""Testes do quadro da equipe. Rode: python3 -m unittest discover -s tests"""
import importlib, io, json, os, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path

RAIZ_REPO = Path(__file__).resolve().parent.parent


class TestQuadro(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["AGENCY_RAIZ"] = self.tmp.name
        sys.path.insert(0, str(RAIZ_REPO))
        import quadro
        self.q = importlib.reload(quadro)

    def tearDown(self):
        os.environ.pop("AGENCY_RAIZ", None)
        self.tmp.cleanup()

    def rodar(self, *a):
        b = io.StringIO()
        with redirect_stdout(b):
            cod = self.q.main(list(a))
        return cod, b.getvalue()

    def pasta(self):
        return next(Path(self.tmp.name, "trabalhos").iterdir())

    def test_novo_registrar_e_ver(self):
        self.assertEqual(self.rodar("novo", "Campanha de Dia das Mães", "--area", "aquisicao", "--pedido", "quero vender o plano X")[0], 0)
        p = self.pasta()
        self.assertTrue(p.name.endswith("campanha-de-dia-das-maes"))
        (p / "anuncios.md").write_text("x")
        self.assertEqual(self.rodar("registrar", "dia-das-maes", "copywriter-de-anuncios", "6 variações em 3 ângulos", "--arquivo", "anuncios.md")[0], 0)
        self.assertEqual(self.rodar("registrar", "dia-das-maes", "gestor-de-trafego", "plano de mídia")[0], 0)
        txt = (p / "trabalho.md").read_text()
        self.assertIn("> quero vender o plano X", txt)
        self.assertLess(txt.index("copywriter-de-anuncios"), txt.index("gestor-de-trafego"))   # ordem em que aconteceu
        self.assertLess(txt.index("gestor-de-trafego"), txt.index("## Decisões deste trabalho"))  # dentro do Andamento

    def test_pergunta_vai_para_a_secao_e_aparece_no_status(self):
        self.rodar("novo", "x")
        self.rodar("perguntar", "x", "atendente-comercial", "Quais bairros atendemos?")
        self.rodar("registrar", "x", "atendente-comercial", "roteiro")
        txt = (self.pasta() / "trabalho.md").read_text()
        self.assertLess(txt.index("** · roteiro"), txt.index("## Perguntas ao dono"))
        self.assertLess(txt.index("Quais bairros"), txt.index("## Decisões deste trabalho"))
        self.assertIn("Quais bairros", self.rodar("status")[1])

    def test_registrar_recusa_arquivo_que_nao_existe(self):
        self.rodar("novo", "x")
        self.assertEqual(self.rodar("registrar", "x", "social-media", "posts", "--arquivo", "fila.md")[0], 1)

    def test_esperando_dono_exige_o_motivo_e_aparece_no_topo(self):
        self.rodar("novo", "Oferta nova"); self.rodar("novo", "Calendário de janeiro")
        self.assertEqual(self.rodar("marcar", "oferta", "esperando_dono")[0], 1)
        self.assertEqual(self.rodar("marcar", "oferta", "esperando_dono", "--espera", "aprovar o preço de R$ 497")[0], 0)
        cod, saida = self.rodar("status")
        self.assertIn("ESPERANDO VOCÊ", saida); self.assertIn("aprovar o preço de R$ 497", saida)
        self.assertLess(saida.index("ESPERANDO VOCÊ"), saida.index("EM ANDAMENTO"))

    def test_concluido_sai_do_quadro_e_volta_com_tudo(self):
        self.rodar("novo", "x"); self.rodar("marcar", "x", "concluido")
        self.assertIn("Nada em aberto", self.rodar("status")[1])
        self.assertIn("ENCERRADOS", self.rodar("status", "--tudo")[1])

    def test_id_ambiguo_e_inexistente(self):
        self.rodar("novo", "campanha a"); self.rodar("novo", "campanha b")
        self.assertEqual(self.rodar("marcar", "campanha", "concluido")[0], 1)
        self.assertEqual(self.rodar("marcar", "nada", "concluido")[0], 1)

    def test_quadro_mostra_video_esperando_aprovacao(self):
        p = Path(self.tmp.name, "producoes", "2027-01-02-reel"); p.mkdir(parents=True)
        (p / "estado.json").write_text(json.dumps({"id": "2027-01-02-reel", "titulo": "Reel", "situacao": "em_andamento",
            "etapas": {"briefing": {"status": "feito"}, "copy": {"status": "aguardando_aprovacao"}, "roteiro": {"status": "pendente"}}}))
        cod, saida = self.rodar("status", "--json")
        v = json.loads(saida)["videos"][0]
        self.assertEqual((v["etapa"], v["espera"]), ("copy", "aprovar copy"))
        self.assertIn("aprovar copy", self.rodar("status")[1])


if __name__ == "__main__":
    unittest.main()
