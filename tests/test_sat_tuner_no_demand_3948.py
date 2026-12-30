#!/usr/bin/env python3
"""TASK-3948 (ADR-434): the heating curve self-tune with a night setback, in a closed loop with one model house.

Register entries 714 (Q-SELFTUNESETBACK1) and 718 (Q-SELFTUNESETBACK4), 2026-12-30: a tick does not count while the room is more than 0.3 C above
the target and SAT asks for no heat. Before this rule the hours of a setback counted as soon as the 4 hours of ADR-412 were over, with the
request at its floor, and the self-tune lowered a curve that was right.

REAL CODE: the whole SAT control loop (PID, PWM, CH, cold cutoff, self-tune; SATcontrol.ino, SATcycles.ino and SATpid.ino from src/ on a stub
clock) with the driver of tests/test_sat_loop_integration.py. Added here by text patch, never in src/: a house, an HOUR event per tuner hour, and the
updateSetting() stub stores the coefficient the tuner writes.
HOUSE: 400 kJ/K of water (the harness), emitter 0.20 kW/K, loss 0.15 kW/K, boiler minimum 7.2 kW, so SAT is mostly in PWM; tau is the time constant.
Outside: 5 C on average, a day curve and a day-to-day offset per seed. Target 20 C from 07:00 to 23:00. No sun, no hot water. 24 days.
With a constant target the self-tune ends at 0.7 to 0.8 in this house, so 0.8 is used as a curve that is right.
NOT COVERED: a real house and boiler; more than this one model. The measurements behind the 0.3 C, 1.0 C included, are in ADR-434.
RED AND GREEN: OTGW_SAT_INO points at another SATcontrol.ino, e.g. the one from before TASK-3948: both setback tests fail there (0.2 to 0.6 at the end).
Run: python tests/test_sat_tuner_no_demand_3948.py
"""
import math
import os
import random
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402

SAT_INO = Path(os.environ.get("OTGW_SAT_INO", B.FW / "SATcontrol.ino"))
START = 1800010800   # 2027-01-15 11:00 UTC
DAYS = 24            # the driver reads `run` with atoi(): at most 24.8 days
SEEDS = (1, 2, 3)

HOUSE = r"""static float g_ua = 0.15f, g_croom = 21600.0f, g_outBase = 5.0f, g_night = 20.0f; static bool g_house = false;
static uint32_t g_nextSun = 0;
static void house(float dt) {
  if (!g_house) return;
  const float h = (float)(harnessTime(nullptr) % 86400) / 3600.0f;
  g_outside = g_outBase - 3.0f * cosf(6.2831853f * (h - 5.0f) / 24.0f);
  g_room += (bo.loadK * (bo.flow - g_room) - g_ua * (g_room - g_outside)) * dt / g_croom;
  bo.roomC = g_room;
  const float want = (h >= 7.0f && h < 23.0f) ? 20.0f : g_night;
  if (want != settings.sat.fTargetTemp) { settings.sat.fTargetTemp = want; satResetControlState(); }   // as updateSetting("SATtargettemp") does
  if ((int32_t)(g_ms - g_nextSun) >= 0) { g_nextSun = g_ms + 1200000; satHandleSunElevation("-5"); }
}
static void physics(uint32_t dtMs) {
  const float dt = dtMs / 1000.0f;
  house(dt);
"""


def patch(text, old, new):
    assert text.count(old) == 1, "anchor must occur exactly once, found %d: %r" % (text.count(old), old[:90])
    return text.replace(old, new)


