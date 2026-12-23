#!/usr/bin/env python3
"""The backlog guard hook (.claude/hooks/backlog-mcp-guard.py) as Claude Code runs it: JSON on stdin, exit 2 blocks, exit 0 allows.

    python tests/test_backlog_guard.py
    BACKLOG_GUARD=<path> python tests/test_backlog_guard.py      # run the same tests against another copy
"""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = Path(os.environ.get("BACKLOG_GUARD", ROOT / ".claude" / "hooks" / "backlog-mcp-guard.py"))
T = "backlog/tasks/task-1 - A-title.md"
Q = f'"{T}"'


def run(payload):
    data = payload if isinstance(payload, str) else json.dumps(payload)
    return subprocess.run([sys.executable, str(HOOK)], input=data, capture_output=True, text=True, encoding="utf-8")


class Guard(unittest.TestCase):
    def check(self, code, command, tool="Bash"):
        with self.subTest(command=command):
            p = run({"tool_name": tool, "tool_input": {"command": command}})
            self.assertEqual(p.returncode, code, p.stderr)
            if code == 2:
                self.assertIn("backlog CLI", p.stderr)

    def test_edit_tools(self):
        for tool in ("Edit", "Write", "MultiEdit"):
            self.assertEqual(run({"tool_name": tool, "tool_input": {"file_path": f"C:\\r\\{T}".replace("/", "\\")}}).returncode, 2)
            self.assertEqual(run({"tool_name": tool, "tool_input": {"file_path": "docs/backlog/tasks.md"}}).returncode, 0)

    def test_shell_writes_are_blocked(self):
        for c in (f"echo x > {Q}", f"echo x >> {Q}", f"echo x >{Q}", f"echo x &> {Q}", f"cat <<'E' > {Q}\nbody\nE",
                  f"printf x | tee {Q}", f"printf x | tee -a {Q}", f"sed -i 's/a/b/' {Q}", f"sed -i.bak 's/a/b/' {Q}",
                  f"sed -E -i 's/a/b/' {Q}", f"sed --in-place 's/a/b/' {Q}", f"perl -pi -e 's/a/b/' {Q}", f"truncate -s 0 {Q}",
                  f"cp /tmp/x.md {Q}", f"mv -f /tmp/x.md {Q}", "cp /tmp/x.md backlog/tasks/", f"dd if=/tmp/x of={Q}",
                  "sed -i 's/a/b/' backlog/tasks/task-1*.md", f"cd /r && git status; sed -i 's/a/b/' /r/{Q}",
                  f"git status\nsed -i 's/a/b/' {Q}", f"(echo x > {Q})", f"FOO=1 sed -i 's/a/b/' {Q}",
                  f"python3 -c \"open('{T}','w').write('x')\"", f"python3 - <<'E'\nfrom pathlib import Path\nPath('{T}').write_text('x')\nE",
                  f"node -e \"require('fs').writeFileSync('{T}','x')\""):
            self.check(2, c)

    def test_finished_and_archived_tasks_are_guarded_too(self):   # TASK-3739: 2.x keeps finished tasks in completed/
        for d in ("completed", "archive/tasks"):
            f = f"backlog/{d}/task-1 - A-title.md"
            self.assertEqual(run({"tool_name": "Edit", "tool_input": {"file_path": "/r/" + f}}).returncode, 2, f)
            for c in (f'echo x > "{f}"', f"sed -i 's/a/b/' \"{f}\"", f"cp /tmp/x.md backlog/{d}/",
                      f"python3 -c \"open('{f}','w').write('x')\""):
                self.check(2, c)
            self.check(0, f'cat "{f}"')
            self.check(0, f'git mv "{f}" "{T}"')

    def test_powershell_writes_are_blocked(self):
        t = '"C:\\r\\backlog\\tasks\\task-1 - A-title.md"'
        for c in (f"Set-Content -Path {t} -Value x", f"'x' | Out-File {t}", f"Add-Content {t} 'x'", f"'x' > {t}", f"Copy-Item C:\\t\\x.md {t}"):
            self.check(2, c, "PowerShell")
        self.check(0, f"Get-Content {t}", "PowerShell")
        self.check(0, f"Get-Content {t} | Set-Content C:\\t\\copy.md", "PowerShell")

    def test_reading_is_allowed(self):
        for c in (f"cat {Q}", f"grep -rn 'x > y' {Q}", "ls backlog/tasks/ | head > /tmp/list.txt", f"sed -n 1,20p {Q}", f"cp {Q} /tmp/copy.md",
                  f"cat {Q} > /tmp/copy.md", f"grep x {Q} 2>/dev/null", f"sed 's/-i/x/' {Q}", f"python3 -c \"print(open('{T}').read())\"",
                  f"diff {Q} /tmp/x.md 2>&1 | tee /tmp/diff.txt", f"perl -ne 'print if /x/' {Q}", "wc -l < backlog/tasks/task-1.md"):
            self.check(0, c)

    def test_the_cli_is_allowed_whatever_a_note_says(self):
        for c in (f"backlog task edit 1 --append-notes \"never run sed -i on {T}\"", f"backlog task edit 1 --append-notes 'echo x > {T}'",
                  f"backlog task edit 1 --plan \"$(cat <<'E'\nsed -i 's/a/b/' {T}\necho x > {T}\nE\n)\"", "backlog task create 'T' > /tmp/out.txt"):
            self.check(0, c)

    def test_git_and_removal_are_allowed(self):
        for c in (f"git add {Q}", f"git commit -m 'TASK-1: x' -- {Q}", f"git mv {Q} 'backlog/tasks/task-2 - A-title.md'", f"git restore {Q}",
                  f"git checkout --theirs {Q}", f"rm {Q}", f"git show HEAD:{Q} > /tmp/old.md"):
            self.check(0, c)

    def test_other_files_are_allowed(self):
        for c in ("sed -i 's/a/b/' docs/a.md", "echo x > backlog/config.yml", f"echo '{T}' > /tmp/list.txt"):
            self.check(0, c)

    def test_it_fails_open(self):
        self.assertEqual(run("not json").returncode, 0)
        for payload in ([], {}, {"tool_name": "Bash"}, {"tool_name": "Bash", "tool_input": "x"}, {"tool_name": None, "tool_input": None}):
            with self.subTest(payload=payload):
                self.assertEqual(run(payload).returncode, 0)
        self.check(0, f"echo 'an unclosed quote > {T}")

    def test_settings_wire_the_guard_to_every_tool_it_checks(self):
        cfg = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        got = [e["matcher"] for e in cfg["hooks"]["PreToolUse"] if any("backlog-mcp-guard.py" in h["command"] for h in e["hooks"])]
        self.assertEqual(len(got), 1)
        self.assertEqual(set(got[0].split("|")), {"Bash", "PowerShell", "Write", "Edit", "MultiEdit"})


if __name__ == "__main__":
    unittest.main()
