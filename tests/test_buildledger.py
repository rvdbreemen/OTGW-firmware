"""TASK-3176: scripts/buildledger.py, the per-build ledger (the single truth for one build), on the REAL code in a temp dir.

check --for publish is RED on an empty ledger and GREEN with a build line (githash + sha256 of the .ino.bin), a soak or waiver line and a
bench or test line; archive moves a ledger whose last PUBLISHED line is 8 days old and leaves one that is 6 days old and one without a
PUBLISHED line; add never creates a ledger; open creates it from the template. The clock is overridden (--now), nothing sleeps.
RED run: OTGW_BUILDLEDGER_MODULE=<a stub with check() that always passes and archive() that moves nothing> python tests/test_buildledger.py
Run: python tests/test_buildledger.py
"""
import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MODULE = Path(os.environ.get("OTGW_BUILDLEDGER_MODULE", REPO / "scripts" / "buildledger.py"))
spec = importlib.util.spec_from_file_location("buildledger_under_test", MODULE)
BL = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BL)

BUILD_EXAMPLE = "build | BUILD 2.0.0-beta.504+1d0c5e4: .ino.bin 2169520 B sha256 d62621202604"
BUILD_FACT = "RELEASE BUILD 1d0c5e459: .ino.bin 2169520 B sha256 d62621202604, size 94.58 %"


