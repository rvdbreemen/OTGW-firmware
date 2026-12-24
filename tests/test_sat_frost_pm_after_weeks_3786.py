#!/usr/bin/env python3
"""TASK-3786: the frost guard and SAT's own PM=25 / PM=28 requests after weeks without a restart.

FrostGuard: the whole SAT loop (SATcontrol.ino, SATcycles.ino, SATpid.ino) on a test clock, SAT off, no thermostat, room 5 C.
  millis() starts again at 0 every 49.7 days; a running guard must not pause then.
Pm: satPm25PollStep(), satPm28PollStep() and SATpm25Poll.h with the bus model of tests/test_sat_pm25_poll.py.
  - an old boiler reply (30 days) is no answer to a new PM=, and an old fault edge does not hide a missing answer;
  - SAT keeps asking when millis() starts again, also when the thermostat read MsgID 25 once, long ago.
STUB: millis(), the boot clock (it counts the turns of millis()), the PIC, the boiler and the thermostat.

Run: python tests/test_sat_frost_pm_after_weeks_3786.py
OTGW_FW_DIR=<folder> takes the firmware source from another copy.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_pm28_poll as p28  # noqa: E402
import hostcc  # noqa: E402

if os.environ.get("OTGW_FW_DIR"):
    B.FW = Path(os.environ["OTGW_FW_DIR"])
FW = Path(B.FW)


class FrostGuard(unittest.TestCase):
    def test_a_running_guard_does_not_pause_when_millis_starts_again(self):
        d = B.rd(HERE / "sat_loop_driver.inc")
        t0 = "static uint32_t g_t0 = 1000000;"      # this test starts at a real boot, 1 s on the clock
        self.assertEqual(d.count(t0), 1)
        d = d.replace(t0, "static uint32_t g_t0 = 1000;")
        old = "    else return 2;"
        self.assertEqual(d.count(old), 1)
        d = d.replace(old, """    else if (!strcmp(cmd, "frostwrap")) {
      settings.sat.bEnabled = false; settings.sat.bUseExternalTemp = true; settings.sat.iSensorMaxAgeS = 1000000;
      int first = -1, off = 0, passes = 0;
      auto room = [] { state.sat.bExternalTempValid = true; state.sat.fExternalTemp = 5.0f; state.sat.iExternalTempLastMs = g_ms ? g_ms : 1; };
      const uint32_t t0 = g_ms;      // 1. the guard starts, but not in the first 60 s after boot
      while (!_sat_frostActive && (uint32_t)(g_ms - t0) < 120000u) { room(); loopOnce(); }
      first = _sat_frostActive ? (int)(g_ms / 1000) : -1;
      g_ms = 0xFFFFFFFFu - 20000u;   // 2. 20 s before millis() starts again, until 120 s after it
      for (int i = 0; i < 10; i++) { room(); loopOnce(); }
      while (g_ms > 0x80000000u || g_ms < 120000u) { room(); loopOnce(); passes++; off += !_sat_frostActive; }
      ev("FROSTWRAP", "first=%d off=%d passes=%d", first, off, passes);
    }
