#!/usr/bin/env python3
"""TASK-3678: scripts/graph.py keeps the code graph fresh and refuses one without the .ino files. A fake graphify stands in for the tool.

    python tests/test_graph_tool.py
"""
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("graph_tool", REPO / "scripts" / "graph.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

FAKE = '''
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
if a[0] == "--version":
    print("graphify " + os.environ.get("FAKE_VERSION", "0.9.132")); sys.exit(0)
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps(a) + "\\n")
if a[0] == "update":
    out = Path("src/graphify-out"); out.mkdir(exist_ok=True)
    keep = [p for p in Path("src").rglob("*") if p.suffix in (".ino", ".h") and not (os.environ.get("FAKE_SKIP_INO") and p.suffix == ".ino")]
    (out / "graph.json").write_text(json.dumps({"nodes": [{"source_file": p.as_posix()} for p in keep]}))
'''


class GraphTool(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "wt"
        (self.root / "src" / "fw").mkdir(parents=True)
        (self.root / "src" / "fw" / "a.ino").write_text("void a() {}\n")
        (self.root / "src" / "fw" / "b.h").write_text("int b;\n")
        fake = Path(tmp.name) / "fake.py"
        fake.write_text(FAKE)
        self.log, self.use = Path(tmp.name) / "log", Path(tmp.name) / "use.tsv"
        self.env = {"OTGW_GRAPHIFY": json.dumps([sys.executable, str(fake)]), "FAKE_LOG": str(self.log), "OTGW_GRAPH_USAGE": str(self.use)}

    def run_tool(self, *argv, **env):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {**self.env, **env}), redirect_stdout(out), redirect_stderr(err):
            rc = G.main(list(argv), root=self.root)
        return rc, out.getvalue(), err.getvalue()

    def calls(self, name):
        return [c for c in map(json.loads, self.log.read_text().splitlines()) if c[0] == name] if self.log.exists() else []

    def test_a_question_builds_once_and_reads_the_built_graph(self):
        self.assertEqual(self.run_tool("affected", "a")[0], 0)
        self.assertEqual(self.run_tool("explain", "a")[0], 0)
        self.assertEqual(len(self.calls("update")), 1)
        self.assertEqual(self.calls("affected")[0][:2], ["affected", "a"])
        self.assertEqual(Path(self.calls("affected")[0][3]), self.root / "src" / "graphify-out" / "graph.json")

    def test_a_changed_added_or_removed_source_rebuilds(self):
        self.run_tool("affected", "a")
        f = self.root / "src" / "fw" / "c.ino"
        for n, change in enumerate((lambda: f.write_text("void c() {}\n"), lambda: f.write_text("void c2() {}\n"), f.unlink), 2):
            change()
            self.assertEqual(self.run_tool("status")[0], 1)
            self.run_tool("affected", "a")
            self.assertEqual(len(self.calls("update")), n)
            self.assertEqual(self.run_tool("status")[0], 0)

    def test_a_graph_without_the_ino_files_is_refused(self):
        rc, out, err = self.run_tool("affected", "a", FAKE_SKIP_INO="1")
        self.assertEqual(rc, 1)
        self.assertIn("a.ino", err)
        self.assertEqual(self.calls("affected"), [])
        self.assertEqual(self.run_tool("status")[0], 1, "a refused graph must not count as fresh")

    def test_an_old_graphify_is_refused_with_the_install_line(self):
        rc, out, err = self.run_tool("affected", "a", FAKE_VERSION="0.9.62")
        self.assertEqual(rc, 1)
        self.assertIn("uv tool install", err)
        self.assertEqual(self.calls("update"), [])

    def test_use_is_recorded(self):
        self.run_tool("affected", "a")
        self.run_tool("explain", "a")
        rc, out, err = self.run_tool("usage")
        self.assertRegex(out, r"\d{4}-\d\d-\d\d 2 affected 1, explain 1")

    def test_an_unknown_command_is_refused(self):
        self.assertEqual(self.run_tool("update", "src")[0], 2)
        self.assertEqual(self.calls("update"), [])


class Instructions(unittest.TestCase):
    def test_the_instructions_name_the_wrapper_and_not_the_bare_tool(self):
        for rel in ("CLAUDE.md", "AGENTS.md", ".github/copilot-instructions.md", ".claude/rules/navigation.md", ".claude/skills/implement-next-task/SKILL.md"):
            text = (REPO / rel).read_text(encoding="utf-8")
            self.assertIn("scripts/graph.py", text, rel)
            self.assertNotRegex(text, r"run `graphify (update|query)", rel)


if __name__ == "__main__":
    unittest.main()
