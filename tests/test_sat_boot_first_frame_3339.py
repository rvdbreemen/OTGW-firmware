#!/usr/bin/env python3
"""TASK-3339 (register entry 703, completes entry 388): on an OTGW32 without a thermostat the 60 s after a boot in which SAT sends no command
count from the first message to the boiler, not from initSAT(). The gateway may wait up to 15 s for the network cable (ADR-369) and already
talks to the boiler in that wait, so counted from initSAT() the boiler would run up to 75 s without a setpoint.

REAL CODE: the whole SAT loop program of tests/test_sat_loop_integration.py (see its header for what is stubbed), plus from OTDirect.ino the
text of otdOwnFirstFrameMs(), otdThermostatServed() and otdNoteOwnFrame(). Which frames call otdNoteOwnFrame(), and that a stable build has
all of this, is tested in tests/test_own_first_frame_stable_3339.py.
SET BY THE TEST: the time of the first frame, whether a thermostat is served, and that a saved PID state waits for the clock.
LIMIT: the commands travel over the PIC transport of that program, not over OT-Direct. Only the moment SAT starts to send is judged here.
Times are milliseconds after initSAT(). In the main case the first frame was sent 15 s before initSAT().

Run: python tests/test_sat_boot_first_frame_3339.py   (OTGW_SAT_INO=<old SATcontrol.ino> for a run on the old code)
"""
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402

OLD = os.environ.get("OTGW_SAT_INO")
AGO = 15000            # the first frame was sent this long before initSAT()
SLACK = 1500           # a loop pass, the command queue and the wire
SILENCE = 60000


def between(text, begin, end):
    a = text.index(begin)
    return text[a:text.index(end, a)]


def otdirect_part():
    """The real accessor and the two things it reads. Empty accessor text on the code before the change: the loop does not call it there."""
    otd = B.rd(B.FW / "OTDirect.ino")
    begin, end = "// --- otdOwnFirstFrameMs begin", "// --- otdOwnFirstFrameMs end"
    return ("\nstatic bool otThermostatSeen = false;\n" + between(otd, "static uint32_t otdOwnFirstMs = 0;", "#if defined(_VERSION_PRERELEASE)")
            + between(otd, "// --- otdThermostatServed begin", "// --- otdThermostatServed end")
            + (between(otd, begin, end) if begin in otd else "") + "\n")


def driver():
    d = L.driver_with_burn()
    old = "  if (getenv(\"SAT_PWMFLAG\"))"
    assert d.count(old) == 1
    d = d.replace(old, """  if (getenv("T_AGO")) otdNoteOwnFrame(g_ms - (uint32_t)atoi(getenv("T_AGO")));
  if (getenv("T_THERMOSTAT")) { state.otd.bThermostatConnected = true; otThermostatSeen = true; }
  if (getenv("T_OFF")) settings.sat.bEnabled = false;
""" + old)
    old = "    else return 2;"
    assert d.count(old) == 1
    return d.replace(old, """    else if (!strcmp(cmd, "on")) settings.sat.bEnabled = true;
    else if (!strcmp(cmd, "firstframe")) otdNoteOwnFrame(g_ms);
    else if (!strcmp(cmd, "waitclock")) { g_ntp = false; _sat_bootPidLoad = SAT_PIDLOAD_WAIT_NTP; }
""" + old)


