#!/usr/bin/env python3
"""TASK-3911 (GH #751): no setpoint warning while the boiler confirms every setpoint of SAT.

Compiled from the source as it is: processOT() with its delayed frame and its call into SAT (OTGW-Core.ino), and from
SATcontrol.ino satOnBoilerCsWrite(), satCheckSetpointSync() (sat/setpoint_mismatch) and the sat/setpoint_sync block of
satPublishMQTT(). Stand-ins: the clock, the setpoint of SAT, and TSet, which the harness sets from each R frame at the moment
that processOT() handles it. Both boards give processOT() the same R and B lines, so they share this path.

RECORDING is the capture that dafik published in GH #751: a PIC with firmware 6.8, beta.883, SAT in PWM. Times in ms from the
first status sample with the warning; only the frames of MsgID 1 and the setpoint changes.

OTGW_CORE_INO and OTGW_SAT_INO point at other copies, for old against new and for the mutants.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_ot_log_order as ot

SAT_INO = Path(os.environ.get("OTGW_SAT_INO", ot.REPO / "src" / "OTGW-firmware" / "SATcontrol.ino"))
RECORDING = [
    (-84298, "CS", 62.0), (-74480, "T", 14540), (-74443, "R", 15872), (-74192, "B", 15872), (-73494, "A", 14540),
    (-66435, "CS", 58.3), (-65531, "CS", 57.1), (-63479, "T", 14540), (-63208, "R", 14618), (-63208, "B", 14617),
    (-63208, "A", 14540), (-62475, "T", 15180), (-62232, "R", 14618), (-62217, "B", 14617), (-61364, "A", 15180),
    (-52149, "CS", 51.2), (-44331, "T", 13337), (-44330, "R", 13108), (-44330, "B", 13107), (-43492, "A", 13337),
    (-37362, "CS", 49.5), (-32465, "T", 12928), (-32326, "R", 12672), (-32315, "B", 12672), (-31491, "A", 12928),
    (-30479, "T", 12928), (-30313, "R", 12672), (-30303, "B", 12672), (-29417, "A", 12928), (-22350, "CS", 47.5),
    (-20474, "T", 12006), (-20200, "R", 12160), (-20199, "B", 12160), (-19490, "A", 12006), (-14363, "T", 12032),
    (-14273, "R", 12160), (-14255, "B", 12160), (-13442, "A", 12032), (-7297, "CS", 46.0),
]
FIRST_TICK = -65354   # the first of two CH=1 repeats, 60 s apart: the control ticks lie at most 1 s before it

SAT_STATE = r"""
#include <math.h>
namespace sample {
struct { struct {
  bool bActive = true, bSetpointMismatch = false, bFrostGuardActive = false, bNoHeatAsked = false,
       bCsNotDeliveredSeen = false, bLastSentValid = true;   // TASK-3945: not a marked gateway here (tests/test_sat_pwm_pause_cs_3945.py has one)
  uint32_t iMismatchSinceMs = 0; float fFinalSetpoint = 0, fLastSentCS = 0;
} sat; } state;
struct { float TSet = 0; } OTcurrentSystemState;
static float satEffectiveMaxSetpoint() { return 80.0f; }
static int s_setpoint_sync; static bool syncOn = false;
static void publishIfChangedBStr(const char*, bool v, int&, const char*, const char*, bool) { syncOn = v; }
"""

MAIN = r"""
namespace sample { static int run() {
  char op[8], line[16]; unsigned ms; float v; int local; float pendingR = -1;
  while (scanf("%7s", op) == 1) {
    if (!strcmp(op, "goal")) { if (scanf("%f", &state.sat.fFinalSetpoint) != 1) return 2; }
    else if (!strcmp(op, "active")) { if (scanf("%f", &v) != 1) return 2; state.sat.bActive = v != 0; }
    else if (!strcmp(op, "frost")) { state.sat.bFrostGuardActive = state.sat.bNoHeatAsked = true; }
    else if (!strcmp(op, "line")) {
      if (scanf("%u %15s %d", &ms, line, &local) != 3) return 2;
      if (pendingR >= 0) OTcurrentSystemState.TSet = pendingR;      // processOT() handles a frame when the next one comes
      pendingR = (line[0] == 'R' && !strncmp(line + 3, "01", 2)) ? (float)strtoul(line + 5, nullptr, 16) / 256.0f : -1;
      g_clock_ms = ms;
      processOT(line, 9, false, local != 0, false);
    }
    else if (!strcmp(op, "tick")) {
      if (scanf("%u", &ms) != 1) return 2;
      g_clock_ms = ms;
      satCheckSetpointSync(); syncPublish();
      printf("%d%d\n", state.sat.bSetpointMismatch, syncOn);
    }
    else return 3;
  }
  return 0;
} }
int main() { return sample::run(); }
"""


def source():
    sat = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    def cut(first, last):
        a = sat.index(first)
        return sat[a:sat.index(last, a) + len(last)]
    frost = cut("static const float SAT_FROST_CS_C", "\n") + cut("static bool satFrostLifts()\n", "\n}\n") + \
        cut("static float satFrostLiftCS(float own)\n", "\n}\n") + \
        (cut("static float satAskedCS()\n", "\n}\n") if "static float satAskedCS()\n" in sat else "")   # TASK-3945
    hook = "void satOnBoilerCsWrite(" in sat
    write = cut("static unsigned long _sat_syncMismatchSince", "\n}\n") + \
        cut("void satOnBoilerCsWrite(", "\n}\n") if hook else ""
    check = cut("static void satCheckSetpointSync()\n", "\n}\n")
    a = sat.index("  {\n", sat.index("  // Sync binary sensors"))
    publish = "static void syncPublish() {\n" + sat[a:sat.index("static unsigned long syncModulationMismatchSince", a)] + "}\n}\n"
    pre = ot.PRE.replace("float f88() const { return 0; }", "float f88() const { return (int16_t)((valueHB << 8) | valueLB) / 256.0f; }")
    assert pre != ot.PRE
    head = "#define SAT_CS_WRITE\nvoid satOnBoilerCsWrite(bool, bool, float);\n" if hook else ""
    tail = "void satOnBoilerCsWrite(bool w, bool a, float v) { sample::satOnBoilerCsWrite(w, a, v); }\n" if hook else ""
    return (head + pre + SAT_STATE + frost + write + check + publish + "}\n" + tail
            + ot.region(ot.CORE.read_text(encoding="utf-8")) + MAIN)


def frame(src, word, msg_type=None, msg_id=1):
    kind = msg_type if msg_type is not None else {"T": 1, "R": 1, "B": 5, "A": 5}[src]
    msg = kind << 28 | msg_id << 16 | word
    return "%s%08X" % (src, msg | (bin(msg).count("1") & 1) << 31)


def line(ms, src, word, msg_type=None, local=0, msg_id=1):
    return ms, "line %d %s %d" % (ms, frame(src, word, msg_type, msg_id), local)


def f88(value):
    return int(value * 256)


def rounds(count, answer, written=None):
    """SAT changes its setpoint 2 s before every control tick; 20 s later the gateway writes it to the boiler."""
    out = []
    for i in range(count):
        goal = 60.0 - 3 * i
        t = 10000 + 30000 * i
        out += [(t, "goal %.1f" % goal), (t + 2000, "tick %d" % (t + 2000))]
        out.append(line(t + 20000, "R", f88(written if written is not None else goal)))
        out += answer(t + 20150)
        out.append(line(t + 21000, "R", 0, 0, msg_id=25))   # the next frame on the bus
    return out


def confirmed(ms):
    return [line(ms, "B", 0)]        # a boiler need not repeat the value


class SetpointWarning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cpp = Path(tmp.name) / "warning.cpp"
        cpp.write_text(source(), encoding="utf-8")
        cls.exe = ot.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def run_events(self, events):
        """Per control tick two digits: sat/setpoint_mismatch and sat/setpoint_sync."""
        text = "\n".join(e[1] for e in sorted(events, key=lambda e: e[0]))   # stable: same time keeps the order
        return subprocess.run([str(self.exe)], input=text + "\n", capture_output=True, text=True, check=True).stdout.split()

    def test_recording_of_a_pic(self):
        base = 100000
        for lag in range(0, 1001, 100):
            events = [(base + t, "goal %.1f" % v) if k == "CS" else line(base + t, k, v) for t, k, v in RECORDING]
            ticks = [base + FIRST_TICK - lag + 30000 * i for i in range(3)]
            events += [(t, "tick %d" % t) for t in ticks]
            self.assertEqual(self.run_events(events), ["00"] * 3, "ticks %d ms before the CH repeat" % lag)
            silent = [e for e in events if " B" not in e[1]]   # the same, but the boiler never answers
            self.assertEqual(self.run_events(silent), ["00", "00", "11"])

    def test_setpoint_that_changes_before_every_tick(self):
        # On an OTGW32 there is no T or A line around the gateway's own write.
        self.assertEqual(self.run_events(rounds(8, confirmed)), ["00"] * 8)

    def test_warning_still_comes_after_the_same_time(self):
        late = ["00", "00", "11", "11", "11"]
        cases = {
            "no answer": rounds(5, lambda t: []),
            "refused": rounds(5, lambda t: [line(t, "B", 0, 7)]),
            "data invalid": rounds(5, lambda t: [line(t, "B", 0, 6)]),
            "an answer of the gateway itself": rounds(5, lambda t: [line(t, "B", 0, local=1)]),
            "another value was written": rounds(5, confirmed, written=20.0),
            "an answer without a write": [e for e in rounds(5, confirmed) if " R" not in e[1] or "R0019" in e[1] or "R8019" in e[1]],
        }
        for name, events in cases.items():
            with self.subTest(name):
                self.assertEqual(self.run_events(events), late)

    def test_answer_to_an_older_write_is_used_once(self):
        # One confirmed write. Then another value on the bus that is no write, and an answer that belongs to no write we saw.
        events = [(1000, "goal 50"), line(2000, "R", f88(50)), line(2100, "B", 0), line(3000, "R", f88(20), 0), line(3100, "B", 0),
                  line(3500, "R", 0, 0, msg_id=25), (10000, "tick 10000"), (40000, "tick 40000"),
                  line(60000, "B", 0), line(61000, "R", 0, 0, msg_id=25), (70000, "tick 70000")]
        self.assertEqual(self.run_events(events), ["00", "00", "11"])

    def test_pause_of_sat(self):
        events = [(1000, "goal 50"), (2000, "tick 2000"),
                  (3000, "goal 0"), (3000, "active 0"), (600000, "active 1"),   # satDisable() sets 0, no tick runs, SAT resumes
                  (602000, "tick 602000"), (602001, "goal 50"),
                  (632000, "tick 632000"), (662000, "tick 662000"), (692000, "tick 692000")]
        self.assertEqual(self.run_events(events), ["00", "00", "00", "00", "11"])

    def test_frost_guard(self):
        # SAT asks 10 C, the frost guard lifts it to 30 C, and the bus carries 30 C: nothing is wrong.
        events = [(1000, "goal 10"), (1000, "frost"), line(2000, "R", f88(30)), line(2100, "R", 0, 0, msg_id=25)]
        events += [(t, "tick %d" % t) for t in range(10000, 130000, 30000)]
        self.assertEqual(self.run_events(events), ["00"] * 4)

    def test_confirmed_setpoint_of_the_frost_guard(self):
        # Every tick sees another value on the bus, but in between the boiler confirmed the 30 C of the frost guard.
        events = [(1000, "goal 10"), (1000, "frost")]
        for t in range(10000, 160000, 30000):
            events += [line(t, "R", f88(45)), line(t + 500, "R", 0, 0, msg_id=25), (t + 1000, "tick %d" % (t + 1000)),
                       line(t + 15000, "R", f88(30)), line(t + 15100, "B", 0), line(t + 16000, "R", 0, 0, msg_id=25)]
        self.assertEqual(self.run_events(events), ["00"] * 5)


if __name__ == "__main__":
    unittest.main()
