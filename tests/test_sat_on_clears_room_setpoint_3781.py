#!/usr/bin/env python3
"""TASK-3781 (Robert, 2026-12-26): when SAT is switched on it clears a room setpoint from outside (BS= or MQTT otgw32/room_setpoint) with BS=0.

REAL CODE: the SAT control loop and the command queue of tests/test_sat_loop_integration.py. Added by text patch: the driver commands `saton`
and `satoff`. What BS=0 does with both kinds of value on OT-Direct is tested in tests/test_otd_tt_pic_parity.py (cases B1 and B2); on the PIC
SetFakeSetpoint in gateway.asm clears it at 0.
Red on the code before: SAT never sends BS=0.
NOT COVERED: a real PIC or boiler. OpenTherm has no message to take a value back: the boiler may keep the last one.
Run: python tests/test_sat_on_clears_room_setpoint_3781.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

_BASE = P.driver


def driver():
    d = _BASE()
    old = "    else return 2;"
    assert d.count(old) == 1
    return d.replace(old, '    else if (!strcmp(cmd, "saton")) settings.sat.bEnabled = true;\n' + old)


class SatOnClearsTheRoomSetpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.driver = driver
        try:
            cls.exe = P.build("room3781")
        finally:
            P.driver = _BASE

    def bs(self, *script):
        r = L.Run(self.exe, script)
        return r, r.tx(0, 10 ** 12, "BS=")

    def test_once_each_time_sat_is_switched_on(self):
        r, bs = self.bs("satoff 1", "run 100000", "user BS=19", "run 110000", "mark on", "saton 1", "run 400000", "satoff 1", "run 410000", "user BS=18",
                        "run 420000", "mark again", "saton 1", "run 700000")
        self.assertEqual([x for _, x in bs], ["BS=19", "BS=0", "BS=18", "BS=0"])
        self.assertLessEqual(bs[1][0] - r.mark("on"), 1000)
        self.assertLessEqual(bs[3][0] - r.mark("again"), 1000)

    def test_after_a_restart_with_sat_on_once_and_not_in_the_silence(self):     # normally not needed: the PIC is reset at start
        _, bs = self.bs("run 600000")
        self.assertEqual([x for _, x in bs], ["BS=0"])
        self.assertGreaterEqual(bs[0][0], 60000)
        self.assertLessEqual(bs[0][0], 61000)

    def test_with_sat_off_nothing(self):                                       # green on both
        self.assertEqual(self.bs("satoff 1", "run 300000")[1], [])

    def test_a_full_queue_only_delays_it(self):
        r, bs = self.bs("satoff 1", "run 100000", "fill 40", "saton 1", "run 200000")
        self.assertTrue([x for _, x in r.kind("ENQ") if x.startswith("BS=0 Dropped")], "setup: the queue was not full")
        self.assertEqual([x for _, x in bs], ["BS=0"])


if __name__ == "__main__":
    unittest.main()
