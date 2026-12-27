"""Needs only the standard library. Run: python -m unittest discover -s tests"""
import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "skill-creator"
TOOL = SKILL / "scripts" / "skill_tool.py"
WHEN = "Usala quando serve."


class SkillTool(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.env = {**os.environ, "USERPROFILE": str(self.home), "HOME": str(self.home), "DSH_HOME": str(self.home / ".dsh")}

        self.env.pop("NoDefaultCurrentDirectoryInExePath", None)  # set by some agents, it hides the planted-program bug
        self.env.pop("PYTHONUTF8", None)
        self.env.pop("PYTHONIOENCODING", None)

    def run_tool(self, *args, stdin="", cwd=None):
        data = stdin.encode("utf-8") if isinstance(stdin, str) else stdin
        r = subprocess.run([sys.executable, str(TOOL), *args], input=data, capture_output=True, env=self.env, cwd=cwd or self.home)
        r.stdout, r.stderr = r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
        return r

    def check_text(self, text, name="prova", raw=None):
        folder = self.home / ".dsh" / "skills" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SKILL.md").write_bytes(raw if raw is not None else text.encode("utf-8"))
        return self.run_tool("check", name)

    def skill_path(self, name, root=".dsh"):
        return self.home / root / "skills" / name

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

    def test_names_the_engine_does_not_load_are_errors(self):
        for name in ("a.b", "a_b", "-a", "a-", "a--b", "x" * 65, "computer-use"):
            r = self.run_tool("new", "--description", WHEN, "--", name, stdin="corpo")
            self.assertEqual(r.returncode, 1, (name, r.stdout, r.stderr))
        for name in ("vecchia_skill.v2", "computer-use"):
            r = self.check_text(f"---\nname: {name}\ndescription: {WHEN}\n---\n# A\n", name)
            self.assertEqual(r.returncode, 1, (name, r.stdout))

    def test_names_yaml_would_not_read_as_text_are_quoted(self):
        for name in ("2024", "null", "true"):
            r = self.run_tool("new", name, "--description", WHEN, stdin="corpo")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(f'name: "{name}"\n', (self.skill_path(name) / "SKILL.md").read_text(encoding="utf-8"))
            self.assertEqual(self.run_tool("check", name).returncode, 0)
            r = self.check_text(f"---\nname: {name}\ndescription: {WHEN}\n---\n# A\n", name)
            self.assertEqual(r.returncode, 1, (name, r.stdout))

    def test_windows_device_names_are_refused_with_a_clear_message(self):
        for name in ("nul", "con", "aux", "com1"):
            r = self.run_tool("new", name, "--description", WHEN, stdin="corpo")
            self.assertEqual(r.returncode, 1, (name, r.stdout, r.stderr))
            self.assertIn("reserved Windows name", r.stdout)

    def test_check_refuses_headers_the_engine_or_the_app_would_drop(self):
        bad = ["description: 'Usala quando l'utente chiede un verbale.'", 'description: "Usala quando" serve un verbale',
               f"description: {WHEN}\nmetadata:\n  summary: Scrive verbali: decisioni", f"description: {WHEN}\ng: [a, , b]",
               f'description: {WHEN}\ng: ["a"', f"description: {WHEN}\ndescription: {WHEN}", f"description: {WHEN}\n\tx: y",
               f"description: {WHEN}\ndisable-model-invocation: forse", f"description: {WHEN}\nuserInvocable: true",
               'description: "a \\q"', "description: &a Usala", "description: 1.5", "description:\n  Usala quando serve.",
               "description: >\n  a\n\t"]
        for lines in bad:
            r = self.check_text(f"---\nname: prova\n{lines}\n---\n# A\n")
            self.assertEqual(r.returncode, 1, (lines, r.stdout, r.stderr))
        r = self.check_text(f"---\nname: prova # la mia\ndescription: {WHEN}\n---\n# A\n")
        self.assertEqual(r.returncode, 1, r.stdout)  # the app reads the comment as part of the name

    def test_check_accepts_common_yaml(self):
        good = ["description: >\n  Usala quando: serve.\n\n  Anche dopo.", "description: |-\n  - uno: due",
                'description: "Usala quando l\'utente dice \\"verbale\\"."', "description: 'Usala quando l''utente chiede.'",
                f"# commento\ndescription: {WHEN} # commento\n  # altro", "description: Usala quando\n  l'utente chiede [un] verbale.",
                f'description: {WHEN}\nmetadata:\n  groups: ["SAP", SAP · ABAP]\n  version: 1.0.0',
                f"description: {WHEN}\nmetadata:\n  groups:\n  - SAP # uno\n  version: '1.0.0' # due",
                f'description: {WHEN}\nmetadata:\n  groups: [\n    "SAP", # uno\n    "b"\n  ]',
                f"description: {WHEN}\nallowed-tools:\n- Read\n- Bash(git:*)\ndisable-model-invocation: false"]
        for lines in good:
            for text in (f"---\nname: prova\n{lines}\n---\n# A\n", f"---\r\nname: prova\r\n{lines}\r\n---\r\n# A\r\n"):
                r = self.check_text(text)
                self.assertEqual(r.returncode, 0, (text, r.stdout, r.stderr))

    def test_check_reports_bom_and_non_utf8_files(self):
        text = f"---\nname: prova\ndescription: {WHEN}\n---\n# A\n"
        r = self.check_text(text, raw=b"\xef\xbb\xbf" + text.encode())
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("BOM", r.stdout)
        r = self.check_text(text, raw=text.replace("serve", "è").encode("cp1252"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("not UTF-8", r.stdout)
        self.assertNotIn("Traceback", r.stderr)

    def test_description_length_is_counted_like_the_app(self):
        r = self.run_tool("new", "lunga", "--description", "\U0001F600" * 600, stdin="corpo")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("longer than 1024", r.stdout)

    def test_body_and_stdin_are_utf8_with_or_without_bom(self):
        body = self.home / "corpo.md"
        body.write_bytes(b"\xef\xbb\xbf" + "# Perché\r\n".encode())
        for name, args, stdin in (("da-file", ["--body-file", str(body)], ""), ("da-stdin", [], "\ufeff# Perché\n"),
                                  ("senza-bom", [], "# Perché\n")):
            r = self.run_tool("new", name, "--description", WHEN, *args, stdin=stdin)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            text = (self.skill_path(name) / "SKILL.md").read_bytes()
            self.assertIn("\n# Perché\n".encode(), text)
            self.assertNotIn(b"\xef\xbb\xbf", text)
        for data in ("Perché".encode("cp1252"), "Perché".encode("utf-16")):
            body.write_bytes(data)
            r = self.run_tool("new", "rotta", "--description", WHEN, "--body-file", str(body))
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("not UTF-8", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_check_name_looks_in_the_skill_folders_first_and_in_disabled(self):
        self.assertEqual(self.run_tool("new", "mia", "--description", WHEN, stdin="corpo").returncode, 0)
        project = self.home / "progetto"
        (project / "mia").mkdir(parents=True)
        self.assertEqual(self.run_tool("check", "mia", cwd=project).returncode, 0)
        r = self.run_tool("check", "." + os.sep + "mia", cwd=project)  # with a separator it is a path
        self.assertIn("no SKILL.md", r.stderr)
        disabled = self.skill_path(".disabled")
        disabled.mkdir()
        self.skill_path("mia").rename(disabled / "mia")
        r = self.run_tool("check", "mia", cwd=project)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(os.name == "nt", "junctions are Windows only")
    def test_global_link_runs_no_program_and_survives_an_ampersand(self):
        planted = self.home / "repo"
        planted.mkdir()
        shutil.copy(Path(os.environ["SystemRoot"]) / "System32" / "whoami.exe", planted / "cmd.exe")
        for home, cwd in ((self.home, planted), (self.home / "R&D", None)):
            self.env.update(USERPROFILE=str(home), HOME=str(home), DSH_HOME=str(home / ".dsh"))
            r = self.run_tool("new", "condivisa", "--scope", "global", "--description", WHEN, stdin="corpo", cwd=cwd)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue((home / ".dsh" / "skills" / "condivisa" / "SKILL.md").exists())

    def test_global_leaves_nothing_behind_when_the_link_fails(self):
        (self.home / ".dsh").mkdir()
        (self.home / ".dsh" / "skills").write_text("a file where the folder should be", encoding="utf-8")
        r = self.run_tool("new", "condivisa", "--scope", "global", "--description", WHEN, stdin="corpo")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)
        self.assertFalse(self.skill_path("condivisa", ".agents").exists())

    def test_check_accepts_compact_json_under_metadata(self):
        for value in ('{"a":1}', "{'a':1}", '{"a":"b","c":["d"]}'):
            r = self.check_text(f"---\nname: prova\ndescription: {WHEN}\nmetadata: {value}\n---\n# A\n")
            self.assertEqual(r.returncode, 0, (value, r.stdout, r.stderr))

    def test_check_accepts_a_closing_bracket_at_the_column_of_its_key(self):
        head = f"---\nname: prova\ndescription: {WHEN}\n"
        for lines, code in (("tags: [\n  a,\n  b\n]", 0), ("m:\n  tags: [\n    a\n  ]", 0),
                            ("m:\n  tags: [\n    a\n]", 1), ("tags: [a, [b\n]]", 1), ("tags: [a,\nb]", 1)):
            r = self.check_text(f"{head}{lines}\n---\n# A\n")
            self.assertEqual(r.returncode, code, (lines, r.stdout, r.stderr))

    def test_a_version_that_is_not_semver_is_advice_in_check_and_an_error_in_new(self):
        r = self.check_text(f"---\nname: prova\ndescription: {WHEN}\nmetadata:\n  version: 1.0\n---\n# A\n")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("advice: metadata.version", r.stdout)
        r = self.run_tool("new", "altra", "--description", WHEN, "--version", "1.0", stdin="corpo")
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_a_cleanup_that_cannot_finish_says_so_and_removes_the_empty_link_folder(self):
        spec = importlib.util.spec_from_file_location("skill_tool", TOOL)
        tool = importlib.util.module_from_spec(spec)

        def failing_link(link, target):
            link.mkdir(parents=True)                      # what a junction leaves behind when it fails half way
            (target / "altro.txt").write_text("x")        # something else landed in the new folder
            raise OSError("link refused")

        args = argparse.Namespace(name="condivisa", description=WHEN, scope="global", license=None, summary=None,
                                  author=None, groups=None, version=None, body_file=str(self.home / "corpo.md"))
        (self.home / "corpo.md").write_text("corpo", encoding="utf-8")
        with mock.patch.dict(os.environ, self.env), mock.patch.object(sys, "dont_write_bytecode", True):
            spec.loader.exec_module(tool)
            tool.link_dir = failing_link
            with self.assertRaises(SystemExit) as stop:
                tool.cmd_new(args)
        self.assertIn("delete it by hand", str(stop.exception))
        self.assertFalse(self.skill_path("condivisa").exists())
        self.assertTrue((self.skill_path("condivisa", ".agents") / "altro.txt").exists())

    def test_the_skill_md_example_runs_as_written(self):
        doc = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        command = re.search(r"^python scripts/skill_tool\.py new .*$", doc, re.M).group()
        self.assertFalse(command.endswith("\\"), "a trailing backslash is a syntax error in PowerShell")
        shells = []
        if os.name == "nt":
            shells.append(["powershell", "-NoProfile", "-NonInteractive", "-Command"])
        git_bash = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git" / "bin" / "bash.exe"
        bash = str(git_bash) if os.name == "nt" else shutil.which("bash")
        if bash and Path(bash).exists():
            shells.append([bash, "-c"])
        line = command.replace("python scripts/skill_tool.py", f'python "{TOOL.as_posix()}"')
        for number, shell in enumerate(shells):
            work = self.home / str(number)
            work.mkdir()
            (work / "corpo.md").write_text("# Verbali\n", encoding="utf-8")
            self.env.update(DSH_HOME=str(work / ".dsh"), PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
            r = subprocess.run([*shell, line], capture_output=True, env=self.env, cwd=work)
            self.assertEqual(r.returncode, 0, (shell[0], r.stdout, r.stderr))
            text = (work / ".dsh" / "skills" / "verbali-riunione" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("«fammi il verbale»", text)

    def test_check_flags_an_unquoted_colon_in_the_description(self):
        folder = self.home / ".dsh" / "skills" / "yaml"
        folder.mkdir(parents=True)
        cases = {"description: Usala quando: serve.": 1, "description: Usala quando\n  serve: subito.": 1,
                 'description: "Usala quando: serve."': 0, "description: >\n  Usala quando: serve.": 0,
                 "description: Usala per http://example.com quando serve.": 0}
        for line, code in cases.items():
            (folder / "SKILL.md").write_text(f"---\nname: yaml\n{line}\n---\n# A\n", encoding="utf-8")
            r = self.run_tool("check", "yaml")
            self.assertEqual(r.returncode, code, (line, r.stdout))


if __name__ == "__main__":
    unittest.main()
