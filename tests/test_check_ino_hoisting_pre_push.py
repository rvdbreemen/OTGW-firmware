"""The pre-push hook runs tests/test_ino_prototype_hoisting.py for a push that changes an .ino or .h (TASK-3494).

Runs the REAL .githooks/pre-push and scripts/check_ino_hoisting_pre_push.py in a scratch git repo. HOOK_DIR=<dir with a
.githooks/pre-push> runs another hook text (old-versus-fix: the hook from before this change lets the bad shape through).
Run: python tests/test_check_ino_hoisting_pre_push.py
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = Path(os.environ.get("HOOK_DIR") or ROOT) / ".githooks" / "pre-push"
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]

GOOD = "enum Res { A = 0 };\nstatic Res fill(bool x);\nstatic Res fill(bool x) {\n  return A;\n}\n"
BAD = "enum Res { A = 0 };\nstatic Res fill(bool x) {\n  return A;\n}\n"        # the TASK-3429 shape: a return type declared later
MAIN = "void setup() {\n}\n"


def git(d, *a):
    return subprocess.run(GIT + list(a), cwd=d, check=True, capture_output=True, text=True).stdout.strip()


class PrePushHoisting(unittest.TestCase):
    def repo(self, d):
        git(d, "init", "-q")
        (Path(d) / "scripts").mkdir()
        (Path(d) / "tests").mkdir()
        (Path(d) / "src" / "OTGW-firmware").mkdir(parents=True)
        shutil.copy(ROOT / "scripts" / "check_ino_hoisting_pre_push.py", Path(d) / "scripts")
        shutil.copy(ROOT / "tests" / "test_ino_prototype_hoisting.py", Path(d) / "tests")
        (Path(d) / "src" / "OTGW-firmware" / "OTGW-firmware.ino").write_text(MAIN)
        # the pattern test_the_gate_sees_the_existing_pattern asks the sketch for (as in OTDirect.ino)
        (Path(d) / "src" / "OTGW-firmware" / "OTDirect.ino").write_text(
            "struct FlameRatioBuf { int a; };\nstatic void flameRatioBufCommit(FlameRatioBuf &b);\nstatic void flameRatioBufCommit(FlameRatioBuf &b) {\n}\n")
        (Path(d) / "README").write_text("x")
        git(d, "add", "-A")
        git(d, "commit", "-q", "-m", "base")
        return git(d, "rev-parse", "HEAD")

    def push(self, d, base, tip, hook=None):
        refs = f"refs/heads/lane {tip} refs/heads/dev {base}\n"
        return subprocess.run(["sh", str(hook or HOOK)], cwd=d, input=refs, capture_output=True, text=True)

    def commit(self, d, rel, text):
        p = Path(d) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        git(d, "add", "-A")
        git(d, "commit", "-q", "-m", "change")
        return git(d, "rev-parse", "HEAD")

    def test_bad_shape_in_an_ino_is_refused_and_the_fixed_shape_passes(self):
        with tempfile.TemporaryDirectory() as d:
            base = self.repo(d)
            bad = self.commit(d, "src/OTGW-firmware/zzz.ino", BAD)
            r = self.push(d, base, bad)
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertIn("test_ino_prototype_hoisting", r.stderr)
            self.assertIn("fill", r.stderr)
            good = self.commit(d, "src/OTGW-firmware/zzz.ino", GOOD)
            r = self.push(d, base, good)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_pushed_commit_is_checked_not_the_working_tree(self):
        with tempfile.TemporaryDirectory() as d:
            base = self.repo(d)
            bad = self.commit(d, "src/OTGW-firmware/zzz.ino", BAD)
            (Path(d) / "src" / "OTGW-firmware" / "zzz.ino").write_text(GOOD)      # dirty fix, not committed
            self.assertEqual(self.push(d, base, bad).returncode, 1)

    def test_a_header_change_runs_it_and_a_push_without_ino_or_h_does_not(self):
        with tempfile.TemporaryDirectory() as d:
            base = self.repo(d)
            Path(d, "tests", "test_ino_prototype_hoisting.py").write_text("import sys\nsys.exit(7)\n")   # a stub that fails when it runs
            git(d, "add", "-A")
            git(d, "commit", "-q", "-m", "stub")
            base = git(d, "rev-parse", "HEAD")
            docs = self.commit(d, "docs/x.md", "x")
            self.assertEqual(self.push(d, base, docs).returncode, 0, "no .ino or .h: not run")
            hdr = self.commit(d, "src/OTGW-firmware/x.h", "// header\n")
            self.assertEqual(self.push(d, base, hdr).returncode, 1, ".h change: run (the stub fails)")
            other = self.commit(d, "src/OTGW-firmware/data/app.js", "x")
            self.assertEqual(self.push(d, hdr, other).returncode, 0, "a src file that is not .ino or .h: not run")

    def test_release_a_delete_and_a_tag_are_not_checked(self):
        with tempfile.TemporaryDirectory() as d:
            base = self.repo(d)
            bad = self.commit(d, "src/OTGW-firmware/zzz.ino", BAD)
            for refs in (f"refs/heads/x {bad} refs/heads/release/1.x {base}\n", f"(delete) {'0' * 40} refs/heads/dev {base}\n",
                         f"refs/tags/t {bad} refs/tags/t {'0' * 40}\n"):
                r = subprocess.run(["sh", str(HOOK)], cwd=d, input=refs, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, refs + r.stderr)


if __name__ == "__main__":
    unittest.main()
