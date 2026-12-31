"""Testes do conferidor de redação."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from redacao import conferir

ANTES = "Descubra como nossa solução inteligente transforma o atendimento da sua clínica. O resultado? Mais vendas!"
DEPOIS = "Sua recepcionista sai às seis. O paciente escreve às oito. A gente responde às oito e um, já com os horários de amanhã."


class TestRedacao(unittest.TestCase):
    def tipos(self, t, **k):
        return {a["tipo"] for a in conferir(t, **k)["avisos"]}

    def test_pega_vicios_e_deixa_texto_bom_em_paz(self):
        self.assertLessEqual({"palavra vazia", "pergunta e resposta"}, self.tipos(ANTES))
        self.assertEqual(conferir(DEPOIS, fala=True, segundos=15)["avisos"], [])
        self.assertIn("não é X, é Y", self.tipos("Isso não é sorte, é método."))

    def test_fala(self):
        self.assertTrue(conferir("Custa [CONFIRMAR: preço].", fala=True)["erros"])
        self.assertTrue(conferir("**Oi** gente", fala=True)["erros"])
        self.assertTrue(conferir("palavra " * 200, fala=True, segundos=45)["erros"])
        self.assertIn("número em algarismo", self.tipos("São 40 pães.", fala=True))

    def test_confirmar_em_copy_nao_impede(self):
        r = conferir("Custa [CONFIRMAR: preço].")
        self.assertEqual((r["confirmar"], r["erros"]), (1, []))


class TestVicios(unittest.TestCase):
    def test_trio_contraste_e_tempo_so_da_copy(self):
        r = conferir("# T\n\nmuita palavra fora\n\n## Copy\nAtendimento simples, rápido e eficiente. Você não perde venda no preço. Perde na demora.\n\n## Sobrou\noutra\n")
        self.assertEqual({a["tipo"] for a in r["avisos"]}, {"trio de adjetivos", "não é X, é Y"})
        self.assertEqual((r["palavras"], r["segundos"]), (14, 6))


if __name__ == "__main__":
    unittest.main()
