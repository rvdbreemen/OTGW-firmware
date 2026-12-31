#!/usr/bin/env python3
"""TASK-3986 / ADR-439 steps 4 and 5: SAT stops when the confirmation does not come, and nothing but a new act brings it back.

Real code in the host program: SATcontrol.ino, SATcycles.ino and SATpid.ino whole, SATconfirm.h, the PIC command queue, safeTimers.h, and the
SATenabled, SATconfirmtimeout and SATstopreason branches of updateSetting(), cut out of settingStuff.ino. MODEL: the boiler and the PIC
(tests/sat_loop_driver.inc). STUB: a flash is a flag, nothing is saved. NOT here: the wait after a restart
(tests/test_sat_confirm_wait_3986.py) and the MQTT handlers (tests/test_sat_confirm_receive_3986.py).

The trial of GH #757 is a case of its own: a confirmation every 30 seconds and a timeout of 2 minutes.
Run: python tests/test_sat_confirm_stop_3986.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402

HANDBACK = ["CS=0", "CH=1", "MM=T"]
# (file, right text, the same with wrong rules in it): one program holds them all. @name@ is true when the test picks that rule.
WRONG = [
    ("SATcontrol.ino", "  if (satConfirmStep()) return;",
     "  if (!(@no_period_during_a_trip@ && state.sat.bSafetyTripped) && satConfirmStep() && !@the_pass_goes_on_after_the_stop@) return;"),
    ("SATcontrol.ino", "  settings.sat.iStopReason = 1;", "  if (!@no_reason_at_the_switch_off@) settings.sat.iStopReason = 1;"),
    ("SATcontrol.ino", "settings.sat.iConfirmTimeoutMin, settings.sat.bEnabled, false",
     "settings.sat.iConfirmTimeoutMin, settings.sat.bEnabled || (@the_takeover_counts_as_on@ && satIsEnabled()), false"),
    ("SATcontrol.ino", "!satConfirmBlocksTakeover() &&", "(@the_takeover_starts_sat_again@ || !satConfirmBlocksTakeover()) &&"),
    ("SATcontrol.ino", "  _sat_confirm.confirmedMs = 0;", "  if (!@an_old_confirmation_stays@) _sat_confirm.confirmedMs = 0;"),
    ("settingStuff.ino", "if (!wasEnabled && state.bSetupComplete && EVALBOOLEAN(newValue)) satConfirmStartPeriod();",
     "if ((!wasEnabled || @a_repeated_on_starts_the_period@) && state.bSetupComplete && EVALBOOLEAN(newValue) && !@no_period_at_a_switch_on@) satConfirmStartPeriod();"),
    ("settingStuff.ino", "!g_loadingSettingsFile) settings.sat.iStopReason = 0;", "!g_loadingSettingsFile && !@the_reason_stays_at_a_switch_on@) settings.sat.iStopReason = 0;"),
    ("settingStuff.ino", "if (before == 0 && state.bSetupComplete)",
     "if ((before == 0 || @each_new_timeout_starts_the_period@) && state.bSetupComplete && !@no_period_when_the_setting_leaves_0@)"),
]


def names(wrong):
    return re.findall(r"@(\w+)@", " ".join(w[2] for w in wrong))


DRIVER = r"""
static bool g_loadingSettingsFile = false;
static void updateSetting(const char* field, const char* newValue) {
  if (!strcmp(field, "SATenabled")) ev("SET", "%s reason=%d", newValue, (int)settings.sat.iStopReason);
  if (false) {}
@BRANCHES@
}
"""

COMMANDS = r"""
    else if (!strcmp(cmd, "sat"))      { state.bSetupComplete = true; updateSetting("SATenabled", a); }
    else if (!strcmp(cmd, "timeout"))  { state.bSetupComplete = true; updateSetting("SATconfirmtimeout", a); }
    else if (!strcmp(cmd, "stored"))   { state.bSetupComplete = false; g_loadingSettingsFile = true; updateSetting("SATconfirmtimeout", a); g_loadingSettingsFile = false; state.bSetupComplete = true; }
    else if (!strcmp(cmd, "confirm"))  ev("CONFIRM", "%d", (int)satConfirmReceived());
    else if (!strcmp(cmd, "every"))    { int s = 0, n = 0; sscanf(a, "%d,%d", &s, &n); while (n--) { satConfirmReceived(); const uint32_t t = g_ms; while (g_ms - t < s * 1000u) loopOnce(); } }
    else if (!strcmp(cmd, "for"))      { const uint32_t t = g_ms; while (g_ms - t < (uint32_t)atoi(a) * 1000u) loopOnce(); }
    else if (!strcmp(cmd, "dhw"))      { settings.sat.bDhwEnabled = true; settings.sat.fDhwSetpoint = (float)v; }
    else if (!strcmp(cmd, "due"))      { CHANGE_INTERVAL_MS(timerSATControl, 1); }
    else if (!strcmp(cmd, "jump"))     g_ms += (uint32_t)strtoul(a, nullptr, 10);
    else if (!strcmp(cmd, "trip"))     state.sat.bSafetyTripped = true;
    else if (!strcmp(cmd, "fault"))    g_fault = atoi(a) != 0;
    else if (!strcmp(cmd, "flash"))    g_flash = atoi(a) != 0;
    else if (!strcmp(cmd, "mqtt"))     { settings.mqtt.bEnable = true; settings.sat.bMqttFallback = true; state.mqtt.bConnected = atoi(a) != 0; state.mqtt.iLastConnectedMs = g_ms; }
    else if (!strcmp(cmd, "wrong"))    g_wrong = atoi(a);
    else if (!strcmp(cmd, "show"))     ev("SHOW", "%s on=%d reason=%d active=%d takeover=%d", a, (int)settings.sat.bEnabled, (int)settings.sat.iStopReason, (int)state.sat.bActive, (int)state.sat.bFallbackActive);
