"""The help text of the commit-msg hook names a pinned backlog CLI version.

An unpinned `npx -y backlog.md` fetches whatever is newest, and a new major version can rewrite the whole backlog/ tree on
its first command (2.x did, TASK-3739). The second
machine guide is held to the same rule. Runs the REAL .githooks/commit-msg in a scratch repo, on a subject that names a
task without a task file. COMMIT_MSG_HOOK=<path> runs another copy of the hook (old-versus-fix).
Run: python tests/test_commit_msg_backlog_version.py
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = Path(os.environ.get("COMMIT_MSG_HOOK") or ROOT / ".githooks" / "commit-msg")
PIN = "backlog.md@2.0.5"
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]


class BacklogVersionPin(unittest.TestCase):
    def test_refusal_text_names_the_pinned_version(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(GIT + ["init", "-q"], cwd=d, check=True)
            Path(d, "code.py").write_text("x = 1\n")
            subprocess.run(GIT + ["add", "code.py"], cwd=d, check=True)
            msg = Path(d, "MSG")
            msg.write_text("fix: something (TASK-999999)\n", encoding="utf-8")
            r = subprocess.run(["sh", str(HOOK), str(msg)], cwd=d, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, out)
        self.assertIn("npx -y " + PIN + " task create", out)

    def test_second_machine_guide_installs_the_pinned_version(self):
        text = (ROOT / "docs" / "guides" / "second-machine-setup.md").read_text(encoding="utf-8")
        installs = re.findall(r"npm install -g backlog\.md[^`\s]*", text)
        self.assertEqual(installs, ["npm install -g " + PIN])


if __name__ == "__main__":
    unittest.main()
