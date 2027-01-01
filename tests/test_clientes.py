"""Clientes no Google: leitura de arquivos, retirada de dado pessoal e o caminho até o vídeo. Dados inventados."""
import json
import unittest

import test_concorrentes as base

import clientes as g  # noqa: E402  (test_concorrentes põe scripts/ no caminho)

CSV = """Relatório de leads
1 de dez. - 31 de dez. de 2026
Nome do cliente,Telefone,E-mail,Tipo de serviço,Data,Mensagem,Cidade
Marcela Prado,+1 (407) 555-0134,marcela@exemplo.com,Conserto de telhado,2026-12-20,"Oi, aqui é a Marcela Prado. Quanto custa consertar uma goteira? Moro na Rua das Flores, 123. Meu número é 407-555-0134",Orlando
João Teste,407 555 0199,joao@exemplo.com,Conserto de telhado,2026-12-18,"Vocês atendem no sábado? joao@exemplo.com",Orlando
Ana Lima,407 555 0177,ana@exemplo.com,Calha entupida,2026-12-17,,Orlando
Total: 3,,,,,,
"""
PESSOAL = ("Marcela", "Prado", "555", "exemplo.com", "Flores", "João", "Teste", "Ana", "Lima", "Orlando")


class Leitura(unittest.TestCase):
    def test_contatos_sem_dado_pessoal(self):
        tipo, itens = g.fichas(g.ler_arquivo(CSV))
        self.assertEqual(tipo, "contato")
        self.assertEqual([(v["titulo"], v["views"]) for v in itens if v["rede"] == "servico"], [("Conserto de telhado", 2), ("Calha entupida", 1)])
        falas = [v["texto"] for v in itens if v["rede"] == "contato"]
        self.assertEqual(len(falas), 2); self.assertIn("Quanto custa consertar uma goteira?", falas[0]); self.assertIn("atendem no sábado", falas[1])
        for x in PESSOAL:
            self.assertNotIn(x, json.dumps(itens, ensure_ascii=False))

    def test_limpar(self):
        for t, sai in (("Call me at (321) 555-0188 please", "0188"), ("My name is Peter Stone and I need help", "Stone"), ("I live at 4521 West Palm Ave near the park", "4521"), ("CPF 123.456.789-09 ok", "456"),
                       ("case IOE0123456789 pending", "0123"), ("veja https://site.com/maria agora", "site.com"), ("Otimo (Translated by Google) Great", "Great"), ("CEP 01310-100 aqui", "01310")):
            self.assertNotIn(sai, g.limpar(t), t)
        for t in ("Custou 1500 reais e levou 30 dias", "Atendem 24 horas desde 2019?", "Abriu em 2026-12-20 e foi ótimo", "I am Brazilian and need a visa", "São 3 quartos e 2 banheiros"):
            self.assertEqual(g.limpar(t), t)

    def test_cada_fonte_de_avaliacao(self):
        fala, outro = "Explicaram tudo com calma", {"text": None, "rating": 5}
        fontes = ({"body": {"output": {"reviews": [{"author": {"name": "Rui Alves", "url": "https://x.y/1"}, "rating": 4, "date": "2026-12-27T11:47:06Z", "text": fala, "owner_reply": {"text": "Obrigado, Rui"}, "url": "https://www.google.com/maps/reviews/abc"}, outro]}}},
                  {"reviews": [{"reviewer": {"displayName": "Rui Alves"}, "starRating": "FOUR", "comment": fala, "createTime": "2026-12-27T11:47:06Z"}]},
                  {"count": 1, "reviews": [{"id": "1", "reviewerName": "Rui Alves", "starRating": 4, "comment": fala, "dateAdded": "2026-12-27T11:47:06Z", "source": "google"}]},
                  [{"rating": 4, "date": "2026-12-27", "text": fala}])
        for f in fontes:
            tipo, itens = g.fichas(g.ler_arquivo(json.dumps(f)))
            self.assertEqual((tipo, [(v["estrelas"], v["publicado"], v["texto"]) for v in itens]), ("avaliacao", [(4, "2026-12-27", fala)]), f)
            self.assertNotIn("Rui", json.dumps(itens))

    def test_formatos_de_arquivo(self):
        self.assertEqual(len(g.fichas(g.ler_arquivo(g.decodificar(CSV.replace(",", "\t").encode("utf-16"))))[1]), 4)
        self.assertIn("sábado", json.dumps(g.fichas(g.ler_arquivo(g.decodificar(CSV.replace(",", ";").encode("cp1252"))))[1], ensure_ascii=False))
        self.assertEqual(len(g.fichas(g.ler_arquivo("Vocês atendem no sábado?\nQuanto custa a visita?\nOi"))[1]), 2)
        with self.assertRaises(g.Erro):
            g.ler_arquivo("Nome,Telefone,Cidade,Status,Valor\nAna,1,2,3,4\nRui,1,2,3,4\n")
        self.assertEqual(g.ler_arquivo("{quebrado")[0]["texto"], "{quebrado")