def build(name="base", old=None, new=None):
    key = "boot3339_" + name
    if key in L._CACHE:
        return L._CACHE[key]
    over = {"SATcontrol.ino": Path(OLD).read_text(encoding="utf-8").replace("\r\n", "\n")} if OLD else {}
    if old:
        over = L.mutant("SATcontrol.ino", old, new)
    cpp = B.assemble(driver=driver(), overrides=over or None)
    mark = "\n// ===== SATcontrol.ino =====\n"
    assert cpp.count(mark) == 1
    stub = [l for l in cpp.split("\n") if l.startswith("static uint32_t otdOwnFirstFrameMs()")]
    assert len(stub) == 1, "the stub of sat_loop_stubs.h changed"
    cpp = cpp.replace(stub[0], "uint32_t otdOwnFirstFrameMs();")   # the real one follows below
    begin = "// --- otdOwnFirstFrameMs begin"
    part = otdirect_part()
    cpp = cpp.replace(mark, part + ("" if begin in part else "uint32_t otdOwnFirstFrameMs() { return 0; }\n") + mark)
    d = Path(L._TMP.name) / key
    d.mkdir()
    (d / "t.cpp").write_text(cpp, encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler (MSVC) found")
    if rc != 0:
        raise RuntimeError("host compile failed for %s:\n%s" % (name, out[-3000:]))
    L._CACHE[key] = d / "t.exe"
    return L._CACHE[key]


def first_command(exe, script, **env):
    r = L.Run(exe, script, env=env or None)
    tx = [t for t, x in r.tx() if x.startswith(L.SAT_CMDS)]
    return tx[0] if tx else None


def handback(exe, **env):
    """The moment of the hand-back CS=0 when the boiler never answers MsgID 25."""
    r = L.Run(exe, ["mute25 1", "run 400000"], env=env or None)
    zero = [t for t, x in r.tx(0, 10 ** 9, "CS=") if float(x[3:]) == 0.0]
    return zero[0] if zero else None


class Checks:
    def at(self, got, want, what):
        self.assertIsNotNone(got, what + ": no SAT command at all")
        self.assertTrue(want <= got <= want + SLACK, "%s: first SAT command at %d ms, expected %d to %d" % (what, got, want, want + SLACK))

    def main_case(self, exe):
        self.at(first_command(exe, ["run 90000"], T_AGO=str(AGO)), SILENCE - AGO, "60 s after the first frame")

    def clock_case(self, exe):
        self.at(first_command(exe, ["waitclock", "run 90000"], T_AGO=str(AGO)), SILENCE - AGO, "clock never set")

    def late_case(self, exe):
        """SAT switched on 72 minutes after the first frame: 32 bit microseconds have wrapped (71.6 min), so no new silence may start."""
        on = 72 * 60000 - AGO
        got = first_command(exe, ["run %d" % on, "on", "run %d" % (on + 60000)], T_AGO=str(AGO), T_OFF="1")
        self.at(got, on, "SAT switched on after 72 minutes")

    def flow_case(self, exe):
        """The 360 s wait for a first flow temperature stays at initSAT(): moved, the boiler would be handed back 15 s earlier."""
        a, b = handback(exe), handback(exe, T_AGO=str(AGO))
        self.assertIsNotNone(a, "no hand-back without a flow temperature")
        self.assertTrue(360000 <= a <= 360000 + 5000, "hand-back at %d ms, expected about 360000" % a)
        self.assertEqual(a, b, "the flow wait moved with the first frame")


class FirstFrame(Checks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = build()

    def test_counts_from_the_first_frame(self):
        self.main_case(self.exe)

    def test_clock_wait_counts_from_the_same_moment(self):
        self.clock_case(self.exe)

    def test_no_frame_yet_counts_from_init(self):
        """Also the Classic: OT-Direct never sends there, so the time of the first frame stays 0."""
        self.at(first_command(self.exe, ["run 90000"]), SILENCE, "no frame sent")

    def test_with_a_thermostat_counts_from_init(self):
        self.at(first_command(self.exe, ["run 90000"], T_AGO=str(AGO), T_THERMOSTAT="1"), SILENCE, "thermostat served")

    def test_a_first_frame_after_init_does_not_make_the_silence_longer(self):
        self.at(first_command(self.exe, ["run 20000", "firstframe", "run 110000"]), SILENCE, "first frame 20 s after initSAT")

    def test_switched_on_after_72_minutes_starts_at_once(self):
        self.late_case(self.exe)

    def test_the_flow_wait_does_not_move(self):
        self.flow_case(self.exe)


@unittest.skipIf(OLD, "mutants need the changed code")
class Mutants(Checks, unittest.TestCase):
    GATE = "  if ((uint32_t)(nowMs - satBootCountStartMs()) < SAT_BOOT_SILENCE_MS) return true;"
    CLOCK = "(uint32_t)(nowMs - satBootCountStartMs()) < SAT_BOOT_DECIDE_MS;"

    def red(self, name, old, new, case):
        exe = build(name, old, new)
        with self.assertRaises(AssertionError) as cm:
            getattr(self, case)(exe)
        print("\nMUTANT %s RED: %s" % (name, str(cm.exception)[:200]))

    def test_silence_counted_from_init(self):
        self.red("m_init", self.GATE, self.GATE.replace("satBootCountStartMs()", "_sat_bootStartMs"), "main_case")

    def test_only_the_silence_moved(self):
        self.red("m_clock", self.CLOCK, self.CLOCK.replace("satBootCountStartMs()", "_sat_bootStartMs"), "clock_case")

    def test_compared_in_microseconds(self):
        self.red("m_us", self.GATE, "  if ((uint32_t)(nowMs * 1000UL - satBootCountStartMs() * 1000UL) < SAT_BOOT_SILENCE_MS * 1000UL) return true;", "late_case")

    def test_the_start_of_sat_itself_moved(self):
        self.red("m_start", "  _sat_bootStartMs = millis();\n", "  _sat_bootStartMs = otdOwnFirstFrameMs() ? otdOwnFirstFrameMs() : millis();\n", "flow_case")


if __name__ == "__main__":
    unittest.main(verbosity=2)
