#!/usr/bin/env python3
"""TASK-3508: step history and same-direction run counter of the SAT heating curve self-tune (diagnostics only).

Like tests/test_sat_curve_selftune.py (whose STUBS, MAIN, extract(), build() and part_hour() this test imports), the real
satCurveTune pure and glue blocks are cut out of src/OTGW-firmware/SATcontrol.ino and compiled with a host C++ compiler,
with the firmware's own constants (prefix "", ADR-320 option B). Nothing of the tuner is re-implemented here.

  AC1 HistoryRecords   the ring (16 steps, oldest first, wraps), the run counter (+k raises, -k lowers, 0 after a manual change),
                       the sign-flip count, the Unix time of each step, persistence across a reboot (a second run of the exe on the
                       same history file), simulation steps that never reach the file, and the file text round trip at its limits.
  AC2 NoBehaviourChange the same token streams through the code BEFORE TASK-3508 (git HEAD~ of the change, or OTGW_SAT_INO_OLD) and
                       through the working tree: every line of the tuner log, the coefficient, the settings writes and the window-file
                       writes are identical; only the new SATTUNES/HIST lines differ.

Run: python tests/test_sat_tune_step_history_3508.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_curve_selftune as base  # noqa: E402  (STUBS, MAIN, extract(), build(), part_hour(): the real tuner blocks)

REPO = Path(__file__).resolve().parent.parent
INO_REL = "src/OTGW-firmware/SATcontrol.ino"
def _pre_3508_rev():
    """The commit just before TASK-3508 added the step history (first commit that adds satTuneHistAdd, then its parent).
    Pinned this way since TASK-3508 is on dev: a moving ref such as origin/dev already has it (TASK-3572 rename: the test
    failed on clean dev with 'origin/dev already has TASK-3508'). None in a shallow clone that lacks that history."""
    r = subprocess.run(["git", "-C", str(REPO), "log", "--format=%H", "-S", "satTuneHistAdd", "--reverse", "HEAD", "--",
                        INO_REL], capture_output=True, text=True)
    first = r.stdout.split()[0] if r.returncode == 0 and r.stdout.split() else None
    if not first:
        return None
    r = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--verify", "--quiet", f"{first}^"], capture_output=True, text=True)
    return r.stdout.strip() or None


OLD_REV = os.environ.get("OTGW_3508_OLD_REV") or _pre_3508_rev()


def hours(sig, n, start=0, shape=17.4):
    """n counted hours at signal sig on a running local clock starting at hour `start` (ADR-320 needs 2+ day-parts)."""
    toks = []
    for i in range(n):
        toks += base.part_hour((start + i) % 24, sig, shape=shape)
    return toks


def old_source():
    p = os.environ.get("OTGW_SAT_INO_OLD")
    if p:
        return Path(p).read_text(encoding="utf-8")
    if not OLD_REV:
        return None
    r = subprocess.run(["git", "-C", str(REPO), "show", f"{OLD_REV}:{INO_REL}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


# The pre-TASK-3508 tuner blocks still call the glue of the 7-day advice that TASK-3483 removed and the shared test stubs
# no longer define (same no-op stubs the shared test carried until then).
OLD_ADVICE_STUBS = """
template <class T> static void satAdviceNoteHour(const T&) {}
static void satAdviceRestore() {}
template <class T> static void satAdviceFillProgress(T&) {}
"""


def old_header():
    """SATcurveTune.h of the same pre-TASK-3508 commit. The old SATcontrol.ino still carries code (the TASK-3483 removed
    7-day advice) that needs types the current header no longer has, so the old build must use its own header (TASK-3612)."""
    if not OLD_REV:
        return ""
    r = subprocess.run(["git", "-C", str(REPO), "show", f"{OLD_REV}:src/OTGW-firmware/SATcurveTune.h"], capture_output=True, text=True)
    return r.stdout.replace("#pragma once", "") if r.returncode == 0 else ""


class Base(unittest.TestCase):
    runs = 0

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = base.build(Path(cls.tmp.name), name="hist", prefix="")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    def run_raw(self, tokens, exe=None, tag=None):
        Base.runs += 1
        tag = tag or f"r{Base.runs}"
        d = Path(self.tmp.name)
        env = dict(os.environ, SATTUNE_FILE=str(d / f"{tag}.json"), SATTUNE_HIST_FILE=str(d / f"{tag}.steps.json"))
        pre = []
        while tokens and re.match(r"(C|sim|int|boot):", tokens[0]):   # boot:M:x = the settings load before the first service
            pre.append(tokens[0][5:] if tokens[0].startswith("boot:") else tokens[0])
            tokens = tokens[1:]
        r = subprocess.run([str(exe or self.exe)], input="\n".join(pre + ["S"] + tokens), capture_output=True, text=True,
                           check=True, env=env)
        return r.stdout, d / f"{tag}.steps.json"

    def hist(self, tokens, tag=None):
        out, f = self.run_raw(tokens + ["HP"], tag=tag)
        line = [l for l in out.splitlines() if l.startswith("HIST ")][-1]
        js = re.match(r"HIST (\{.*\}) hw=(\d+)$", line)
        return json.loads(js.group(1)), int(js.group(2)), out, f


class HistoryRecords(Base):
    def test_raises_build_a_positive_run(self):
        h, hw, out, f = self.hist(["E:1765990000"] + hours(3.0, 36))
        coeffs = [(round(o, 2), round(n, 2)) for _, o, n in h["history"]]
        self.assertEqual(coeffs, [(2.0, 2.2), (2.2, 2.4), (2.4, 2.6)], "3 steps of the 0.20 cap, one per 12 counted hours")
        self.assertEqual((h["steps"], h["run"], h["sign_flips"], h["last_sign"]), (3, 3, 0, 1))
        self.assertEqual([a for a, _, _ in h["history"]], [1765990000] * 3, "the stub clock does not move between steps")
        self.assertEqual(hw, 3, "the history file is written once per step")
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("SATTUNES ")]), 3)
        self.assertEqual(json.loads(f.read_text())["steps"], 3, "the file holds the same history")

    def test_direction_change_counts_a_flip_and_restarts_the_run(self):
        h, *_ = self.hist(hours(3.0, 24) + hours(-3.0, 36, start=0))
        dirs = ["+" if n > o else "-" for _, o, n in h["history"]]
        self.assertEqual(dirs, ["+", "+", "-", "-", "-"])
        self.assertEqual((h["steps"], h["run"], h["sign_flips"]), (5, -3, 1))

    def test_no_clock_gives_at_zero(self):
        h, *_ = self.hist(hours(3.0, 12))
        self.assertEqual([a for a, _, _ in h["history"]], [0])

    def test_manual_change_ends_the_run_but_is_no_step_and_no_flip(self):
        h, hw, *_ = self.hist(hours(3.0, 24) + ["M:2.5", "S"])
        self.assertEqual((h["steps"], h["run"], h["sign_flips"], h["last_sign"]), (2, 0, 0, 1))
        self.assertEqual(hw, 3, "2 steps and 1 manual change")
        # the hour the manual change falls in does not count (coeff_changed), so the next step needs 13 hours
        h, *_ = self.hist(hours(3.0, 24) + ["M:2.5", "S"] + hours(3.0, 13))
        self.assertEqual((h["steps"], h["run"], h["sign_flips"]), (3, 1, 0), "same direction after the manual change: no flip")
        h, *_ = self.hist(hours(3.0, 24) + ["M:2.5", "S"] + hours(-3.0, 13))
        self.assertEqual((h["steps"], h["run"], h["sign_flips"]), (3, -1, 1), "opposite direction after the manual change: a flip")

    def test_ring_keeps_the_newest_16_oldest_first(self):
        toks = []
        for k in range(10):   # 20 steps alternating up 2, down 2: stays inside 0.1..5.0
            toks += hours(3.0 if (k % 2 == 0) else -3.0, 24, start=0)
        h, *_ = self.hist(toks)
        self.assertEqual(h["steps"], 20)
        self.assertEqual(len(h["history"]), 16)
        seq = [(round(o, 2), round(n, 2)) for _, o, n in h["history"]]
        for a, b in zip(seq, seq[1:]):
            self.assertAlmostEqual(a[1], b[0], places=2, msg="consecutive entries chain: oldest first, no gap")
        self.assertEqual((h["run"], h["sign_flips"]), (-2, 9))

    def test_history_survives_a_reboot_and_the_tuner_restart(self):
        _, _, _, f = self.hist(hours(3.0, 24), tag="boot")
        self.assertTrue(f.exists())
        h, hw, *_ = self.hist(["tune:0", "S", "tune:1", "S"] + hours(3.0, 12), tag="boot")   # second run = reboot, then off/on
        # Robert 2026-12-17 (TASK-3518): back from off the run and the settled count start over; the step ring is kept
        self.assertEqual((h["steps"], h["run"], len(h["history"])), (3, 1, 3), "restored 2 steps from the file, then 1 more")
        self.assertEqual(hw, 2, "one write for the reset on tune:1, one for the step")

    def test_simulation_steps_never_reach_the_file(self):
        self.hist(hours(3.0, 12), tag="sim")
        h, hw, *_ = self.hist(["sim:1"] + hours(3.0, 24), tag="sim")
        self.assertEqual((h["steps"], hw), (2, 0), "simulated history starts empty and is never written")
        h, hw, *_ = self.hist([], tag="sim")
        self.assertEqual(h["steps"], 1, "after the simulation the real history from the file is back")

    def test_invalid_file_starts_empty(self):
        d = Path(self.tmp.name)
        for i, bad in enumerate(['{"v":2,"steps":1,"run":1,"sign_flips":0,"last_sign":1,"history":[[0,2.00,2.20]]}',   # no band_hours
                                 '{"v":1,"steps":1,"run":1,"sign_flips":0,"last_sign":1,"band_hours":0,"history":[[0,2.00,2.20]]}',
                                 '{"v":1,"steps":1,"run":1,"sign_flips":0,"last_sign":1,"history":[[0,2.00,9.20]]}',
                                 '{"v":1,"steps":1,"run":1,"sign_flips":0,"last_sign":1,"history":[[0,2.00]]}',
                                 '{"v":1,"steps":1,"run":1,"sign_flips":0,"last_sign":1,"history":[' +
                                 ",".join(["[0,2.00,2.20]"] * 17) + ']}',
                                 'garbage']):
            tag = f"bad{i}"
            (d / f"{tag}.steps.json").write_text(bad)
            h, *_ = self.hist([], tag=tag)
            self.assertEqual((h["steps"], h["history"]), (0, []), bad[:40])

    def test_damaged_v2_file_starts_empty(self):
        """Each text has the current version, so it is refused for its own defect and not for the version number."""
        d = Path(self.tmp.name)
        good = ('{"v":2,"steps":3,"run":2,"sign_flips":2,"last_sign":1,"band_hours":0,"confidence":0.00,'
                '"history":[[1700000001,1.51,1.52],[1700000002,1.52,1.53],[1700000003,1.53,1.54]]}')
        (d / "good.steps.json").write_text(good)
        h, *_ = self.hist([], tag="good")
        self.assertEqual((h["steps"], h["run"], len(h["history"])), (3, 2, 3), "control: the undamaged text loads")
        # a write that stopped anywhere before the closing bracket of the history, and an empty file
        end = good.index("]]}") + 1
        cuts = {f"cut{n}": good[:n] for n in (0, 1, 6, 20, 60, good.index("[[") + 1, good.index("[[") + 8,
                                              good.index(",[1700000002") + 1, end - 3, end)}
        bad = dict(cuts,
                   coeff=good.replace("1.54]", "9.20]"),
                   pair=good.replace(",1.54]", "]"),
                   many=good[:good.index("[[") + 1] + ",".join(["[1,1.51,1.52]"] * 17) + "]}",
                   run=good.replace('"run":2', '"run":200'),
                   text=good.replace("1700000002", "xx"))
        for tag, text in bad.items():
            with self.subTest(tag):
                self.assertNotEqual(text, good)
                (d / f"{tag}.steps.json").write_text(text)
                h, *_ = self.hist([], tag=tag)
                self.assertEqual((h["steps"], h["run"], h["sign_flips"], h["history"]), (0, 0, 0, []), text[-60:])

    def test_file_round_trip_at_the_limits(self):
        d = Path(self.tmp.name)
        steps = [[4294967295, 5.0, 0.1] if i % 2 else [4294967295, 0.1, 5.0] for i in range(16)]
        text = ('{"v":2,"steps":65535,"run":-127,"sign_flips":65535,"last_sign":-1,"band_hours":65535,"history":[' +
                ",".join(f"[{a},{o:.2f},{n:.2f}]" for a, o, n in steps) + "]}")
        (d / "lim.steps.json").write_text(text)
        h, _, out, _ = self.hist([], tag="lim")
        self.assertEqual((h["steps"], h["run"], h["sign_flips"], h["last_sign"], h["band_hours"]), (65535, -127, 65535, -1, 65535))
        self.assertEqual(h["confidence"], 0.0, "16 alternating steps: stable 0, so confidence 0 however settled")
        self.assertEqual(h["history"], steps)
        line = [l for l in out.splitlines() if l.startswith("HIST ")][-1]
        n = len(re.match(r"HIST (\{.*\}) hw", line).group(1))
        print(f"  widest history text: {n} bytes (buffer 512)")
        self.assertLess(n, 512)


class Confidence(Base):
    """TASK-3518: confidence = settled x stable, from the real satTuneConfidence() through the real glue."""

    def test_settles_after_48_band_hours(self):
        # 4 raises (cap 0.20) bring the plant to c_true; then hours inside the band are counted, not steps
        h, *_ = self.hist(hours(3.0, 24) + hours(0.4, 12 + 24))   # 12 to refill the window, then 24 decisions inside the band
        self.assertEqual(h["steps"], 2)
        self.assertEqual(h["band_hours"], 25, "the 12th hour after the step is the first decision, then 24 more")
        self.assertAlmostEqual(h["confidence"], round(25 / 48, 2), places=2, msg="stable 1 (no flip), settled 25/48")
        h, *_ = self.hist(hours(3.0, 24) + hours(0.4, 12 + 60))
        self.assertEqual(h["confidence"], 1.0, "48 or more band hours and no flip")

    def test_a_step_resets_settled_and_flips_lower_stable(self):
        h, *_ = self.hist(hours(3.0, 12) + hours(0.4, 40) + hours(-3.0, 12))
        self.assertEqual((h["band_hours"], h["confidence"]), (0, 0.0), "a step: settled 0")
        h, *_ = self.hist(hours(3.0, 12) + hours(-3.0, 12) + hours(3.0, 12) + hours(0.4, 60))
        self.assertEqual(h["sign_flips"], 2)
        self.assertAlmostEqual(h["confidence"], 0.0, places=2, msg="3 steps, 2 pairs, both flips: stable 0")

    def test_manual_change_resets_settled(self):
        h, *_ = self.hist(hours(3.0, 12) + hours(0.4, 40) + ["M:2.0", "S"])
        self.assertEqual((h["band_hours"], h["confidence"]), (0, 0.0))

    def test_manual_change_resets_settled_without_any_step(self):
        # PR #720 review (Codex): already inside the band from the start, so no step and run 0; a manual change must still
        # reset the band hours, also in the file
        h, *_ = self.hist(hours(0.4, 12 + 60), tag="nostep")
        self.assertEqual((h["steps"], h["run"]), (0, 0))
        self.assertGreater(h["band_hours"], 0)
        h, *_ = self.hist(hours(0.4, 12 + 60) + ["M:2.5", "S"], tag="nostep2")
        self.assertEqual((h["band_hours"], h["confidence"]), (0, 0.0), "the old confidence describes another coefficient")
        h, *_ = self.hist([], tag="nostep2")
        self.assertEqual(h["band_hours"], 0, "the reset is persisted")

    def test_manual_change_while_the_tuner_is_off_resets_settled(self):
        # PR #720 review (Codex): the change lands while the tuner is off; the old confidence must not come back on tune:1
        pre = hours(0.4, 12 + 60)
        h, *_ = self.hist(pre + ["tune:0", "S", "M:2.5", "S", "tune:1", "S"], tag="off")
        self.assertEqual((h["band_hours"], h["confidence"]), (0, 0.0))
        h, *_ = self.hist([], tag="off")
        self.assertEqual(h["band_hours"], 0, "the reset is persisted")
        h, *_ = self.hist(pre + ["sat:0", "S", "M:2.5", "S", "sat:1", "S"], tag="satoff")
        self.assertEqual((h["band_hours"], h["confidence"]), (0, 0.0), "also with SAT itself off")

    def test_off_means_off(self):
        # Robert 2026-12-17: self-tune only works with SAT on and the tuner on; otherwise it is simply off. While off the step
        # history is neither read nor written, also not on a manual change; back on, the settled count starts over.
        pre = hours(0.4, 12 + 60)
        h0, hw0, *_ = self.hist(pre, tag="oo")
        for off in ("tune", "sat"):
            with self.subTest(off):
                _, hw, out, _ = self.hist(pre + [f"{off}:0", "S"] + hours(3.0, 30) + ["M:2.5", "S"], tag=f"oo_{off}")
                self.assertEqual(hw, hw0, "no step-history write while off")
                self.assertEqual(out.count("SATTUNED "), self.hist(pre, tag=f"oo_ref_{off}")[2].count("SATTUNED "),
                                 "no tuner decision while off")
        h, *_ = self.hist(pre + ["tune:0", "S", "tune:1", "S"], tag="oo_back")
        self.assertEqual((h["band_hours"], h["confidence"]), (0, 0.0), "back from off without a manual change: settled starts over")
        self.assertEqual(h["steps"], h0["steps"], "the step ring itself is kept")

    def test_off_from_boot_never_loads_the_history(self):
        self.hist(hours(3.0, 24), tag="ob")             # steps on file
        _, hw, out, f = self.hist(["boot:tune:0", "S"] + hours(3.0, 30), tag="ob")   # off before the first service pass
        h = json.loads(re.search(r"HIST (\{.*\}) hw", out).group(1))
        self.assertEqual((h["steps"], hw), (0, 0), "off from boot: nothing read, nothing written")

    def test_boot_settings_load_keeps_the_history(self):
        # the boot settings load changes the coefficient from its default before the first service pass: no manual change
        self.hist(hours(0.4, 12 + 60), tag="boot")
        h0, *_ = self.hist([], tag="boot")
        h, *_ = self.hist(["boot:M:2.5"], tag="boot")
        self.assertEqual(h["band_hours"], h0["band_hours"])

    def test_band_hours_survive_a_reboot(self):
        self.hist(hours(3.0, 12) + hours(0.4, 12 + 17), tag="cboot")   # 18 band hours: file written at 6, 12, 18
        h, *_ = self.hist([], tag="cboot")
        self.assertEqual(h["band_hours"], 18)

    def test_log_and_rest_numbers(self):
        _, _, out, _ = self.hist(hours(3.0, 12) + hours(0.4, 12))
        c = [l for l in out.splitlines() if l.startswith("SATTUNEC ")]
        self.assertEqual(c[-1], "SATTUNEC band_hours=1 settled=0.02 stable=1.00 confidence=0.02")


@unittest.skipIf(old_source() is None, f"no pre-TASK-3508 version of SATcontrol.ino (rev {OLD_REV}; shallow clone?)")
class NoBehaviourChange(Base):
    """AC2: identical tuner decisions and output with and without the diagnostics, against the commit before TASK-3508.
    A later deliberate change of the tuner's decisions makes this fail: then retire the scenario or move OTGW_3508_OLD_REV."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        src = old_source()
        assert "satTuneHistAdd" not in src, f"{OLD_REV} already has TASK-3508: set OTGW_3508_OLD_REV to the commit before it"
        hdr = old_header()
        # base.extract() adds the CURRENT header unless the source already defines SatTune: hand it a marker and put the
        # header of the old commit in front instead (TASK-3612: the current one lacks the removed advice types)
        body = hdr + "\n" + base.extract(src + "\n// struct SatTune {") if hdr else base.extract(src)
        cls.exe_old = base.build(Path(cls.tmp.name), body=body, name="old",
                                 prefix="#define OTGW_NO_HIST_PROBE 1\n" + OLD_ADVICE_STUBS)

    SCENARIOS = {
        "clock_raise_lower": hours(3.0, 48) + hours(-2.5, 48, start=5) + hours(0.4, 24),
        "manual_change": hours(3.0, 24) + ["M:1.7"] + hours(-3.0, 30),
        "legacy_no_clock": sum(([f"H:-1"] + [base.tk(sig=3.0, shape=17.4)] * 4 + [f"A:{base.HOUR}"] for _ in range(40)), []),
        "simulation_switch": hours(3.0, 14) + ["sim:1"] + hours(-3.0, 14) + ["sim:0"] + hours(3.0, 14),
        "tuner_off_on": hours(3.0, 20) + ["tune:0", "S", "tune:1"] + hours(3.0, 20),
        "excluded_and_mixed": hours(1.2, 6) + base.excluded_hour(2.0, "dhw") * 3 + hours(-1.8, 30, start=9) + ["P"],
    }

    @staticmethod
    def strip(text):
        # TASK-3575 added the counter target_change and TASK-3948 no_demand: the old build has no such lines. Only the value 0 is left out here.
        return [l for l in text.splitlines()
                if not l.startswith(("SATTUNES ", "SATTUNEC ", "HIST ")) and l not in ("EXCL target_change=0", "EXCL no_demand=0")]

    @staticmethod
    def blankless(lines):
        """TASK-3613: the current build prints more empty lines than the pre-3508 one (counted in the notes: the nonblank
        lines, every SATTUNED decision included, are identical in all scenarios). Empty lines carry no behaviour."""
        return [l for l in lines if l.strip()]

    def test_blankless_keeps_every_other_difference(self):
        a = ["SATTUNED up old=2.0 new=2.2", "", "SATTUNEH hour=1"]
        self.assertEqual(self.blankless(a), ["SATTUNED up old=2.0 new=2.2", "SATTUNEH hour=1"])
        self.assertNotEqual(self.blankless(a), self.blankless(["SATTUNED up old=2.0 new=2.3", "SATTUNEH hour=1"]))

    def test_identical_output(self):
        for name, toks in self.SCENARIOS.items():
            with self.subTest(name):
                new, _ = self.run_raw(list(toks), tag=f"n_{name}")
                old, _ = self.run_raw(list(toks), exe=self.exe_old, tag=f"o_{name}")
                self.assertEqual(self.blankless(self.strip(new)), self.blankless(old.splitlines()), name)
                self.assertTrue(any(l.startswith("SATTUNED ") for l in old.splitlines()), "the scenario reached decisions")

    def test_identical_after_a_reboot(self):
        first = hours(3.0, 18)
        second = hours(-3.0, 30, start=18)
        for exe, tag in ((self.exe, "nb"), (self.exe_old, "ob")):
            self.run_raw(list(first), exe=exe, tag=tag)
        new, _ = self.run_raw(list(second), tag="nb")
        old, _ = self.run_raw(list(second), exe=self.exe_old, tag="ob")
        self.assertEqual(self.blankless(self.strip(new)), self.blankless(old.splitlines()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
