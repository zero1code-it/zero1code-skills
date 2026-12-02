"""Needs only the standard library. Run: python -m unittest discover -s tests"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "skills" / "zero1code-skill-creator" / "scripts" / "skill_tool.py"


class SkillTool(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.env = {**os.environ, "USERPROFILE": str(self.home), "HOME": str(self.home), "DSH_HOME": str(self.home / ".dsh")}

    def run_tool(self, *args, stdin=""):
        return subprocess.run([sys.executable, str(TOOL), *args], input=stdin, capture_output=True, text=True, env=self.env)

    def test_new_local_writes_a_valid_skill_and_check_accepts_it(self):
        r = self.run_tool("new", "verbali", "--description", 'Usa questa skill quando serve un verbale: "formato aziendale" con azioni e scadenze.',
                          stdin="# Verbali\n\n1. Scrivi le decisioni.\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        skill = self.home / ".dsh" / "skills" / "verbali" / "SKILL.md"
        self.assertTrue(skill.exists())
        text = skill.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\nname: verbali\ndescription: "))
        self.assertFalse((self.home / ".agents" / "skills" / "verbali").exists())
        r = self.run_tool("check", "verbali")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("ok", r.stdout)

    def test_new_global_writes_the_library_and_links_it_for_zero1code(self):
        r = self.run_tool("new", "condivisa", "--scope", "global", "--description", "Usa questa skill quando serve condividere qualcosa.", stdin="# Corpo\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        library = self.home / ".agents" / "skills" / "condivisa" / "SKILL.md"
        linked = self.home / ".dsh" / "skills" / "condivisa" / "SKILL.md"
        self.assertTrue(library.exists())
        self.assertTrue(linked.exists())                       # reachable through the link
        self.assertEqual(library.read_text(encoding="utf-8"), linked.read_text(encoding="utf-8"))

    def test_refuses_bad_names_duplicates_and_empty_input(self):
        bad = self.run_tool("new", "Nome Brutto", "--description", "Usa questa skill quando x.", stdin="corpo")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("lowercase", bad.stdout)
        ok = self.run_tool("new", "una", "--description", "Usa questa skill quando x.", stdin="corpo")
        self.assertEqual(ok.returncode, 0)
        dup = self.run_tool("new", "una", "--description", "Usa questa skill quando x.", stdin="altro")
        self.assertNotEqual(dup.returncode, 0)
        self.assertIn("already exists", dup.stderr)
        empty = self.run_tool("new", "vuota", "--description", "Usa questa skill quando x.", stdin="   ")
        self.assertNotEqual(empty.returncode, 0)
        self.assertFalse((self.home / ".dsh" / "skills" / "vuota").exists())

    def test_check_reports_errors_and_advice(self):
        folder = self.home / ".dsh" / "skills" / "rotta"
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text("---\nname: altro\ndescription: Aiuta.\n---\nTesto senza titoli\n", encoding="utf-8")
        r = self.run_tool("check", "rotta")
        self.assertEqual(r.returncode, 1)
        self.assertIn("must equal the folder name", r.stdout)
        self.assertIn("WHEN", r.stdout)
        self.assertIn("headings", r.stdout)

    def test_check_advises_against_shouting_rules(self):
        folder = self.home / ".dsh" / "skills" / "urla"
        folder.mkdir(parents=True)
        body = "# Urla\nALWAYS do A. NEVER do B. You MUST do C.\n"
        head = "---\nname: urla\ndescription: Usala quando l'utente chiede un riepilogo ordinato dei documenti.\n---\n"
        (folder / "SKILL.md").write_text(head + body, encoding="utf-8")
        r = self.run_tool("check", "urla")
        self.assertIn("MUST/ALWAYS/NEVER", r.stdout)

    def test_new_writes_metadata_the_app_reads(self):
        r = self.run_tool("new", "meta", "--description", "Usala quando l'utente chiede un verbale di riunione nel formato aziendale.",
                          "--summary", "Scrive verbali già pronti: decisioni e azioni", "--author", "Nicolò Rossi",
                          "--groups", "SAP", "SAP · ABAP", "--version", "1.2.0", stdin="# Corpo\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        raw = (self.home / ".dsh" / "skills" / "meta" / "SKILL.md").read_bytes()
        text = raw.decode("utf-8")
        self.assertIn("\nmetadata:\n", text)                 # the app looks for an exact `metadata:` line
        self.assertIn('\n  summary: "Scrive verbali già pronti: decisioni e azioni"\n', text)
        self.assertIn('\n  author: "Nicolò Rossi"\n', text)
        self.assertIn('\n  version: "1.2.0"\n', text)
        self.assertIn('\n  groups: ["SAP", "SAP · ABAP"]\n', text)
        self.assertIn("già".encode("utf-8"), raw)            # real UTF-8, not à
        self.assertNotIn(b"\\u00", raw)
        r = self.run_tool("check", "meta")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("metadata.summary", r.stdout)

    def test_new_refuses_metadata_over_the_limits(self):
        cases = [("--summary", "x" * 201), ("--author", "x" * 81), ("--version", "1.0"), ("--version", "v1.0.0")]
        for flag, value in cases:
            r = self.run_tool("new", "limiti", "--description", "Usala quando serve.", flag, value, stdin="# Corpo\n")
            self.assertEqual(r.returncode, 1, (flag, value, r.stdout))
            self.assertIn("not created", r.stdout)
        for groups in (["a", "b", "c", "d", "e", "f"], ["x" * 61], ["SAP", "SAP"], [" "]):
            r = self.run_tool("new", "limiti", "--description", "Usala quando serve.", "--groups", *groups, stdin="# Corpo\n")
            self.assertEqual(r.returncode, 1, (groups, r.stdout))
        self.assertFalse((self.home / ".dsh" / "skills" / "limiti").exists())
        ok = self.run_tool("new", "limiti", "--description", "Usala quando serve.", "--summary", "è" * 200, stdin="# Corpo\n")
        self.assertEqual(ok.returncode, 0, ok.stdout)        # 200 accented characters are within the limit

    def test_check_flags_hand_edited_metadata_and_gives_token_advice(self):
        folder = self.home / ".dsh" / "skills" / "amano"
        folder.mkdir(parents=True)
        head = ("---\nname: amano\ndescription: Usala quando " + "x " * 300 + "\nmetadata:\n"
                "  summary: " + "y" * 210 + "\n  groups:\n    - SAP\n    - " + "z" * 61 + "\n  version: 2\n---\n")
        (folder / "SKILL.md").write_text(head + "# Corpo\n", encoding="utf-8")
        r = self.run_tool("check", "amano")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("summary is longer", r.stdout)
        self.assertIn("each group", r.stdout)
        self.assertIn("semver", r.stdout)
        self.assertIn("every request", r.stdout)          # long description: token cost advice

    def test_check_reads_only_the_groups_block_list(self):
        folder = self.home / ".dsh" / "skills" / "blocco"
        folder.mkdir(parents=True)
        head = ("---\nname: blocco\ndescription: Usala quando l'utente chiede un verbale di riunione.\nmetadata:\n"
                "  groups:\n    - SAP\n  tags:\n    - a\n    - b\n    - c\n    - d\n    - e\n---\n")
        (folder / "SKILL.md").write_text(head + "# Corpo\n", encoding="utf-8")
        r = self.run_tool("check", "blocco")
        self.assertEqual(r.returncode, 0, r.stdout)        # the 5 tags are not groups

    def test_check_advises_summary_and_groups_when_missing(self):
        r = self.run_tool("new", "nuda", "--description", "Usala quando l'utente chiede un verbale di riunione nel formato aziendale.", stdin="# Corpo\n")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("metadata:", (self.home / ".dsh" / "skills" / "nuda" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("metadata.summary", r.stdout)
        self.assertIn("metadata.groups", r.stdout)


if __name__ == "__main__":
    unittest.main()
