#!/usr/bin/env python3
"""TASK-3773: every value of the send schedule gets its turn, whatever MI= is.

MsgID 0 went first whenever its 800 ms had passed. From MI=800 up that was at every turn, so nothing else in the table was sent any more:
MsgID 25 stopped, and with SAT on SAT hands back after 60 s without it (SATcontrol.ino). MI= can be set up to 1275.
Now the entry that is furthest past its interval goes out (largest age / interval), MsgID 0 included.

REAL code: scheduleMasterRequest() and its constants with the harness of tests/test_otd_offline_retry.py (fake time, fake bus). The table has
the shape of the real one: MsgID 0 every 800 ms, 13 entries of 10 s with MsgID 25 as the first, 80 entries of 60 s and, in the full cases, 11
write entries. The boiler answers all of them after 100 ms, so this is the heaviest load; a real boiler refuses many of the 80, and those drop out. Old code: OTGW_OTD_INO=<older
OTDirect.ino>; the MI= cases from 800 up are red there. Not covered: a real boiler and the timing of the main loop (bench, AC5).
Run: python tests/test_otd_fair_turns_3773.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402
import test_otd_status_priority as prio  # noqa: E402

SAT_LIMIT_MS = 60000
# twice the interval of MsgID 0: 1.6 s at 800 ms, 4 s at the 2 s of TASK-3774
_SRC = prio.ofr.OTD_INO.read_text(encoding="utf-8")
STATUS_MS = int(re.search(r"uint32_t OT_STATUS_INTERVAL_MS\s*=\s*(\d+)", _SRC).group(1))
STATUS_MAX_MS = 2 * STATUS_MS
# TASK-3774: 3 s until every ID has been asked, so for a while after a reset as well
FIRST_MS = int((re.search(r"uint32_t OT_STATUS_FIRST_MS\s*=\s*(\d+)", _SRC) or re.search(r"uint32_t OT_STATUS_INTERVAL_MS\s*=\s*(\d+)", _SRC)).group(1))

MAIN = r"""
static uint32_t g_last[128], g_gap[128], g_count[128], g_reqAt = 0, g_readyAt = 0;
static void clearCounts() { for (int i = 0; i < 128; i++) { g_count[i] = 0; g_gap[i] = 0; g_last[i] = g_now; } }
// Runs until `end`; per table entry (one MsgID each) how often it went out and the longest time without it.
static void runUntil(uint32_t end) {
  for (; g_now < end; g_now++) {
    if (otMasterRequestActive) { if (g_now - g_reqAt >= 100) { otMasterRequestActive = false; otdLastConvEndMs = g_now; g_readyAt = g_now + 50; } continue; }
    if (g_now < g_readyAt) continue;
    const int before = g_sent; g_sent = 0;
    scheduleMasterRequest();
    if (g_sent) {
      const unsigned id = (g_sentFrames[0] >> 16) & 0xFF;
      g_reqAt = g_now; otLastAnySendMs = g_now;
      if (id < 128) { g_count[id]++; if (g_now - g_last[id] > g_gap[id]) g_gap[id] = g_now - g_last[id]; g_last[id] = g_now; }
    }
    g_sent += before;
  }
  for (int i = 0; i < 128; i++) if (g_now - g_last[i] > g_gap[i]) g_gap[i] = g_now - g_last[i];
}
static void report(int entries) {
  uint32_t least = 0xFFFFFFFF, most = 0, slow = 0, fast = 0;
  for (int i = 0; i < entries; i++) {
    const int id = otSchedule[i].msgId;
    if (g_count[id] < least) least = g_count[id];
    if (g_count[id] > most) most = g_count[id];
    if (otSchedule[i].intervalMs() == 60000 && g_gap[id] > slow) slow = g_gap[id];
    if (otSchedule[i].intervalMs() == 10000 && g_gap[id] > fast) fast = g_gap[id];
  }
  printf("least=%u most=%u gap0=%u gap25=%u fast=%u slow=%u\n", (unsigned)least, (unsigned)most, (unsigned)g_gap[0], (unsigned)g_gap[25], (unsigned)fast, (unsigned)slow);
}
// argv: <MI> <case> <full>. Cases: steady = 10 minutes from the first minute on; offline = after half an hour without a boiler; away = after an
// hour in which the scheduler was not called (monitor mode); reset = after the REAL loop of resetTransientState(), an hour after the boot;
// blips = 10 minutes with one failed MsgID 0 every 20 s. full: also the 11 write entries, all with a value.
int main(int, char** argv) {
  otMinIntervalMs = settings.otd.iMsgInterval = (uint16_t)atoi(argv[1]);
  const char what = argv[2][0]; const bool full = argv[3][0] == '1';
  otCurrentMode = OTD_MODE_MASTER;
  for (int i = 0; i < OT_SCHEDULE_SIZE; i++) otSchedule[i] = schedEntry(0, 60000, true);
  int n = 0;
  otSchedule[n++] = schedEntry(0, OT_STATUS_INTERVAL_MS, false);
  for (int k = 0; k < 13; k++) otSchedule[n++] = schedEntry((uint8_t)(25 + k), 10000, false);
  for (int k = 0; k < 80; k++) otSchedule[n++] = schedEntry((uint8_t)(40 + k), 60000, false);
  for (int k = 0; full && k < 11; k++) { otSchedule[n] = schedEntry((uint8_t)(1 + k), 15000, false); otSchedule[n].isWrite = otSchedule[n].valueSet = true; n++; }
  state.otBus.bOnline = true;
  g_now = 1000; runUntil(61000);
  if (what == 'o') {
    state.otBus.bOnline = false; clearCounts(); runUntil(61000 + 1800000);
    printf("offline: "); report(n); state.otBus.bOnline = true;
  }
  if (what == 'a' || what == 'r') g_now = 3661000;
  if (what == 'r') {
@RESET@
  }
  clearCounts();
  if (what == 'b') for (int i = 0; i < 30; i++) { runUntil(g_now + 19000); state.otBus.bOnline = false; runUntil(g_now + 1000); state.otBus.bOnline = true; }
  else runUntil(g_now + 600000);
  report(n);
  return 0;
}
"""


def build_source():
    full = prio.build_source()
    src = prio.ofr.OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
    a = src.index("  // Force all schedule entries to poll immediately on next cycle\n")
    return "#include <cstdlib>\n" + full[:full.rindex("// argv[1]:")] + MAIN.replace("@RESET@", src[a:src.index("\n  }\n", a) + 5])


class FairTurns(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="otd_fair_")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cpp = Path(cls.tmp) / "t.cpp"
        cpp.write_text(build_source(), encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp) / ("t.exe" if os.name == "nt" else "t"))
        if not cls.exe:
            raise unittest.SkipTest("no host C++ compiler")

    def go(self, mi, case, full=False):
        out = subprocess.run([str(self.exe), str(mi), case, "1" if full else "0"], capture_output=True, text=True, check=True, timeout=120).stdout.strip()
        print(f"MI={mi} {case}{' all writes' if full else ''}: {out}", file=sys.stderr)
        return [{k: int(v) for k, v in (x.split("=") for x in line.split() if "=" in x)} for line in out.split("\n")]

    def test_every_entry_gets_its_turn_at_any_mi(self):
        for full in (False, True):
            for mi in (100, 795, 800, 1000, 1275):
                with self.subTest(mi=mi, full=full):
                    r = self.go(mi, "steady", full)[-1]
                    self.assertGreaterEqual(r["least"], 1, "an entry was not sent in 10 minutes")

    def test_msgid_25_stays_under_the_limit_of_sat_at_mi_1000(self):
        self.assertLess(self.go(1000, "steady")[-1]["gap25"], SAT_LIMIT_MS, "SAT hands back after 60 s without MsgID 25")

    def test_at_a_gap_of_100_ms_the_short_intervals_stay_short(self):
        # STATUS_MAX_MS and the 16 s: guards against getting worse, no requirement
        # the burst of the 60 s group stretches everything a little; the model says 1.4 s and 14.8 s with all entries active
        for case in ("steady", "offline"):
            for full in (False, True):
                with self.subTest(case=case, full=full):
                    r = self.go(100, case, full)[-1]
                    self.assertLessEqual(r["gap0"], STATUS_MAX_MS)
                    self.assertLessEqual(r["gap25"], 16000, "TASK-1981: the 60 s group does not hold back MsgID 25")

    def test_after_a_time_without_turns_the_old_values_do_not_go_first(self):
        for case in ("offline", "away", "reset"):
            for mi, most25 in ((100, 16000), (1000, SAT_LIMIT_MS)):
                with self.subTest(case=case, mi=mi):
                    r = self.go(mi, case)[-1]
                    # At one frame per second this table asks for three times what fits, so everything stretches; the status may not stretch more
                    # than half as much again as the slowest group. Absolute times with the real table: tests/test_otd_slow_sending_3774.py.
                    if mi == 100: self.assertLessEqual(r["gap0"], 2 * FIRST_MS if case == "reset" else STATUS_MAX_MS)
                    else:
                        self.assertLessEqual(r["gap0"] / FIRST_MS, 1.5 * r["slow"] / 60000)
                        self.assertLessEqual(r["gap0"], 15000)   # guards against getting worse, no requirement
                    self.assertLessEqual(r["gap25"], most25)
                    self.assertGreaterEqual(r["least"], 1)

    def test_while_the_boiler_is_away_only_msgid_0_goes_out(self):
        off = self.go(100, "offline")[0]
        self.assertGreater(off["most"], 1000)
        self.assertEqual(off["least"], 0)

    def test_missed_answers_do_not_take_away_a_turn(self):
        for mi in (100, 1000):
            with self.subTest(mi=mi):
                self.assertGreaterEqual(self.go(mi, "blips")[-1]["least"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
