#!/usr/bin/env python3
"""TASK-3986 / ADR-439 step 1: the decision of the SAT confirmation timeout, src/OTGW-firmware/SATconfirm.h.

HOST evidence: that file is compiled as it is. It has no Arduino call and no globals, so what runs here is what runs on the gateway.
NOT covered: who writes the two times and what a stop does. Those are later steps with tests of their own.

OTGW_SATCONFIRM_H points at another copy of the header (to show that a changed rule makes a test red).
Run: python tests/test_sat_confirm_3986.py
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import hostcc

HDR = Path(os.environ.get("OTGW_SATCONFIRM_H", Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "SATconfirm.h"))
MIN = 60 * 1000

CPP = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "SATconfirm.h"

static SatConfirmTimes t;
static uint32_t g_now, g_landsAt;            // g_landsAt != 0: a confirmation comes in while the clock is read
static unsigned long clock_() { if (g_landsAt) { satConfirmNote(t, g_landsAt); } return g_now; }

// clamp <value> | note <ms> | ask <minutes> <SAT on> <waits> <start ms> <confirmed ms> <now ms> <lands at ms>
int main(int argc, char** argv) {
  static const char* const names[] = { "off", "inactive", "ok", "waiting", "expired" };
  if (!strcmp(argv[1], "clamp")) { printf("%u\n", (unsigned)satConfirmClampMinutes(atol(argv[2]))); return 0; }
  uint32_t v[8] = {}; for (int i = 2; i < argc; i++) v[i - 2] = (uint32_t)strtoull(argv[i], nullptr, 10);
  if (!strcmp(argv[1], "note")) { t.confirmedMs = 0; satConfirmNote(t, v[0]); printf("%lu\n", (unsigned long)t.confirmedMs); return 0; }
  t.startMs = v[3]; t.confirmedMs = v[4]; g_now = v[5]; g_landsAt = v[6];
  const SatConfirmView r = satConfirmDecide((uint8_t)v[0], v[1] != 0, v[2] != 0, t, clock_);
  printf("%s %lu\n", names[r.state], (unsigned long)r.remainingS);
  return 0;
}
"""


