#!/usr/bin/env python3
"""Flip review M6 (2026-12-02): Start() forgets what was captured before the consent, like Stop(). Wiring test on the real
RemoteTelemetryDevice.h (the function needs the platform, so it cannot run on the host): remoteTelemetryStart() and remoteTelemetryStop() both call
remoteTelemetryDropCaptured(), which frees the busy slots and restarts the record under the lock. Red on the old source (Start without the call)."""
import re, unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")


def body(src, name):
    m = re.search(r"static void %s\(\) \{\n(.*?)\n\}\n" % name, src, re.S)
    assert m, name
    return m.group(1)


class StartDrops(unittest.TestCase):
    def test_start_and_stop_drop_what_was_captured(self):
        for fn in ("remoteTelemetryStart", "remoteTelemetryStop"):
            self.assertIn("remoteTelemetryDropCaptured();", body(SRC, fn), fn)
        helper = body(SRC, "remoteTelemetryDropCaptured")
        self.assertIn("rtel::stageDiscardAll(remoteTelemetryStage, remoteTelemetryStageCount);", helper)   # ADR-417: a slot in use is only marked
        self.assertIn("remoteTelemetry.begin(", helper)

    def test_old_start_is_caught(self):
        old = SRC.replace("  remoteTelemetryDropCaptured();                           // M6:", "  // M6:")
        self.assertNotIn("remoteTelemetryDropCaptured();", body(old, "remoteTelemetryStart"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
