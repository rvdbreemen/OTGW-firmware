"""TASK-3163 (ADR-310): the read-only 7-day curve advice of the self-tune, host test on the REAL pure tuner block.

The block between "// --- satCurveTune begin (pure" and "end (pure)" of src/OTGW-firmware/SATcontrol.ino (and SATcurveTune.h) is compiled with a
small driver. What is checked (Alexwijn SAT 5.1.0, tag 9c2fad9a7, heating_curve.py:95-97, :266-298, :341-366):
  - implied coefficient = coeff + 4 x mean / shape, nothing below a shape of 4;
  - one slot per local day with sum(shape x implied) and sum(shape): a weighted mean within the day (ADR-310 decision 4: a stated deviation
    from 5.1.0's weighted median);
  - the advice is the median of the daily means over the last 7 days, at least 2 days with data, else "insufficient"; no date = "no_date";
  - a counted hour reports its mean shape; the file text round-trips and refuses a wrong version.
Red on the code without the advice (the block has no satAdviceAddHour: the compile fails); green with it.
Run: python tests/test_sat_curve_advice.py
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
import test_sat_curve_selftune as cc   # noqa: E402  (shared compile helper and block extraction)

SAT_INO = Path(os.environ.get("OTGW_SAT_INO", cc.SAT_INO))

STUBS = r'''
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
using std::isnan; using std::isfinite; using std::isinf;
#define F(x) x
#define PSTR(x) x
#define snprintf_P snprintf
typedef const char* PGM_P;
'''

MAIN = r'''
int main(int argc, char** argv) {
  // commands on stdin: A coeff day mean shape | E today valid | C | S (save text) | R (restore from stdin text is separate) | H mean shape ticks (hour)
  static SatAdvice a; satAdviceClear(a);
  char cmd[8];
  while (scanf("%7s", cmd) == 1) {
    if (!strcmp(cmd, "A")) {
      double coeff, mean, shape; long day; int dv;
      scanf("%lf %ld %d %lf %lf", &coeff, &day, &dv, &mean, &shape);
      const bool ok = satAdviceAddHour(a, (float)coeff, dv != 0, (int32_t)day, true, (float)mean, true, (float)shape);
      printf("ADD %d\n", ok ? 1 : 0);
    } else if (!strcmp(cmd, "E")) {
      long today; int dv; scanf("%ld %d", &today, &dv);
      SatAdviceOut o; satAdviceEvaluate(a, dv != 0, (int32_t)today, o);
      printf("EVAL state=%u days=%u coeff=%.3f\n", (unsigned)o.state, (unsigned)o.days, (double)o.coeff);
    } else if (!strcmp(cmd, "S")) {
      static char buf[SAT_CA_FILE_BUF]; satAdviceFormat(a, buf, sizeof(buf));
      printf("FILE %zu %s\n", strlen(buf), buf);
    } else if (!strcmp(cmd, "P")) {   // parse the rest of the line (JSON without spaces) into a fresh ring and evaluate it
      char json[600]; scanf("%599s", json);
      SatAdvice b; const bool ok = satAdviceParse(json, b);
      SatAdviceOut o; satAdviceEvaluate(b, true, b.curDay, o);
      printf("PARSE %d days=%u curDay=%ld\n", ok ? 1 : 0, (unsigned)o.days, (long)b.curDay);
    } else if (!strcmp(cmd, "D")) {
      int y, m, d; scanf("%d %d %d", &y, &m, &d);
      printf("DAY %ld\n", (long)satAdviceDayNumber(y, m, d));
    } else if (!strcmp(cmd, "H")) {   // a counted hour through the real accumulators: H shape ticks signal
      double shape, sig; int ticks; scanf("%lf %d %lf", &shape, &ticks, &sig);
      static SatTune t; satTuneReset(t);
      for (int i = 0; i < ticks; i++) {
        SatTuneTickIn in = {}; in.satActive = true; in.sunValid = true; in.sunElevation = 0.0f; in.error = 0.0f;
        in.relMod = 50.0f; in.minMod = 5.0f; in.signal = (float)sig; in.shape = (float)shape;
        satTuneAddTick(t, in);
      }
      SatTuneHourOut h; satTuneCloseHour(t, h, 1, (uint32_t)ticks);
      printf("HOUR counted=%d haveShape=%d shape=%.3f mean=%.3f\n", h.counted ? 1 : 0, h.haveShape ? 1 : 0, (double)h.shape, (double)h.mean);
    }
  }
  return 0;
}
'''


class CurveAdvice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        # the pure block only: the glue block needs the firmware stubs of the self-tune harness
        m = re.search(r"// --- satCurveTune begin \(pure.*?\n(.*?)// --- satCurveTune end \(pure\)", SAT_INO.read_text(encoding="utf-8"), re.S)
        hdr = (SAT_INO.with_name("SATcurveTune.h")).read_text(encoding="utf-8").replace("#pragma once", "")
        cpp = d / "advice.cpp"
        cpp.write_text(STUBS + hdr + "\n" + m.group(1) + MAIN, encoding="utf-8")
        cls.exe = cc.compile_cpp(cpp, d / "advice.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_cmds(self, text):
        out = subprocess.run([str(self.exe)], input=text, capture_output=True, text=True, check=True).stdout
        return out.strip().splitlines()

    def test_implied_coefficient_and_the_shape_floor(self):
        # mean 1.0 at shape 10, coeff 2.0: 2.0 + 4 x 1.0 / 10 = 2.4; two days give the advice
        r = self.run_cmds("A 2.0 100 1 1.0 10\nA 2.0 101 1 1.0 10\nE 101 1\n")
        self.assertEqual(r[0], "ADD 1")
        self.assertIn("state=2 days=2 coeff=2.400", r[2])
        # shape 3.9 is below the floor of 4: not added; 4.0 is
        r = self.run_cmds("A 2.0 100 1 1.0 3.9\nA 2.0 100 1 1.0 4.0\n")
        self.assertEqual(r, ["ADD 0", "ADD 1"])

    def test_the_weighted_mean_within_a_day(self):
        # hour 1: shape 8, mean 1.0 -> implied 2.5; hour 2: shape 4, mean -0.4 -> implied 1.6; weighted: (8 x 2.5 + 4 x 1.6) / 12 = 2.2
        r = self.run_cmds("A 2.0 100 1 1.0 8\nA 2.0 100 1 -0.4 4\nA 2.0 101 1 1.0 8\nA 2.0 101 1 -0.4 4\nE 101 1\n")
        self.assertIn("coeff=2.200", r[-1])

    def test_the_median_over_the_days_odd_and_even(self):
        # three days at implied 2.4, 1.6, 2.0 -> median 2.0; the same two days 2.4 and 1.6 -> mean of the middle two 2.0
        days = "A 2.0 100 1 1.0 10\nA 2.0 101 1 -1.0 10\nA 2.0 102 1 0.0 10\n"
        self.assertIn("days=3 coeff=2.000", self.run_cmds(days + "E 102 1\n")[-1])
        two = "A 2.0 100 1 1.0 10\nA 2.0 101 1 -1.0 10\n"
        self.assertIn("days=2 coeff=2.000", self.run_cmds(two + "E 101 1\n")[-1])

    def test_one_day_is_insufficient_and_no_date_is_no_date(self):
        r = self.run_cmds("A 2.0 100 1 1.0 10\nE 100 1\nE 100 0\nA 2.0 100 0 1.0 10\n")
        self.assertIn("state=1 days=1", r[1])        # insufficient
        self.assertIn("state=0 days=0", r[2])        # no_date
        self.assertEqual(r[3], "ADD 0")              # no valid date: nothing is added

    def test_days_older_than_seven_drop_out_and_a_gap_stays_empty(self):
        # data on day 100 and 101; today is 108: day 100 is out of the last 7 (102..108), day 101 too -> nothing
        r = self.run_cmds("A 2.0 100 1 1.0 10\nA 2.0 101 1 1.0 10\nE 106 1\nE 107 1\nE 108 1\n")
        self.assertIn("days=2", r[2]); self.assertIn("days=1", r[3]); self.assertIn("days=0", r[4])
        # a jump of 20 days empties the ring, then one new day
        r = self.run_cmds("A 2.0 100 1 1.0 10\nA 2.0 120 1 1.0 10\nE 120 1\n")
        self.assertIn("days=1", r[2])

    def test_a_coefficient_change_does_not_reset_the_days(self):
        # the implied coefficient is absolute: the tuner moves 2.00 -> 2.05 between two days and both days still count
        r = self.run_cmds("A 2.00 100 1 1.0 10\nA 2.05 101 1 1.0 10\nE 101 1\n")
        self.assertIn("days=2", r[2])
        self.assertIn("coeff=2.425", r[2])    # median of 2.400 and 2.450

    def test_the_clock_going_back_starts_over(self):
        r = self.run_cmds("A 2.0 100 1 1.0 10\nA 2.0 101 1 1.0 10\nA 2.0 99 1 1.0 10\nE 99 1\n")
        self.assertIn("days=1", r[3])

    def test_the_advice_is_clamped_to_the_setting_range(self):
        r = self.run_cmds("A 4.9 100 1 5.0 8\nA 4.9 101 1 5.0 8\nE 101 1\nA 0.2 102 1 -5.0 8\n")
        self.assertIn("coeff=5.000", r[2])

    def test_the_file_text_round_trips_and_refuses_a_wrong_version(self):
        r = self.run_cmds("A 2.0 100 1 1.0 10\nA 2.0 101 1 -1.0 10\nS\n")
        line = r[-1]
        self.assertTrue(line.startswith("FILE "))
        n, text = line.split(" ", 2)[1:]
        self.assertLessEqual(int(n), 447)
        self.assertEqual(self.run_cmds("P %s\n" % text)[0], "PARSE 1 days=2 curDay=101")
        self.assertEqual(self.run_cmds("P %s\n" % text.replace('"v":1', '"v":2'))[0].split()[1], "0")
        self.assertEqual(self.run_cmds("P %s\n" % text.replace('"h":1', '"h":9'))[0].split()[1], "0")

    def test_the_advice_file_cap_follows_the_keep_list_and_the_buffer(self):
        # TASK-3163 review (d): a filesystem update must keep /sat_advice7d.json; the KEEP_LIST cap is the buffer size
        src = SAT_INO.read_text(encoding="utf-8")
        upd = (SAT_INO.with_name("OTGW-ModUpdateServer-esp32.h")).read_text(encoding="utf-8")
        buf = int(re.search(r"#define SAT_CA_FILE_BUF\s+(\d+)", src).group(1))
        keep = re.search(r'\{"/sat_advice7d.json",\s*(\d+)\}', upd)
        self.assertIsNotNone(keep, "/sat_advice7d.json is not in the KEEP_LIST")
        self.assertEqual(int(keep.group(1)), buf)

    def test_the_progress_read_has_one_caller_on_the_loop_task_and_the_buffer_has_a_guard(self):
        # TASK-3163 review (c) and (b): the ring is read where it is written (loop task); the shared file buffer sits behind an RAII lock
        src = SAT_INO.read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"satAdviceFillProgress\(p\);", src)), 1)
        self.assertEqual(len(re.findall(r"satCurveTuneGetProgress\(state\.sat\.tuneProgress\);", src)), 1)
        self.assertIn("struct SatAdviceBufLock", src)
        self.assertEqual(len(re.findall(r"SatAdviceBufLock lock;\s*\n\s*if \(!lock\.locked\) return;", src)), 2)

    def test_the_day_number_is_days_since_1970(self):
        r = self.run_cmds("D 1970 1 1\nD 2000 3 1\nD 2026 11 28\n")
        self.assertEqual(r, ["DAY 0", "DAY 11017", "DAY 20785"])

    def test_a_counted_hour_reports_its_mean_shape(self):
        r = self.run_cmds("H 10.0 4 1.0\n")
        self.assertEqual(r[0], "HOUR counted=1 haveShape=1 shape=10.000 mean=1.000")


if __name__ == "__main__":
    unittest.main(verbosity=2)
