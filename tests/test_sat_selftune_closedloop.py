#!/usr/bin/env python3
"""TASK-3236: gate for the closed-loop self-tune model (scripts/sat_selftune_closedloop.py).

The model re-implements the candidate tuner rules in Python (the PORT). Its trust rests on two proofs against the REAL compiled tuner block
(SATcontrol.ino satCurveTune begin/end + SATcurveTune.h), on rule "now" (ADR-260, the only rule the compiled block has):
  P1  open loop: the port gets the compiled block's own hour rows and must give the same decision and reason on every hour (3 anonymous fixtures);
  P2  closed loop: the compiled block is driven hour by hour with synthetic ticks by a simulated plant (with and without thermal lag, plus two probe
      profiles for the floating-phase branches the recorded data never reaches); decision, reason and coefficient must be equal on every hour.
Each proof must go RED when one constant of the port changes (decision band, step, float-vote threshold). Without a host C++ compiler the tests skip.

Run: python tests/test_sat_selftune_closedloop.py
"""
import gzip
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "tests"))
import sat_selftune_replay as R  # noqa: E402
import sat_selftune_closedloop as C  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
FIX = REPO / "tests" / "data" / "selftune_replay"
NAMES = ("indigo", "marcel", "will")


def load(name):
    text = gzip.open(FIX / ("%s.txt.gz" % name), "rt", encoding="ascii").read()
    return text, float(re.search(r"^C ([\d.]+)$", text, re.M).group(1))


class ClosedLoopPort(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        try:
            cls.exe = R.compile_driver(str(FW / "SATcontrol.ino"), str(FW / "SATcurveTune.h"), "fw", Path(cls.tmp.name))
        except SystemExit:
            raise unittest.SkipTest("no host C++ compiler")
        cls.rows = {}
        for n in NAMES:
            text, coeff = load(n)
            cls.rows[n] = (R.run(cls.exe, text, coeff), coeff)
        cls.saved = dict(C.K)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def tearDown(self):
        C.K.clear(); C.K.update(self.saved)

    def p1(self):
        profs = {n: dict(rows=r, coeff=c) for n, (r, c) in self.rows.items()}
        return C.p1(profs)

    def p2_all(self, reps=1, days=7):
        prof = C.profile_from_rows(*self.rows["marcel"])
        bad = steps = 0
        for lag in ("L0", "L66"):
            t, b, s, _ = C.p2(prof, self.exe, reps, days, lag)
            bad += b; steps += s
        for tag, pr in C.probe_profiles(prof):
            t, b, s, _ = C.p2(pr, self.exe, reps, days, "L66")
            bad += b; steps += s
        return bad, steps

    def test_p1_open_loop_port_equals_the_compiled_block_on_the_fixtures(self):
        total, bad, seen, det = self.p1()
        self.assertGreater(total, 30)
        self.assertEqual(bad, 0, det[:3])

    def test_p2_closed_loop_port_equals_the_compiled_block(self):
        bad, steps = self.p2_all()
        self.assertGreater(steps, 8, "the plant must make the compiled block step, or the proof proves nothing")
        self.assertEqual(bad, 0)

    def test_mutant_decision_band_is_caught(self):
        C.K["band"] = 0.8
        self.assertGreater(self.p2_all()[0], 0)

    def test_mutant_step_is_caught(self):
        C.K["step_now"] = 0.06
        self.assertGreater(self.p2_all()[0], 0)

    def test_mutant_float_vote_threshold_is_caught(self):
        C.K["floatmin_ticks"] = 60
        self.assertGreater(self.p2_all()[0], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
