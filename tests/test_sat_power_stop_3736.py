#!/usr/bin/env python3
"""TASK-3736: sat/power reads 0 once SAT stops controlling (switched off, handed back, boiler reply lost), instead of keeping its last value.

REAL CODE: the sat_loop harness compiles the real SATcontrol.ino whole; satControlLoop(), its gates, satDisable(), satPublishMQTT() and
satPublishCoreState() run. Reuses the recorder of test_sat_static_echo_3129.py. STUBBED: the float publish helper prints every sat/power
call with its value and marks the shadow as sent, as the real helper does after a send. Not modelled: the outbox, the epoch, the heartbeat.

OTGW_SAT_INO points at another SATcontrol.ino, e.g. the one from before TASK-3736: the three stop cases fail on it.
Run: python tests/test_sat_power_stop_3736.py
"""
import os
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_static_echo_3129 as E  # noqa: E402

_ORIG = E.patched_program


def patched_program(overrides=None):
    src = _ORIG(overrides)
    old = "float v_, SATShadowF&, float, uint8_t, bool r_) { g_mqttPublishes++;"
    assert src.count(old) == 1
    cmd = '    else if (!strcmp(cmd, "stale"))'
    assert src.count(cmd) == 1
    src = src.replace(cmd, '    else if (!strcmp(cmd, "enabled")) settings.sat.bEnabled = atoi(a) != 0;\n' + cmd)   # the SATenabled setting
    return src.replace(old, "float v_, SATShadowF& s_, float, uint8_t, bool r_) { g_mqttPublishes++; s_.valid = true;")


def power_rows(script):
    """[(value, after the MARK?)] of every sat/power publish; the script says `reconnect` to set the MARK."""
    E.patched_program = patched_program
    alt = os.environ.get("OTGW_SAT_INO")
    try:
        exe = E.build("power3736", {"SATcontrol.ino": Path(alt).read_text(encoding="utf-8")} if alt else None)
    finally:
        E.patched_program = _ORIG
    _, out, _ = E.pubs(exe, script)
    rows, after = [], False
    for l in out.splitlines():
        after = after or l.endswith(" MARK reconnect")
        m = re.match(r"PUB sat/power (\d) (\S+)", l)
        if m:
            rows.append((float(m.group(2)), after))
    return rows, out


class PowerAfterStop(unittest.TestCase):
    def stop_case(self, stop):
        rows, out = power_rows(["run 400000", "reconnect", stop, "run 700000", "snap end"])
        before = [v for v, a in rows if not a]
        after = [v for v, a in rows if a]
        self.assertTrue(before and max(before) > 0.5, "the boiler never burned before the stop: the case proves nothing")
        self.assertIn("bActive=0", out)
        self.assertTrue(after, "no sat/power after the stop: the broker keeps %.2f kW" % before[-1])
        self.assertEqual(after[-1], 0.0)

    def test_switched_off(self):
        self.stop_case("enabled 0")

    def test_outside_temperature_lost(self):
        self.stop_case("stale 1")

    def test_boiler_reply_lost(self):
        self.stop_case("link 0")

    def test_sat_that_never_ran_publishes_no_power(self):
        rows, _ = power_rows(["stale 1", "run 150000", "snap end"])
        self.assertEqual(rows, [])

    def test_a_controlling_sat_keeps_its_power(self):
        rows, _ = power_rows(["run 400000", "reconnect", "run 700000", "snap end"])
        self.assertGreater(max(v for v, a in rows if a), 0.5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
