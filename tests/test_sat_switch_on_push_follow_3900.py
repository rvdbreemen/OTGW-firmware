#!/usr/bin/env python3
"""TASK-3900 (register entries 612 and 614): with "Follow thermostat" on, SAT's target becomes the thermostat's setpoint every time SAT is
switched on. With "Push setpoint" on as well, SAT sent its old target first, the thermostat took it over, and SAT then took its own old value
back from the thermostat.

Real code in the host program: SATcontrol.ino, SATcycles.ino and SATpid.ino whole, the PIC command queue, safeTimers.h, and the whole
SATenabled branch of updateSetting(), cut out of settingStuff.ino. MODEL: the thermostat. It writes MsgID 16 in a fixed rhythm: its own dial,
or the value of the last TC= when it honours that. TC=0 and a lost thermostat end the override, as in the PIC. STUB: updateSetting() stores
SATtargettemp only; the control loop, which runs on another task in the gateway, gets one pass inside the SATenabled branch.

Run: python tests/test_sat_switch_on_push_follow_3900.py
OTGW_FW_DIR=<folder with SATcontrol.ino and settingStuff.ino> runs the scenes on another version (old code: red).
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

SRC = Path(os.environ.get("OTGW_FW_DIR", B.FW))
OLD, DIAL = 21.0, 18.0           # SAT's target before the switch-on, and the thermostat's own setpoint
INTERVAL_S = 30                  # settings.sat.iControlInterval, default in SATtypes.h
WAIT_S = 300                     # SAT_TC_RETURN_WAIT_MS

# name -> (file, right text, wrong text): one program holds them all, g_wrong picks one
WRONG = {
    "hold_after_sat_is_on": ("settingStuff.ino", ") satPushHoldAtSwitchOn();", ") { if (!@) satPushHoldAtSwitchOn(); }"),
    "hold_at_a_repeated_on": ("settingStuff.ino", "if (!wasEnabled && EVALBOOLEAN(newValue)", "if ((!wasEnabled || @) && EVALBOOLEAN(newValue)"),
    "hold_after_a_restart": ("settingStuff.ino", "EVALBOOLEAN(newValue) && state.bSetupComplete)", "EVALBOOLEAN(newValue) && (state.bSetupComplete || @))"),
    "adoption_not_armed_before_sat_is_on": ("SATcontrol.ino", "  state.sat.bFollowAdoptPending = true;\n", "  if (!@) state.sat.bFollowAdoptPending = true;\n"),
    "old_target_not_noted": ("SATcontrol.ino", "    state.sat.fLastSentTC = settings.sat.fTargetTemp;          //", "    if (!@) state.sat.fLastSentTC = settings.sat.fTargetTemp;  //"),
    "start_of_the_wait_not_noted": ("SATcontrol.ino", "    state.sat.iTCPushMs   = millis() ? millis() : 1;", "    if (!@) state.sat.iTCPushMs   = millis() ? millis() : 1;"),
    "a_standing_push_is_overwritten": ("SATcontrol.ino", "void satPushHoldAtSwitchOn() {\n  if (!state.sat.bTCAccountedValid) {", "void satPushHoldAtSwitchOn() {\n  if (!state.sat.bTCAccountedValid || @) {"),
    "a_new_target_waits_too": ("SATcontrol.ino", "!_sat_tcPushed && fabsf(", "!_sat_tcPushed && (@ ? 0.0f : 1.0f) * fabsf("),
    "waits_again_after_the_push": ("SATcontrol.ino", "bFollowAdoptPending && !_sat_tcPushed", "bFollowAdoptPending && (@ || !_sat_tcPushed)"),
    "wait_without_an_end": ("SATcontrol.ino", "return (back || switchedOn) && (uint32_t)", "return (back || switchedOn) && (@) || (back || switchedOn) && (uint32_t)"),
    "first_switch_on_since_boot_not_held": ("SATcontrol.ino", "bPushSetpoint && !satPushWaits()) satEnqueueIfChangedTC(settings.sat.fTargetTemp);\n",
                                            "bPushSetpoint && (@ || !satPushWaits())) satEnqueueIfChangedTC(settings.sat.fTargetTemp);\n"),
    "a_hand_back_ends_the_wait": ("SATcontrol.ino", "if (!satPushWaits()) state.sat.iTCPushMs = 0;", "if (@ || !satPushWaits()) state.sat.iTCPushMs = 0;"),
    "control_tick_does_not_wait": ("SATcontrol.ino", "      if (!satPushWaits()) satEnqueue", "      if (@ || !satPushWaits()) satEnqueue"),
}

# declared before the command queue, which hands a TC= to it
THERMOSTAT = """struct Thermostat { float dial = 18.0f, over = 0.0f; bool honours = true, there = true; uint32_t per = 60000, next = 0; } th;
"""

DRIVER = r"""
// ---- MODEL: the thermostat
static void thermostatStep() {
  const time_t now = 1700000000 + (g_ms - g_t0) / 1000;
  state.otBus.bThermostatState = th.there; if (th.there) state.otBus.tThermostatLastSeen = now;
  if (!th.there || !th.per || (int32_t)(g_ms - th.next) < 0) return;
  while ((int32_t)(g_ms - th.next) >= 0) th.next += th.per;
  const float v = (th.honours && th.over > 0) ? th.over : th.dial;
  ev("TR16", "%.1f", v); satOnThermostatSetpoint(v);
}
static bool g_loadingSettingsFile = false;
static bool g_race = false;                    // the loop task runs while updateSetting() is in the SATenabled branch
static void otherTask() { if (g_race) loopOnce(); }
static void satEnabledSetting(const char* newValue) {
@BRANCH@
}
"""

COMMANDS = r"""
    else if (!strcmp(cmd, "sat"))     { state.bSetupComplete = true; g_race = true; satEnabledSetting(a); g_race = false; ev("SAT", "%s", a); }
    else if (!strcmp(cmd, "bootsat")) { state.bSetupComplete = false; settings.sat.bEnabled = false; satEnabledSetting(a); state.bSetupComplete = true; }
    else if (!strcmp(cmd, "push"))    settings.sat.bPushSetpoint = atoi(a) != 0;
    else if (!strcmp(cmd, "follow"))  settings.sat.bFollowThermostat = atoi(a) != 0;
    else if (!strcmp(cmd, "once"))    settings.sat.bEnabledOnce = atoi(a) != 0;
    else if (!strcmp(cmd, "target"))  { settings.sat.fTargetTemp = (float)v; ev("USERTARGET", "%.1f", v); }
    else if (!strcmp(cmd, "fallback")) { settings.mqtt.bEnable = true; settings.sat.bMqttFallback = true; state.sat.bFallbackActive = atoi(a) != 0; }
    else if (!strcmp(cmd, "dial"))    th.dial = (float)v;
    else if (!strcmp(cmd, "honours")) th.honours = atoi(a) != 0;
    else if (!strcmp(cmd, "per"))     th.per = (uint32_t)atoi(a);
    else if (!strcmp(cmd, "next"))    th.next = g_ms + (uint32_t)atoi(a);
    else if (!strcmp(cmd, "there"))   { th.there = atoi(a) != 0; if (!th.there) th.over = 0; satNotifyThermostat(th.there); }
    else if (!strcmp(cmd, "for"))     { const uint32_t t = g_ms; while ((uint32_t)(g_ms - t) < (uint32_t)atoi(a)) loopOnce(); }
    else if (!strcmp(cmd, "wrong"))   g_wrong = atoi(a);
    else if (!strcmp(cmd, "show"))    ev("SHOW", "%s target=%.1f dial=%.1f over=%.1f follow=%d", a, settings.sat.fTargetTemp, th.dial, th.over, (int)settings.sat.bFollowThermostat);
