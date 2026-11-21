#!/usr/bin/env python3
"""TASK-2937 AC #9 (Robert 2026-11-21): the remote telemetry stream carries no IP addresses and no MAC/BSSID.

The masking itself (diagScrubAddrs in localRecording.h) is tested on the real header by
test/host/test_local_recording_redaction.py (cases A1-A6, with mutants). This test checks that the recorder applies it
on every text path into the stream (RemoteTelemetryDevice.h):
  a  a raw debug line is masked before it is stored (remoteTelemetryTeeFlushLocked)
  b  a printf whose output holds an address skips the token path (which stores the arguments as they are) and goes
     the masked raw path
  c  MQTT publishes are masked (MQTT in and REST bodies go through diagRedactBody, which masks too)
  d  setting values go through diagRedactSetting -> diagRedactBody -> diagScrubAddrs
Bench 2026-11-21 (beta.408): the decoded download held ETHipaddress/ETHgateway/ETHsubnet/ETHdns, the MQTT broker IP,
the gateway IP and the AP's BSSID; before this change a, b, c and d fail.
Run: python tests/test_remote_telemetry_no_addresses.py
"""
import re
import unittest
from pathlib import Path

FW = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"


def body(src, start):
    i = src.index(start)
    return src[i:src.index("\n}\n", i)]


class NoAddresses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")
        cls.h = (FW / "localRecording.h").read_text(encoding="utf-8")

    def test_a_raw_debug_line_masked(self):
        f = body(self.dev, "static void remoteTelemetryTeeFlushLocked() {")
        i = f.index("diagScrubAddrs(recTee, recTeeLen, true);")
        self.assertLess(i, f.index("dbgLineRaw("), "masked before it is stored")
        self.assertLess(i, f.index("dbgRaw("))

    def test_b_printf_with_address_takes_the_raw_path(self):
        f = body(self.dev, "void remoteTelemetryPrintf(const char *fmt, va_list ap, const char *printed, size_t printedLen, bool truncated) {")
        self.assertIn("const bool hasAddr = diagScrubAddrs((char *)printed, printedLen, false) > 0;", f)
        self.assertRegex(f, r"if \(!hasAddr && recBolPending && remoteTelemetryInFlash\(fmt\)")
        self.assertIn("remoteTelemetryTeeFlushLocked();", f)

    def test_c_mqtt_publish_masked(self):
        f = body(self.dev, "void remoteTelemetryEvMqttPub(const char *topic, const char *value) {")
        self.assertIn("diagScrubAddrs(tmp, k, true);", f)
        self.assertIn("e.text(tmp, k);", f)
        self.assertNotIn("e.textz(value);", f)
        for start in ("void remoteTelemetryEvMqttIn(", "void remoteTelemetryEvRestIn("):
            self.assertIn("diagRedactBody(tmp, k);", body(self.dev, start), start)

    def test_d_settings_and_bodies_masked(self):
        b = body(self.h, "static inline void diagRedactBody(char* buf, size_t len) {")
        self.assertIn("diagScrubAddrs(buf, len, true);", b)
        s = body(self.h, "static inline void diagRedactSetting(const char* field, const char* value, char* out, size_t cap) {")
        self.assertIn("diagRedactBody(out, n);", s)
        self.assertIn("diagRedactSetting(field, value ? value : \"\", red, sizeof(red));", self.dev)


if __name__ == "__main__":
    unittest.main()
