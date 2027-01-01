#!/usr/bin/env python3
"""TASK-3986 / ADR-439 step 6: after a restart with SAT on, SAT waits for the first confirmation.

The same host program as tests/test_sat_confirm_stop_3986.py (real control loop, see there), started as a gateway that boots: the clock is
at 5 s at initSAT(), the settings are there before it. STUB on top of that: the saved PID state counts as restored (`_sat_bootPidLoad`),
because the rule of the wait must also hold when the restored state is valid. MODEL: `fault`, `link`, `noout` and `slot` set what the
boiler, the bus and the thermostat do; the frost guard gets the room temperature of the model at each pass.

Run: python tests/test_sat_confirm_wait_3986.py
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_confirm_stop_3986 as S  # noqa: E402

HANDBACK = S.HANDBACK
MQTT = S.B.rd(S.B.FW / "MQTTstuff.ino")
MQTT_ON = "".join(re.search(p, MQTT, re.M | re.S).group(0) for p in (r"^static bool _mqttMsgRetained = false;[^\n]*\n", r"^static void _satEnabledCmd\(const char\* v\)\n\{.*?^\}\n"))
WRONG = [
    ("SATcontrol.ino", "  if (!_sat_bootDecided) _sat_bootPidLoad = result;", "  if (!_sat_bootDecided) _sat_bootPidLoad = SAT_PIDLOAD_RESTORED; (void)result;"),   # the STUB of the docstring
    ("SATcontrol.ino", "  state.sat.bConfirmWait = settings.sat.bEnabled && settings.sat.iConfirmTimeoutMin != 0;",
     "  state.sat.bConfirmWait = settings.sat.bEnabled && settings.sat.iConfirmTimeoutMin != 0 && !@no_wait@;"),
    ("SATcontrol.ino", "    const bool valid = !waits &&", "    const bool valid = (!waits || @a_valid_state_needs_no_hand_back@) &&"),
    ("SATcontrol.ino", "  if (state.sat.bConfirmWait) return true;", "  if (state.sat.bConfirmWait && !@the_target_goes_out@) return true;"),
    ("SATcontrol.ino", "state.sat.bConfirmHandedBack || state.sat.bSafetyTripped);", "(state.sat.bConfirmHandedBack && !@the_frost_guard_leaves_it_to_sat@) || (state.sat.bConfirmWait && @the_frost_guard_looks_at_the_wait@) || state.sat.bSafetyTripped);"),
    ("SATcontrol.ino", "|| state.sat.bConfirmHandedBack;   // ADR-439", "|| (state.sat.bConfirmHandedBack && !@a_stop_hands_back_again@);   // ADR-439"),
    ("SATcontrol.ino", "(state.sat.bActive || state.sat.bFlowTempMissing || state.sat.bConfirmWait) &&\n                       !settings", "(state.sat.bActive || state.sat.bFlowTempMissing || (state.sat.bConfirmWait && !@the_flow_is_not_read@)) &&\n                       !settings"),
    ("SATcontrol.ino", "      if (settings.sat.bPushSetpoint && !satPushWaits()) satEnqueueIfChangedTC(settings.sat.fTargetTemp);   // the push of the boot decision",
     "      if (settings.sat.bPushSetpoint && !satPushWaits() && !@the_target_waits_for_the_first_tick@) satEnqueueIfChangedTC(settings.sat.fTargetTemp);"),
    ("SATcontrol.ino", "!satConfirmBlocksTakeover() &&", "(@the_takeover_starts_sat_again@ || !satConfirmBlocksTakeover()) &&"),
    ("SATcontrol.ino", "  if (satBoilerFaultNow()) {             // ADR-439", "  if (satBoilerFaultNow() && !@the_wait_wins_over_a_fault@) {             // ADR-439"),
    ("SATcontrol.ino", "      state.sat.bConfirmHandedBack = false;\n      return false;", "      if (!@the_fault_keeps_the_hand_back@) state.sat.bConfirmHandedBack = false;\n      return false;"),
    ("SATcontrol.ino", "  state.sat.bConfirmWait = false;   // ADR-439", "  if (!@a_switch_on_keeps_the_wait@) state.sat.bConfirmWait = @a_switch_on_starts_a_wait@;   // ADR-439"),
]
DRIVER = [
    ("int main() {", MQTT_ON + "int main(int argc, char** argv) {"),
    ("  g_ms = g_t0;\n", "  g_t0 = 5000;   // a gateway that starts\n  g_ms = g_t0;\n"),
    ("  initSAT();\n", "  settings.sat.iConfirmTimeoutMin = atoi(argv[1]); settings.sat.bEnabled = atoi(argv[2]) != 0; settings.sat.bPushSetpoint = true;\n"
                       "  g_wrong = atoi(argv[3]); state.bSetupComplete = argc > 0; state.otBus.bGatewayModeKnown = state.otBus.bGatewayMode = true;\n  initSAT();\n"),
    ("static void weather() {", "static bool g_slot = false;\nstatic void weather() {\n  if (g_slot) state.otBus.pm25.slotMs = g_ms;\n  _sat_frostTh.room = g_room; _sat_frostTh.roomMs = g_ms; _sat_frostTh.roomSeen = true;\n  if (g_noOut) { state.sat.weather.bValid = false; return; }"),
    ("    else return 2;", "    else if (!strcmp(cmd, \"reason\"))   settings.sat.iStopReason = atoi(a);\n"
                               "    else if (!strcmp(cmd, \"enabled\"))  { _mqttMsgRetained = strstr(line, \"retained\") != nullptr; _satEnabledCmd(a); }\n"
                               "    else if (!strcmp(cmd, \"slot\"))     g_slot = atoi(a) != 0;\n"
                               "    else if (!strcmp(cmd, \"integral\")) { if (!strcmp(a, \"show\")) ev(\"PID\", \"%.2f\", _pid_integral); else satPidRestoreState((float)v, 0); }\n    else return 2;"),
]


class Wait(S.Host):
    WRONG = WRONG
    DRIVER = DRIVER

    def boot(self, minutes, *steps, on=1, wrong=None):
        return self.go(*steps, args=(minutes, on, S.names(WRONG).index(wrong) + 1 if wrong else 0))

    # --- the wait
    def one_wait(self, wrong=None):
        r = self.boot(5, "for 59", "mark silent", "for 3", "mark back", "for 120", "mark confirm", "confirm", "for 1", "show end", wrong=wrong)
        silent, back, confirm = map(r.mark, ("silent", "back", "confirm"))
        self.assertEqual(r.sent()[:3], HANDBACK)
        first = [t for t, k, x in r.ev if k == "TX" and x == "CS=0"]
        self.assertEqual(len(first), 1)
        self.assertTrue(silent < first[0] < back, first)
        after = [(t, x) for t, k, x in r.ev if k == "TX" and t >= confirm]
        self.assertEqual(len(r.sent()), 3 + len(r.sent(confirm)), "nothing of SAT between the hand-back and the confirmation")
        for kind in ("CS=", "TC="):
            at = [t for t, x in after if x.startswith(kind) and x != "CS=0"]
            self.assertTrue(at and at[0] - confirm < 0.5, (kind, after[:8]))
        self.assertEqual((r.show("end")["on"], r.show("end")["active"]), (1, 1))

    def test_one_hand_back_then_nothing_until_the_confirmation(self):
        self.one_wait()
        self.red(self.one_wait, "no_wait")

    def integral(self, wrong=None):
        r = self.boot(5, "integral 3.5", "for 100", "integral show", "mark confirm", "confirm", "for 1", "integral show", wrong=wrong)
        self.assertEqual([x for t, k, x in r.ev if k == "TX" and t < r.mark("confirm") and x[:3] in ("CS=", "CH=", "MM=", "TC=")], HANDBACK)
        held, started = [float(x) for t, k, x in r.ev if k == "PID"]
        self.assertEqual(held, 3.5)
        self.assertAlmostEqual(started, 3.5, delta=0.2, msg="SAT starts with the restored PID state")
        self.assertTrue([x for x in r.sent(r.mark("confirm")) if x.startswith("CS=") and x != "CS=0"])

    def test_the_hand_back_keeps_the_restored_integral(self):
        """satSendRelease() at the boot decision, not satDisable(): that one resets the PID controller."""
        self.integral()
        self.red(self.integral, "a_valid_state_needs_no_hand_back")

    def test_a_confirmation_in_the_silent_minute_gives_the_restart_of_today(self):
        today = self.boot(0, "for 600")
        r = self.boot(5, "for 30", "every 30,19")
        self.assertNotIn("CS=0", r.sent())
        self.assertEqual([(t, x) for t, k, x in r.ev if k == "TX" and t < 595], [(t, x) for t, k, x in today.ev if k == "TX" and t < 595])

    def without_one(self, wrong=None):
        """The period runs from the start of the gateway (5 s before initSAT()), so the stop comes at 115 s."""
        r = self.boot(2, "for 114", "show before", "for 200", "show after", wrong=wrong)
        self.assertEqual((r.show("before")["on"], r.show("after")["on"], r.show("after")["reason"]), (1, 0, 1))
        self.assertAlmostEqual(r.off[0][0], 115, delta=0.1)
        self.assertEqual([x for x in r.sent() if x[:3] in ("CS=", "CH=", "MM=", "TC=")], HANDBACK)

    def test_without_a_confirmation_sat_stops_and_hands_back_once(self):
        self.without_one()
        self.red(self.without_one, "a_stop_hands_back_again")

    def later(self, wrong=None):
        r = self.boot(2, "for 300", "mark on", "sat 1", "for 60", "show on", "for 58", "show late", "for 5", "show end", on=0, wrong=wrong)
        self.assertEqual([r.show(t)["on"] for t in ("on", "late", "end")], [1, 1, 0])
        self.assertEqual(r.show("on")["active"], 1, "no wait")

    def test_a_later_switch_on_has_no_wait(self):
        self.later()
        self.red(self.later, "a_switch_on_starts_a_wait")

    def off_and_on(self, wrong=None):
        """Two clicks between two passes of the loop: the loop never sees SAT off."""
        r = self.boot(3, "for 100", "sat 0", "sat 1", "for 1", "show on", "for 170", "show late", "for 15", "show end", wrong=wrong)
        self.assertEqual((r.show("on")["on"], r.show("on")["active"]), (1, 1))
        self.assertEqual((r.show("late")["on"], r.show("end")["on"]), (1, 0))

    def test_switching_off_and_on_ends_the_wait(self):
        self.off_and_on()
        self.red(self.off_and_on, "a_switch_on_keeps_the_wait")

    def test_a_timeout_of_0_ends_the_wait(self):
        r = self.boot(5, "for 100", "show waits", "timeout 0", "for 1", "show end")
        self.assertEqual((r.show("waits")["active"], r.show("end")["active"]), (0, 1))

    # --- the other states during the wait
    def frost(self, wrong=None):
        r = self.boot(20, "for 100", "room 4", "for 300", "show end", wrong=wrong)
        self.assertEqual(r.sent()[:3], HANDBACK)
        self.assertIn("CS=30.0", r.sent())
        self.assertEqual(r.show("end")["active"], 0)

    def test_the_frost_guard_works_during_the_wait(self):
        self.frost()
        self.red(self.frost, "the_frost_guard_leaves_it_to_sat")

    def fault(self, wrong=None):
        """A room of 4 degrees: the frost guard may not send CS=30 against the fault stop."""
        r = self.boot(20, "room 4", "for 100", "mark fault", "fault 1", "for 100", "mark late", "for 100", "mark gone", "fault 0", "for 0", "due", "for 2",
                      "mark after", "for 60", "mark confirm", "confirm", "for 1", wrong=wrong)
        during = r.sent(r.mark("fault"))[:-len(r.sent(r.mark("gone")))]
        self.assertIn("CS=10.0", during)
        self.assertIn("CH=0", during)
        self.assertNotIn("CS=30.0", [x for t, k, x in r.ev if k == "TX" and r.mark("late") <= t < r.mark("gone")])
        gone = [x for t, k, x in r.ev if k == "TX" and r.mark("gone") <= t < r.mark("confirm") and x[:3] in ("CS=", "CH=", "MM=", "TC=")]
        self.assertEqual(gone[:3], HANDBACK, "again after the fault")
        self.assertEqual(gone.count("CS=0"), 1)
        self.assertEqual([x for t, k, x in r.ev if k == "TX" and x.startswith("TC=") and t < r.mark("confirm")], [], "no target before the confirmation")
        cs = [t for t, k, x in r.ev if k == "TX" and x.startswith("CS=") and x not in ("CS=0", "CS=30.0") and t >= r.mark("confirm")]
        self.assertTrue(cs and cs[0] - r.mark("confirm") < 0.5, cs[:2])

    def test_a_boiler_fault_wins_and_is_followed_by_one_new_hand_back(self):
        self.fault()
        for wrong in ("the_wait_wins_over_a_fault", "the_frost_guard_looks_at_the_wait"):
            self.red(self.fault, wrong)

    def stop_in_a_fault(self, wrong=None):
        """The fault stop has taken the boiler back, so the stop at the end of the period hands it back again."""
        r = self.boot(4, "for 100", "fault 1", "for 180", "show end", wrong=wrong)
        self.assertEqual((r.show("end")["on"], r.show("end")["reason"]), (0, 1))
        self.assertAlmostEqual(r.off[0][0], 235, delta=0.1)
        self.assertEqual([x for t, k, x in r.ev if k == "TX" and x.startswith("CS=") and t < r.off[0][0]][-1], "CS=10.0")
        self.assertEqual(r.sent(r.off[0][0]), HANDBACK)

    def test_the_period_ends_during_a_fault_in_the_wait(self):
        self.stop_in_a_fault()
        self.red(self.stop_in_a_fault, "the_fault_keeps_the_hand_back")

    def thermostat_back(self, wrong=None):
        """The target may not go out at the boot decision, with a fault neither."""
        r = self.boot(20, "for 100", "fault 1", "for 100", "fault 0", "for 60", wrong=wrong)
        self.assertEqual([x for x in r.sent() if x.startswith("TC=")], [])

    def test_no_target_goes_to_the_thermostat(self):
        self.thermostat_back()
        self.red(self.thermostat_back, "the_target_goes_out")

    def test_an_opentherm_loss_in_the_wait_gives_no_second_hand_back(self):
        r = self.boot(20, "for 100", "link 0", "for 60", "link 1", "for 60", "mark confirm", "confirm", "for 1", "show end")
        self.assertEqual(r.sent().count("CS=0"), 1)
        self.assertEqual(r.show("end")["active"], 1)
        r = self.boot(20, "for 100", "link 0", "for 60", "link 1", "for 60", "room 4", "for 120", "show end")
        self.assertEqual(([x for x in r.sent() if x[:3] == "CS="][:2], r.show("end")["active"]), (["CS=0", "CS=30.0"], 0), "the frost guard works again, SAT waits on")
        r = self.boot(4, "for 100", "link 0", "for 200", "show end")
        self.assertEqual((r.sent().count("CS=0"), r.show("end")["on"]), (1, 0))

    def no_outside(self, wrong=None):
        """SAT stays handed back, without a second hand-back, and starts when the value is there. The target goes to the thermostat at once (TASK-1520)."""
        r = self.boot(20, "noout 1", "for 100", "mark confirm", "confirm", "for 60", "show missing", "mark back", "noout 0", "for 1", "show end", wrong=wrong)
        self.assertEqual((r.show("missing")["active"], r.show("end")["active"]), (0, 1))
        self.assertEqual(r.sent().count("CS=0"), 1)
        tc = [t for t, k, x in r.ev if k == "TX" and x.startswith("TC=")]
        self.assertTrue(tc and 0 <= tc[0] - r.mark("confirm") < 0.5, tc)

    def test_the_other_gates_decide_after_the_confirmation(self):
        self.no_outside()
        self.red(self.no_outside, "the_target_waits_for_the_first_tick")

    def flow(self, wrong=None):
        r = self.boot(60, "flowper 90000000", "slot 1", "for 900", "mark end", wrong=wrong)
        self.assertGreater(len([1 for t, k, x in r.ev if k == "TX" and x == "PM=25"]), 5)

    def test_the_flow_temperature_is_read_during_the_wait(self):
        self.flow()
        self.red(self.flow, "the_flow_is_not_read")

    def long_wait(self, wrong=None):
        """The thermostat never reads the flow temperature, and the wait is longer than the 360 s in which a new start may be without one."""
        r = self.boot(60, "flowper 90000000", "slot 1", "for 500", "mark confirm", "confirm", "for 200", "show end", wrong=wrong)
        self.assertEqual(r.show("end")["active"], 1)
        cs = [x for x in r.sent() if x.startswith("CS=")]
        self.assertEqual((cs[0], cs.count("CS=0")), ("CS=0", 1), "only the hand-back of the wait, none for the flow temperature")
        at = [t for t, k, x in r.ev if k == "TX" and x.startswith("CS=") and x != "CS=0"]
        self.assertLess(at[0] - r.mark("confirm"), 0.5)
        self.assertEqual([x for t, k, x in r.ev if k == "TX" and r.mark("confirm") <= t < at[0] and x == "PM=25"], [], "SAT has the flow temperature and does not ask for it first")

    def test_a_wait_of_more_than_360_seconds_with_pm25(self):
        self.long_wait()
        self.red(self.long_wait, "the_flow_is_not_read")

    def dead_broker(self, wrong=None):
        """The broker dies, SAT stops, the gateway starts again with the settings of that moment, and the broker comes back with a retained "on"."""
        first = self.boot(5, "mqtt 1", "confirm", "for 100", "mqtt 0", "for 700", "show stopped", wrong=wrong).show("stopped")
        self.assertEqual(first, {"on": 0, "reason": 1, "active": 0, "takeover": 0})
        r = self.boot(5, "reason %d" % first["reason"], "mqtt 1", "for 70", "mqtt 0", "for 700", "show dead", "mqtt 1", "enabled 1 retained", "for 5", "show retained",
                      "enabled 1 live", "for 5", "show live", on=first["on"], wrong=wrong)
        for tag in ("dead", "retained"):
            self.assertEqual(r.show(tag), first, tag)
        on = next(t for t, k, x in r.ev if k == "SET" and x.startswith("1"))
        self.assertEqual([x for t, k, x in r.ev if k == "TX" and t < on and x[:3] in ("CS=", "CH=", "MM=", "TC=", "TT=")], [], "SAT is off: nothing for the boiler or the thermostat")
        self.assertEqual((r.show("live")["on"], r.show("live")["reason"], r.show("live")["active"]), (1, 0, 1))

    def test_a_dead_broker_a_restart_the_takeover_and_a_retained_on(self):
        self.dead_broker()
        for wrong in ("the_takeover_starts_sat_again",):
            self.red(self.dead_broker, wrong)

    def test_a_flash_during_the_wait_sends_nothing_new(self):
        r = self.boot(20, "for 100", "flash 1", "for 100", "flash 0", "for 60", "show end")
        self.assertEqual((r.sent(), r.show("end")["active"]), (HANDBACK, 0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
