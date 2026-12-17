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
OLD_REV = os.environ.get("OTGW_3508_OLD_REV", "origin/dev")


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
    r = subprocess.run(["git", "-C", str(REPO), "show", f"{OLD_REV}:{INO_REL}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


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
        while tokens and re.match(r"(C|sim|int):", tokens[0]):
            pre.append(tokens[0])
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
        self.assertEqual((h["steps"], h["run"], len(h["history"])), (3, 3, 3), "restored 2 steps from the file, then 1 more")
        self.assertEqual(hw, 1)

    def test_simulation_steps_never_reach_the_file(self):
        self.hist(hours(3.0, 12), tag="sim")
        h, hw, *_ = self.hist(["sim:1"] + hours(3.0, 24), tag="sim")
        self.assertEqual((h["steps"], hw), (2, 0), "simulated history starts empty and is never written")
        h, hw, *_ = self.hist([], tag="sim")
        self.assertEqual(h["steps"], 1, "after the simulation the real history from the file is back")

    def test_invalid_file_starts_empty(self):
        d = Path(self.tmp.name)
        for i, bad in enumerate(['{"v":2,"steps":1,"run":1,"sign_flips":0,"last_sign":1,"history":[[0,2.00,2.20]]}',
                                 '{"v":1,"steps":1,"run":1,"sign_flips":0,"last_sign":1,"history":[[0,2.00,9.20]]}',
                                 '{"v":1,"steps":1,"run":1,"sign_flips":0,"last_sign":1,"history":[[0,2.00]]}',
                                 '{"v":1,"steps":1,"run":1,"sign_flips":0,"last_sign":1,"history":[' +
                                 ",".join(["[0,2.00,2.20]"] * 17) + ']}',
                                 'garbage']):
            tag = f"bad{i}"
            (d / f"{tag}.steps.json").write_text(bad)
            h, *_ = self.hist([], tag=tag)
            self.assertEqual((h["steps"], h["history"]), (0, []), bad[:40])

    def test_file_round_trip_at_the_limits(self):
        d = Path(self.tmp.name)
        steps = [[4294967295, 5.0, 0.1] if i % 2 else [4294967295, 0.1, 5.0] for i in range(16)]
        text = ('{"v":1,"steps":65535,"run":-127,"sign_flips":65535,"last_sign":-1,"history":[' +
                ",".join(f"[{a},{o:.2f},{n:.2f}]" for a, o, n in steps) + "]}")
        (d / "lim.steps.json").write_text(text)
        h, _, out, _ = self.hist([], tag="lim")
        self.assertEqual((h["steps"], h["run"], h["sign_flips"], h["last_sign"]), (65535, -127, 65535, -1))
        self.assertEqual(h["history"], steps)
        line = [l for l in out.splitlines() if l.startswith("HIST ")][-1]
        n = len(re.match(r"HIST (\{.*\}) hw", line).group(1))
        print(f"  widest history text: {n} bytes (buffer 512)")
        self.assertLess(n, 512)


@unittest.skipIf(old_source() is None, f"no {OLD_REV} version of SATcontrol.ino")
class NoBehaviourChange(Base):
    """AC2: identical tuner decisions and output with and without the diagnostics."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        src = old_source()
        assert "satTuneHistAdd" not in src, f"{OLD_REV} already has TASK-3508: set OTGW_3508_OLD_REV to the commit before it"
        cls.exe_old = base.build(Path(cls.tmp.name), body=base.extract(src), name="old",
                                 prefix="#define OTGW_NO_HIST_PROBE 1\n")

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
        return [l for l in text.splitlines() if not l.startswith(("SATTUNES ", "HIST "))]

    def test_identical_output(self):
        for name, toks in self.SCENARIOS.items():
            with self.subTest(name):
                new, _ = self.run_raw(list(toks), tag=f"n_{name}")
                old, _ = self.run_raw(list(toks), exe=self.exe_old, tag=f"o_{name}")
                self.assertEqual(self.strip(new), old.splitlines(), name)
                self.assertTrue(any(l.startswith("SATTUNED ") for l in old.splitlines()), "the scenario reached decisions")

    def test_identical_after_a_reboot(self):
        first = hours(3.0, 18)
        second = hours(-3.0, 30, start=18)
        for exe, tag in ((self.exe, "nb"), (self.exe_old, "ob")):
            self.run_raw(list(first), exe=exe, tag=tag)
        new, _ = self.run_raw(list(second), tag="nb")
        old, _ = self.run_raw(list(second), exe=self.exe_old, tag="ob")
        self.assertEqual(self.strip(new), old.splitlines())


if __name__ == "__main__":
    unittest.main(verbosity=2)