"""


def once(text, old, new):
    assert text.count(old) == 1, (text.count(old), old[:90])
    return text.replace(old, new)


def program(wrong=WRONG, driver=()):
    """The host program with the wrong rules in it; `driver`: more (old, new) edits of the driver."""
    files = {n: B.rd(B.FW / n) for n in ("SATcontrol.ino", "settingStuff.ino")}
    for name, right, bad in wrong:
        files[name] = once(files[name], right, re.sub(r"@(\w+)@", lambda m: "(g_wrong == %d)" % (names(wrong).index(m[1]) + 1), bad))
    sets = files["settingStuff.ino"]
    branches = "".join(re.search(r'^  else if \(strcasecmp_P\(field, PSTR\("%s"\)\) == 0\)(?: \{[^\n]*\n.*?^  \}\n| [^\n]*\n)' % k, sets, re.M | re.S).group(0)
                       for k in ("SATenabled", "SATconfirmtimeout", "SATstopreason"))
    d = B.rd(HERE / "sat_loop_driver.inc")
    d = once(d, "static uint32_t g_t0 = 1000000;", "static bool g_fault = false;\nstatic uint32_t g_t0 = 1000000;")
    d = once(d, "OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0)", "OTcurrentSystemState.SlaveStatus = (g_fault ? 0x01 : 0) | (bo.flame ? 0x08 : 0)")
    d = once(d, "int main() {", DRIVER.replace("@BRANCHES@", branches) + "\nint main() {")
    d = once(d, "    else return 2;", COMMANDS + "    else return 2;")
    for old, new in driver:
        d = once(d, old, new)
    src = B.assemble(driver=d, overrides={"SATcontrol.ino": files["SATcontrol.ino"]})
    src = once(src, "static void updateSetting(const char*, const char*) {}", "static void updateSetting(const char*, const char*);")
    src = once(src, "static bool isFlashing() { return false; }", "static bool g_flash = false;\nstatic bool isFlashing() { return g_flash; }")
    return once(src, '#include "safeTimers.h"\n', '#include "safeTimers.h"\nstatic int g_wrong = 0;\n')


class Run:
    def __init__(self, out):
        self.ev = [(int(m[1]) / 1000, m[2], m[3]) for m in re.finditer(r"^EV (\d+) (\S+) ?(.*)$", out, re.M)]
        self.off = [(t, x) for t, k, x in self.ev if k == "SET" and x.startswith("0")]   # the switch-offs, by SAT itself or by the test

    def sent(self, since=0.0):
        return [x for t, k, x in self.ev if k == "TX" and t >= since and x[:3] in ("CS=", "CH=", "MM=", "SW=", "SH=", "TC=")]

    def show(self, tag):
        x = next(x for t, k, x in self.ev if k == "SHOW" and x.split()[0] == tag)
        return {k: int(v) for k, v in (f.split("=") for f in x.split()[1:])}

    def mark(self, tag):
        return next(t for t, k, x in self.ev if k == "MARK" and x == tag)


class Host(unittest.TestCase):
    WRONG = WRONG
    DRIVER = ()

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / "t.cpp").write_text(program(cls.WRONG, cls.DRIVER), encoding="utf-8")
        rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
        if rc is None:
            raise unittest.SkipTest(out)
        if rc:
            raise AssertionError("the harness does not compile:\n" + "\n".join(ln for ln in out.splitlines() if "error" in ln)[:3000])
        cls.exe = d / "t.exe"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def go(self, *steps, wrong=None, args=()):
        lines = (["wrong %d" % (names(self.WRONG).index(wrong) + 1)] if wrong else []) + list(steps)
        r = subprocess.run([str(self.exe), *map(str, args)], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout[-500:] + r.stderr[-500:])
        return Run(r.stdout)

    def red(self, check, wrong):
        """The same check must fail with that wrong rule in the code."""
        with self.assertRaises(AssertionError, msg=wrong):
            check(wrong)


class Stop(Host):
    # --- the stop
    def one_stop(self, wrong=None):
        r = self.go("dhw 55", "for 100", "mark start", "timeout 2", "for 119", "show before", "due", "for 400", "show after", wrong=wrong)
        self.assertEqual(r.show("before")["on"], 1)
        self.assertEqual(r.show("after"), {"on": 0, "reason": 1, "active": 0, "takeover": 0})
        self.assertEqual(len(r.off), 1)
        self.assertAlmostEqual(r.off[0][0] - r.mark("start"), 120, delta=0.1)
        self.assertEqual(r.off[0][1], "0 reason=1", "the reason is there when the switch-off is saved")
        after = r.sent(r.off[0][0])
        self.assertEqual([x for x in after if x[:3] in ("CS=", "CH=", "MM=")], HANDBACK)
        self.assertEqual(len([x for x in after if x.startswith("SW=")]), 0, after)   # the boiler model has no MsgID 56, so there is no old value to give back

    def test_without_a_confirmation_sat_hands_back_once_and_is_off(self):
        self.one_stop()
        self.red(self.one_stop, "the_pass_goes_on_after_the_stop")
        self.red(self.one_stop, "no_reason_at_the_switch_off")
        self.red(self.one_stop, "no_period_when_the_setting_leaves_0")

    def test_the_trial_of_gh_757(self):
        """Every 30 s with 2 minutes: three lost confirmations are no stop, the fourth one is."""
        r = self.go("for 60", "timeout 2", "every 30,20", "show on", "mark lost", "for 85", "confirm", "for 1", "show three", "mark last", "for 118", "show late", "for 5", "show off")
        self.assertEqual([r.show(t)["on"] for t in ("on", "three", "late", "off")], [1, 1, 1, 0])
        self.assertEqual(len(r.off), 1)
        self.assertAlmostEqual(r.off[0][0] - r.mark("last"), 119, delta=0.1)

    def test_a_setting_of_0_changes_nothing(self):
        r, confirmed = self.go("for 1500", "show end"), self.go("every 30,50", "show end")
        self.assertEqual(r.show("end")["on"], 1)
        self.assertEqual(r.off, [])
        self.assertEqual(r.sent(), confirmed.sent())

    def test_the_period_after_a_restart_runs_from_the_start_of_the_gateway(self):
        """The clock of this program is at 1000 s at the first pass, so 20 minutes are over after 200 s."""
        r = self.go("stored 20", "for 190", "show before", "for 20", "show after")
        self.assertEqual((r.show("before")["on"], r.show("after")["on"]), (1, 0))
        self.assertAlmostEqual(r.off[0][0], 200, delta=0.1)

    # --- the period
    def during_a_trip(self, wrong=None):
        r = self.go("for 60", "timeout 2", "for 30", "trip", "for 100", "show end", wrong=wrong)
        self.assertEqual((r.show("end")["on"], r.show("end")["reason"]), (0, 1))

    def test_the_period_runs_on_after_a_safety_trip(self):
        self.during_a_trip()
        self.red(self.during_a_trip, "no_period_during_a_trip")

    def switched_on_again(self, wrong=None):
        r = self.go("for 60", "timeout 2", "for 130", "show off", "for 300", "mark on", "sat 1", "show on", "for 60", "sat 1", "for 55", "show late", "for 10", "show end", wrong=wrong)
        self.assertEqual((r.show("off")["on"], r.show("on")), (0, {"on": 1, "reason": 0, "active": 0, "takeover": 0}))
        self.assertEqual((r.show("late")["on"], r.show("end")["on"]), (1, 0))
        self.assertAlmostEqual(r.off[1][0] - r.mark("on"), 120, delta=0.1)

    def test_a_switch_on_gives_one_full_period_and_clears_the_reason(self):
        self.switched_on_again()
        for wrong in ("no_period_at_a_switch_on", "a_repeated_on_starts_the_period", "the_reason_stays_at_a_switch_on"):
            self.red(self.switched_on_again, wrong)

    def old_confirmation(self, how, wrong=None):
        """49.7 days later the clock comes past the moment of an old confirmation: 60 s after the start of a new period it would look fresh."""
        off, on = {"switch-on": ("sat 0", "sat 1"), "setting": ("timeout 0", "timeout 2")}[how]
        r = self.go("for 60", "timeout 2", "confirm", off, "jump %d" % (2**32 - 60000), "mark on", on, "for 119", "show before", "for 2", "show after", wrong=wrong)
        self.assertEqual((r.show("before")["on"], r.show("after")["on"]), (1, 0), how)

    def test_a_confirmation_from_before_the_period_never_counts(self):
        for how in ("switch-on", "setting"):
            self.old_confirmation(how)
            self.red(lambda wrong: self.old_confirmation(how, wrong), "an_old_confirmation_stays")

    def other_timeout(self, wrong=None):
        r = self.go("for 60", "timeout 10", "for 180", "timeout 4", "for 55", "show before", "for 10", "show after", wrong=wrong)
        self.assertEqual((r.show("before")["on"], r.show("after")["on"]), (1, 0))

    def test_another_timeout_keeps_the_time_of_the_last_confirmation(self):
        self.other_timeout()
        self.red(self.other_timeout, "each_new_timeout_starts_the_period")

    def test_a_flash_decides_nothing_and_the_first_pass_after_it_does(self):
        steps = ("for 60", "timeout 2", "for 10", "flash 1", "for 300", "show during")
        r = self.go(*steps, "flash 0", "for 1", "show after")
        self.assertEqual((r.show("during")["on"], r.show("after")["on"]), (1, 0))
        r = self.go(*steps, "confirm", "flash 0", "for 1", "show after")
        self.assertEqual(r.show("after")["on"], 1)

    # --- a stop while SAT has handed back already, or during a fault
    def test_a_stop_during_an_opentherm_loss_sends_no_second_hand_back(self):
        r = self.go("for 60", "timeout 2", "for 10", "mark lost", "link 0", "for 200", "show end")
        self.assertEqual(r.show("end"), {"on": 0, "reason": 1, "active": 0, "takeover": 0})
        self.assertEqual(r.sent(r.mark("lost")).count("CS=0"), 1)

    def test_a_stop_during_a_boiler_fault_ends_the_fault_stop(self):
        r = self.go("for 60", "timeout 2", "for 30", "fault 1", "for 85", "mark late", "for 300")
        before = [x for t, k, x in r.ev if k == "TX" and x.startswith("CS=") and t < r.off[0][0]]
        self.assertEqual(before[-1], "CS=10.0")
        self.assertEqual(r.sent(r.off[0][0]), HANDBACK)

    # --- the takeover of SATmqttfallback
    def takeover_runs(self, wrong=None):
        r = self.go("sat 0", "timeout 2", "mqtt 1", "for 1", "mqtt 0", "for 700", "show end", wrong=wrong)   # a switch-off by hand holds until MQTT was back
        self.assertEqual(r.show("end"), {"on": 0, "reason": 0, "active": 1, "takeover": 1})

    def test_the_takeover_has_no_period(self):
        self.takeover_runs()
        self.red(self.takeover_runs, "the_takeover_counts_as_on")

    def stays_off(self, wrong=None):
        """A dead broker first stops SAT; it may not start it again, also not when it was back for a moment."""
        r = self.go("for 60", "mqtt 0", "timeout 2", "for 400", "show dead", "mqtt 1", "for 5", "mqtt 0", "for 400", "show again", wrong=wrong)
        for tag in ("dead", "again"):
            self.assertEqual(r.show(tag), {"on": 0, "reason": 1, "active": 0, "takeover": 0}, tag)

    def test_the_takeover_does_not_start_sat_after_a_stop(self):
        self.stays_off()
        self.red(self.stays_off, "the_takeover_starts_sat_again")

    def test_the_takeover_works_again_when_the_setting_goes_to_0(self):
        r = self.go("for 60", "mqtt 0", "timeout 2", "for 200", "timeout 0", "mqtt 1", "for 5", "mqtt 0", "for 400", "show end")
        self.assertEqual((r.show("end")["reason"], r.show("end")["takeover"]), (0, 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
