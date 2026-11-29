"""TASK-3176: scripts/buildledger.py, the per-build ledger (the single truth for one build), on the REAL code in a temp dir.

check --for publish is RED on an empty ledger and GREEN with a build line (githash + sha256 of the .ino.bin), a soak or waiver line and a
bench or test line; archive moves a ledger whose last PUBLISHED line is 8 days old and leaves one that is 6 days old and one without a
PUBLISHED line; add never creates a ledger; open creates it from the template. The clock is overridden (--now), nothing sleeps.
RED run: OTGW_BUILDLEDGER_MODULE=<a stub with check() that always passes and archive() that moves nothing> python tests/test_buildledger.py
Run: python tests/test_buildledger.py
"""
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MODULE = Path(os.environ.get("OTGW_BUILDLEDGER_MODULE", REPO / "scripts" / "buildledger.py"))
spec = importlib.util.spec_from_file_location("buildledger_under_test", MODULE)
BL = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BL)

BUILD_FACT = "RELEASE BUILD 1d0c5e459: .ino.bin 2169520 B sha256 d62621202604, size 94.58 %"


class BuildLedger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *args):
        return BL.main(["--dir", str(self.dir), *args])

    def test_open_creates_the_template_and_add_never_creates_a_ledger(self):
        self.assertEqual(self.run_main("add", "9.9.9-x", "me", "note", "no ledger yet"), 3)
        self.assertFalse((self.dir / "9.9.9-x.md").exists())
        self.assertEqual(self.run_main("open", "9.9.9-x"), 0)
        text = (self.dir / "9.9.9-x.md").read_text(encoding="utf-8")
        self.assertIn("## STATUS", text)
        self.assertIn("## Log", text)
        self.assertEqual(self.run_main("--now", "2026-11-29 10:00", "add", "9.9.9-x", "me", "note", "fact | with pipe", "path"), 0)
        rows = BL.read_rows(self.dir / "9.9.9-x.md")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["time"], "2026-11-29 10:00")
        self.assertEqual(rows[0]["fact"], "fact / with pipe")

    def test_check_is_red_on_an_empty_ledger_and_green_with_the_required_lines(self):
        BL.open_ledger("1.0.0-b1", self.dir)
        self.assertEqual(self.run_main("check", "1.0.0-b1", "--for", "publish"), 1)
        missing, _ = BL.check_for_publish("1.0.0-b1", self.dir)
        self.assertEqual(len(missing), 3)
        BL.add("1.0.0-b1", "dev", "build", BUILD_FACT, "", self.dir)
        BL.add("1.0.0-b1", "bench", "soak", "soak 60 min clean", "", self.dir)
        self.assertEqual(self.run_main("check", "1.0.0-b1", "--for", "publish"), 1)   # still no bench or test line
        BL.add("1.0.0-b1", "dev", "test", "run_tests 127 pass 0 fail", "", self.dir)
        self.assertEqual(self.run_main("check", "1.0.0-b1", "--for", "publish"), 0)

    def test_a_waiver_counts_for_the_soak_and_a_build_line_without_a_hash_does_not(self):
        BL.open_ledger("1.0.0-b2", self.dir)
        BL.add("1.0.0-b2", "dev", "build", "built it, looks fine", "", self.dir)
        BL.add("1.0.0-b2", "robert", "waiver", "no extra soak", "", self.dir)
        BL.add("1.0.0-b2", "bench", "bench", "OTA ok", "", self.dir)
        missing, _ = BL.check_for_publish("1.0.0-b2", self.dir)
        self.assertEqual(len(missing), 1)
        self.assertIn("githash", missing[0])
        BL.add("1.0.0-b2", "dev", "build", BUILD_FACT, "", self.dir)
        self.assertEqual(BL.check_for_publish("1.0.0-b2", self.dir)[0], [])

    def test_check_on_a_missing_ledger_fails(self):
        self.assertEqual(self.run_main("check", "0.0.0-none", "--for", "publish"), 1)

    def test_archive_moves_an_8_day_old_published_ledger_and_leaves_the_rest(self):
        for build, when in (("2.0.0-old", "2026-11-21 09:00"), ("2.0.0-new", "2026-11-23 09:00")):
            BL.open_ledger(build, self.dir)
            BL.add(build, "docs", "publish", "PUBLISHED https://example.invalid/release", "", self.dir, now=when)
        BL.open_ledger("2.0.0-draft", self.dir)
        BL.add("2.0.0-draft", "docs", "publish", "DRAFT created", "", self.dir, now="2026-11-01 09:00")
        # dry run: nothing moves
        self.assertEqual(self.run_main("--now", "2026-11-29 09:00", "archive", "--days", "7", "--dry-run"), 0)
        self.assertTrue((self.dir / "2.0.0-old.md").exists())
        # real run: the 8-day-old one moves to archive/2026/, the 6-day-old one and the DRAFT-only one stay
        self.assertEqual(self.run_main("--now", "2026-11-29 09:00", "archive", "--days", "7"), 0)
        self.assertFalse((self.dir / "2.0.0-old.md").exists())
        self.assertTrue((self.dir / "archive" / "2026" / "2.0.0-old.md").exists())
        self.assertTrue((self.dir / "2.0.0-new.md").exists())
        self.assertTrue((self.dir / "2.0.0-draft.md").exists())


