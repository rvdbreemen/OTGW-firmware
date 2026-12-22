#!/usr/bin/env python3
"""TASK-3639: the build refuses when a compiled-in submodule's checkout differs from the gitlink in HEAD.

On 2026-12-21 two worktrees had src/libraries/OpenTherm checked out at 51aa68e while HEAD recorded e150abf; a build
there ships the old library under the new githash. scripts/submodule_check.check_drift() compares, per BUILD submodule,
`git ls-tree HEAD <path>` with the checkout's HEAD and looks for modified tracked files. Read-only: it never checks
anything out. One line on pass, on skip and on refusal (exit 2). OTGW_SUBMODULE_DRIFT_OK=<reason> lets a lane build a
deliberate local library commit, with a WARNING line in the build log; an empty reason refuses.

The cases run on a throw-away superproject with a throw-away library as submodule. build.py itself is not run (no build
slot, coordinator 2026-12-21): its call order is checked in the source (test_k); the first real build on dev shows the
pass line.
Run: python tests/test_submodule_drift.py
"""
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import submodule_check as sc  # noqa: E402

LIB = "src/libraries/OpenTherm"
WANTED = {"OpenTherm": (LIB, "src/OpenTherm.h")}
ENV = "OTGW_SUBMODULE_DRIFT_OK"


