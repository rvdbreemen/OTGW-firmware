#!/usr/bin/env python3
"""Flip review S9: AceTime (timezoneManager) is not thread safe, so the date marker is computed only on the loop task. Wiring test on the real
RemoteTelemetryDevice.h: remoteTelemetryTask() never calls remoteTelemetryEvDateIfNew(); remoteTelemetryLoop() does; the session marker only sets
remoteTelemetryDateForce. Red on the old source (the task called it)."""
import re, unittest
from pathlib import Path
SRC = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")


def fn(src, sig):
    i = src.index(sig)
    return src[i:src.index("\n}\n", i)]


class AceTimeLoopOnly(unittest.TestCase):
    def test_only_the_loop_task_touches_the_timezone(self):
        self.assertNotIn("remoteTelemetryEvDateIfNew(", fn(SRC, "static void remoteTelemetryTask(void *) {"))
        self.assertIn("remoteTelemetryEvDateIfNew(", fn(SRC, "void remoteTelemetryLoop() {"))
        self.assertNotIn("remoteTelemetryEvDateIfNew(", fn(SRC, "void remoteTelemetryEvSession("))
        self.assertIn("remoteTelemetryDateForce = true;", fn(SRC, "void remoteTelemetryEvSession("))

    def test_old_source_is_caught(self):
        old = SRC.replace("static void remoteTelemetryTask(void *) {\n", "static void remoteTelemetryTask(void *) {\n  remoteTelemetryEvDateIfNew(false);\n", 2)
        self.assertIn("remoteTelemetryEvDateIfNew(", fn(old, "static void remoteTelemetryTask(void *) {"))

    # Second read: the loop calls the marker on every pass; the timezone conversion may run once a second at most (a forced marker still runs at once).
    def test_the_date_check_is_throttled_before_the_conversion(self):
        body = fn(SRC, "static void remoteTelemetryEvDateIfNew(bool force) {")
        self.assertIn("millis() - lastCheckMs < 1000u", body)
        self.assertLess(body.index("lastCheckMs < 1000u"), body.index("ZonedDateTime::forUnixSeconds64"))
        self.assertLess(body.index("lastCheckMs < 1000u"), body.index("createForZoneName"))
        self.assertIn("!force &&", body[body.index("lastCheckMs <") - 60: body.index("lastCheckMs <") + 5])

    def test_old_unthrottled_source_is_caught(self):
        old = SRC.replace("  if (!force && lastCheckMs && millis() - lastCheckMs < 1000u) return;\n", "")
        self.assertNotIn("lastCheckMs < 1000u", fn(old, "static void remoteTelemetryEvDateIfNew(bool force) {"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
