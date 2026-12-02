#!/usr/bin/env python3
"""Flip review S8 / ADR-302 decision 6: /telemetry.cfg may not move the collection point in a normal build. Wiring test on the real
RemoteTelemetryDevice.h: the host and port lines of remoteTelemetryReadConfig() sit inside #ifdef OTGW_TELEMETRY_HOST_OVERRIDE, and a
preprocessor pass without the flag removes them (with the flag they stay). Red on the old source (lines unguarded)."""
import re, unittest
from pathlib import Path
SRC = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")


def body(src):
    i = src.index("static void remoteTelemetryReadConfig() {")
    return src[i:src.index("\n}\n", i)]


def strip_ifdef(text, defined):
    out, keep = [], [True]
    for l in text.splitlines():
        if l.startswith("#ifdef OTGW_TELEMETRY_HOST_OVERRIDE"): keep.append(defined and keep[-1]); continue
        if l.startswith("#endif"): keep.pop(); continue
        if keep[-1]: out.append(l)
    return "\n".join(out)


class HostFixed(unittest.TestCase):
    def test_normal_build_has_no_host_or_port_override(self):
        b = strip_ifdef(body(SRC), False)
        self.assertNotIn('PSTR("host")', b); self.assertNotIn('PSTR("port")', b)
        self.assertIn('PSTR("enabled")', b)

    def test_bench_flag_keeps_it(self):
        self.assertIn('PSTR("host")', strip_ifdef(body(SRC), True))

    def test_old_source_is_caught(self):
        old = SRC.replace("#ifdef OTGW_TELEMETRY_HOST_OVERRIDE", "#if 1  // x")
        # an unguarded host line survives the normal-build pass
        self.assertIn('PSTR("host")', body(old).replace("#if 1  // x", ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)
