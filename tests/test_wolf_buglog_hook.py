#!/usr/bin/env python3
"""TASK-3677: the OpenWolf hooks read .wolf/buglog.json as the plain list it is. Runs the real hooks with node.

    python tests/test_wolf_buglog_hook.py
    WOLF_HOOKS=<dir with older hooks> python tests/test_wolf_buglog_hook.py
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOKS = Path(os.environ.get("WOLF_HOOKS", REPO / ".wolf" / "hooks"))
BUG = {"id": "bug-7", "timestamp": "2026-01-01", "error_message": "queue overflow on reconnect", "file": "src/OTGW-firmware/MQTTstuff.ino, src/x.h:12",
       "root_cause": "no drain", "fix": "drain first", "tags": ["reconnect"], "related_bugs": [], "occurrences": 1, "last_seen": "2026-01-01"}


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BuglogHook(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        (self.root / ".wolf").mkdir()
        self.log = self.root / ".wolf" / "buglog.json"

    def hook(self, name, payload):
        return subprocess.run(["node", str(HOOKS / name)], input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}, cwd=self.root)

    def edit(self, file, name="pre-write.js", old="reconnect()", new="reconnect(); drain()"):
        return self.hook(name, {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / file), "old_string": old, "new_string": new}})

    def test_an_earlier_bug_of_the_file_is_shown_for_both_forms(self):
        for form in ([BUG], {"version": 1, "bugs": [BUG]}):
            self.log.write_text(json.dumps(form))
            for f in ("src/OTGW-firmware/MQTTstuff.ino", "src/x.h"):
                with self.subTest(form=type(form).__name__, file=f):
                    self.assertIn("bug-7", self.edit(f).stderr)
            self.assertNotIn("bug-7", self.edit("src/other.ino").stderr)

    def test_an_incomplete_entry_does_not_hide_the_others(self):
        self.log.write_text(json.dumps([{"id": "bug-1", "file": "src/x.h"}, None, BUG]))
        p = self.edit("src/x.h")
        self.assertEqual(p.returncode, 0)
        self.assertIn("bug-7", p.stderr)

    def test_the_list_is_never_written_by_the_automatic_detection(self):
        self.log.write_text(json.dumps([BUG]))
        (self.root / "a.js").write_text("x")
        before = self.log.read_text()
        self.edit("a.js", "post-write.js", "f()", "try { f() } catch (e) { log(e) }")
        self.assertEqual(self.log.read_text(), before)


class LiveLog(unittest.TestCase):
    def test_the_log_is_a_list_with_unique_ids(self):
        log = json.loads((REPO / ".wolf" / "buglog.json").read_text(encoding="utf-8"))
        self.assertIsInstance(log, list)
        ids = [b["id"] for b in log]
        self.assertEqual(sorted({i for i in ids if ids.count(i) > 1}), [])


if __name__ == "__main__":
    unittest.main()
