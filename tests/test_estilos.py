"""Os estilos que o painel oferece têm guia, prévia e kit inteiros."""
import json
import re
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class Estilos(unittest.TestCase):
    def test_guia_e_previa_existem(self):
        for e in json.loads((REPO / "estilos/estilos.json").read_text(encoding="utf-8")):
            for campo in ("guia", "previa"):
                self.assertTrue((REPO / e[campo]).is_file(), f"{e['id']}: falta {e[campo]}")

    def test_scripts_dos_kits_sao_bash_valido(self):
        for f in (REPO / "estilos").rglob("*.sh"):
            r = subprocess.run(["bash", "-n", str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{f}: {r.stderr}")

    def test_modelo_do_palco_desenha_toda_cena_listada(self):
        k = REPO / "estilos/palco3d"
        cenas = json.loads(re.search(r"window\.CENAS = (\[.*\])", (k / "cenas.js").read_text(encoding="utf-8"), re.S).group(1))
        html = (k / "cena.html").read_text(encoding="utf-8")
        for c in cenas:
            self.assertRegex(html, rf"\n  {c['id']}\(\) ", f"cena.html não desenha {c['id']}")
            self.assertIn(f'"{c["tipo"]}"', (k / "montar.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
