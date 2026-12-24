#!/usr/bin/env python3
"""SAT switched off for weeks and then on again must control within one control interval, without a restart of the gateway.

DUE() (safeTimers.h) compares through a signed 32-bit difference: right only when a timer is looked at at least every
24.8 days. With SAT off nobody looks at the control timer, so after 25 to 49 days off it seemed to be due in the future.

Real code in the host program: SATcontrol.ino, SATcycles.ino and SATpid.ino whole, safeTimers.h, and the off -> on part of
the SATenabled setting, cut out of settingStuff.ino. STUB: millis() is a test clock; while SAT is off the clock moves one
hour per loop pass (the timer is not read then, so the number of passes does not matter); boiler and PIC are models.

Run: python tests/test_sat_switch_on_after_long_off.py
OTGW_SAFETIMERS_H=<file> runs the same test on another copy of safeTimers.h.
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

INTERVAL_S = 30          # settings.sat.iControlInterval, default in SATtypes.h
DAYS = (1, 24, 25, 30, 40, 49, 50, 75)


def switch_code():
    """The real start of the SATenabled branch of updateSetting(): the switch-off and the switch-on."""
    src = B.rd(B.FW / "settingStuff.ino")
    return B.slice_between(src, "    bool wasEnabled = settings.sat.bEnabled;\n", "    // TASK-3340 AC4", include_end=False)


def driver():
    d = B.rd(HERE / "sat_loop_driver.inc")
    d = d.replace("int main() {", "static void satEnabledSetting(const char* newValue) {\n" + switch_code() + "}\n\nint main() {", 1)
    old = "    else return 2;"
    assert d.count(old) == 1
    return d.replace(old, """    else if (!strcmp(cmd, "sat")) { state.bSetupComplete = true; satEnabledSetting(a); }
    else if (!strcmp(cmd, "days")) { for (long h = 0; h < atol(a) * 24; h++) { g_ms += 3600000UL - g_dt; loopOnce(); } }
    else if (!strcmp(cmd, "untiltick")) {     // the control tick is the only place that sets bActive
      const uint32_t t = g_ms; const uint32_t limit = (uint32_t)atol(a) * 1000UL;
      while (!state.sat.bActive && (uint32_t)(g_ms - t) < limit) loopOnce();
      ev("FIRSTTICK", "%d %lu", (int)state.sat.bActive, (unsigned long)(g_ms - t));
    }
""" + old)


class SwitchOnAfterLongOff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        other = os.environ.get("OTGW_SAFETIMERS_H")
        if other:   # found before the one of the firmware: the folder of the source file comes first
            (d / "safeTimers.h").write_text(Path(other).read_text(encoding="utf-8"), encoding="utf-8")
        (d / "t.cpp").write_text(B.assemble(driver=driver()), encoding="utf-8")
        rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
        if rc is None:
            raise unittest.SkipTest("no host C++ compiler found")
        if rc != 0:
            raise RuntimeError("host compile failed:\n" + out[-3000:])
        cls.exe = d / "t.exe"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def script(self, *lines):
        out = subprocess.run([str(self.exe)], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True).stdout
        return [(m[1] == "1", int(m[2]) / 1000) for m in re.finditer(r"^EV \d+ FIRSTTICK (\d) (\d+)", out, re.M)]

    def test_first_control_tick_after_switching_on(self):
        for days in DAYS:
            with self.subTest(days_off=days):
                # the first untiltick proves that SAT controlled before the switch-off: the once-per-boot start is used up
                before, after = self.script("run 90000", "untiltick 60", "sat 0", f"days {days}", "sat 1", "untiltick 600")
                self.assertTrue(before[0], "SAT did not control before the switch-off")
                self.assertTrue(after[0], f"no control tick in the 10 minutes after {days} days off")
                self.assertLessEqual(after[1], INTERVAL_S + 1)

    def test_switched_on_for_the_first_time_after_a_long_time(self):
        """SAT never ran since the boot: the start-up path sets the timer itself, so this was right before the fix."""
        (ticked, seconds), = self.script("sat 0", "days 30", "sat 1", "untiltick 600")
        self.assertTrue(ticked)
        self.assertLessEqual(seconds, INTERVAL_S + 1)


if __name__ == "__main__":
    unittest.main(verbosity=1)