class BuildLedger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *args):
        return BL.main(["--dir", str(self.dir), *args])

    def append_old_row(self, build, fact):
        """A build row as an older script wrote it, without the check of add()."""
        with open(BL.ledger_path(build, self.dir), "a", encoding="utf-8", newline="\n") as handle:
            handle.write(f"| 2026-12-23 10:00 | dev | build | {fact} |  |\n")

    def refused_build_line(self, fact):
        """TASK-3810: add ends with 4, writes nothing, and the message is returned."""
        led = "2.0.0-beta.9+1d0c5e4"
        BL.open_ledger(led, self.dir)
        before = BL.ledger_path(led, self.dir).read_bytes()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.run_main("add", led, "dev", "build", fact)
        self.assertEqual(code, 4, fact)
        self.assertEqual(BL.ledger_path(led, self.dir).read_bytes(), before)
        self.assertIn(BUILD_EXAMPLE, out.getvalue())
        return out.getvalue().split("Example:")[0]

    def test_add_refuses_a_build_line_without_a_githash(self):
        said = self.refused_build_line("BUILD: .ino.bin 2169520 B sha256 d62621202604")
        self.assertIn("githash", said)
        self.assertNotIn("sha256", said)

    def test_add_refuses_a_build_line_without_the_ino_bin(self):
        said = self.refused_build_line("BUILD 2.0.0-beta.9+1d0c5e4: app 2169520 B sha256 d62621202604")
        self.assertIn(".ino.bin", said)
        self.assertNotIn("githash", said)
        self.assertNotIn("sha256", said)

    def test_add_refuses_a_build_line_without_the_sha256(self):
        for fact in ("BUILD 2.0.0-beta.9+1d0c5e4: .ino.bin 2169520 B",
                     "BUILD 2.0.0-beta.9+1d0c5e4: .ino.bin 2169520 B sha256 d6262120"):   # 8 hex is too short
            said = self.refused_build_line(fact)
            self.assertIn("sha256", said)
            self.assertNotIn("githash", said)

    def test_add_names_everything_that_is_missing(self):
        said = self.refused_build_line("static RAM 224136 B")
        for word in ("githash", ".ino.bin", "sha256"):
            self.assertIn(word, said)

    def test_complete_build_lines_are_written_and_other_types_are_not_checked(self):
        led = "2.0.0-beta.9"
        BL.open_ledger(led, self.dir)
        good = [BUILD_FACT, BUILD_EXAMPLE.split(" | ")[1],
                "BUILD 2.0.0-beta.9+1234567: .ino.bin 2169520 B sha256 123456789012",     # hashes of digits only
                "sha256 .ino.bin 753267e9fb59230006d3db5212e41112f8d1d7206b738b1e2d073cd51465bdec, commit eab86695c"]
        for fact in good:
            self.assertEqual(self.run_main("add", led, "dev", "build", fact), 0, fact)
        for typ in BL.TYPES:
            if typ != "build":
                self.assertEqual(self.run_main("add", led, "dev", typ, "static RAM 224136 B"), 0, typ)
        rows = BL.read_rows(BL.ledger_path(led, self.dir))
        self.assertEqual([r["fact"] for r in rows if r["type"] == "build"], good)
        self.assertEqual(len(rows), len(good) + len(BL.TYPES) - 1)

    def test_the_name_without_the_first_dot_is_complete(self):
        # the build line of beta.861, shortened: it says "ino.bin", as many real lines do
        self.assertEqual(BL.build_line_problems("BUILD 2.0.0-beta.861+a71e7f4 from a71e7f471, rc 0. ino.bin 2352096 B; sha256 2e6a454d95528e56118f6b1a"), [])
        self.assertEqual(BL.build_line_problems("BUILD 2.0.0-beta.861+a71e7f4: app 2352096 B sha256 2e6a454d95528e56118f6b1a"), ["the word .ino.bin"])

    def test_add_and_check_judge_the_same_line_the_same_way(self):
        """One rule: check --for publish asks for a build line exactly when add refuses the only build line there is."""
        facts = [BUILD_FACT, "BUILD: .ino.bin 1 B sha256 d62621202604", "BUILD 1d0c5e4: app 1 B sha256 d62621202604",
                 "BUILD 1d0c5e4: .ino.bin 1 B", "BUILD 2.0.0-beta.9+1234567: .ino.bin 1 B sha256 123456789012"]
        for n, fact in enumerate(facts):
            led = f"1.0.{n}-b1"
            BL.open_ledger(led, self.dir)
            refused = self.run_main("add", led, "dev", "build", fact) == 4
            if refused:
                self.append_old_row(led, fact)
            missing, _ = BL.check_for_publish(led, self.dir)
            self.assertEqual(any("'build' line" in m for m in missing), refused, fact)

    def test_two_half_build_lines_are_not_one_complete_line(self):
        led = "1.0.0-b7"
        BL.open_ledger(led, self.dir)
        self.append_old_row(led, "candidate b4467c7e8 built")
        self.append_old_row(led, "image .ino.bin sha256 d62621202604")
        missing, _ = BL.check_for_publish(led, self.dir)
        self.assertTrue(any("'build' line" in m for m in missing), missing)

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

    def test_a_field_line_is_a_valid_type_and_never_satisfies_the_publish_gate(self):
        """TASK-3387: the field-proof evaluator writes type 'field'. It is a fact about the field, not a bench or soak on hardware:
        a ledger with a field line and nothing else is still red for publish."""
        BL.open_ledger("2.0.0-beta.9", self.dir)
        self.assertEqual(self.run_main("--now", "2026-12-10 23:30", "add", "2.0.0-beta.9", "field-proof", "field",
                                       "TASK-3277 AC2 INSUFFICIENT: units 1 of 2", "inputs 1a2b3c4d"), 0)
        rows = BL.read_rows(self.dir / "2.0.0-beta.9.md")
        self.assertEqual([r["type"] for r in rows], ["field"])
        self.assertIn("INSUFFICIENT", rows[0]["fact"])
        self.assertIn("field", BL.TYPES)
        missing, _ = BL.check_for_publish("2.0.0-beta.9", self.dir)
        self.assertEqual(len(missing), 3, "a field line must not count as the build, hardware or test leg")

    def test_a_field_line_never_carries_a_whole_telemetry_id(self):
        """TASK-3387: a field row holds the first 4 characters of a unit id. The refusal is by the names of the unit folders under
        remote-telemetry/ (a shape rule would hit ordinary 10-letter words) and by the legacy otgw-<12 hex> form (it embeds a MAC)."""
        root = self.dir / "fd"
        led = root / "_builds"
        (root / "remote-telemetry" / "abcdef2345").mkdir(parents=True)
        (root / "remote-telemetry" / "otgw-0123456789ab").mkdir()
        BL.open_ledger("2.0.0-beta.9", led)
        for fact, evidence in (("unit abcdef2345 had 0 x 503", ""), ("unit ABCDEF2345 had 0 x 503", ""), ("ok", "from run of abcdef2345"),
                               ("legacy otgw-0123456789ab", ""), ("another legacy otgw-aaaaaaaaaaaa", "")):
            with self.assertRaises(ValueError, msg=f"{fact!r} {evidence!r}"):
                BL.add("2.0.0-beta.9", "field-proof", "field", fact, evidence, led)
        self.assertEqual(BL.read_rows(led / "2.0.0-beta.9.md"), [], "a refused row must not be written")
        for fact in ("unit abcd had 0 x 503", "a background evaluation of 10 letters"):
            self.assertIsNotNone(BL.add("2.0.0-beta.9", "field-proof", "field", fact, "", led), fact)
        self.assertEqual(len(BL.read_rows(led / "2.0.0-beta.9.md")), 2)
        BL.open_ledger("2.0.0-beta.9", self.dir)   # a ledger in a directory without unit folders next to it
        self.assertEqual(self.run_main("add", "2.0.0-beta.9", "me", "field", "no unit folders here: abcdef2345"), 0)
        self.assertEqual(BL.main(["--dir", str(led), "add", "2.0.0-beta.9", "me", "field", "x abcdef2345"]), 4)

    def test_concurrent_adds_never_interleave_rows(self):
        """TASK-3387 AC4: the evaluator and a human can append at the same time; one row is one write."""
        import threading
        BL.open_ledger("2.0.0-beta.8", self.dir)

        def worker(n):
            for i in range(25):
                BL.add("2.0.0-beta.8", f"w{n}", "field", f"row {n}-{i} " + "x" * 200, "", self.dir)
        threads = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        rows = BL.read_rows(self.dir / "2.0.0-beta.8.md")
        self.assertEqual(len(rows), 200)
        self.assertEqual(len({r["fact"] for r in rows}), 200)
        self.assertTrue(all(r["fact"].endswith("x" * 200) and r["type"] == "field" for r in rows))

    def test_check_is_red_on_an_empty_ledger_and_green_with_the_required_lines(self):
        BL.open_ledger("1.0.0-b1", self.dir)
        self.assertEqual(self.run_main("check", "1.0.0-b1", "--for", "publish"), 1)
        missing, _ = BL.check_for_publish("1.0.0-b1", self.dir)
        self.assertEqual(len(missing), 3)
        BL.add("1.0.0-b1", "dev", "build", BUILD_FACT, "", self.dir)
        BL.add("1.0.0-b1", "bench", "soak", "soak 60 min PASS, clean on .63", "", self.dir)
        BL.add("1.0.0-b1", "dev", "test", "run_tests 127 pass 0 fail", "", self.dir)
        BL.add("1.0.0-b1", "architect", "review", "second read, read only", "", self.dir)
        self.assertEqual(self.run_main("check", "1.0.0-b1", "--for", "publish"), 1)   # a host test and a review are not the hardware leg
        BL.add("1.0.0-b1", "bench", "bench", "OTA of the image on .63 ok", "", self.dir)
        self.assertEqual(self.run_main("check", "1.0.0-b1", "--for", "publish"), 0)

    def test_the_sha_prefix_alone_never_satisfies_the_githash(self):
        # architect's scratch case: a build line with a sha256 prefix and NO githash must not pass
        BL.open_ledger("1.0.0-b3", self.dir)
        self.append_old_row("1.0.0-b3", "candidate build sha256 c20774409452 .ino.bin")   # add() refuses it since TASK-3810
        BL.add("1.0.0-b3", "bench", "bench", "OTA on .63 ok", "", self.dir)
        BL.add("1.0.0-b3", "robert", "waiver", "no extra soak", "", self.dir)
        missing, _ = BL.check_for_publish("1.0.0-b3", self.dir)
        self.assertEqual(len(missing), 1)
        self.assertIn("build", missing[0])
        self.assertIn("example:", missing[0])          # the message prints the exact format it wants

    def test_the_gate_is_bound_to_the_published_binary(self):
        # beta.504 case: soak and bench were on the candidate b4467c7, the published binary is 1d0c5e4; a waiver without the githash does not cover it
        led = "2.0.0-beta.504"
        BL.open_ledger(led, self.dir)
        BL.add(led, "dev", "build", "CANDIDATE b4467c7e8: .ino.bin 2169520 B sha256 c20774409452", "", self.dir)
        BL.add(led, "dev", "build", "RELEASE BUILD 1d0c5e459: .ino.bin 2169520 B sha256 d62621202604", "", self.dir)
        BL.add(led, "bench", "bench", "OTA of b4467c7 on .63 ok", "", self.dir)
        BL.add(led, "bench", "soak", ".63 soak 60 min PASS, clean on b4467c7", "", self.dir)
        BL.add(led, "robert", "waiver", "Er is reeds een soak gedaan voor 504.", "", self.dir)
        self.assertEqual(BL.check_for_publish(led, self.dir)[0], [])                                   # unbound: passes (old behaviour)
        bound = BL.check_for_publish(led, self.dir, "1d0c5e459", "d62621202604")[0]
        self.assertEqual(len(bound), 2)                                                                 # no bench, no soak/waiver naming the release
        BL.add(led, "bench-tester", "bench", "Release image 1d0c5e4 OTA on .63 ok (sha256 d62621202604 match)", "", self.dir)
        BL.add(led, "coordinator", "waiver", "no extra soak of 1d0c5e4: Robert 'Er is reeds een soak gedaan voor 504.'", "", self.dir)
        self.assertEqual(BL.check_for_publish(led, self.dir, "1d0c5e459", "d62621202604")[0], [])
        # a different release githash is still not covered
        self.assertEqual(len(BL.check_for_publish(led, self.dir, "9999999a", "ffffffffffff")[0]), 3)   # build line, bench, soak/waiver
        self.assertEqual(self.run_main("check", led, "--for", "publish", "--githash", "1d0c5e459", "--sha", "d62621202604"), 0)
        self.assertEqual(self.run_main("check", led, "--for", "publish", "--githash", "9999999a", "--sha", "ffffffffffff"), 1)

    def test_a_unit_test_line_is_not_the_hardware_leg(self):
        # architect's NIT: the word unit alone ("unit test suite passed") must not count as a bench on a unit
        led = "1.0.0-b5"
        BL.open_ledger(led, self.dir)
        BL.add(led, "dev", "build", BUILD_FACT, "", self.dir)
        BL.add(led, "robert", "waiver", "no extra soak", "", self.dir)
        BL.add(led, "dev", "bench", "unit test suite passed", "", self.dir)
        self.assertEqual(len(BL.check_for_publish(led, self.dir)[0]), 1)
        BL.add(led, "bench", "bench", "OTA on unit .63 ok", "", self.dir)
        self.assertEqual(BL.check_for_publish(led, self.dir)[0], [])
        BL.open_ledger("1.0.0-b6", self.dir)
        BL.add("1.0.0-b6", "dev", "build", BUILD_FACT, "", self.dir)
        BL.add("1.0.0-b6", "robert", "waiver", "no extra soak", "", self.dir)
        BL.add("1.0.0-b6", "bench", "bench", "flashed on the bench unit, boots", "", self.dir)
        self.assertEqual(BL.check_for_publish("1.0.0-b6", self.dir)[0], [])

    def test_issue_lines_never_block_but_are_listed(self):
        led = "1.0.0-b4"
        BL.open_ledger(led, self.dir)
        BL.add(led, "dev", "build", BUILD_FACT, "", self.dir)
        BL.add(led, "bench", "bench", "OTA on .63 ok", "", self.dir)
        BL.add(led, "robert", "waiver", "no extra soak", "", self.dir)
        BL.add(led, "bench", "issue", "heap dip seen on .76", "", self.dir)
        missing, status = BL.check_for_publish(led, self.dir)
        self.assertEqual(missing, [])
        self.assertIn("heap dip seen on .76", status)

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

    def test_the_hook_line_passes_the_publish_check(self):
        # the line build.py writes must satisfy check_for_publish (coordinator 10:19): feed the hook output into the check
        with tempfile.TemporaryDirectory() as tmp:
            proj, semver = self.make_project(tmp)
            led = Path(tmp) / "ledgers"
            led.mkdir()
            os.environ["OTGW_BUILD_LEDGER_DIR"] = str(led)
            try:
                BL.open_ledger("9.9.9-beta.1", led)
                self.build.append_build_ledger(proj, semver, ["esp32-combo"])
                BL.add("9.9.9-beta.1", "bench", "bench", "OTA of abcdef1 on .63 ok", "", led)
                BL.add("9.9.9-beta.1", "robert", "waiver", "no extra soak of abcdef1", "", led)
                self.assertEqual(BL.check_for_publish("9.9.9-beta.1", led)[0], [])
                ino_sha = [r for r in BL.read_rows(led / "9.9.9-beta.1.md") if r["type"] == "build"][0]["fact"].split(".ino.bin 1000 B sha256 ")[1][:12]
                self.assertEqual(BL.check_for_publish("9.9.9-beta.1", led, "abcdef1", ino_sha)[0], [])
            finally:
                os.environ.pop("OTGW_BUILD_LEDGER_DIR", None)

    def test_no_ledger_is_skipped_silently_and_the_switch_turns_it_off(self):
        self.assertIsNone(self.run_hook({}))                                  # no ledger for the build: nothing is created
        self.assertEqual(self.run_hook({"open": True, "os": {"OTGW_BUILD_LEDGER": "0"}}), [])   # OTGW_BUILD_LEDGER=0: no line