def git(cwd, *args):
    return subprocess.run(["git", "-c", "protocol.file.allow=always", "-c", "user.name=t", "-c", "user.email=t@t",
                           "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args], cwd=str(cwd),
                          check=True, capture_output=True, text=True).stdout.strip()


class Drift(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="drift3639-"))
        lib = self.tmp / "lib"
        (lib / "src").mkdir(parents=True)
        git(lib, "init", "-q", "-b", "main")
        (lib / "src" / "OpenTherm.h").write_text("// v1\n")
        git(lib, "add", "-A"); git(lib, "commit", "-q", "-m", "v1")
        self.lib_v1 = git(lib, "rev-parse", "HEAD")
        (lib / "src" / "OpenTherm.h").write_text("// v2\n")
        git(lib, "commit", "-q", "-am", "v2")
        self.lib_v2 = git(lib, "rev-parse", "HEAD")
        self.sup = self.tmp / "sup"
        self.sup.mkdir()
        git(self.sup, "init", "-q", "-b", "dev")
        git(self.sup, "submodule", "add", "-q", str(lib), LIB)
        git(self.sup, "commit", "-q", "-m", "add lib at v2")
        self.sub = self.sup / LIB

    def tearDown(self):
        import shutil
        def onerr(f, p, _e):
            os.chmod(p, 0o700); f(p)
        shutil.rmtree(self.tmp, onerror=onerr)

    def run_drift(self, env=None, root=None):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with mock.patch.dict(os.environ, env or {}, clear=False), redirect_stdout(out), redirect_stderr(err):
            if not env:
                os.environ.pop(ENV, None)
            try:
                sc.check_drift(root or self.sup, WANTED)
            except SystemExit as e:
                code = e.code
        return code, out.getvalue() + err.getvalue()

    def test_a_match_passes_with_one_line(self):
        code, text = self.run_drift()
        self.assertEqual(code, 0, text)
        lines = [ln for ln in text.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 1, text)
        self.assertIn("match HEAD", lines[0])
        self.assertIn(self.lib_v2[:7], lines[0])

    def test_b_older_checkout_is_refused_with_both_commits_and_the_fix(self):
        git(self.sub, "checkout", "-q", self.lib_v1)
        code, text = self.run_drift()
        self.assertEqual(code, 2, text)
        self.assertIn("REFUSED", text)
        self.assertIn(self.lib_v1[:7], text)
        self.assertIn(self.lib_v2[:7], text)
        self.assertIn(git(self.sup, "rev-parse", "--short", "HEAD"), text)     # which commit HEAD is
        self.assertIn(f"git submodule update -- {LIB}.", text)                    # only the drifted path
        self.assertIn(ENV, text)

    def test_c_modified_tracked_file_is_refused(self):
        (self.sub / "src" / "OpenTherm.h").write_text("// local edit\n")
        code, text = self.run_drift()
        self.assertEqual(code, 2, text)
        self.assertIn("modified", text)
        # A submodule update keeps local edits, so the fix names the edits instead (coordinator 2026-12-21).
        self.assertIn(f"git -C {LIB} status", text)
        self.assertNotIn("git submodule update", text)

    def test_d_untracked_file_in_the_library_is_not_drift(self):
        (self.sub / "notes.txt").write_text("x\n")
        code, text = self.run_drift()
        self.assertEqual(code, 0, text)

    def test_e_opt_out_with_a_reason_warns_and_continues(self):
        git(self.sub, "checkout", "-q", self.lib_v1)
        code, text = self.run_drift({ENV: "OT timing epic B2 builds a local library commit"})
        self.assertEqual(code, 0, text)
        self.assertIn("WARNING", text)
        self.assertIn("OT timing epic B2 builds a local library commit", text)
        self.assertIn(self.lib_v1[:7], text)

    def test_f_empty_reason_is_refused(self):
        git(self.sub, "checkout", "-q", self.lib_v1)
        for blank in ("", "   "):
            code, text = self.run_drift({ENV: blank})
            self.assertEqual(code, 2, text)
            self.assertIn(ENV, text)

    def test_g_a_lane_that_commits_the_gitlink_bump_passes(self):
        git(self.sub, "checkout", "-q", self.lib_v1)
        git(self.sup, "add", LIB)
        git(self.sup, "commit", "-q", "-m", "lane: pin the library at v1 on purpose")
        code, text = self.run_drift()
        self.assertEqual(code, 0, text)
        self.assertIn(self.lib_v1[:7], text)

    def test_h_not_initialised_is_left_to_check(self):
        git(self.sup, "submodule", "deinit", "-q", "-f", LIB)
        code, text = self.run_drift()
        self.assertEqual(code, 0, text)
        self.assertNotIn("REFUSED", text)
        with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
            sc.check(self.sup, WANTED)                                         # the TASK-1725 message, not a drift one
        self.assertIn("Missing git submodule", err.getvalue())

    def test_i_not_a_git_checkout_is_skipped_with_one_line(self):
        plain = self.tmp / "plain" / LIB / "src"
        plain.mkdir(parents=True)
        (plain / "OpenTherm.h").write_text("x\n")
        code, text = self.run_drift(root=self.tmp / "plain")
        self.assertEqual(code, 0, text)
        self.assertIn("skipped", text)

    def test_l_quiet_mode_returns_the_line_for_the_build_log(self):
        # build.py opens its log after the lock; the pass or WARNING line must still reach the log (dev-2's build
        # 74f83da2c showed the pass line on the console only, 2026-12-21).
        git(self.sub, "checkout", "-q", self.lib_v1)
        out = io.StringIO()
        with mock.patch.dict(os.environ, {ENV: "epic B2"}), redirect_stdout(out), redirect_stderr(out):
            line = sc.check_drift(self.sup, WANTED, echo=False)
        self.assertEqual(out.getvalue(), "", "echo=False prints nothing")
        self.assertTrue(line.startswith("WARNING: submodule drift allowed"), line)
        git(self.sub, "checkout", "-q", self.lib_v2)
        with redirect_stdout(out):
            line = sc.check_drift(self.sup, WANTED, echo=False)
        self.assertIn("match HEAD", line)

    def test_j_build_set_never_holds_the_register_or_other_projects(self):
        paths = [p for p, _ in sc.BUILD.values()]
        self.assertEqual(sorted(sc.BUILD), ["OpenTherm", "SimpleTelnet"])
        self.assertNotIn("docs/sat/decisions", paths)
        self.assertNotIn("other-projects", paths)

    def test_k_build_py_calls_it_after_check_and_before_the_lock_and_run_tests_does_not(self):
        bp = (ROOT / "build.py").read_text(encoding="utf-8")
        main = bp[bp.index("def main():"):]
        self.assertLess(main.index("submodule_check.check("), main.index("submodule_check.check_drift("))
        self.assertLess(main.index("submodule_check.check_drift("), main.index("acquire_build_lock("))
        self.assertIn("echo=False", main[main.index("submodule_check.check_drift("):main.index("acquire_build_lock(")])
        log_at = main.index("start_build_log(")
        self.assertRegex(main[log_at:log_at + 600], r"print\(_drift_line\)", "the drift line goes into the build log")
        rt = (ROOT / "scripts" / "run_tests.py").read_text(encoding="utf-8")
        self.assertNotIn("check_drift", rt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
