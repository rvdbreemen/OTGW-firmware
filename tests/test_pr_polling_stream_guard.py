#!/usr/bin/env python3
"""TASK-3444 (1.x, GH #715): no own PR= queries while a port-25238 client is connected.

Structural check on the real OTGW-Core.ino: each of the three senders of the firmware's own PR= queries
(queryOTGWgatewaymode -> PR=M, queryNextPICsetting -> settings cycle, pollPicTempSensor -> PR=E) returns
through otgwStreamClientHoldsPIC() before it queues a command, and the cycle index is not advanced while
held. This proves the guard is wired in, not that pyotgw stays quiet: that part is the bench check
(pyotgw client against a unit, 0x "Unknown message in command queue").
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

    def test_guard_reads_connected_clients(self):
        g = body(self.src, "static bool otgwStreamClientHoldsPIC()")
        self.assertIn("OTGWstream.connectedCount() > 0", g)

    def _guard_before(self, signature, queue_call):
        fn = body(self.src, signature)
        self.assertIn("otgwStreamClientHoldsPIC()", fn, signature)
        self.assertLess(fn.index("otgwStreamClientHoldsPIC()"), fn.index(queue_call), signature)
        return fn

    def test_pr_m_poll(self):
        self._guard_before("void queryOTGWgatewaymode(){", 'addOTWGcmdtoqueue("PR=M"')

    def test_settings_cycle_keeps_index(self):
        fn = self._guard_before("void queryNextPICsetting() {", "addOTWGcmdtoqueue(cmd")
        self.assertLess(fn.index("otgwStreamClientHoldsPIC()"), fn.index("picSettingsQueryIdx++"))

    def test_pr_e_poll_before_due(self):
        fn = self._guard_before("void pollPicTempSensor() {", 'addOTWGcmdtoqueue("PR=E"')
        self.assertLess(fn.index("otgwStreamClientHoldsPIC()"), fn.index("DUE(timerPicTempSensor)"))


if __name__ == "__main__":
    unittest.main()
