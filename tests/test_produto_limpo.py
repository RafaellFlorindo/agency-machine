"""O repositório é um produto em branco: nada da empresa de quem publica pode ir junto. Só roda na pasta de quem publica (remoto origin)."""
import json
import re
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def git(*a: str) -> str:
    return subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(REPO), *a], capture_output=True, text=True, encoding="utf-8").stdout


@unittest.skipUnless(git("remote").split() == ["origin"], "só na pasta de quem publica")
class ProdutoLimpo(unittest.TestCase):
    def test_empresa_em_branco(self):
        for x, onde in (("perfil.md", "empresa"), ("decisoes.md", "empresa"), ("aprendizados.md", "empresa"), ("reacoes.md", "estudio/aprendizado")):
            self.assertEqual(git("show", f":{onde}/{x}"), (REPO / "equipe/modelo" / x).read_text(encoding="utf-8"), f"{onde}/{x} tem dado de empresa. Use uma empresa em empresas/ para trabalhar.")
        c = json.loads(git("show", ":config.json"))
        self.assertEqual([c[k] for k in ("marca_padrao", "avatar_padrao", "voz_padrao", "comecou")], [None, None, None, False], "config.json tem escolha de alguém")

    def test_so_exemplos(self):
        pode = re.compile(r"(^|/)\.gitkeep$|^estudio/marcas/exemplo/|^empresa/[a-z]+\.md$|^estudio/aprendizado/reacoes\.md$")
        sobra = [f for f in git("ls-files", "--", "producoes", "trabalhos", "entrada", "empresa", "empresas", "pesquisas", "painel/fotos", "painel/avatares.json", "estudio/marcas", "estudio/projetos", "estudio/entrada", "estudio/aprendizado", "estudio/estilos").splitlines() if not pode.search(f)]
        self.assertEqual(sobra, [])
        self.assertEqual(git("grep", "-nIiE", r"go ?high ?level|\bghl\b|leadconnector", "--", ".", ":(exclude)tests/test_produto_limpo.py"), "")
        self.assertNotRegex(git("show", ":estudio/skills/motion-design/reference/historico.md"), r"(?m)^\| *\d")


if __name__ == "__main__":
    unittest.main()
