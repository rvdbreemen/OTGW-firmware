#!/usr/bin/env python3
"""TASK-3194 (ADR-302 decision 8): a port 25238 bridge line never enters the command queue or sendPICSerial().

Read result (OTGW-Core.ino at origin/dev d489430fb+): addCommandToQueue()/sendPICSerial() are the only places that record a command
as EV_PIC_CMD or print the queued text (cmdqueue[].cmd). The Classic bridge in handlePICSerial() hands the bytes to enqueuePICTx()
and never to those two, so a bridge command cannot be recorded as EV_PIC_CMD there. On OT-Direct the bridge line goes through
sendPICSerial() but carries the otdBridgeLine flag (test_otd_ring_bridge_flag_3135.py). This test pins the Classic half: inside
handlePICSerial() no call to addCommandToQueue( or sendPICSerial( takes the line buffers sWrite/sRaw as its text. A change that
queues the bridge text (to let the queue retry, say) turns it red.
Old-vs-fix style: OTGW_CORE_INO=<patched copy> python tests/test_bridge_line_never_queued_3194.py
Run: python tests/test_bridge_line_never_queued_3194.py
"""
import os
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = Path(os.environ.get("OTGW_CORE_INO", HERE.parent / "src" / "OTGW-firmware" / "OTGW-Core.ino"))


def handle_pic_serial():
    t = CORE.read_text(encoding="utf-8").replace("\r\n", "\n")
    a = t.index("\nvoid handlePICSerial()")
    b = t.index("// END of handlePICSerial", a)
    return t[a:b]


class BridgeLineNotQueued(unittest.TestCase):
    def test_function_found_and_sends_bytes_through_the_tx_queue(self):
        body = handle_pic_serial()
        self.assertIn("enqueuePICTx(sRaw, rawLen)", body)   # the verbatim path (ADR-177)

    def test_no_queue_or_sendpicserial_call_takes_the_bridge_buffers(self):
        body = handle_pic_serial()
        bad = [m.group(0) for m in re.finditer(r"\b(addCommandToQueue|sendPICSerial)\s*\(([^;]*)\)\s*;", body)
               if re.search(r"\b(sWrite|sRaw)\b", m.group(2))]
        self.assertEqual(bad, [], "a bridge line buffer is handed to the command queue / sendPICSerial")

    def test_the_bridge_handler_has_no_queue_call_at_all(self):
        # The readout trigger (triggerReadoutForSettingsCmd) derives its own PR= text inside another function; the handler itself
        # calls neither. Pin that so a new caller is noticed.
        body = handle_pic_serial()
        calls = sorted(set(re.findall(r"\b(addCommandToQueue|sendPICSerial)\s*\(", body)))
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
