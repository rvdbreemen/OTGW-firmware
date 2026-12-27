#!/usr/bin/env python3
"""TASK-3772 (ADR-379, register entry 699): the frost guard with a thermostat connected, SAT off, on the real control loop.

The whole SAT control loop (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub clock, a water model for the boiler, the real command
queue), built by the helpers of tests/test_sat_frost_flow_handback_3336.py. Added by text patch, never in src/: the driver commands `satoff`,
`thermostat <CH enable> <setpoint>` (frames every second; -1 as CH enable = on the bus, but MsgID 0 and 1 have not come in), `throom <C>` (MsgID 24
every 10 s), `drop <S|H>` (the next CS= or CH= of the guard is refused once, as by a full queue) and `floodcs0 <0|1>` (a CS=0 of someone else on every pass).
What is checked: ADR-379 points 1, 2, 4, 5 and 9. The pure rules, one by one, are in tests/test_sat_frost_guard.py.
Old-vs-new: in a tree before TASK-3772 the hook satFrostOnThermostatFrame() does not exist; this file then feeds the frames to an empty
function, so that code compiles and its behaviour goes red. test_a_thermostat_that_asks_for_heat_keeps_the_guard_off is green on both: it
guards against a wrong repair.
NOT COVERED: which frames reach the hook (processOT()), OT-Direct, a retained MQTT value, a real boiler or thermostat.
Run: python tests/test_sat_frost_thermostat_3772.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_frost_flow_handback_3336 as F  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

SAT_INO = HERE.parent / "src" / "OTGW-firmware" / "SATcontrol.ino"
_exe = []
SEND = "static bool satFrostSend(const char* cmd)\n{\n"
DROP = (SEND, "static char g_drop = 0; static int g_dropped = 0;   // test only\n" + SEND + "  if (g_drop != 0 && cmd[1] == g_drop) { g_drop = 0; g_dropped++; return false; }\n")


def driver():
    d = F.driver()
    has_hook = "void satFrostOnThermostatFrame(" in SAT_INO.read_text(encoding="utf-8")
    old = "static void loopOnce() {"
    assert d.count(old) == 1
    stub = "" if has_hook else "static void satFrostOnThermostatFrame(int, int, int) {}\n"
    d = d.replace(old, stub + """static int g_thCh = -2; static float g_thSp = 0, g_thRoom = NAN; static bool g_floodCs0 = false;   // -2: no thermostat
static void thermostatFrames() {
  static uint32_t nextTh = 0, nextRoom = 0;
  if (g_thCh == -2) return;
  state.otBus.bThermostatState = true;
  if (g_thCh >= 0 && (int32_t)(g_ms - nextTh) >= 0) {
    nextTh = g_ms + 1000;
    satFrostOnThermostatFrame(0, OT_READ_DATA, g_thCh ? 0x0100 : 0);
    satFrostOnThermostatFrame(1, OT_WRITE_DATA, (uint16_t)(int16_t)(g_thSp * 256));
  }
  if (!isnan(g_thRoom) && (int32_t)(g_ms - nextRoom) >= 0) { nextRoom = g_ms + 10000; satFrostOnThermostatFrame(24, OT_WRITE_DATA, (uint16_t)(int16_t)(g_thRoom * 256)); }
}
""" + old)
    old = "  g_sent[0] = 0;\n  handleCommandQueue();\n"
    assert d.count(old) == 1
    d = d.replace(old, "  thermostatFrames();\n  if (g_floodCs0) addCommandToQueue(\"CS=0\", 4, false, 0, false);\n" + old)
    old = "    else return 2;"
    assert d.count(old) == 1
    return d.replace(old, """    else if (!strcmp(cmd, "satoff")) settings.sat.bEnabled = false;
    else if (!strcmp(cmd, "thermostat")) { float sp = 0; sscanf(line, "%*s %d %f", &g_thCh, &sp); g_thSp = sp; }
    else if (!strcmp(cmd, "throom")) g_thRoom = (float)v;
    else if (!strcmp(cmd, "drop")) g_drop = a[0];
    else if (!strcmp(cmd, "drops")) ev("DROPS", "%d", g_dropped);
    else if (!strcmp(cmd, "floodcs0")) g_floodCs0 = atoi(a) != 0;