def program():
    d = L.driver_with_tuner()
    d = patch(d, "static void ev(const char* kind, const char* fmt, ...) {\n",
              'static void ev(const char* kind, const char* fmt, ...) {\n  if (g_quiet && strcmp(kind, "HOUR") && strcmp(kind, "SETTING")) return;\n')
    d = patch(d, "static void physics(uint32_t dtMs) {\n  const float dt = dtMs / 1000.0f;\n", HOUSE)
    d = patch(d, "    else return 2;", """    else if (!strcmp(cmd, "house")) { g_house = true; g_quiet = true; g_dt = 1000; }
    else if (!strcmp(cmd, "croom")) g_croom = (float)v;
    else if (!strcmp(cmd, "outbase")) g_outBase = (float)v;
    else if (!strcmp(cmd, "night")) g_night = (float)v;
    else return 2;""")
    src = patch(B.rd(SAT_INO), "static void satTuneLogHour(const SatTuneHourOut& h)\n{\n",
                "static void ev(const char* kind, const char* fmt, ...);\nstatic void satTuneLogHour(const SatTuneHourOut& h)\n{\n"
                '  ev("HOUR", "%d %s", (int)h.counted, satTuneReasonName(h.reason));\n')
    cpp = L.with_tuner_environment(B.assemble(driver=d, overrides={"SATcontrol.ino": src}))
    cpp = patch(cpp, '{ ev("SETTING", "%s %s", k, v); }',
                '{ ev("SETTING", "%s %s", k, v); if (!strcmp(k, "SATcoefficient")) settings.sat.fHeatingCurveCoeff = (float)atof(v); }')
    return "static bool g_quiet = false;\n" + cpp


class Run:
    def __init__(self, exe, seed, night, tau, start):
        rng, off = random.Random("3948|%d" % seed), 0.0
        cmds = ["house", "clock %d" % START, "loadk 0.2", "croom %.0f" % (tau * 3600 * 0.15), "coeff %.2f" % start, "qmin 30", "night %.1f" % night, "room 20"]
        for d in range(DAYS):
            off = 0.7 * off + math.sqrt(0.51) * 3.0 * rng.gauss(0, 1)
            cmds += ["outbase %.2f" % (5.0 + off), "run %d" % ((d + 1) * 86400000)]
        r = subprocess.run([exe], input="\n".join(cmds) + "\n", capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, (r.returncode, r.stderr[-500:])
        self.coeff, self.hours = start, []
        for line in r.stdout.splitlines():
            q = line.split()
            if q[2] == "HOUR":
                self.hours.append("counted" if q[3] == "1" else q[4])
            elif q[2] == "SETTING" and q[3] == "SATcoefficient":
                self.coeff = float(q[4])


class ClosedLoop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        w = Path(cls.tmp.name)
        (w / "house.cpp").write_text(program(), encoding="utf-8")
        cls.exe = w / "house.exe"
        rc, out = B.cl_compile(w / "house.cpp", cls.exe, "/O2")
        if rc is None:
            raise unittest.SkipTest(out)
        assert rc == 0, out[-3000:]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def runs(self, **kw):
        with ThreadPoolExecutor(3) as pool:
            runs = list(pool.map(lambda s: Run(str(self.exe), s, **kw), SEEDS))
        for r in runs:
            self.assertGreater(len(r.hours), DAYS * 24 - 5)
            self.assertGreater(r.hours.count("counted"), 200, "the self-tune still learns")
        return runs

    def setback(self, night):
        runs = self.runs(night=night, tau=40, start=0.8)
        for seed, r in zip(SEEDS, runs):
            with self.subTest(night=night, seed=seed):
                self.assertGreaterEqual(r.coeff, 0.7, "a curve that was right was lowered")
                self.assertLessEqual(r.coeff, 0.9)
                self.assertGreater(r.hours.count("no_demand"), 0)

    def test_a_night_setback_to_17_leaves_the_curve_alone(self):
        self.setback(17.0)

    def test_a_night_setback_to_18_leaves_the_curve_alone(self):
        self.setback(18.0)

    def test_without_a_setback_a_steep_curve_still_comes_down(self):
        # risk 4 of ADR-434: the rule must not keep a curve that really is too steep. The PID holds the room, so the rule is never reached.
        for seed, r in zip(SEEDS, self.runs(night=20.0, tau=100, start=2.0)):
            with self.subTest(seed=seed):
                self.assertLessEqual(r.coeff, 0.85)
                self.assertEqual(r.hours.count("no_demand"), 0)


if __name__ == "__main__":
    unittest.main()