"""


def once(text, old, new):
    assert text.count(old) == 1, (text.count(old), old[:90])
    return text.replace(old, new)


def program(wrong):
    """The host program; with wrong=True every line of WRONG has a switch."""
    files = {n: B.rd(SRC / n) for n in ("SATcontrol.ino", "settingStuff.ino")}
    if wrong:
        for i, (name, right, bad) in enumerate(WRONG.values(), 1):
            files[name] = once(files[name], right, bad.replace("@", "(g_wrong == %d)" % i))
    sets = files["settingStuff.ino"]
    branch = B.slice_between(sets, "    bool wasEnabled = settings.sat.bEnabled;\n",
                             '  }\n  else if (strcasecmp_P(field, PSTR("SATsystem"))', include_end=False)
    on = "    settings.sat.bEnabled = EVALBOOLEAN(newValue);\n"
    late = "    if (g_wrong == 1 && !wasEnabled && settings.sat.bEnabled) satPushHoldAtSwitchOn();\n" if wrong else ""
    branch = once(branch, on, on + "    otherTask();\n" + late)
    d = B.rd(HERE / "sat_loop_driver.inc")
    d = once(d, "int main() {", DRIVER.replace("@BRANCH@", branch) + "\nint main() {")
    d = once(d, "    else return 2;", COMMANDS + "    else return 2;")
    d = once(d, 'boilerGetsCmd(line); s = strchr', 'boilerGetsCmd(line); if (!strncmp(line, "TC=", 3)) th.over = (float)atof(line + 3); s = strchr')
    d = once(d, "static void loopOnce() {", "static void thermostatStep();\nstatic void loopOnce() {")
    d = once(d, "  g_sent[0] = 0;\n  handleCommandQueue();", "  thermostatStep();\n  g_sent[0] = 0;\n  handleCommandQueue();")
    src = B.assemble(driver=d, overrides={"SATcontrol.ino": files["SATcontrol.ino"]})
    src = once(src, "static void updateSetting(const char*, const char*) {}",
               'static void updateSetting(const char* f, const char* v) { if (!strcmp(f, "SATtargettemp")) settings.sat.fTargetTemp = (float)atof(v); }')
    if "void satNotifyThermostat(bool" not in files["SATcontrol.ino"]:   # code from before TASK-3777
        src = once(src, "// ---- MODEL: the thermostat\n", "static void satNotifyThermostat(bool) {}\n")
    return once(src, '#include "safeTimers.h"\n', '#include "safeTimers.h"\nstatic int g_wrong = 0;\n' + THERMOSTAT)


class Run:
    def __init__(self, out):
        self.ev = [(int(m[1]) / 1000, m[2], m[3]) for m in re.finditer(r"^EV (\d+) (\S+) ?(.*)$", out, re.M)]
        self.on = max((t for t, k, x in self.ev if k == "SAT" and x == "1"), default=0.0)
        self.old = [t for t, k, x in self.ev if k == "TX" and x == "TC=%.1f" % OLD and t >= self.on - 0.1]
        self.tc = [(t, x) for t, k, x in self.ev if k == "TX" and x.startswith("TC=") and t >= self.on - 0.1]

    def show(self, tag):
        return next(dict(f.split("=") for f in x.split()[1:]) for t, k, x in self.ev if k == "SHOW" and x.split()[0] == tag)

    def text(self):
        return "\n".join("%.1f %s %s" % e for e in self.ev if e[1] in ("SAT", "TR16", "SHOW", "USERTARGET") or (e[1] == "TX" and e[2].startswith("TC=")))


class SwitchOnPushFollow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.fixed = "satPushHoldAtSwitchOn" in B.rd(SRC / "SATcontrol.ino")
        cls.exe = cls.build("real", False)
        cls.bad = cls.build("wrong", True) if cls.fixed else None

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def build(cls, name, wrong):
        d = Path(cls.tmp.name) / name
        d.mkdir()
        (d / "t.cpp").write_text(program(wrong), encoding="utf-8")
        rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
        if rc is None:
            raise unittest.SkipTest("no host C++ compiler found")
        if rc != 0:
            raise RuntimeError("host compile failed:\n" + out[-3000:])
        return d / "t.exe"

    def go(self, *lines, push=1, follow=1, sat_at_boot=1, wrong=0, exe=None):
        head = [f"wrong {wrong}", f"push {push}", f"follow {follow}", f"target {OLD}", f"dial {DIAL}"]
        if not sat_at_boot:
            head.append("bootsat 0")
        r = subprocess.run([str(exe or self.exe)], input="\n".join(head + list(lines)) + "\n", capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr)
        return Run(r.stdout)

    def held(self, r, tag="end"):
        """The thermostat's setpoint is the target and SAT's old target was never sent."""
        self.assertEqual(r.old, [], "SAT's old target was sent after the switch-on\n" + r.text())
        self.assertEqual(float(r.show(tag)["target"]), DIAL, r.text())

    # ---- criterion 1: the target after the switch-on is the thermostat's setpoint
    BEFORE = ("for 120000", "sat 0", "for 420000")   # SAT ran, then it was off for 7 minutes

    # Off for 1 minute: the control tick is due and comes in the first pass after the switch-on. Off for more than 10 intervals (5 minutes):
    # safeTimers.h starts the timer again and the first tick comes one interval later.
    def check_every_place_in_the_rhythm(self, offs=(60000, 420000), **k):
        for off, honours in ((o, h) for o in offs for h in (1, 0)):
            for at in (1000, 11000, 21000, 31000, 41000, 51000):      # the next MsgID 16 comes this long after the switch-on
                with self.subTest(off_ms=off, honours=honours, next_msgid16_ms=at):
                    r = self.go(f"honours {honours}", "for 120000", "sat 0", f"for {off}", "show off", f"next {at}", "sat 1", "for 130000", "show end", **k)
                    self.assertEqual(float(r.show("off")["target"]), OLD, "the scene does not start with the old target\n" + r.text())
                    self.held(r)

    def test_the_target_becomes_the_setpoint_of_the_thermostat(self):
        self.check_every_place_in_the_rhythm()

    def check_first_time(self, follow=1, **k):
        r = self.go("for 600000", "next 25000", "sat 1", "for 130000", "show end", sat_at_boot=0, follow=follow, **k)
        self.assertEqual(r.show("end")["follow"], "1")
        self.held(r)

    def test_switched_on_for_the_first_time_since_the_boot(self):
        self.check_first_time()

    def test_the_first_switch_on_that_also_switches_follow_on(self):
        self.check_first_time(follow=0)

    def check_slow_thermostat(self, **k):
        r = self.go("per 113000", *self.BEFORE, "next 112000", "sat 1", "for 150000", "show end", **k)
        self.held(r)

    def test_a_thermostat_that_writes_its_setpoint_every_113_s(self):
        self.check_slow_thermostat()

    def check_lost_in_between(self, **k):
        r = self.go("for 120000", "there 0", "for 30000", "sat 0", "there 1", "for 400000", "next 45000", "sat 1", "for 130000", "show end", **k)
        self.held(r)

    def test_a_thermostat_that_was_away_when_sat_was_switched_off(self):
        self.check_lost_in_between()

    def check_hand_back(self, **k):
        """No fresh flow temperature at the switch-on: SAT hands the boiler back, asks for it and goes on when it comes."""
        r = self.go("per 100000", "for 120000", "sat 0", "for 300000", "mute25 1", "for 120000", "next 90000", "sat 1", "for 20000", "mute25 0",
                    "for 120000", "show end", **k)
        self.held(r)

    def test_a_hand_back_during_the_wait_does_not_end_it(self):
        self.check_hand_back()

    def test_a_target_of_the_user_goes_out_as_before_after_that(self):
        r = self.go(*self.BEFORE, "next 11000", "sat 1", "for 100000", "target 19.0", "for 70000", "show end")
        self.assertEqual([x for _, x in r.tc], ["TC=19.0"], r.text())
        self.assertEqual(float(r.show("end")["target"]), 19.0)

    # ---- criterion 2: without a setpoint of the thermostat the target goes out after the wait
    def check_no_setpoint(self, *extra, **k):
        r = self.go(*extra, *self.BEFORE, "sat 1", "for 400000", "show end", **k)
        self.assertEqual(len(r.old), 1, r.text())
        self.assertTrue(WAIT_S <= r.old[0] - r.on <= WAIT_S + INTERVAL_S + 1, "%.1f s after the switch-on" % (r.old[0] - r.on))
        self.assertEqual(float(r.show("end")["target"]), OLD)

    def test_a_thermostat_that_never_writes_its_setpoint(self):
        if not self.fixed:
            self.skipTest("old code: sent at once")
        self.check_no_setpoint("per 0")

    def test_no_thermostat(self):
        if not self.fixed:
            self.skipTest("old code: sent at once")
        self.check_no_setpoint("there 0")

    def check_only_one_wait(self, **k):
        """Still no setpoint of the thermostat when the wait is over: a later push does not wait again. TASK-3777: once more after a loss."""
        r = self.go("per 0", *self.BEFORE, "sat 1", "for 400000", "there 0", "for 20000", "there 1", "for 5000", "show end", **k)
        self.assertEqual(len(r.old), 2, r.text())
        self.assertGreater(r.old[1] - r.on, 419, r.text())

    def test_the_wait_comes_only_once(self):
        if not self.fixed:
            self.skipTest("old code: sent at once")
        self.check_only_one_wait()

    def test_with_follow_off_the_target_goes_out_at_once(self):
        r = self.go("once 1", *self.BEFORE, "sat 1", "for 60000", "show end", follow=0)
        self.assertEqual(len(r.old), 1, r.text())
        self.assertLessEqual(r.old[0] - r.on, INTERVAL_S + 1)

    def check_restart(self, **k):
        """Entry 616: after a restart SAT keeps its target. TASK-1520: it goes out when the 60 s of silence are over."""
        r = self.go("bootsat 1", "next 100000", "for 150000", "show end", **k)
        self.assertEqual(len(r.old), 1, r.text())
        self.assertLessEqual(r.old[0], 62)
        self.assertEqual(float(r.show("end")["target"]), OLD, r.text())

    def test_after_a_restart_the_target_goes_out_as_before(self):
        self.check_restart()

    # ---- the wait is for the old target only
    def check_target_after_the_switch_on(self, **k):
        r = self.go(*self.BEFORE, "next 55000", "sat 1", "for 5000", "target 22.0", "for 100000", "show end", **k)
        self.assertEqual([x for _, x in r.tc], ["TC=22.0"], r.text())
        self.assertLessEqual(r.tc[0][0] - r.on, 5 + INTERVAL_S + 1)
        self.assertEqual(float(r.show("end")["target"]), 22.0)

    def test_a_target_set_after_the_switch_on_goes_out(self):
        self.check_target_after_the_switch_on()

    def check_repeated_on(self, **k):
        """Another client or a retained MQTT message can repeat SATenabled=1: that is no switch-on."""
        r = self.go("honours 0", "bootsat 1", "for 130000", "sat 1", "for 130000", "show end", **k)
        self.assertEqual(float(r.show("end")["target"]), OLD, r.text())

    def test_a_repeated_on_changes_nothing(self):
        self.check_repeated_on()

    def check_switched_on_during_the_takeover(self, **k):
        """SAT already runs (takeover after an MQTT loss) and its target changed just before the user switches it on: that target still goes out."""
        r = self.go("once 1", "for 600000", "fallback 1", "for 90000", "target 22.0", "sat 1", "for 60000", "show end", sat_at_boot=0, follow=0, **k)
        self.assertIn("TC=22.0", [x for _, x in r.tc], r.text())

    def test_switched_on_while_the_takeover_runs(self):
        self.check_switched_on_during_the_takeover()

    def test_push_off_sends_nothing(self):
        r = self.go(*self.BEFORE, "next 11000", "sat 1", "for 400000", "show end", push=0)
        self.assertEqual(r.tc, [])
        self.assertEqual(float(r.show("end")["target"]), DIAL)

    def runTest(self):
        """Replaced by judge()."""

    # ---- each wrong variant is refused by a scene that passes on the real code in the same program
    CASES = {
        "hold_after_sat_is_on": "check_every_place_in_the_rhythm",
        "hold_at_a_repeated_on": "check_repeated_on",
        "hold_after_a_restart": "check_restart",
        "adoption_not_armed_before_sat_is_on": "check_every_place_in_the_rhythm",
        "old_target_not_noted": "check_first_time",
        "start_of_the_wait_not_noted": "check_slow_thermostat",
        "a_standing_push_is_overwritten": "check_switched_on_during_the_takeover",
        "a_new_target_waits_too": "check_target_after_the_switch_on",
        "wait_without_an_end": "check_no_setpoint",
        "waits_again_after_the_push": "check_only_one_wait",
        "first_switch_on_since_boot_not_held": "check_first_time",
        "a_hand_back_ends_the_wait": "check_hand_back",
        "control_tick_does_not_wait": "check_every_place_in_the_rhythm",
    }

    def test_wrong_variants_are_refused(self):
        if not self.fixed:
            self.skipTest("old code")
        self.assertEqual(set(self.CASES), set(WRONG))
        for i, name in enumerate(WRONG, 1):
            check = self.CASES[name]
            args = ("per 0",) if name == "wait_without_an_end" else ()
            with self.subTest(wrong=name):
                self.judge(check, args, 0, False)
                self.judge(check, args, i, True)

    def judge(self, check, args, wrong, refused):
        """Runs the check in a test case of its own, because a failure inside subTest() does not raise."""
        inner = type(self)("runTest")
        inner.runTest = lambda: getattr(inner, check)(*args, wrong=wrong, exe=self.bad)
        res = unittest.TestResult()
        inner.run(res)
        self.assertEqual(res.errors, [], "the scene did not run")
        self.assertEqual(bool(res.failures), refused, res.failures[0][1][-600:] if res.failures else "the scene stayed green")


if __name__ == "__main__":
    unittest.main(verbosity=2)
