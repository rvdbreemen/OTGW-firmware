#!/usr/bin/env python3
"""TASK-3584 (2.x port of 1.x TASK-3444, GH #715 A): no own PR= queries while a port-25238 client is connected.

Structural check on the real OTGW-Core.ino: each sender of the firmware's own periodic PR= queries
(queryOTGWgatewaymode -> PR=M, queryNextPICsetting -> settings cycle, pollPicTempSensor -> PR=E) returns
through otgwStreamClientHoldsPIC() before it queues a command, and the settings cycle index is not advanced
while held. This proves the guard is wired in, not that pyotgw stays quiet: that is the bench check
(a pyotgw client against a PIC unit, no "Unknown message in command queue").
Run: python tests/test_pr_polling_stream_guard.py
"""
import unittest
from pathlib import Path

CORE = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "OTGW-Core.ino"


def body(text, signature):
    i = text.index(signature)
    j = text.index("\n}\n", i)
    return text[i:j]


class StreamGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = CORE.read_text(encoding="utf-8")

    def test_guard_reads_connected_clients_of_the_enabled_port(self):
        g = body(self.src, "static bool otgwStreamClientHoldsPIC()")
        self.assertIn("OTGWstream.connectedCount() > 0", g)
        self.assertIn("settings.mqtt.bLegacyPort25238Enabled", g)

    def _guard_before(self, signature, queue_call):
        fn = body(self.src, signature)
        self.assertIn("otgwStreamClientHoldsPIC()", fn, signature)
        self.assertLess(fn.index("otgwStreamClientHoldsPIC()"), fn.index(queue_call), signature)
        return fn

    def test_pr_m_poll(self):
        fn = self._guard_before("void queryOTGWgatewaymode(){", 'addCommandToQueue("PR=M"')
        # The first query (mode unknown) still runs: the guard is conditioned on a known mode.
        self.assertIn("bGatewayModeKnown && otgwStreamClientHoldsPIC()", fn)

    def test_settings_cycle_keeps_index(self):
        fn = self._guard_before("bool queryNextPICsetting() {", "addCommandToQueue(cmd")
        self.assertLess(fn.index("otgwStreamClientHoldsPIC()"), fn.index("picSettingsQueryIdx++"))

    def test_pr_e_poll_before_due(self):
        fn = self._guard_before("void pollPicTempSensor()\n{", 'addCommandToQueue("PR=E"')
        self.assertLess(fn.index("otgwStreamClientHoldsPIC()"), fn.index("DUE(timerPicTempSensor)"))

    def test_the_return_water_poll_is_not_paused(self):
        # The maintainer's decision of 2026-12-19 (TASK-3584): SAT needs this value, so PR=D and PR=E go on with a client connected.
        self.assertNotIn("otgwStreamClientHoldsPIC()", body(self.src, "void pollPicReturnSensor()\n{"))


if __name__ == "__main__":
    unittest.main()
