#!/usr/bin/env python3
"""TASK-3462: scripts/gate.py (areas, one file at a time, ledger line, dirty refusal, artifact sha check).

The area scenarios run the real gate.py on a throw-away git repository with tiny fake test files, so each run is
fast. The classification test runs on THIS repository: every tracked tests/test_*.py and tests/webui/*.test.mjs
must belong to an area or to a family listed in FULL_ONLY_FAMILIES.

Run: python tests/test_gate.py
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATE = REPO / "scripts" / "gate.py"
LEDGER = REPO / "scripts" / "buildledger.py"
sys.path.insert(0, str(REPO / "scripts"))
import gate  # noqa: E402

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid", "PYTHONIOENCODING": "utf-8"}
PASS = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n    def test_b(self): pass\nunittest.main()\n"
FAIL = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): self.fail('red')\nunittest.main()\n"
SKIPPED = "import unittest\nclass T(unittest.TestCase):\n    @unittest.skip('no compiler')\n    def test_a(self): pass\nunittest.main()\n"
STAMP = ("import sys, time, pathlib\nlog = pathlib.Path(sys.argv[0]).with_suffix('.stamp')\n"
         "t0 = time.time(); time.sleep(0.6); t1 = time.time()\nwith open(log, 'w') as f: f.write('%s %f %f\\n' % (sys.argv[0], t0, t1))\n")


def git(root, *args):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, env=ENV)
    assert r.returncode == 0, r.stderr
    return r.stdout


class Scratch:
    def __init__(self, files):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.ledgers = Path(self.tmp.name) / "ledgers"
        self.ledgers.mkdir()
        (self.root / "tests").mkdir(parents=True)
        (self.root / "src" / "OTGW-firmware").mkdir(parents=True)
        (self.root / "src" / "OTGW-firmware" / "version.h").write_text(
            "#define _VERSION_MAJOR 2\n#define _VERSION_MINOR 0\n#define _VERSION_PATCH 0\n"
            "#define _VERSION_PRERELEASE beta.9\n", encoding="utf-8")
        for name, text in files.items():
            (self.root / "tests" / name).write_text(text, encoding="utf-8")
        git(self.root, "init", "-q", "-b", "dev")
        git(self.root, "config", "core.autocrlf", "false")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "base")
        self.sha = git(self.root, "rev-parse", "--short=7", "HEAD").strip()
        self.build = "2.0.0-beta.9+" + self.sha
        self.env = {**ENV, "OTGW_GATE_ROOT": str(self.root), "OTGW_BUILD_LEDGER_DIR": str(self.ledgers)}

    def open_ledger(self):
        subprocess.run([sys.executable, str(LEDGER), "--dir", str(self.ledgers), "open", self.build],
                       capture_output=True, text=True, env=self.env, check=True)

    def ledger_text(self):
        p = self.ledgers / (self.build + ".md")
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def run(self, *args):
        r = subprocess.run([sys.executable, str(GATE), *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=self.env)
        return r.returncode, r.stdout + r.stderr


class Classification(unittest.TestCase):
    def test_every_tracked_test_file_belongs_to_an_area_or_a_listed_family(self):
        unknown = [f for f in gate.tracked_tests(REPO) if gate.classify(f) is None]
        self.assertEqual(unknown, [], "these test files belong to no area: add the family to FULL_ONLY_FAMILIES in "
                         "scripts/gate.py (or to an area) on purpose: %r" % unknown[:10])

    def test_a_new_family_is_unclassified_until_listed(self):
        self.assertIsNone(gate.classify("tests/test_zzznewfamily_x.py"))
        self.assertEqual(gate.classify("tests/test_sat_x.py"), "sat")
        self.assertEqual(gate.classify("tests/test_otd_x.py"), "otd")
        self.assertEqual(gate.classify("tests/webui/a.test.mjs"), "webui")
        self.assertEqual(gate.classify("tests/test_rest_x.py"), "full")

    def test_areas_are_disjoint_and_full_is_the_union(self):
        full = set(gate.files_for("full", REPO))
        parts = [set(gate.files_for(a, REPO)) for a in ("sat", "otd", "webui")]
        self.assertTrue(all(not (parts[i] & parts[j]) for i in range(3) for j in range(i + 1, 3)))
        self.assertTrue(set().union(*parts) <= full)


class Areas(unittest.TestCase):
    def setUp(self):
        self.s = Scratch({"test_sat_a.py": PASS, "test_sat_b.py": FAIL, "test_sat_c.py": SKIPPED,
                          "test_otd_a.py": PASS, "test_rest_a.py": PASS})
        self.addCleanup(self.s.tmp.cleanup)
        self.s.open_ledger()

    def test_red_a_failing_file_exits_non_zero_and_names_the_file(self):
        rc, out = self.s.run("sat")
        self.assertEqual(rc, 1, out)
        self.assertIn("FAIL    test_sat_b.py", out)
        self.assertIn("OK      test_sat_a.py", out)
        self.assertIn("SKIP    test_sat_c.py", out)

    def test_green_an_area_without_failures_exits_zero(self):
        rc, out = self.s.run("otd")
        self.assertEqual(rc, 0, out)
        self.assertIn("files 1, passed 1, failed 0, skipped 0, tests 2", out)

    def test_ledger_line_holds_area_counts_sha_and_tree_state(self):
        self.s.run("sat")
        text = self.s.ledger_text()
        line = [l for l in text.splitlines() if "gate sat" in l][0]
        self.assertIn("| test |", line)
        self.assertIn("files 3 passed 1 failed 1 skipped 1", line)
        self.assertIn("sha " + self.s.sha, line)
        self.assertIn("tree clean", line)

    def test_missing_ledger_is_said_and_not_created(self):
        rc, out = self.s.run("otd", "--build", "2.0.0-beta.9+aaaaaaa")
        self.assertEqual(rc, 0, out)
        self.assertIn("no ledger for build 2.0.0-beta.9+aaaaaaa", out)
        self.assertFalse((self.s.ledgers / "2.0.0-beta.9+aaaaaaa.md").exists())

    def test_only_marks_the_ledger_line_partial(self):
        self.s.run("sat", "--only", "test_sat_a.py")
        self.assertIn("PARTIAL (--only test_sat_a.py)", self.s.ledger_text())

    def test_full_refuses_a_dirty_tree_and_allow_dirty_says_so_in_the_ledger(self):
        (self.s.root / "tests" / "test_rest_a.py").write_text(PASS + "# edit\n", encoding="utf-8")
        rc, out = self.s.run("full")
        self.assertEqual(rc, 2, out)
        self.assertIn("refused: the tree is dirty", out)
        self.assertNotIn("gate full", self.s.ledger_text())
        rc, out = self.s.run("full", "--allow-dirty", "--only", "test_rest_a.py")
        self.assertEqual(rc, 0, out)
        self.assertIn("tree DIRTY", self.s.ledger_text())

    def test_full_on_a_clean_tree_runs(self):
        rc, out = self.s.run("full", "--only", "test_otd_a.py", "--only", "test_rest_a.py")
        self.assertEqual(rc, 0, out)

    def overlaps(self, area, family):
        """Runs three files of 0.6 s with --jobs 4 and says whether two of them ran at the same time."""
        s = Scratch({"test_%s_%s.py" % (family, x): STAMP for x in "pqr"})
        self.addCleanup(s.tmp.cleanup)
        rc, out = s.run(area, "--no-ledger", "--jobs", "4")
        self.assertEqual(rc, 0, out)
        rows = sorted(tuple(map(float, l.split()[1:])) for l in
                      (p.read_text() for p in (s.root / "tests").glob("*.stamp")))
        self.assertEqual(len(rows), 3)
        return any(a1 > b0 + 0.001 for (_, a1), (b0, _) in zip(rows, rows[1:]))

    def test_sat_and_otd_never_overlap_files_even_with_jobs(self):
        for area in ("sat", "otd"):
            self.assertFalse(self.overlaps(area, area), "two %s files ran at the same time" % area)

    def test_full_with_jobs_does_overlap_so_the_check_above_can_see_it(self):
        self.assertTrue(self.overlaps("full", "rest"))


class SeamGap(unittest.TestCase):
    """The gap of 2026-12-16 in miniature: a function a test slices out of the source gained a call whose stub the
    host test lacks. The host test is red, the gate for the area is red; with the stub it is green. (The real
    files are tests/test_sat_restart_quiet.py and tests/test_sat_ot_loss.py on b9a916933; the real run is in the
    task notes. This miniature re-implements nothing of the firmware: it proves the gate, not the firmware.)"""
    SLICE_TEST = ("import unittest\nSRC = open('src/OTGW-firmware/x.ino').read()\nSTUBS = open('tests/stubs.h').read()\n"
                  "class T(unittest.TestCase):\n    def test_every_called_name_has_a_stub(self):\n"
                  "        for name in ('satFlameRequestBreak',):\n            if name + '(' in SRC:\n"
                  "                self.assertIn(name, STUBS, 'C3861 %s not found' % name)\nunittest.main()\n")

    def build(self, with_stub):
        s = Scratch({"test_sat_slice.py": self.SLICE_TEST, "stubs.h": "static void other() {}\n" + (
            "static void satFlameRequestBreak() {}\n" if with_stub else "")})
        self.addCleanup(s.tmp.cleanup)
        (s.root / "src" / "OTGW-firmware" / "x.ino").write_text("void f() { satFlameRequestBreak(); }\n", encoding="utf-8")
        git(s.root, "add", "-A"); git(s.root, "commit", "-q", "-m", "seam")
        return s

    def test_red_without_the_stub_green_with_it(self):
        red = self.build(False)
        rc, out = red.run("sat", "--no-ledger")
        self.assertEqual(rc, 1, out)
        self.assertIn("FAIL    test_sat_slice.py", out)
        green = self.build(True)
        rc, out = green.run("sat", "--no-ledger")
        self.assertEqual(rc, 0, out)


class Artifact(unittest.TestCase):
    def setUp(self):
        self.s = Scratch({"test_sat_a.py": PASS})
        self.addCleanup(self.s.tmp.cleanup)
        self.good = Path(self.s.tmp.name) / "OTGW-firmware-esp32-combo-2.0.0-beta.9+1111111.ino.bin"
        self.good.write_bytes(b"image of the build the ledger names")
        self.other = Path(self.s.tmp.name) / "OTGW-firmware-esp32-combo-2.0.0-beta.9+2222222.ino.bin"
        self.other.write_bytes(b"image of another build")
        sha = hashlib.sha256(self.good.read_bytes()).hexdigest()
        self.s.build = "2.0.0-beta.9+1111111"
        self.s.open_ledger()
        subprocess.run([sys.executable, str(LEDGER), "--dir", str(self.s.ledgers), "add", self.s.build, "poc-dev",
                        "build", "BUILD %s: .ino.bin sha256 %s" % (self.s.build, sha[:12]), "build/"],
                       capture_output=True, text=True, env=self.s.env, check=True)

    def test_green_the_artifact_the_ledger_names(self):
        rc, out = self.s.run("artifact", str(self.good))
        self.assertEqual(rc, 0, out)
        self.assertIn("artifact OK", out)

    def test_red_an_artifact_of_another_build_against_the_ledger(self):
        rc, out = self.s.run("artifact", str(self.other), "--build", self.s.build)
        self.assertEqual(rc, 1, out)
        self.assertIn("MISMATCH", out)

    def test_no_ledger_is_a_usage_problem(self):
        rc, out = self.s.run("artifact", str(self.other))
        self.assertEqual(rc, 2, out)
        self.assertIn("no ledger for build 2.0.0-beta.9+2222222", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
