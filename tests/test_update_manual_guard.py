"""TASK-3241 M3 guard: the manual upload path (ota_flash.py, curl, flash_otgw.sh) is not edited by the GitHub-source work.

Robert, 2026-12-03 23:31: "Make sure you can do upgrade directly from github, but don't remove manual binary upload".
The behaviour itself is pinned by the existing tests listed below, which must stay green and unchanged; this guard checks
that a branch does not touch them or the scripts they test. On origin/dev itself the diff is empty, so it passes there.
"""
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PINNED = [
    "tests/test_ota_flash.py",
    "tests/test_firmware_ota_path.py",
    "tests/test_fs_ota_refusal_before_unmount.py",
    "tests/test_fs_update_keep.py",
    "tests/test_flash_otgw_sh_update.py",
    "scripts/ota_flash.py",
    "flash_otgw.sh",
    "flash_otgw.bat",
]


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


class ManualPathGuard(unittest.TestCase):
    def test_pinned_files_exist(self):
        for rel in PINNED:
            self.assertTrue((ROOT / rel).exists(), rel + " is part of the manual path and must exist")

    def test_branch_does_not_edit_them(self):
        base = git("merge-base", "HEAD", "origin/dev")
        if base.returncode != 0:
            self.skipTest("no origin/dev to compare with")
        diff = git("diff", "--name-only", base.stdout.strip(), "HEAD", "--", *PINNED)
        self.assertEqual(diff.returncode, 0, diff.stderr)
        self.assertEqual(diff.stdout.split(), [], "the manual path files changed on this branch")


if __name__ == "__main__":
    unittest.main()
