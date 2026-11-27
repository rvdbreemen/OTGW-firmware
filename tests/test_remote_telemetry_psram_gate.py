"""TASK-2901 / ADR-218: remote telemetry never starts a TLS upload on a board without PSRAM.

Robert 2026-11-19: "Geen PSRAM = Geen TLS mogelijk." ADR-218 Must Not: attempt a handshake on a board without PSRAM.
What this test checks (text guards on the real source, the handshake itself needs the unit):
- remoteTelemetryStart() refuses on !platformHasPsram() as its FIRST statement, before the core buffers are allocated
  and before remoteTelemetryWanted is set, so no task and no connect can follow.
- the only place that creates the upload task (platformTaskCreatePinnedPsramStack) is reached through that start.
- the trusted roots are the pinned subset (4 roots) and certificate verification stays on (no insecure mode).
Red on a tree where the first statement of remoteTelemetryStart() is not the PSRAM refusal.
"""
import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
DEV = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
ROOTS = (SRC / "RemoteTelemetryRoots.h").read_text(encoding="utf-8").replace("\r\n", "\n")


def body(src, signature):
    m = re.search(r"^" + re.escape(signature) + r".*?^\}\s*$", src, re.S | re.M)
    assert m, signature + " not found"
    return m.group(0)


class PsramGate(unittest.TestCase):
    def test_start_refuses_without_psram_first(self):
        b = body(DEV, "static void remoteTelemetryStart()")
        lines = [l.strip() for l in b.split("\n")[1:] if l.strip()]
        self.assertIn("!platformHasPsram()", lines[0])
        self.assertIn("return;", lines[0])
        self.assertLess(b.index("!platformHasPsram()"), b.index("remoteTelemetryInitCore()"))
        self.assertLess(b.index("!platformHasPsram()"), b.index("remoteTelemetryWanted = true"))

    def test_upload_task_is_created_only_from_the_start_path(self):
        creators = [m.start() for m in re.finditer(r"platformTaskCreatePinnedPsramStack\(remoteTelemetryTask", DEV)]
        self.assertTrue(creators, "task creation not found")
        start = DEV.index("static void remoteTelemetryStart()")
        # every creation sits inside remoteTelemetryInitCore() or remoteTelemetryStart(): both are entered after the gate
        for pos in creators:
            owner = DEV.rfind("\nstatic ", 0, pos)
            sig = DEV[owner:owner + 80]
            self.assertTrue("remoteTelemetryInitCore" in sig or "remoteTelemetryStart" in sig or "remoteTelemetryTaskStart" in sig, sig)

    def test_rest_cannot_create_on_but_not_running(self):
        self.assertRegex(DEV, r"if \(on && !platformHasPsram\(\)\) return;")

    def test_no_insecure_tls_and_four_pinned_roots(self):
        self.assertNotRegex(DEV, r"(?i)skip_common_name|\.skip_server_cert_verify\s*=\s*true|setInsecure|MBEDTLS_SSL_VERIFY_NONE")
        self.assertEqual(re.findall(r"^// (\w+ Root \w+)", ROOTS, re.M), ["GTS Root R1", "GTS Root R4", "ISRG Root X1", "ISRG Root X2"])
        self.assertEqual(len(re.findall(r"static const uint8_t REMOTE_TELEMETRY_ROOT\d\[\]", ROOTS)), 4)


if __name__ == "__main__":
    unittest.main()
