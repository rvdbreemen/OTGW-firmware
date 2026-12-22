#!/usr/bin/env python3
"""TASK-3424 AC2 (register entries 656 and 658, ADR-344): a boiler fault while BOTH hand-back flags stand, no thermostat, room at 5 C.

The defect (since e3e94c1fb): the fault branch of the outside-temperature gate in satRestartStep() cleared only bOutsideTempMissing and returned
before the flow gate. bFlowTempMissing stayed true, so the frost guard still saw a hand-back and sent CS=30.0 between the CS=10 of the fault stop.
Two ways to get there:
  quiet restart  no valid saved state, a boiler that never answers MsgID 25, an outside temperature that comes only after the 360 s flow grace and
                 goes missing again: the quiet hand-back makes no satDisable() call, which would have cleared the flow flag;
  same pass      a normal flow hand-back stands, and the outside temperature goes missing in the same pass in which the fault bit is first seen.
One flag alone (outside, flow) is FaultDuringTheHandBackOutranksTheGuard in tests/test_sat_frost_flow_handback_3336.py; its check is used here.

REAL CODE: the whole SAT control loop with the driver of that file; the driver commands `gates` (both flags and the flow hand-back counter) and
`wxfault` (outside temperature gone and fault bit set before one pass) are added here by text patch. src/ is never written.
RED PROOF: the source before the fix (OTGW_SAT_INO points at a copy, or the mutant below, which takes the fix line out).
NOT COVERED: a real boiler or PIC, OT-Direct, a BLE room source.
Run: python tests/test_sat_fault_frost_3424.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_flow_resume_3036 as T  # noqa: E402
import test_sat_frost_flow_handback_3336 as F  # noqa: E402  (driver, scenarios, check)
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

FIX = "    if (OTcurrentSystemState.SlaveStatus & 0x01) state.sat.bFlowTempMissing = false;"
NO_FIX = (FIX, "")
GUARD_ON = (F.GLUE_NEW, F.GLUE_NEW[:-1] + " || (OTcurrentSystemState.SlaveStatus & 0x01),")   # the guard acts on top of a working fault stop

BOTH = ["noweather 1", "outside 12", "extroom 5", "mute25 1", "run 400000", "noweather 0", "runfor 20000", "noweather 1", "runfor 60000"]
START = ["froststate", "gates", "mark fault_on", "fault 1"]
STOP = ["froststate", "gates", "mark fault_off", "fault 0", "runfor 60000", "froststate", "gates", "mark end"]
SC = {
    "both": BOTH + START + ["runfor 90000"] + STOP + ["noweather 0", "runfor 30000", "gates", "mark outside_back"],
    "outside_back": BOTH + START + ["runfor 60000", "noweather 0", "runfor 60000"] + STOP,
    "flow_back": BOTH + START + ["runfor 60000", "mute25 0", "runfor 60000"] + STOP,
    "same_pass": ["outside 12", "extroom 5", "run 100000", "mute25 1", "runfor 150000", "froststate", "gates", "mark fault_on", "wxfault", "runfor 90000"] + STOP,
}
_exe = {}


def driver():
    d = F.driver()
    old = "| (g_fault ? 0x01 : 0);\n"
    assert d.count(old) == 1
    d = d.replace(old, old + '  { static bool was = false; if (g_fault && !was) ev("FAULTBIT", "status frame"); was = g_fault; }\n')
    old = "    else return 2;"
    assert d.count(old) == 1
    return d.replace(old, (
        '    else if (!strcmp(cmd, "gates")) ev("GATES", "out=%d flow=%d hb=%lu", (int)state.sat.bOutsideTempMissing, (int)state.sat.bFlowTempMissing, '
        '(unsigned long)state.sat.iFlowHandBacks);\n'
        '    else if (!strcmp(cmd, "wxfault")) { g_noWeather = true; g_fault = true; OTcurrentSystemState.SlaveStatus |= 0x01; ev("FAULTBIT", "same pass"); }\n') + old)


def exe(name="base", edits=()):
    if name not in _exe:
        P.driver = driver
        try:
            _exe[name] = P.build("faultfrost3424_" + name, edits)
        finally:
            P.driver = T._BASE_DRIVER
    return _exe[name]


def run(key, name="base", edits=()):
    return L.Run(exe(name, edits), SC[key], env=F.ENV if key == "same_pass" else {})


def gates(r):
    return [x for _, x in r.kind("GATES")]


def hb(line):
    return int(line.split("hb=")[1])


def check_stop(tc, r, before):
    """While the bit is set only the fault stop is on the wire, and the guard is off."""
    on, off = r.mark("fault_on"), r.mark("fault_off")
    fr = [x for _, x in r.kind("FROST")]
    for x in before + ["active=1"]:
        tc.assertIn(x, fr[0], "setup before the fault")
    bit = r.kind("FAULTBIT")[0][0]   # SAT knows the fault from here on: every command that leaves the queue counts, the passes before the first tick too
    tc.assertLess(bit - on, 1500)
    stop = [t for t, v in F.cs_values(r, on, off) if v == 10.0]
    tc.assertTrue(stop and stop[0] - on < 35000, "no fault stop CS=10 within one control interval: %r" % r.tx(on, off))
    tc.assertEqual([v for _, v in F.cs_values(r, bit, off) if v != 10.0], [], "another CS than 10 while the fault bit was set: %r" % r.tx(on, off))
    for a in range(stop[0], off - 30000, 30000):   # one guard period (30 s) at a time
        tc.assertIn(10.0, [v for _, v in F.cs_values(r, a, a + 31000)], "no CS=10 in a guard period: %r" % r.tx(on, off))
    tc.assertEqual({x for _, x in r.tx(bit, off, "CH=")}, {"CH=0"}, "another CH than 0 while the fault bit was set")
    tc.assertIn("active=0", fr[1], "the guard is still active in the fault")
    tc.assertIn("out=0 flow=0", gates(r)[1], "a hand-back flag stands during the fault stop")


def check_one_hand_back(tc, r, a, b):
    sent = r.tx(a, b)
    tc.assertEqual([len([1 for _, v in F.cs_values(r, a, b) if v == 0.0]), [x for _, x in sent].count("MM=T")], [1, 1], "not exactly one hand-back: %r" % sent)
    zero = [t for t, v in F.cs_values(r, a, b) if v == 0.0][0]
    tc.assertIn(30.0, [v for t, v in F.cs_values(r, a, b) if t > zero], "the frost guard did not act again after the hand-back: %r" % sent)


def check_both(tc, r):
    check_stop(tc, r, ["outMissing=1", "flowMissing=1"])
    check_one_hand_back(tc, r, r.mark("fault_off"), r.mark("end"))
    g = gates(r)
    tc.assertIn("out=1 flow=0", g[2])
    tc.assertEqual(hb(g[2]), hb(g[0]), "the outside hand-back was counted as a flow hand-back: %r" % g)
    check_one_hand_back(tc, r, r.mark("end"), r.mark("outside_back"))   # the outside temperature is back, the flow is not: now the flow hand-back
    tc.assertIn("out=0 flow=1", g[3])
    tc.assertEqual(hb(g[3]), hb(g[0]) + 1, "the flow hand-back after the fault is not counted exactly once: %r" % g)


def check_outside_back(tc, r):
    check_stop(tc, r, ["outMissing=1", "flowMissing=1"])
    check_one_hand_back(tc, r, r.mark("fault_off"), r.mark("end"))
    g = gates(r)
    tc.assertIn("out=0 flow=1", g[2])
    tc.assertEqual(hb(g[2]), hb(g[0]) + 1, "the flow hand-back after the fault is not counted exactly once: %r" % g)


def check_flow_back(tc, r):
    check_stop(tc, r, ["outMissing=1", "flowMissing=1"])
    check_one_hand_back(tc, r, r.mark("fault_off"), r.mark("end"))
    g = gates(r)
    tc.assertIn("out=1 flow=0", g[2])
    tc.assertEqual(hb(g[2]), hb(g[0]), "a flow hand-back was counted although the flow is back: %r" % g)


def check_same_pass(tc, r):
    check_stop(tc, r, ["outMissing=0", "flowMissing=1"])
    check_one_hand_back(tc, r, r.mark("fault_off"), r.mark("end"))
    tc.assertIn("out=1 flow=0", gates(r)[2])


CHECK = {"both": check_both, "outside_back": check_outside_back, "flow_back": check_flow_back, "same_pass": check_same_pass}


class RealCode(unittest.TestCase):
    def test_both_flags_then_both_hand_backs_return(self):
        check_both(self, run("both"))

    def test_outside_back_during_the_fault_flow_still_missing(self):
        check_outside_back(self, run("outside_back"))

    def test_flow_back_during_the_fault_outside_still_missing(self):
        check_flow_back(self, run("flow_back"))

    def test_outside_lost_in_the_pass_that_first_sees_the_fault(self):
        check_same_pass(self, run("same_pass"))


class MutantsGoRed(unittest.TestCase):
    def test_outside_gate_without_the_fix(self):
        for key, ck in CHECK.items():
            with self.subTest(key), self.assertRaises(AssertionError) as cm:
                ck(self, run(key, "nofix", (NO_FIX,)))
            # same pass: the guard's CS=30.0 replaces the waiting CS=10 in the command queue every time, so CS=10 never goes out
            self.assertIn("no fault stop CS=10" if key == "same_pass" else "another CS than 10 while the fault bit was set", str(cm.exception), key)

    def test_flow_gate_without_its_fault_branch(self):
        r = L.Run(exe("flowoff", (F.FLOW_OFF,)), F.SC_FAULT_FLOW, env=F.ENV)
        with self.assertRaises(AssertionError) as cm:
            F.check_fault_outranks_the_guard(self, r, "flowMissing")
        self.assertIn("no fault stop CS=10", str(cm.exception))

    def test_guard_on_top_of_a_working_stop(self):
        with self.assertRaises(AssertionError) as cm:
            check_both(self, run("both", "guardon", (GUARD_ON,)))
        self.assertIn("another CS than 10 while the fault bit was set", str(cm.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