class Caminho(base.Painel):
    """Usa o painel de teste das pesquisas; os testes de lá não rodam de novo aqui."""

    def test_do_cliente_ao_video(self):
        for corpo in ({}, {"negocio": "ab"}, {"arquivo": "oi"}, {"negocio": "Loja Teste", "formato": "x"}):
            self.assertEqual(self.pedir("POST", "/api/clientes", corpo)[0], 400, corpo)
        s, d = self.pedir("POST", "/api/clientes", {"negocio": "Telhados Teste, Orlando", "arquivo": CSV}); self.assertEqual(s, 201, d)
        i = d["id"]; url = f"/api/pesquisas/{i}"; d = self.pedir("GET", url)[1]
        self.assertEqual((d["situacao"], d["falta_google"], d["contagem"]), ("lida", True, {"avaliacoes": 0, "contatos": 2, "servicos": 2}))
        p = self.raiz / "pesquisas" / i; gravado = (p / "pesquisa.json").read_text()
        for x in PESSOAL[:-1]:
            self.assertNotIn(x, gravado.replace("Telhados Teste", ""))
        r = self.pedir("POST", "/api/abrir", {"oque": "pesquisa", "id": i, "so_comando": True})[1]; self.assertEqual(r["ia"], "claude"); self.assertIn(f"/clientes {i}", r["comando"])
        for acao in ("coletar", "tirar", "outras"):
            self.assertEqual(self.pedir("POST", f"{url}/{acao}", {"video": "x"})[0], 400, acao)
        self.assertEqual(self.script("concorrentes.py", "coletar", i)[0], 1); self.assertEqual(self.pedir("GET", url)[1]["situacao"], "lida")
        arq = self.raiz / "av.json"; arq.write_text(json.dumps([{"rating": 5, "date": "2026-12-27", "text": "Chegaram na hora e explicaram o preço antes"}, {"rating": 2, "date": "2026-12-01", "text": "Demoraram para responder a mensagem"}]))
        for _ in range(2):  # ler de novo não repete
            self.assertEqual(self.script("clientes.py", "guardar", i, str(arq))[0], 0)
        d = self.pedir("GET", url)[1]; self.assertEqual((d["falta_google"], d["contagem"]), (False, {"avaliacoes": 2, "contatos": 2, "servicos": 2}))
        s, t = self.script("clientes.py", "ver", i); self.assertEqual(s, 0); self.assertIn("serviço pedido por 2 contatos", t); self.assertNotIn("FALTA LER", t)
        servico = next(v["id"] for v in d["videos"] if v["rede"] == "servico"); fala = next(v["id"] for v in d["videos"] if v["rede"] == "contato")
        (p / "analise.md").write_text("## O que mais pedem\n- telhado")
        (p / "ideias.json").write_text(json.dumps([{"titulo": "Quanto custa uma goteira", "gancho": "A goteira é pequena. A conta não.", "porque": "dúvida que se repete", "pedido": "Explicar o que muda o preço.", "referencias": [servico, fala]}]))
        self.assertEqual(self.script("clientes.py", "ideias", i)[0], 0)
        arq.write_text("Mensagem,Serviço\nTem garantia do serviço?,Pintura\n"); self.assertEqual(self.script("clientes.py", "guardar", i, str(arq))[0], 0)
        d = self.pedir("GET", url)[1]; ids = {v["id"] for v in d["videos"]}
        self.assertEqual(d["situacao"], "pronta"); self.assertTrue({servico, fala} <= ids); self.assertNotIn("Calha entupida", [v["titulo"] for v in d["videos"]])  # o que a ideia cita fica
        s, d = self.pedir("POST", url + "/criar", {"ideias": [1]}); self.assertEqual((s, len(d["criados"])), (200, 1), d)
        ref = (self.raiz / "producoes" / d["criados"][0] / "material" / "referencias.md").read_text()
        self.assertIn("goteira", ref); self.assertIn("só com autorização", ref)
        s, t = self.script("clientes.py", "ver", self.pesquisa()); self.assertEqual(s, 1)


for nome in [n for n in dir(base.Painel) if n.startswith("test_")]:
    setattr(Caminho, nome, None)
