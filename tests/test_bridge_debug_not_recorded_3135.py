#!/usr/bin/env python3
"""TASK-3135 (architect review of the telemetry flip, Must M4): bridge command text must not enter the telemetry stream.

ADR-302 decision 8: port 25238 bridge traffic is not recorded, in either direction (remoteTelemetryEvBridge() is a no-op).
But handlePICSerial()'s two debug lines "Net2Ser: Sending to OTGW: [%s]" and "Net2Ser blocked by simulation mode: [%s]" print the
command, and OTDebugTf() records under DEBUG_GATED() whenever the otmsg log flag is in the telemetry mask (the default mask is every
flag), also when the OT debug switch is off. satNoteExternalRefused() prints the refused command the same way.

The fix brackets each such call with remoteTelemetryMute(true) / remoteTelemetryMute(false) (HAS_REMOTE_TELEMETRY), which makes the
calling task's debug lines skip the recorder (RemoteTelemetryDevice.h, remoteTelemetryMuted(): tee, rec-only and flush paths).

Source-level wiring test on the real OTGW-Core.ino (the function needs the whole firmware): every debug call that prints the bridge
line buffer sWrite, and the call to satNoteExternalRefused(), is directly preceded by remoteTelemetryMute(true) and directly followed
by remoteTelemetryMute(false), each inside #if HAS_REMOTE_TELEMETRY; and the mute is never left on (equal counts of true and false).
OTGW_CORE_INO points at an older copy for the red run.
Run: python tests/test_bridge_debug_not_recorded_3135.py
"""
import os
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = Path(os.environ.get("OTGW_CORE_INO", HERE.parent / "src" / "OTGW-firmware" / "OTGW-Core.ino"))


def lines():
    return CORE.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")


def prev_code(L, i):
    j = i - 1
    while j >= 0 and (L[j].strip() == "" or L[j].lstrip().startswith("//")):
        j -= 1
    return j


def next_code(L, i):
    j = i + 1
    while j < len(L) and (L[j].strip() == "" or L[j].lstrip().startswith("//")):
        j += 1
    return j


class BridgeDebugMuted(unittest.TestCase):
    def check_bracketed(self, L, i, what):
        p = prev_code(L, i)
        self.assertEqual(L[p].strip(), "#endif", f"{what}: line {i + 1} not preceded by the mute block")
        q = prev_code(L, p)
        self.assertIn("remoteTelemetryMute(true)", L[q], f"{what}: line {i + 1} is not preceded by remoteTelemetryMute(true)")
        self.assertEqual(L[prev_code(L, q)].strip(), "#if HAS_REMOTE_TELEMETRY")
        n = next_code(L, i)
        self.assertEqual(L[n].strip(), "#if HAS_REMOTE_TELEMETRY", f"{what}: line {i + 1} not followed by the unmute block")
        self.assertIn("remoteTelemetryMute(false)", L[next_code(L, n)], f"{what}: line {i + 1} not followed by remoteTelemetryMute(false)")

    def test_every_debug_line_with_the_bridge_command_is_muted(self):
        L = lines()
        hits = [i for i, l in enumerate(L) if re.search(r"\b(OT)?Debug[A-Za-z]*\(", l) and "sWrite" in l and not l.lstrip().startswith("//")]
        self.assertGreaterEqual(len(hits), 2, "expected the Sending and the simulation-blocked debug lines")
        for i in hits:
            if "Removing" in L[i]:
                continue   # prints a queued command (cmdqueue), not the bridge line
            self.check_bracketed(L, i, "debug line")

    def test_refused_command_log_is_muted(self):
        L = lines()
        hits = [i for i, l in enumerate(L) if "satNoteExternalRefused(sWrite" in l]
        self.assertEqual(len(hits), 1)
        self.check_bracketed(L, hits[0], "satNoteExternalRefused")

    def test_mute_is_never_left_on(self):
        s = "\n".join(lines())
        on = len(re.findall(r"remoteTelemetryMute\(true\)", s))
        off = len(re.findall(r"remoteTelemetryMute\(false\)", s))
        self.assertEqual(on, off, f"mute(true) x{on} but mute(false) x{off}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