class Confirm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="confirm3986_")
        d = Path(cls.tmp.name)
        (d / "SATconfirm.h").write_text(HDR.read_text(encoding="utf-8"), encoding="utf-8")
        (d / "t.cpp").write_text(CPP, encoding="utf-8")
        cls.exe = hostcc.compile_cpp(d / "t.cpp", d / "t.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_(self, *args):
        return subprocess.run([str(self.exe), *map(str, args)], capture_output=True, text=True, check=True).stdout.strip()

    def ask(self, minutes=15, on=1, waits=0, start=0, confirmed=0, now=0, lands=0):
        state, left = self.run_("ask", minutes, on, waits, *(x % 2**32 for x in (start, confirmed, now, lands))).split()
        return state, int(left)

    def test_the_setting_is_0_or_2_to_240_minutes(self):
        got = {v: int(self.run_("clamp", v)) for v in (-5, 0, 1, 2, 15, 239, 240, 241, 100000)}
        self.assertEqual(got, {-5: 0, 0: 0, 1: 2, 2: 2, 15: 15, 239: 239, 240: 240, 241: 240, 100000: 240})

    def test_with_the_setting_at_0_nothing_ever_expires(self):
        for waits in (0, 1):
            self.assertEqual(self.ask(minutes=0, waits=waits, now=500 * MIN), ("off", 0))

    def test_sat_that_the_user_did_not_switch_on_has_no_period(self):
        """Also the takeover of SATmqttfallback: SAT runs then, but SATenabled is off (ADR-439 point 10)."""
        self.assertEqual(self.ask(on=0, now=500 * MIN), ("inactive", 0))

    def test_the_period_ends_after_the_whole_time_and_not_before(self):
        self.assertEqual(self.ask(minutes=2, now=2 * MIN - 1), ("ok", 1))
        self.assertEqual(self.ask(minutes=2, now=2 * MIN), ("expired", 0))
        self.assertEqual(self.ask(minutes=240, now=240 * MIN - 1), ("ok", 1))
        self.assertEqual(self.ask(minutes=240, now=240 * MIN), ("expired", 0))

    def test_a_confirmation_starts_the_period_again(self):
        self.assertEqual(self.ask(confirmed=14 * MIN, now=28 * MIN), ("ok", 60))
        self.assertEqual(self.ask(confirmed=14 * MIN, now=29 * MIN), ("expired", 0))

    def test_two_minutes_with_a_confirmation_every_30_s_may_lose_three_in_a_row(self):
        """The trial of the user of GH #757: the fourth one is due when the period ends, so it must be a little early."""
        last = 10 * MIN
        self.assertEqual(self.ask(minutes=2, confirmed=last, now=last + 90_500), ("ok", 30))                 # 3 lost
        self.assertEqual(self.ask(minutes=2, confirmed=last + 119_999, now=last + 120_000), ("ok", 120))      # the fourth is in time
        self.assertEqual(self.ask(minutes=2, confirmed=last, now=last + 120_000), ("expired", 0))             # or it is not

    def test_the_confirmation_counts_and_not_the_start(self):
        self.assertEqual(self.ask(start=5 * MIN, confirmed=20 * MIN, now=30 * MIN), ("ok", 5 * 60))

    def test_the_start_is_not_fresh_again_after_49_7_days(self):
        """SAT is on for 2^32 ms, and the confirmations end one minute before that. The age of the start begins at 0 again then."""
        last = 1000 + 2**32 - MIN
        self.assertEqual(self.ask(minutes=240, start=1000, confirmed=last, now=last + 240 * MIN - 1), ("ok", 1))
        self.assertEqual(self.ask(minutes=240, start=1000, confirmed=last, now=last + 240 * MIN), ("expired", 0))

    def test_the_wait_after_a_restart_lasts_one_period_and_ends_at_a_confirmation(self):
        self.assertEqual(self.ask(waits=1, now=14 * MIN), ("waiting", 60))
        self.assertEqual(self.ask(waits=1, now=15 * MIN), ("expired", 0))
        self.assertEqual(self.ask(waits=1, confirmed=1 * MIN, now=2 * MIN), ("ok", 14 * 60))

    def test_the_clock_may_wrap_within_a_period(self):
        start = 2**32 - 5 * MIN
        self.assertEqual(self.ask(start=start, now=start + 14 * MIN), ("ok", 60))
        self.assertEqual(self.ask(start=start, now=start + 15 * MIN), ("expired", 0))
        self.assertEqual(self.ask(start=start, confirmed=start + 6 * MIN, now=start + 20 * MIN), ("ok", 60))

    def test_a_confirmation_that_lands_while_the_clock_is_read_does_not_stop_sat(self):
        """It lies after the time that is read. With the clock read first the age would be 49.7 days, and SAT would stop."""
        self.assertEqual(self.ask(confirmed=10 * MIN, now=20 * MIN, lands=20 * MIN + 1)[0], "ok")
        self.assertEqual(self.ask(start=19 * MIN, now=20 * MIN, lands=20 * MIN + 1)[0], "ok")

    def test_a_confirmation_at_time_0_is_still_a_confirmation(self):
        self.assertEqual(self.run_("note", 0), "1")
        self.assertEqual(self.run_("note", 12345), "12345")

    def test_the_seconds_left_are_rounded_up(self):
        self.assertEqual(self.ask(now=0), ("ok", 900))
        self.assertEqual(self.ask(now=1), ("ok", 900))
        self.assertEqual(self.ask(now=1000), ("ok", 899))

    def test_the_header_stays_a_pure_decision(self):
        code = re.sub(r"//[^\n]*|/\*.*?\*/", "", HDR.read_text(encoding="utf-8"), flags=re.S)
        for word in ("millis", "settings.", "state.", "Arduino", "Debug", "String"):
            self.assertNotIn(word, code)


if __name__ == "__main__":
    unittest.main(verbosity=2)