""" + old)


def exe():
    if not _exe:
        keep = P.driver
        P.driver = driver
        try:
            _exe.append(P.build("frostthermostat3772", (DROP,)))
        finally:
            P.driver = keep
    return _exe[0]


def run(*script):
    return L.Run(exe(), ["satoff"] + list(script), env=F.ENV)


COLD_NO_HEAT = ["extroom 5", "thermostat 0 0", "run 90000", "froststate", "mark a"]


class FrostGuardWithAThermostat(unittest.TestCase):
    def active(self, r):
        return ["active=1" in x for _, x in r.kind("FROST")]

    def cs(self, r, a, b):
        return [v for _, v in F.cs_values(r, a, b)]

    def test_a_thermostat_that_asks_for_no_heat_leaves_the_guard_on(self):      # AC1
        r = run(*COLD_NO_HEAT, "extroom 7", "runfor 20000", "froststate", "mark b")
        self.assertEqual(self.active(r), [True, False])
        self.assertIn("CH=1", [x for _, x in r.tx(0, r.mark("a"))])
        self.assertEqual(self.cs(r, r.mark("a"), r.mark("b"))[-1], 0.0)

    def test_ch_enable_on_with_a_setpoint_of_10_is_no_request(self):            # AC1, ADR-379 point 1
        r = run("extroom 5", "thermostat 1 10", "run 90000", "froststate")
        self.assertEqual(self.active(r), [True])

    def test_a_thermostat_that_asks_for_heat_keeps_the_guard_off(self):         # AC2
        r = run("extroom 5", "thermostat 1 45", "run 120000", "froststate", "mark a")
        self.assertEqual(self.active(r), [False])
        self.assertNotIn(30.0, self.cs(r, 0, r.mark("a")))

    def test_the_guard_lets_go_at_once_when_the_thermostat_asks_for_heat(self): # AC2
        r = run(*COLD_NO_HEAT, "thermostat 1 45", "runfor 3000", "froststate", "mark b", "runfor 60000", "froststate", "mark c")
        self.assertEqual(self.active(r), [True, False, False])
        self.assertEqual(self.cs(r, r.mark("a"), r.mark("b"))[-1:], [0.0], "no CS=0 within 3 s")
        self.assertEqual(self.cs(r, r.mark("b"), r.mark("c")), [])

    def test_what_a_thermostat_asks_is_unknown_so_the_guard_waits(self):        # ADR-379 point 2
        r = run("extroom 5", "thermostat -1", "run 120000", "froststate", "thermostat 0 0", "runfor 10000", "froststate")
        self.assertEqual(self.active(r), [False, True])

    def test_the_room_temperature_of_the_thermostat_counts(self):               # AC3
        r = run("thermostat 0 0", "throom 5", "run 90000", "froststate", "throom 7.5", "runfor 20000", "froststate")
        self.assertEqual(self.active(r), [True, False])

    def test_a_room_temperature_of_exactly_0_from_the_thermostat_is_ignored(self):   # ADR-398 point 4; red before that rule
        r = run("thermostat 0 0", "throom 0", "run 90000", "froststate", "mark a")
        self.assertEqual(self.active(r), [False], "a 0.0 that nobody measured starts the guard")
        self.assertNotIn(30.0, self.cs(r, 0, r.mark("a")))
        r = run("thermostat 0 0", "throom 20", "run 90000", "throom 0", "runfor 20000", "froststate", "runfor 400000", "froststate")
        self.assertEqual(self.active(r), [False, False])

    def test_0_1_and_minus_0_1_from_the_thermostat_still_count(self):          # ADR-398 point 4: green on both, guards a rule that is too wide
        for room in ("0.1", "-0.1"):
            with self.subTest(room=room):
                r = run("thermostat 0 0", "throom " + room, "run 90000", "froststate")
                self.assertEqual(self.active(r), [True])

    def test_a_0_does_not_wipe_the_reading_before_it(self):                    # ADR-398 point 4: 5 C stays valid for its 5 minutes
        # It asks for heat until the 0.0 has come in, so only the 5 C from before can start the guard.
        r = run("thermostat 1 45", "throom 5", "run 90000", "froststate", "throom 0", "runfor 25000", "thermostat 0 0", "runfor 20000", "froststate")
        self.assertEqual(self.active(r), [False, True])

    def test_an_external_0_still_counts(self):                                 # ADR-398 point 4: only the thermostat's value has the rule
        r = run("extroom 0", "thermostat 0 0", "run 90000", "froststate")
        self.assertEqual(self.active(r), [True])

    def test_a_room_below_minus_10_is_cold(self):                               # ADR-379 point 4: the wider limit
        r = run("thermostat 0 0", "throom -12", "run 90000", "froststate")
        self.assertEqual(self.active(r), [True])

    def test_ch1_goes_with_every_cs30(self):                                    # AC9
        r = run(*COLD_NO_HEAT, "user CH=0", "runfor 100000", "froststate", "mark b")
        lines = [x for _, x in r.tx(r.mark("a"), r.mark("b"))]
        cs30, ch1 = [x for x in lines if x.startswith("CS=30")], [x for x in lines if x == "CH=1"]
        self.assertGreaterEqual(len(cs30), 3, lines)
        self.assertEqual(len(ch1), len(cs30), lines)
        self.assertGreater(len(lines) - 1 - lines[::-1].index("CH=1"), lines.index("CH=0"), "the CH=0 of someone else stays")

    def test_a_low_user_cs_does_not_stop_it_and_goes_back_at_the_end(self):     # ADR-379 point 5
        r = run("extroom 5", "thermostat 1 45", "user CS=7.99", "run 90000", "froststate", "mark a", "extroom 7", "runfor 20000", "froststate", "mark b")
        self.assertEqual(self.active(r), [True, False])
        self.assertEqual(self.cs(r, r.mark("a"), r.mark("b"))[-1], 7.9)

    def test_a_cs0_of_someone_else_is_answered_with_a_limit(self):              # ADR-379 point 5, plan 3772
        r = run(*COLD_NO_HEAT, "user CS=0", "runfor 9000", "froststate", "mark b")
        seen = self.cs(r, r.mark("a"), r.mark("b"))
        self.assertIn(0.0, seen)
        self.assertEqual(seen[-1], 30.0, "CS=30 is not back within 9 s: %r" % seen)
        r = run(*COLD_NO_HEAT, "floodcs0 1", "runfor 60000", "floodcs0 0", "runfor 9000", "froststate", "mark b")
        asked = [x for t, x in r.kind("TX") if t > r.mark("a") and x.startswith("CS=30")]
        self.assertTrue(1 <= len(asked) <= 14, "%d times CS=30 in 69 s" % len(asked))
        self.assertEqual(self.active(r), [True, True])

    def test_a_cs0_is_answered_without_a_thermostat_too(self):                 # ADR-398 point 3; red before TASK-3772 for this reason alone
        # The guard starts at 60 to 65 s; 75 to 84 s ends before its 30 s repeat, so only the answer to the CS=0 can bring CS=30 back.
        r = run("extroom 5", "run 75000", "froststate", "mark a", "user CS=0", "runfor 9000", "mark b")
        self.assertEqual(self.active(r), [True], "setup: the guard is not on")
        self.assertEqual(self.cs(r, r.mark("a"), r.mark("b")), [0.0, 30.0])

    def test_a_refused_command_is_sent_again_at_the_next_evaluation(self):     # ADR-398 point 3
        # The first CS=0 makes the last CS=30 at most 9 s old, so the 30 s repeat cannot help within the 12 s after the second one.
        for letter in "SH":
            with self.subTest(refused="C" + letter):
                r = run(*COLD_NO_HEAT, "user CS=0", "runfor 9000", "drop " + letter, "mark b", "user CS=0", "runfor 12000", "drops", "froststate", "mark c")
                self.assertEqual([x for _, x in r.kind("DROPS")], ["1"], "setup: nothing was refused")
                lines = [x for _, x in r.tx(r.mark("b"), r.mark("c"))]
                self.assertEqual(self.cs(r, r.mark("b"), r.mark("c"))[-1:], [30.0], lines)
                self.assertIn("CH=1", lines)
                self.assertEqual(self.active(r), [True, True])


if __name__ == "__main__":
    unittest.main()