class SameBinaryRule(unittest.TestCase):
    """TASK-3358 (Robert, DM reply "B", id 1580467253013512273): a rebuild whose `git diff --quiet <benched> <release> -- <SAME_BINARY_PATHS>`
    is empty counts as the same binary, with ONE ledger note line that holds the command and its exit code. The check runs git itself, so the
    note alone is never trusted. The list is `src/ data/ platformio.ini` plus the other image inputs (coordinator, 10 Dec 2026 07:48): i18n/ (the
    language packs live in the repo root, build.py stages them into the LittleFS image, so the literal list lets the b0f20d6 to fc7732f pair through),
    partitions_otgw_esp32.csv, build.py, safeboot/ and the build scripts named in scripts/buildledger.py."""

    CMD = "git diff --quiet {old} {new} -- " + " ".join(BL.SAME_BINARY_PATHS)

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.tmp.name) / "repo"
        for rel, text in (("src/OTGW-firmware/a.ino", "int a;\n"), ("i18n/de.json", '{"k": "eins"}\n'), ("platformio.ini", "[env]\n"), ("docs/x.md", "x\n")):
            (cls.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (cls.repo / rel).write_text(text, encoding="utf-8", newline="\n")
        cls.tick = 0                                              # fixed commit dates: the hashes are the same on every run
        cls.git("init", "-q", "-b", "dev")
        cls.git("add", "-A")
        cls.base = cls.commit("base")
        cls.docs = cls.change("docs/x.md", "y\n", "docs only")
        cls.src = cls.change("src/OTGW-firmware/a.ino", "int b;\n", "src change")
        cls.i18n = cls.change("i18n/de.json", '{"k": "zwei"}\n', "i18n only")
        cls.ini = cls.change("platformio.ini", "[env]\nx=1\n", "platformio.ini change")
        cls.tool = cls.change("scripts/some_tool.py", "print(1)\n", "a tool outside the image inputs")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def git(cls, *args):
        import subprocess
        date = "2026-12-10T08:%02d:%02d+00:00" % (cls.tick // 60, cls.tick % 60)
        env = {**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
        return subprocess.run(["git", "-C", str(cls.repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.autocrlf=false", *args],
                              capture_output=True, text=True, check=True, env=env).stdout.strip()

    @classmethod
    def commit(cls, msg):
        # check_for_publish reads a githash as a hex token with at least one letter (HEX in scripts/buildledger.py): a test hash of digits only is
        # redone with another message, deterministically (fixed dates), so the hashes are the same on every run
        for attempt in range(10):
            cls.tick += 1
            cls.git("commit", "-q", "-m", msg + (f" #{attempt}" if attempt else ""))
            sha = cls.git("rev-parse", "--short=9", "HEAD")
            if any(c in "abcdef" for c in sha):
                return sha
            cls.git("reset", "-q", "--soft", "HEAD~1")
        raise AssertionError("no fixture hash with a letter")

    @classmethod
    def change(cls, rel, text, msg):
        cls.git("checkout", "-q", cls.base)                      # every change is its own commit on top of the base
        (cls.repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (cls.repo / rel).write_text(text, encoding="utf-8", newline="\n")
        cls.git("add", "-A")
        return cls.commit(msg)

    def setUp(self):
        self.tmpd = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmpd.name)

    def tearDown(self):
        self.tmpd.cleanup()

    def ledger(self, benched, release, note=True, note_text=None, repo=None):
        led = "2.0.0-beta.9"
        BL.open_ledger(led, self.dir)
        # TASK-3309: a same-binary pair is a rebased lane, so its build line carries the range-diff path
        BL.add(led, "dev", "build", f"RELEASE BUILD {release}: .ino.bin 2169520 B sha256 d62621202604", "", self.dir,
               range_diff="evidence/range-diff.txt")
        BL.add(led, "bench-tester", "bench", f"OTA of {benched} on .63 ok", "", self.dir)
        BL.add(led, "bench-tester", "soak", f".63 soak 60 min PASS, clean on {benched}", "", self.dir)
        if note:
            BL.add(led, "bench-tester", "note", note_text or (self.CMD.format(old=benched, new=release) + " exit 0: same binary as the benched " + benched), "", self.dir)
        return BL.check_for_publish(led, self.dir, release, "d62621202604", repo=repo or self.repo)[0]

    def test_an_empty_diff_with_the_note_line_counts_as_the_same_binary(self):
        self.assertEqual(self.ledger(self.base, self.docs), [])

    def test_the_old_rule_refuses_the_same_pair_so_the_new_one_is_a_change(self):
        # the benched githash is another one than the release githash: without the rule this was refused until a waiver was written
        self.assertEqual(len(self.ledger(self.base, self.docs, note=False)), 2)          # bench leg and soak leg

    def test_without_the_note_line_the_pair_is_refused_and_the_message_names_the_line_to_write(self):
        missing = self.ledger(self.base, self.docs, note=False)
        self.assertEqual(len(missing), 2)
        for line in missing:
            self.assertIn(self.CMD.format(old=self.base[:7], new=self.docs[:7]), line)
            self.assertIn("exit 0", line)

    def test_a_note_that_says_exit_1_is_not_the_exit_code_0(self):
        text = self.CMD.format(old=self.base, new=self.docs) + " exit 1"
        self.assertEqual(len(self.ledger(self.base, self.docs, note_text=text)), 2)

    def test_a_src_change_is_refused_even_with_a_note_that_claims_exit_0(self):
        missing = self.ledger(self.base, self.src)
        self.assertEqual(len(missing), 2)
        self.assertIn("src/OTGW-firmware/a.ino", " ".join(missing))

    def test_an_i18n_only_change_is_refused_and_names_the_language_pack(self):
        missing = self.ledger(self.base, self.i18n)
        self.assertEqual(len(missing), 2)
        self.assertIn("i18n/de.json", " ".join(missing))

    def test_a_platformio_ini_change_is_refused(self):
        self.assertIn("platformio.ini", " ".join(self.ledger(self.base, self.ini)))

    def test_a_tool_that_is_no_image_input_does_not_block_the_same_binary(self):
        self.assertEqual(self.ledger(self.base, self.tool), [])

    def test_every_listed_image_input_refuses_when_it_changes(self):
        self.assertGreaterEqual(len(BL.SAME_BINARY_PATHS), 13)
        for path in BL.SAME_BINARY_PATHS:
            rel = path + "x.txt" if path.endswith("/") else path
            release = self.change(rel, "changed " + path + "\n", "change " + path)
            missing = self.ledger(self.base, release)
            self.assertEqual(len(missing), 2, path)
            self.assertIn(rel, " ".join(missing), path)

    def test_the_literal_pathspec_without_i18n_would_let_the_i18n_pair_through(self):
        # why i18n/ is in the pathspec: with Robert's literal `src/ data/ platformio.ini` the language pack change is an empty diff
        old = BL.SAME_BINARY_PATHS
        try:
            BL.SAME_BINARY_PATHS = ("src/", "data/", "platformio.ini")
            self.assertEqual(self.ledger(self.base, self.i18n), [])
        finally:
            BL.SAME_BINARY_PATHS = old
        self.assertEqual(len(self.ledger(self.base, self.i18n)), 2)

    def test_a_hex_token_that_is_not_a_commit_is_ignored(self):
        led = "2.0.0-beta.8"
        BL.open_ledger(led, self.dir)
        BL.add(led, "dev", "build", f"RELEASE BUILD {self.docs}: .ino.bin 2169520 B sha256 d62621202604", "", self.dir)
        BL.add(led, "bench-tester", "bench", "OTA on .63 ok, md5 2b6d42299cd029568bba3d8bef4c4d92", "", self.dir)
        BL.add(led, "bench-tester", "soak", ".63 soak 60 min PASS, clean, md5 2b6d42299cd029568bba3d8bef4c4d92", "", self.dir)
        missing = BL.check_for_publish(led, self.dir, self.docs, "d62621202604", repo=self.repo)[0]
        self.assertEqual(len(missing), 2)
        self.assertNotIn("2b6d422", " ".join(missing))

    def test_the_real_575_579_pairs_pass_and_the_real_3350_pair_is_refused(self):
        real = (("4a1abd8", "95f98c0"), ("cccc48e", "5466af9"), ("a16d81378", "c0e3ee075"))
        probe = ("b0f20d6", "fc7732f")
        import subprocess
        for sha in [h for pair in real for h in pair] + list(probe):
            if subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", sha + "^{commit}"], capture_output=True).returncode != 0:
                self.skipTest(f"commit {sha} is not in this clone (shallow or other history)")
        for n, (benched, release) in enumerate(real):
            led = f"2.0.0-beta.9{n}"
            BL.open_ledger(led, self.dir)
            BL.add(led, "dev", "build", f"RELEASE BUILD {release}: .ino.bin 2169520 B sha256 d62621202604", "", self.dir,
                   range_diff="evidence/range-diff.txt")
            BL.add(led, "bench-tester", "bench", f"OTA of {benched} on .76 ok", "", self.dir)
            BL.add(led, "bench-tester", "soak", f".76 soak 60 min PASS, clean on {benched}", "", self.dir)
            BL.add(led, "bench-tester", "note", self.CMD.format(old=benched, new=release) + " exit 0", "", self.dir)
            self.assertEqual(BL.check_for_publish(led, self.dir, release, "d62621202604", repo=REPO)[0], [], (benched, release))
        led = "2.0.0-beta.99"
        BL.open_ledger(led, self.dir)
        BL.add(led, "dev", "build", f"RELEASE BUILD {probe[1]}: .ino.bin 2169520 B sha256 d62621202604", "", self.dir)
        BL.add(led, "bench-tester", "bench", f"OTA of {probe[0]} on .76 ok", "", self.dir)
        BL.add(led, "bench-tester", "soak", f".76 soak 60 min PASS, clean on {probe[0]}", "", self.dir)
        BL.add(led, "bench-tester", "note", self.CMD.format(old=probe[0], new=probe[1]) + " exit 0", "", self.dir)
        missing = BL.check_for_publish(led, self.dir, probe[1], "d62621202604", repo=REPO)[0]
        self.assertEqual(len(missing), 2)
        self.assertIn("i18n/de.json", " ".join(missing))


class LabelReservations(unittest.TestCase):
    """TASK-3309: one label, several binaries (beta.566 had e382ad5 and 2099a05 plus the failed 723d354; beta.563 had 81e62f1 and e5ad048)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *args):
        return BL.main(["--dir", str(self.dir), *args])

    def rows(self, build):
        return BL.read_rows(self.dir / f"{build}.md")

    def test_beta_566_three_hashes_one_label(self):
        label = "2.0.0-beta.566"
        self.assertEqual(self.run_main("open", label + "+e382ad5"), 0)
        self.assertEqual(self.run_main("reserve", label, "dev"), 0)          # binds the one existing ledger (e382ad5)
        self.assertEqual(self.run_main("open", label + "+2099a05"), 4)       # refused: another hash under the same label
        self.assertFalse((self.dir / f"{label}+2099a05.md").exists(), "a refused open must not create the ledger")
        self.assertEqual(self.run_main("open", label + "+2099a05", "--supersedes", "e382ad5"), 0)
        old = self.rows(label + "+e382ad5")
        self.assertEqual(old[-1]["type"], "note")
        self.assertIn("superseded-by", old[-1]["fact"])
        self.assertIn("2099a05", old[-1]["fact"])
        # the label now belongs to 2099a05: the failed 723d354 needs its own supersede
        self.assertEqual(self.run_main("add", label + "+723d354", "dev", "note", "third"), 4)
        self.assertEqual(self.run_main("add", label + "+2099a05", "dev", "note", "ok"), 0)

    def test_beta_563_two_hashes(self):
        label = "2.0.0-beta.563"
        self.assertEqual(self.run_main("open", label + "+81e62f1"), 0)
        self.assertEqual(self.run_main("reserve", label, "dev"), 0)
        self.assertEqual(self.run_main("open", label + "+e5ad048"), 4)
        self.assertEqual(self.run_main("open", label + "+e5ad048", "--supersedes", "81e62f1"), 0)
        self.assertEqual(self.run_main("add", label + "+e5ad048", "dev", "note", "second"), 0)
        self.assertIn("superseded-by", self.rows(label + "+81e62f1")[-1]["fact"])

    def test_a_reserved_label_belongs_to_one_lane(self):
        self.assertEqual(self.run_main("reserve", "2.0.0-beta.7", "dev"), 0)
        self.assertEqual(self.run_main("reserve", "2.0.0-beta.7", "wt-9"), 4)
        self.assertEqual(self.run_main("reserve", "2.0.0-beta.7", "dev"), 0)

    def test_without_a_reservation_nothing_is_refused(self):
        self.assertEqual(self.run_main("open", "2.0.0-beta.8+1111111"), 0)
        self.assertEqual(self.run_main("open", "2.0.0-beta.8+2222222"), 0)

    def test_supersedes_must_name_the_reserved_hash(self):
        label = "2.0.0-beta.6+3333333"
        self.assertEqual(self.run_main("open", label), 0)
        self.assertEqual(self.run_main("reserve", "2.0.0-beta.6", "dev"), 0)
        self.assertEqual(self.run_main("open", "2.0.0-beta.6+4444444", "--supersedes", "5555555"), 4)


class RangeDiff(unittest.TestCase):
    """TASK-3309: a bench of another commit that is the same binary is a rebased lane; the build line then carries the range-diff path."""

    OLD, NEW, SHA = "aaaaaaa", "bbbbbbb", "d62621202604"
    BUILD = f"RELEASE BUILD {NEW}: .ino.bin 2169520 B sha256 {SHA}"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.led = "2.0.0-beta.120+" + self.NEW
        BL.open_ledger(self.led, self.dir)
        BL.add(self.led, "dev", "build", self.BUILD, "", self.dir)
        BL.add(self.led, "bench-tester", "bench", f"OTA of {self.OLD} on .63 ok", "", self.dir)
        BL.add(self.led, "bench-tester", "soak", f".63 soak 60 min PASS, clean on {self.OLD}", "", self.dir)
        BL.add(self.led, "bench-tester", "note", f"same binary {self.OLD} {self.NEW} git diff --quiet exit 0", "", self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def missing(self):
        with unittest.mock.patch.object(BL, "git_text", return_value=(0, "")):
            return BL.check_for_publish(self.led, self.dir, self.NEW, self.SHA, repo=REPO)[0]

    def test_a_rebased_lane_needs_the_range_diff_path(self):
        missing = self.missing()
        self.assertTrue(any("range-diff" in m for m in missing), missing)

    def test_the_range_diff_path_on_the_build_line_satisfies_it(self):
        BL.add(self.led, "dev", "build", self.BUILD, "", self.dir, range_diff="evidence/range-diff.txt")
        self.assertEqual(self.missing(), [])
        self.assertIn("range-diff evidence/range-diff.txt", BL.read_rows(self.dir / f"{self.led}.md")[-1]["evidence"])


class SoakLength(unittest.TestCase):
    """Robert, 2026-12-24 11:15: "Breng maximale soak tijd op 15min. Alleen voor een echte release gaan we lang soak van 75min doen." A soak line is evidence
    for the publish of a beta from 15 min, of a stable release from 75 min."""

    def missing(self, build, soak_fact):
        with tempfile.TemporaryDirectory() as d:
            led = Path(d)
            BL.open_ledger(build, led)
            BL.add(build, "dev", "build", "RELEASE BUILD 1d0c5e4: .ino.bin 2169520 B sha256 d62621202604", "", led)
            BL.add(build, "bench-tester", "bench", "OTA of 1d0c5e4 on .63 ok", "", led)
            BL.add(build, "bench-tester", "soak", soak_fact, "", led)
            unbound = BL.check_for_publish(build, led)[0]
            bound = BL.check_for_publish(build, led, "1d0c5e4", "d62621202604")[0]
            self.assertEqual(bool(unbound), bool(bound), (unbound, bound))
            return unbound

    def test_prereleases_need_15_min(self):
        for build in ("2.0.0-beta.9", "2.0.0-rc.1", "2.0.0-beta.9+1d0c5e4"):
            with self.subTest(build=build):
                m = self.missing(build, ".63 soak 14 min PASS, clean on 1d0c5e4")
                self.assertTrue(any("14 min is under the 15 min of a beta" in x for x in m), m)
                self.assertEqual(self.missing(build, ".63 soak 15 min PASS, clean on 1d0c5e4"), [])

    def test_a_stable_release_needs_75_min(self):
        for build in ("2.0.0", "2.0.0+1d0c5e4"):
            with self.subTest(build=build):
                for minutes in (15, 60, 74):
                    m = self.missing(build, f".63 soak {minutes} min PASS, clean on 1d0c5e4")
                    self.assertTrue(any(f"{minutes} min is under the 75 min of a stable release" in x for x in m), m)
                self.assertEqual(self.missing(build, ".63 soak 75 min PASS, clean on 1d0c5e4"), [])

    def test_an_old_class_small_line_still_counts_for_a_beta(self):
        self.assertEqual(self.missing("2.0.0-beta.9", ".63 soak 15 min PASS, clean on 1d0c5e4, class small, reason: web UI only, ref abcdef1"), [])


class SoakNeedsAResult(unittest.TestCase):
    """TASK-3717: a soak that only started, was interrupted or failed is no evidence, and the last result of a unit decides. The two START lines are those
    of the beta.736 ledger; the 855 lines are copied from the ledger of beta.855 (shortened after the result)."""

    START1 = "aed94ad (ino.bin sha 7bc47a827171) op .63: SOAK START 16:09, expected END 17:12 (61 min), no restart or flash of .63 until then"
    START2 = "aed94ad (ino.bin sha 7bc47a827171) op .63: SOAK 2 START 17:04, expected END 18:06, same binary, no flash or restart"
    PASS = ".63 soak PASS, 15 min on 1d0c5e4: 30/30 samples, boot 42 start and end, 0 failed"
    FAIL = ".63 soak FAIL, 9 min on 1d0c5e4: restart"

    def check(self, *rows, bench="OTA of 1d0c5e4 on .63 PASS", build="2.0.0-beta.9"):
        """The missing lines, unbound and bound to the published binary; both must agree on ready or not."""
        with tempfile.TemporaryDirectory() as d:
            led = Path(d)
            BL.open_ledger(build, led)
            BL.add(build, "dev", "build", "BUILD 1d0c5e4: .ino.bin 2169520 B sha256 d62621202604", "", led)
            if bench:
                BL.add(build, "bench-tester", "bench", bench, "", led)
            for typ, fact in rows:
                BL.add(build, "bench-tester", typ, fact, "", led)
            unbound = BL.check_for_publish(build, led)[0]
            bound = BL.check_for_publish(build, led, "1d0c5e4", "d62621202604")[0]
            self.assertEqual(bool(unbound), bool(bound), (unbound, bound))
            return unbound

    def refused(self, *rows, why, line, **kw):
        m = " ".join(self.check(*rows, **kw))
        self.assertIn(why, m)
        self.assertIn(line[:60], m)          # the refusal quotes the line it read

    def test_a_soak_that_only_started_is_refused(self):
        for fact in (self.START1, self.START2, ".63 soak INTERRUPTED, 12 min on 1d0c5e4", ".63 SOAK START 16:09, PASS needs 15 min on 1d0c5e4"):
            with self.subTest(fact=fact):
                self.refused(("soak", fact), why="only started or was interrupted", line=fact)

    def test_a_failed_soak_is_refused(self):
        self.refused(("soak", self.FAIL), why="its result is FAIL", line=self.FAIL)

    def test_a_pass_followed_by_a_fail_is_refused(self):
        self.refused(("soak", self.PASS), ("soak", self.FAIL), why="is the last soak result there and says FAIL", line=self.FAIL)

    def test_a_fail_that_names_no_unit_or_binary_also_blocks(self):
        self.refused(("soak", self.PASS), ("soak", "SOAK FAIL, restart"), why="says FAIL", line="SOAK FAIL, restart")

    def test_a_pass_after_the_fail_counts_again(self):
        self.assertEqual(self.check(("soak", self.FAIL), ("soak", self.PASS)), [])

    def test_a_pass_on_another_unit_does_not_repair_a_fail(self):
        other = self.PASS.replace(".63", ".76")
        self.refused(("soak", self.FAIL), ("soak", other), why="on the same unit", line=self.FAIL)

    def test_a_too_short_pass_does_not_repair_a_fail(self):
        self.refused(("soak", self.PASS), ("soak", self.FAIL), ("soak", ".63 soak PASS, 5 min on 1d0c5e4"), why="says FAIL", line=self.FAIL)

    def test_a_bench_line_that_failed_or_only_started_is_refused(self):
        for fact in ("OTA of 1d0c5e4 on .63 FAIL, the unit does not start", "BENCH START of 1d0c5e4 on .63", "bench of 1d0c5e4 on .63 INTERRUPTED"):
            with self.subTest(fact=fact):
                self.refused(("soak", self.PASS), why="does not count: it says", line=fact, bench=fact)

    def test_a_failed_bench_of_one_feature_does_not_block_next_to_a_good_one(self):
        self.assertEqual(self.check(("bench", ".63 port reuse on 1d0c5e4: FAIL as known"), ("soak", self.PASS)), [])

    def test_no_fail_is_not_a_failure_and_no_pass_is_not_a_pass(self):
        self.assertEqual(self.check(("soak", ".63 soak PASS, 15 min on 1d0c5e4, no FAIL, 0 FAILED"), bench=".63 part B of 1d0c5e4, no FAIL: 25 of 25"), [])
        fact = ".63 soak 15 min on 1d0c5e4, no PASS"
        self.refused(("soak", fact), why="it has no result", line=fact)

    def test_a_line_without_result_or_without_minutes_is_refused(self):
        for fact, why in ((".63 soak 15 min clean on 1d0c5e4", "it has no result"), (".63 soak PASS on 1d0c5e4", "does not name its length")):
            with self.subTest(fact=fact):
                self.refused(("soak", fact), why=why, line=fact)

    def test_minutes_written_in_full_are_read(self):
        self.refused(("soak", "Soak of 5 minutes PASS on .63, 1d0c5e4"), why="5 min is under the 15 min", line="Soak of 5 minutes")
        self.assertEqual(self.check(("soak", "Soak of 15 minutes PASS on .63, 1d0c5e4")), [])

    def test_a_waiver_lifts_what_was_written_before_it(self):
        waiver = ("waiver", "Robert: no extra soak of 1d0c5e4")
        self.assertEqual(self.check(("soak", self.START1), waiver), [])
        self.assertEqual(self.check(("soak", self.FAIL), waiver), [])
        self.refused(waiver, ("soak", self.FAIL), why="says FAIL", line=self.FAIL)

    # the waiver of RC2 (ledger of beta.835, shortened): about a red test, not about the soak
    RC2_WAIVER = ('Robert, interactive 13:30: "Ja, RC2 mag uit (Recommended)" for the condition "all tests green". 901 test files: 898 green on 1d0c5e4, '
                  "1 red: test_loadtest_restcap_sweep.py. Follow-up TASK-3806")

    def test_a_waiver_about_something_else_is_no_soak_waiver(self):
        for rows in ((), (("soak", self.START1),), (("soak", self.FAIL),)):
            with self.subTest(rows=rows):
                self.refused(*rows, ("waiver", self.RC2_WAIVER), why="does not replace the soak: it does not name it" if not rows or rows[0][1] != self.FAIL else "says FAIL",
                             line=self.RC2_WAIVER if not rows or rows[0][1] != self.FAIL else self.FAIL)

    def test_a_waiver_that_names_the_soak_replaces_it(self):
        self.assertEqual(self.check(("waiver", "Robert, interactive 13:30: \"geen Soak voor deze\" (1d0c5e4)")), [])
        self.assertEqual(self.check(("waiver", self.RC2_WAIVER), ("soak", self.PASS)), [])

    B855 = "2.0.0-beta.855+3ede088"
    SHA855 = "ddc43cf82dabde0f2ee14dc9ae65b91dc46cc8154f79aac5b802210b14e2b1a6"
    ROWS855 = (
        ("build", f"BUILD {B855}: .ino.bin sha256 {SHA855}"),
        ("bench", f"Flash PASS on .63 (Classic with S3 module), app sha256 {SHA855}"),
        ("soak", f".76 (OTGW32 without PSRAM), {B855}, app sha256 {SHA855}: soak 15 min, 16:08:24-16:23:27, page closed, PASS: 30/30 samples, 0 failed, no restart"),
        ("soak", f"Soak of 15 minutes PASS on .63 (Classic S3 with PSRAM), {B855}, app sha256 {SHA855}, 16:24:03 to 16:39:36 (15.55 minutes): 31 of 31 good"),
        ("bench", ".76, app sha256 ddc43cf82dab, TASK-3788 AC5 part B, no FAIL: hd_min_free_heap before/after 2 min Monitor > Values 77108/77020"),
    )

    def test_the_lines_of_beta_855_pass(self):
        with tempfile.TemporaryDirectory() as d:
            BL.open_ledger(self.B855, Path(d))
            for typ, fact in self.ROWS855:
                BL.add(self.B855, "bench-tester", typ, fact, "", Path(d))
            self.assertEqual(BL.check_for_publish(self.B855, Path(d))[0], [])
            self.assertEqual(BL.check_for_publish(self.B855, Path(d), "3ede088df", self.SHA855)[0], [])

    def test_beta_publish_takes_the_minutes_from_here(self):
        spec = importlib.util.spec_from_file_location("beta_publish_3717", REPO / "scripts" / "beta_publish.py")
        text = Path(spec.origin).read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^MIN_SOAK_MINUTES = _build_ledger\(\)\.BETA_SOAK_MIN\b")


if __name__ == "__main__":
    unittest.main(verbosity=2)
