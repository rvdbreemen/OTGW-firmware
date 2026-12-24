#!/usr/bin/env python3
"""TASK-3214 AC1 (Robert 2026-12-02 23:51: remote telemetry is off on a unit without PSRAM): an existing opt-in is ignored
(off) without PSRAM, also where it is read back.

The paths that could switch it on are already closed on dev (settings.ini/import never apply it, REST answers 409, MQTT has
no route, remoteTelemetryStart() refuses without PSRAM: tests/test_rtel_nopsram_unavailable.py,
tests/test_settings_ini_remotetelemetry_no_optin_3135.py, tests/test_remote_telemetry_psram_gate.py). The gap: a stored 1
(an older build, or NVS copied from another board) still read as on in GET /api/v2/settings and in the health JSON while
nothing runs.

  1  the REAL rtel::effectiveOptin() of src/OTGW-firmware/RemoteTelemetryPolicy.h, compiled: stored 0/1/2 x psram
     false/true; only a 1 without PSRAM changes, to 0; "never asked" (2) stays 2 so the asked flag is unchanged
  2  wiring (source check: the web server and the health reader cannot run on the host): GET settings
     (restAPI.ino) and the health read (RemoteTelemetryDevice.h) report effectiveOptin(..., platformHasPsram());
     remotetelemetryasked and remotetelemetrypsram stay as they are
Run: python tests/test_remote_telemetry_optin_readback_no_psram.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("RTEL_SRC", HERE.parent / "src" / "OTGW-firmware"))

PROG = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#endif
#include "@HDR@"
int main() {
  for (int stored = 0; stored <= 2; stored++)
    for (int psram = 0; psram <= 1; psram++)
      printf("E %d %d %d\n", stored, psram, (int)rtel::effectiveOptin((uint8_t)stored, psram != 0));
  return 0;
}
"""


class ReadbackNoPsram(unittest.TestCase):
    def test_1_effective_optin_table(self):
        with tempfile.TemporaryDirectory() as d:
            cpp = Path(d) / "eff.cpp"
            cpp.write_text(PROG.replace("@HDR@", str(SRC / "RemoteTelemetryPolicy.h").replace("\\", "/")), encoding="utf-8")
            exe = compile_cpp(cpp, Path(d) / ("eff.exe" if os.name == "nt" else "eff"))
            if exe is None:
                self.skipTest("no host compiler")
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        got = {(int(a), int(b)): int(c) for _, a, b, c in (l.split() for l in out.splitlines() if l.startswith("E "))}
        self.assertEqual(got, {(0, 0): 0, (0, 1): 0, (1, 0): 0, (1, 1): 1, (2, 0): 2, (2, 1): 2})

    def test_2_get_settings_reads_back_the_effective_value(self):
        rest = (SRC / "restAPI.ino").read_text(encoding="utf-8")
        # Since TASK-3698 the answer reads each value once, into DeviceSettingsLive, so the check follows the value from there.
        for name, value in (("telemetryOn", "rtel::effectiveOptin(remoteTelemetryOptIn(), platformHasPsram()) == 1"),
                            ("telemetryAsked", "remoteTelemetryOptIn() != 2")):
            got = re.findall(r"\b%s\s*=\s*([^;\n]+);" % name, rest)
            self.assertEqual(got, [value], name)
        self.assertIn('addBool(F("remotetelemetry"), live->telemetryOn, "b");', rest)
        self.assertIn('addBool(F("remotetelemetryasked"), live->telemetryAsked, "b");', rest)
        self.assertIn('addBool(F("remotetelemetrypsram"), platformHasPsram(), "b");', rest)

    def test_3_health_reports_the_effective_value(self):
        dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")
        self.assertIn("h.optin = rtel::effectiveOptin(remoteTelemetryOptIn(), platformHasPsram());", dev)


if __name__ == "__main__":
    unittest.main(verbosity=2)