""" + old)
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "t.cpp").write_text(B.assemble(driver=d), encoding="utf-8")
            rc, out = B.cl_compile(t / "t.cpp", t / "t.exe")
            if rc is None:
                raise unittest.SkipTest("no host C++ compiler found")
            self.assertEqual(rc, 0, out[-3000:])
            out = subprocess.run([str(t / "t.exe")], input="frostwrap\n", capture_output=True, text=True, timeout=100).stdout
        m = re.search(r"FROSTWRAP first=(-?\d+) off=(\d+) passes=(\d+)", out)
        self.assertIsNotNone(m, out[-1500:])
        first, off, passes = map(int, m.groups())
        print("frost: first=%d s, passes without guard=%d of %d" % (first, off, passes))
        self.assertGreaterEqual(first, 60, "the 60 s grace after a real boot stays")
        self.assertLessEqual(first, 70)
        self.assertGreater(passes, 100)
        self.assertEqual(off, 0)


SCENARIOS = r"""  else if (!strcmp(sc, "old_reply") || !strcmp(sc, "old_reply28") || !strcmp(sc, "old_fault")) {   // the PIC never serves the PM=; the last reply or fault is 30 days old
    const uint32_t T = 2592000000u;
    g_picServes = false;
    if (!strcmp(sc, "old_reply")) { state.otBus.feedTboiler.eventMs = 1000; }
    else if (!strcmp(sc, "old_reply28")) { state.otBus.feedTret.eventMs = 1000; g_t25Period = 40000; }   // the thermostat reads 25 itself: PM=28 alone
    else state.otBus.pm25.faultEdgeMs = 1000;
    g_ms = 1000; platformUptimeSeconds();
    run(T, T + 400000u); report(); return 0;
  }
  else if (!strcmp(sc, "t25_240") || !strcmp(sc, "t25_290")) {            // the thermostat reads MsgID 25 itself, just inside the quiet time
    g_t25Period = strcmp(sc, "t25_240") ? 290000 : 240000; run(1000, 3600000); report(); return 0;
  }
  else if (!strcmp(sc, "wrap_never") || !strcmp(sc, "wrap_once")) {     // the thermostat never read MsgID 25, or once, right after boot
    if (!strcmp(sc, "wrap_once")) state.otBus.pm25.t25ReadMs = 1000;
    g_ms = 1000; platformUptimeSeconds();
    run(4294800000u, 4294967000u); run(1000, 200000); report(); return 0;
  }
"""


class Pm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = p28.build(B.rd(FW / "OTGW-Core.ino"), B.rd(FW / "SATcontrol.ino"), B.rd(FW / "SATpm25Poll.h"))
        old = '  else if (!strcmp(sc, "quiet_aa"))'
        assert src.count(old) == 1
        src = src.replace(old, SCENARIOS + old)
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(src, encoding="utf-8")
        cls.exe = hostcc.compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_sc(self, name):
        out = subprocess.run([str(self.exe), name], capture_output=True, text=True, timeout=100, check=True).stdout
        r = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
        print(name, {k: r[k] for k in ("n_sent", "n_answered", "n_unanswered", "n28_sent", "n28_answered", "n28_unanswered", "no_slot")})
        return r

    def test_an_old_boiler_reply_is_not_an_answer(self):
        r = self.run_sc("old_reply")
        self.assertGreater(int(r["n_sent"]), 0)
        self.assertEqual(r["n_answered"], "0")
        self.assertGreater(int(r["n_unanswered"]), 0)
        self.assertEqual(r["no_slot"], "1", "the warning that PM=25 gets no answer")

    def test_an_old_return_reply_is_not_an_answer(self):
        r = self.run_sc("old_reply28")
        self.assertEqual(r["n_sent"], "0")
        self.assertGreater(int(r["n28_sent"]), 0)
        self.assertEqual(r["n28_answered"], "0")
        self.assertGreater(int(r["n28_unanswered"]), 0)

    def test_an_old_fault_does_not_hide_a_missing_answer(self):
        r = self.run_sc("old_fault")
        self.assertGreater(int(r["n_sent"]), 0)
        self.assertGreater(int(r["n_unanswered"]), 0)

    def check_wrap(self, name):
        r = self.run_sc(name)
        t = [int(x) for x in r["sent_ms"].split(",") if x]
        before, after = [x for x in t if x > 200000], sorted(x for x in t if x <= 200000)
        self.assertGreater(len(before), 3, "SAT asked before millis() started again")
        self.assertGreater(len(after), 5, "PM=25 in the 200 s after it: %r" % after)
        self.assertLessEqual(max(b - a for a, b in zip([0] + after, after)), 30000)
        self.assertGreaterEqual(min(b - a for a, b in zip(after, after[1:])), 20000, "at most one PM=25 per 20 s")

    def test_a_thermostat_that_reads_msgid_25_itself_is_left_alone(self):
        for name in ("t25_240", "t25_290"):
            with self.subTest(name):
                self.assertEqual(self.run_sc(name)["n_sent"], "0")

    def test_sat_keeps_asking_when_millis_starts_again(self):
        self.check_wrap("wrap_never")

    def test_one_read_long_ago_does_not_stop_the_asking(self):
        self.check_wrap("wrap_once")


if __name__ == "__main__":
    unittest.main(verbosity=1)