class BuildPyHook(unittest.TestCase):
    """build.py append_build_ledger() (REAL function) writes ONE build line after a successful build, best effort."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("build_under_test", REPO / "build.py")
        cls.build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.build)

    def make_project(self, tmp):
        proj = Path(tmp) / "proj"
        (proj / "scripts").mkdir(parents=True)
        (proj / "build").mkdir()
        (proj / "scripts" / "buildledger.py").write_text(MODULE.read_text(encoding="utf-8"), encoding="utf-8")
        semver = "9.9.9-beta.1+abcdef1"
        stem = f"OTGW-firmware-{self.build.asset_slug('esp32-combo')}-{semver}"
        (proj / "build" / f"{stem}.ino.bin").write_bytes(b"A" * 1000)
        (proj / "build" / f"{stem}.littlefs.bin").write_bytes(b"B" * 500)
        (proj / "build" / f"{stem}-flash.zip").write_bytes(b"C" * 700)
        return proj, semver

    def run_hook(self, env):
        with tempfile.TemporaryDirectory() as tmp:
            proj, semver = self.make_project(tmp)
            led = Path(tmp) / "ledgers"
            led.mkdir()
            old = {k: os.environ.get(k) for k in ("OTGW_BUILD_LEDGER_DIR", "OTGW_BUILD_LEDGER")}
            os.environ["OTGW_BUILD_LEDGER_DIR"] = str(led)
            os.environ.pop("OTGW_BUILD_LEDGER", None)
            os.environ.update(env.get("os", {}))
            try:
                if env.get("open"):
                    BL.open_ledger("9.9.9-beta.1", led)
                self.build.append_build_ledger(proj, semver, ["esp32-combo"])
                path = led / "9.9.9-beta.1.md"
                return BL.read_rows(path) if path.exists() else None
            finally:
                for k, v in old.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v

    def test_one_build_line_with_githash_sha256_sizes_and_the_size_gate(self):
        rows = self.run_hook({"open": True})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["type"], "build")
        for needle in ("abcdef1", ".ino.bin 1000 B sha256", ".littlefs.bin 500 B sha256", "flash zip 700 B sha256", "% of the app slot"):
            self.assertIn(needle, rows[0]["fact"])

    def test_no_ledger_is_skipped_silently_and_the_switch_turns_it_off(self):
        self.assertIsNone(self.run_hook({}))                                  # no ledger for the build: nothing is created
        self.assertEqual(self.run_hook({"open": True, "os": {"OTGW_BUILD_LEDGER": "0"}}), [])   # OTGW_BUILD_LEDGER=0: no line


if __name__ == "__main__":
    unittest.main(verbosity=2)
