#!/usr/bin/env python3
"""Flip review S6: the low-heap gate. Real RemoteTelemetryHeapGate.h on the host (limits), plus wiring on the real RemoteTelemetryDevice.h:
remoteTelemetryConnect() and remoteTelemetryRefresh() both call rtel::heapGateOk() before connect(). Red on the old source (Refresh without it)."""
import re, subprocess, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402
FW = HERE.parent / "src" / "OTGW-firmware"
SRC = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")


def fn(src, sig):
    i = src.index(sig)
    return src[i:src.index("\n}\n", i)]


class HeapGate(unittest.TestCase):
    def test_limits(self):
        out = Path(tempfile.mkdtemp(prefix="rtel_gate_"))
        exe = out / "g.exe"
        ok, log = host_cxx_build([HERE / "remote_telemetry_heap_gate.cpp"], exe, includes=[FW], workdir=out)
        self.assertTrue(ok, log[-600:])
        res = dict(l.split() for l in subprocess.run([str(exe)], capture_output=True, text=True, timeout=30).stdout.splitlines())
        self.assertEqual(res, {"GATE_LOW_HEAP": "ok", "GATE_LOW_BLOCK": "ok", "GATE_OK": "ok"})

    def test_connect_and_refresh_use_the_gate_before_connect(self):
        for sig in ("static bool remoteTelemetryConnect(", "static int remoteTelemetryRefresh("):
            body = fn(SRC, sig)
            self.assertLess(body.index("rtel::heapGateOk("), body.index(".connect("), sig)

    # Second read: a refresh skipped for low heap is a local dip, not a server failure: it must take the same 30 s retry without a back-off step as
    # a skipped connect (remoteTelemetryBackoff() reads remoteTelemetryLastSkipped).
    def test_a_skipped_refresh_is_a_local_skip_like_a_skipped_connect(self):
        for sig in ("static bool remoteTelemetryConnect(", "static int remoteTelemetryRefresh("):
            body = fn(SRC, sig)
            gate = body[body.index("rtel::heapGateOk("):body.index(".connect(")]
            self.assertIn("remoteTelemetryLastSkipped = true", gate, sig)
        self.assertIn("static bool remoteTelemetryLastSkipped", SRC[:SRC.index("static int remoteTelemetryRefresh(")])
        self.assertIn("remoteTelemetryLastSkipped && !uidClash", fn(SRC, "static void remoteTelemetryBackoff("))

    def test_old_refresh_that_looked_like_a_server_failure_is_caught(self):
        old = SRC.replace("remoteTelemetryHeapSkips++; remoteTelemetryLastSkipped = true; return 0; }", "remoteTelemetryHeapSkips++; return 0; }", 1)
        body = fn(old, "static int remoteTelemetryRefresh(")
        self.assertNotIn("remoteTelemetryLastSkipped = true", body[body.index("rtel::heapGateOk("):body.index(".connect(")])

    def test_old_refresh_is_caught(self):
        old = re.sub(r"  if \(!rtel::heapGateOk\(platformFreeHeap\(\)[^\n]*\n", "", SRC, count=1)
        self.assertNotIn("heapGateOk", fn(old, "static int remoteTelemetryRefresh("))


if __name__ == "__main__":
    unittest.main(verbosity=2)
