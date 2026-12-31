"""A lista de avatares sai da conversa de qualquer IA."""
import json, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "painel"))
import avatares

LISTA = lambda n: json.dumps({"items": [{"id": n, "preferred_orientation": "portrait"}]})
VOZES = json.dumps({"items": [{"voice_id": "v1", "mode": "x"}]})


class TestAvatares(unittest.TestCase):
    def test_claude_e_codex_o_mais_novo_ganha(self):
        with tempfile.TemporaryDirectory() as t:
            casa = Path(t)
            c = casa / ".claude/projects" / avatares.re.sub(r"[^A-Za-z0-9]", "-", str(avatares.AQUI.parent)); c.mkdir(parents=True)
            x = casa / ".codex/sessions/2026/12/31"; x.mkdir(parents=True)
            cl = lambda s: json.dumps({"message": {"content": [{"type": "tool_result", "content": [{"type": "text", "text": s}]}]}})
            (c / "a.jsonl").write_text(cl(LISTA("velho")) + "\n" + cl(VOZES) + "\nlixo voice_id\n"); os.utime(c / "a.jsonl", (1, 1))
            (x / "b.jsonl").write_text(json.dumps({"payload": {"type": "function_call_output", "output": json.dumps([{"type": "text", "text": LISTA("novo")}])}}))
            r = avatares.da_sessao(casa)
            self.assertEqual((r["avatares"]["items"][0]["id"], r["vozes"]["items"][0]["voice_id"]), ("novo", "v1"))


if __name__ == "__main__":
    unittest.main()
