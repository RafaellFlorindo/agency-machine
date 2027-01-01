"""O que acontece com o vídeo pronto: ajustes, estilo copiado, cortes, resultados, limpeza e a conferência do roteiro longo."""
import contextlib
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "scripts")]
MODULOS = ("concorrentes", "resultados", "limpeza", "estilo", "cortes")
FIXO = b"x" * 60_000
LONGA = """## Copy
Quem demora perde a venda, e eu mostro como parar com isso. Atendo clínicas há dez anos.

O paciente chamou às nove. O que aconteceu depois?

Ligue o aviso do celular hoje.

## Conferência
- promessa: sim, "eu mostro como parar com isso"
- credibilidade: sim, "Atendo clínicas há dez anos"
- caminho: não, são três dicas independentes
- suspense: sim, "O que aconteceu depois?"
- enrolação: sim, "O paciente chamou às nove"
- fim: sim, "Ligue o aviso do celular hoje."
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp()).resolve()
        self.antes = {k: os.environ.get(k) for k in ("AGENCY_RAIZ", "AGENCY_LIXEIRA", "AGENCY_YTDLP", "AGENCY_IA")}
        os.environ["AGENCY_RAIZ"] = str(self.raiz); os.environ.pop("AGENCY_IA", None)
        self.lixo = self.raiz / "lixeira"; self.lixo.mkdir(); os.environ["AGENCY_LIXEIRA"] = str(self.lixo)
        import ajustes, maquina
        self.aj, self.m = ajustes, importlib.reload(maquina)
        for n in MODULOS:
            setattr(self, n, importlib.reload(importlib.import_module(n)))

    def tearDown(self):
        for k, v in self.antes.items():
            os.environ.pop(k, None) if v is None else os.environ.update({k: v})
        shutil.rmtree(self.raiz)
        import maquina
        importlib.reload(maquina)
        for n in MODULOS:
            importlib.reload(importlib.import_module(n))

    def roda(self, *a, mod=None):
        s, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(s), contextlib.redirect_stderr(e):
            c = (mod or self.m).main(list(a))
        return c, s.getvalue() + e.getvalue()

    def pronto(self, titulo="Um vídeo", formato="reel", **k):
        self.assertEqual(self.roda("nova", titulo, "--formato", formato)[0], 0)
        i = f"{datetime.now():%Y-%m-%d}-{self.m.slug(titulo)}"; p = self.raiz / "producoes" / i
        e = self.m.ler(p)
        for n in self.m.ORDEM:
            e["etapas"][n]["status"] = "feito"
        e["situacao"] = "concluida"; e["dados"] = {"heygen_video_id": "h", "projeto_estudio": "estudio/projetos/p"}; e.update(k)
        (p / "final.mp4").write_bytes(FIXO); (p / "06-revisao.md").write_text("ok"); self.m.gravar(p, e, "teste")
        return i, p


class Ajustes(Base):
    def test_do_pedido_a_versao_nova(self):
        i, p = self.pronto()
        self.assertIn("pelo menos um ajuste", self.roda("ajustar", "-p", i)[1])
        self.aj.anotar(p, 12.34, "O título\ncobre | o rosto"); self.aj.anotar(p, 3, "Som baixo"); self.aj.anotar(p, 5, "Troque a frase")
        self.assertEqual(self.roda("ajustar", "-p", i)[0], 0)
        e = self.m.ler(p)
        self.assertEqual((e["situacao"], self.m.etapa_atual(e), e["etapas"]["edicao"]["correcoes"][0], e["etapas"]["copy"]["status"]), ("em_andamento", "edicao", "0:03: Som baixo", "feito"))
        self.assertTrue((p / "versoes/final-v1.mp4").is_file()); self.assertFalse((p / "06-revisao.md").exists())  # a revisão velha não vale para a versão nova
        self.assertIn("resposta aos ajustes 1, 2, 3", self.roda("concluir", "edicao", "-p", i)[1])
        r = lambda n, *x: self.roda("responder", i, str(n), "feito aqui", *x, mod=self.aj)
        self.assertEqual(r(1, "--causa", "texto")[0], 1)  # sem --conferir o erro volta no próximo vídeo
        self.assertEqual(r(1, "--causa", "inventada", "--conferir", "x")[0], 1)
        self.assertEqual(r(1, "--causa", "texto", "--conferir", "título fora do rosto")[0], 0); self.assertEqual(r(2, "--causa", "som", "--conferir", "-14 LUFS")[0], 0)
        self.assertEqual(r(3, "--causa", "fala", "--nao-feito")[0], 0)
        self.assertIn("final.mp4 novo", self.roda("concluir", "edicao", "-p", i)[1])  # respondeu tudo, mas o vídeo é o mesmo
        (p / "final.mp4").write_bytes(FIXO + b"novo"); self.assertEqual(self.roda("concluir", "edicao", "-p", i)[0], 0)
        erros = (self.raiz / "estudio/aprendizado/erros.md").read_text()
        self.assertEqual(erros.count("\n| 20"), 2); self.assertIn("| texto na tela | O título cobre / o rosto | título fora do rosto |", erros)
        d = self.aj.ler(p); self.assertEqual((d["versao"], d["pedido"]), (2, None))
        self.assertEqual(self.roda("concluir", "revisao", "-p", i)[0], 1)  # pede a revisão nova

    def test_so_pedido_recusado_fecha_com_o_mesmo_video(self):
        i, p = self.pronto(); self.aj.anotar(p, 1, "Outra voz"); self.roda("ajustar", "-p", i)
        self.roda("responder", i, "1", "precisa de avatar novo", "--causa", "fala", "--nao-feito", mod=self.aj)
        self.assertEqual(self.roda("concluir", "edicao", "-p", i)[0], 0); self.assertFalse((self.raiz / "estudio/aprendizado/erros.md").exists())

    def test_recusas(self):
        i, p = self.pronto()
        for t, x in ((-1, "a"), ("3", "a"), (True, "a"), (float("nan"), "a"), (1, " "), (1, "a" * 601)):
            with self.assertRaises(self.aj.Recusado):
                self.aj.anotar(p, t, x)
        self.roda("nova", "Outro"); self.assertEqual(self.roda("ajustar")[0], 1)  # sem vídeo pronto não há o que ajustar


class Longo(Base):
    def test_conferencia(self):
        r = self.m.conferir_longo(LONGA); self.assertEqual((r["faltam"], r["avisos"], [x["passou"] for x in r["itens"]].count(False)), ([], [], 1))
        self.assertEqual(self.m.conferir_longo(LONGA.replace("há dez anos\"", "há vinte anos\""))["faltam"], ["credibilidade (o trecho citado não está na copy)"])
        self.assertEqual(len(self.m.conferir_longo("## Copy\nOi")["faltam"]), 6)
        ruim = self.m.conferir_longo(LONGA.replace("Quem demora", "Olá, pessoal! Quem demora").replace("Ligue o aviso do celular hoje.\n\n", "Resumindo, ligue o aviso do celular hoje.\n\n"))
        self.assertEqual(len(ruim["avisos"]), 2)

    def test_copy_longa_so_fecha_conferida(self):
        self.roda("nova", "L", "--formato", "longo"); p = next((self.raiz / "producoes").glob("*")); (p / "01-briefing.md").write_text("b"); self.roda("concluir", "briefing")
        (p / "02-copy.md").write_text("## Copy\nTexto."); self.assertIn("Conferência", self.roda("concluir", "copy")[1])
        (p / "02-copy.md").write_text(LONGA); self.assertEqual(self.roda("concluir", "copy")[0], 0)


class Resultados(Base):
    def test_links(self):
        i, p = self.pronto(); e = self.m.ler(p); self.assertEqual(self.m.links(e), {})
        (self.raiz / "config.json").write_text(json.dumps({"link_principal": "https://loja.com/a?x=1&utm_source=velho#topo"}))
        self.assertEqual(self.m.links(e)["youtube"], f"https://loja.com/a?x=1&utm_source=youtube&utm_medium=video&utm_content={i}#topo")
        for ruim in ("javascript:alert(1)", "loja.com", "https://a.com/<x>", "https://u:s@a.com", ""):
            with self.assertRaises(self.m.Erro):
                self.m.link_certo(ruim)

    def test_rede_e_nota(self):
        velho = (datetime.now().astimezone() - timedelta(days=9)).isoformat()
        for n, v in enumerate((100, 200, 300, 400, 1000)):
            i, p = self.pronto(f"Vídeo {n}"); self.resultados.publicado(i, f"https://youtu.be/abc{n}"); e = self.m.ler(p); e["publicado"][0]["em"] = velho; self.m.gravar(p, e, "t"); self.resultados.views(i, "youtube", v)
        t = self.resultados.tabela(); self.assertEqual((t[0]["views"], t[0]["nota"]), (1000, 4.0))
        novo, _ = self.pronto("Novo"); self.resultados.publicado(novo, "https://www.youtube.com/shorts/z"); self.resultados.views(novo, "youtube", "9.000")
        self.assertIsNone(next(x for x in self.resultados.tabela() if x["id"] == novo)["nota"])  # saiu hoje: é cedo
        self.assertIn("4.0× o normal", self.roda("resumo", mod=self.resultados)[1])
        for ruim in ("https://youtube.com.golpe.com/x", "https://facebook.com/x", "nada"):
            with self.assertRaises(self.m.Erro):
                self.resultados.publicado(novo, ruim)

    def test_atualizar_le_o_publico(self):
        falso = self.raiz / "yt"; falso.write_text('#!/bin/sh\necho \'{"view_count": 77, "upload_date": "20260101"}\'\n'); falso.chmod(0o755); os.environ["AGENCY_YTDLP"] = str(falso)
        i, p = self.pronto(); self.resultados.publicado(i, "https://youtu.be/a"); self.resultados.publicado(i, "https://instagram.com/reel/a"); self.assertEqual(self.roda("atualizar", mod=self.resultados)[0], 0)
        y, g = self.m.ler(p)["publicado"]; self.assertEqual((y["views"], y["em"][:10], g["views"]), (77, "2026-01-01", None))


class Limpeza(Base):
    def test_so_sai_o_que_se_refaz_e_so_depois_de_postado(self):
        i, p = self.pronto(); (p / "avatar").mkdir(exist_ok=True); (p / "versoes").mkdir(); (p / "cortes").mkdir()
        proj = self.raiz / "estudio/projetos/p/v1"; (proj / "cenas").mkdir(parents=True); (proj / "fonte").mkdir()
        fora = self.raiz / "fora.mp4"; fora.write_bytes(FIXO); (proj / "atalho.mp4").symlink_to(fora)
        for x in (p / "avatar/avatar.mp4", p / "versoes/final-v1.mp4", p / "cortes/corte-1.mp4", proj / "bruto.mp4", proj / "cenas/a.png", proj / "fonte/edicao.json"):
            x.write_bytes(FIXO)
        self.assertEqual(self.limpeza.lista(), []); self.resultados.publicado(i, "https://youtu.be/a"); self.assertEqual(self.limpeza.lista(), [])  # postado hoje
        e = self.m.ler(p); e["publicado"][0]["em"] = (datetime.now().astimezone() - timedelta(days=4)).isoformat(); self.m.gravar(p, e, "t")
        self.assertEqual(self.limpeza.fazer(), 4 * len(FIXO))
        self.assertEqual([x.exists() for x in (p / "final.mp4", p / "cortes/corte-1.mp4", proj / "fonte/edicao.json", fora, p / "avatar/avatar.mp4", p / "versoes/final-v1.mp4", proj / "bruto.mp4", proj / "cenas")], [True] * 4 + [False] * 4)
        self.assertEqual(len(list(self.lixo.iterdir())), 4); self.assertEqual(self.limpeza.lista(), [])

    def test_projeto_de_fora_ou_dividido_nao_entra(self):
        i, p = self.pronto(); (self.raiz / "estudio/projetos/p").mkdir(parents=True); (self.raiz / "estudio/projetos/p/a.mp4").write_bytes(FIXO)
        e = self.m.ler(p); chave = str(self.raiz / "estudio/projetos/p")
        self.assertEqual(len(self.limpeza.do_projeto(e, {chave: 1})), 1); self.assertEqual(self.limpeza.do_projeto(e, {chave: 2}), [])
        for fora in ("../..", "producoes", "estudio/projetos", "/", ""):
            self.assertEqual(self.limpeza.do_projeto({"dados": {"projeto_estudio": fora}}, {}), [])


class Estilo(Base):
    PROPOSTA = {"descricao": "Cartões azuis sobre papel", "bom_para": "Explicar número", "base": "painel-editorial", "formatos": ["reel"], "legenda_padrao": True,
                "cores": [{"hex": "#101114", "papel": "fundo"}, {"hex": "#F4F4F2", "papel": "letra"}, {"hex": "#F2D13C", "papel": "destaque"}], "movimentos": [{"nome": "Número", "oque": "sobe"}]}

    def novo(self, nome="Papel"):
        (self.raiz / "entrada").mkdir(exist_ok=True); shutil.copy(REPO / "estilos/previas/limpo.mp4", self.raiz / "entrada/r.mp4")
        return self.estilo.novo("r.mp4", nome)["id"]

    def test_do_video_a_opcao_no_painel(self):
        i = self.novo(); d = self.estilo.estudar(i); p = self.raiz / "estudio/estilos" / i
        med = json.loads((p / "estudo/medidas.json").read_text()); self.assertEqual((d["situacao"], d["formato"]), ("estudado", "reel")); self.assertTrue(med["cores"] and med["folhas"] and all((p / "estudo" / f["arquivo"]).is_file() for f in med["folhas"]))
        self.assertNotIn(i, [e["id"] for e in self.m.estilos()]); self.assertIn("ficha.md", self.roda("pronto", i, mod=self.estilo)[1])
        (p / "ficha.md").write_text("".join(f"## {s}\ntexto\n\n" for s in self.estilo.SECOES)); (p / "proposta.json").write_text(json.dumps(self.PROPOSTA)); self.assertEqual(self.roda("pronto", i, mod=self.estilo), (0, "pronto: já aparece no painel como opção de edição\n"))
        self.roda("nova", "V"); self.assertEqual(self.roda("escolher", f"estilo={i}")[0], 0)
        e = self.m.escolhas(self.m.ler(next((self.raiz / "producoes").glob("*")))); self.assertEqual((e["guia_estilo"], e["guia_base"], e["legenda"]), (f"estudio/estilos/{i}/ficha.md", "estilos/painel-editorial/REFERENCIA.md", True))
        self.assertIn("usa esse estilo", self.roda("apagar", i, mod=self.estilo)[1]); self.roda("cancelar"); self.assertEqual(self.roda("apagar", i, mod=self.estilo)[0], 0); self.assertFalse(p.exists())

    def test_proposta_errada_nao_passa(self):
        i = self.novo(); p = self.raiz / "estudio/estilos" / i; (p / "ficha.md").write_text("".join(f"## {s}\ntexto\n\n" for s in self.estilo.SECOES))
        for k, v in (("base", "xyz"), ("base", ["a"]), ("formatos", ["longo"]), ("formatos", []), ("cores", [{"hex": "red", "papel": "x"}] * 3), ("cores", []), ("movimentos", []), ("legenda_padrao", "sim"), ("descricao", "")):
            (p / "proposta.json").write_text(json.dumps({**self.PROPOSTA, k: v})); self.assertTrue(self.estilo.problemas(i)[0], (k, v))

    def test_origem_e_nome(self):
        self.novo("Limpo 2")
        for o, n in (("../config.json", "ab"), ("/etc/passwd", "ab"), ("nao-existe.mp4", "ab"), ("https://golpe.com/v", "ab"), ("https://youtube.com/", "ab"), ("r.mp4", "x"), ("r.mp4", "LIMPO 2"), ("r.mp4", "Limpo"), ("--exec=x", "ab")):
            with self.assertRaises(self.m.Erro, msg=(o, n)):
                self.estilo.novo(o, n)

    def test_arquivo_estragado_nao_derruba(self):
        i = self.novo(); (self.raiz / "estudio/estilos" / i / "estilo.json").write_text("<<<<"); self.assertEqual(len(self.m.estilos()), 3)


class Cortes(Base):
    def falas(self):
        t, ps = 0.0, []
        for f in ("O paciente chamou às nove da manhã.", "Ninguém respondeu até o meio-dia, e ele foi embora.", "E isso muda tudo por aqui.", "Ligue o aviso do celular hoje mesmo."):
            for w in f.split():
                ps.append({"w": w, "t": round(t, 2), "e": round(t + 1.8, 2)}); t += 2
        return ps

    def test_regua(self):
        ps = self.falas(); c = lambda *partes, **k: self.cortes.acertar({"titulo": "Nove da manhã", "topo": "Ninguém respondeu", "motivo": "cena inteira", "partes": [list(p) for p in partes], **k}, ps, 1)[0]
        self.assertEqual(c((0, 31.8)), [])
        for ruim, diz in (((0, 13.8), "use de 30"), ((2, 31.8), "começa no meio"), ((0, 29.8), "termina no meio"), ((32, 57.8), "depende do que veio antes"), ((500, 600), "não achei fala")):
            self.assertTrue(any(diz in x for x in c(ruim)), (ruim, c(ruim)))
        self.assertTrue(any("repete" in x for x in c((0, 31.8), (14, 31.8)))); self.assertTrue(c((5, 2))); self.assertTrue(c((0, 31.8), topo="")); self.assertTrue(c((0, 31.8), quadro="torto"))

    def test_legenda_troca_na_pausa_e_nao_passa_da_linha(self):
        b = self.cortes.blocos(self.falas()); self.assertTrue(all(len(x["texto"]) <= 24 for x in b)); self.assertEqual(" ".join(x["texto"] for x in b), " ".join(p["w"] for p in self.falas()))

    def test_so_video_longo_pronto(self):
        i, _ = self.pronto()
        with self.assertRaises(self.m.Erro):
            self.cortes.onde(i)


if __name__ == "__main__":
    unittest.main()
