#!/usr/bin/env python3
"""TASK-3871: the fixed 45 C setpoint "after 2 hours without a room temperature" is gone from the SAT control loop.

SAT can take over when MQTT is lost (satMqttFallbackStep()). The loop had a branch for that case: 2 hours after the last known room
temperature it sent CS=45. satUpdateThermalLearning() renews the time of that last known temperature on every pass with a room temperature
between -10 and 50 C, the estimate included, and without a room temperature the branch did not run at all. So it was only reached with a room
temperature of exactly -10.0 or exactly 50.0 C for 2 hours: the branch counted those two values as valid, the stamp does not.

REAL CODE: what tests/test_sat_loop_integration.py compiles (SATcontrol.ino, SATcycles.ino, SATpid.ino whole). The takeover runs through the
real detection: SAT off, the takeover setting on, MQTT lost for 5 minutes. src/ is never written.
  OTGW_SATCONTROL_INO=<file>   test another copy of SATcontrol.ino. A copy that still has the branch reports every time it is reached.

Run: python tests/test_sat_no_safe_setpoint_branch_3871.py
"""
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_loop_integration as I  # noqa: E402

HOUR = 3600000
MARK = "_sat_thermalSafeActive = true;"
NAMES = r"SAT_THERMAL_SAFE_FLOW|SAT_THERMAL_MAX_EST_MS|satThermalSafeSetpoint|_sat_thermalSafeActive"
_TMP = tempfile.TemporaryDirectory()
_EXE = {}


def build(path=None):
    path = path or os.environ.get("OTGW_SATCONTROL_INO") or str(B.FW / "SATcontrol.ino")
    if path not in _EXE:
        old = "    else return 2;"
        d = B.rd(HERE / "sat_loop_driver.inc")
        assert d.count(old) == 1
        d = d.replace(old, '    else if (!strcmp(cmd, "takeover")) { settings.sat.bEnabled = false; settings.sat.bMqttFallback = true;\n'
                           '      settings.mqtt.bEnable = true; state.mqtt.bConnected = false; state.mqtt.iLastConnectedMs = g_ms; }\n'
                           '    else if (!strcmp(cmd, "sat")) ev("SAT", "%s takeover=%d active=%d src=%c", a, (int)state.sat.bFallbackActive,\n'
                           '      (int)state.sat.bActive, _sat_roomSrc);\n' + old)
        src = B.rd(path).replace(MARK, MARK + ' ev("SAFE45", "reached");')
        w = Path(_TMP.name) / str(len(_EXE))
        w.mkdir()
        (w / "t.cpp").write_text(B.assemble(driver=d, overrides={"SATcontrol.ino": src}), encoding="utf-8")
        rc, out = B.cl_compile(w / "t.cpp", w / "t.exe")
        if rc is None:
            raise unittest.SkipTest("no host C++ compiler found")
        if rc != 0:
            raise RuntimeError("host compile failed:\n" + out[-3000:])
        _EXE[path] = w / "t.exe"
    return _EXE[path]


# 10 minutes with a room of 19 C, MQTT lost, takeover 5 minutes later, then the case for more than 3 hours.
START = ["room 19", "outside 5", "run 600000", "takeover", "run 1200000", "sat before"]
END = ["run %d" % (1200000 + 3 * HOUR + 600000), "sat after"]
CASES = {
    "room temperature stays normal": [],
    "room temperature is lost": ["mutetr 1"],
    "room temperature is out of range": ["room 60"],
    "sensor reports exactly 50.0": ["room 50"],
    "sensor reports exactly -10.0": ["room -10"],
}
EDGE = ("sensor reports exactly 50.0", "sensor reports exactly -10.0")


def play(case, path=None):
    return I.Run(build(path), START + CASES[case] + END)


class NoSafeSetpointBranch(unittest.TestCase):
    def ran(self, case):
        r = play(case)
        for tag, x in ((x.split()[0], x) for _, x in r.kind("SAT")):
            self.assertIn("takeover=1 active=1", x, "%s, %s: SAT had not taken over, the case proves nothing" % (case, tag))
        self.assertEqual(len(r.kind("SAT")), 2)
        return r

    def test_the_cases_that_happen_never_reach_it(self):
        for case in CASES:
            if case not in EDGE:
                with self.subTest(case):
                    self.assertEqual(self.ran(case).kind("SAFE45"), [])

    def test_a_sensor_on_the_edge_is_regulated_on_as_any_other_value(self):
        for case in EDGE:
            with self.subTest(case):
                self.assertEqual(self.ran(case).kind("SAFE45")[:1], [], "SAT sent the fixed 45 C")

    def test_a_room_of_50_degrees_gets_no_heat(self):
        r = self.ran("sensor reports exactly 50.0")
        t = 1200000 + 2 * HOUR + 600000
        self.assertEqual({x for _, x in r.tx(t, prefix="CS=")}, {"CS=10.0"})
        self.assertNotIn("CH=1", {x for _, x in r.tx(t, prefix="CH=")})

    def test_the_names_are_gone_from_the_firmware(self):
        if os.environ.get("OTGW_SATCONTROL_INO"):
            texts = [("SATcontrol.ino", B.rd(os.environ["OTGW_SATCONTROL_INO"]))]
        else:
            texts = [(p.name, B.rd(p)) for p in sorted(B.FW.iterdir()) if p.suffix in (".ino", ".h", ".cpp", ".c")]
        self.assertEqual([n for n, t in texts if re.search(NAMES, t)], [])


if __name__ == "__main__":
    unittest.main()
