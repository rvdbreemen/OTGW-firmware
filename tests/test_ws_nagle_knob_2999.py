#!/usr/bin/env python3
"""TASK-2999: the prerelease knob "wsnagle" turns Nagle on for new /ws connections; the default leaves them as they are.

Compiles the REAL wsTrack block of webSocketStuff.ino and the REAL restGateDiag.h against the stubs of
test_ws_rx_timeout_reap.py. NOT proven here: the effect on the send queue and the heap (bench, TASK-2999).
Run: python tests/test_ws_nagle_knob_2999.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_ws_rx_timeout_reap as reap  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
PLATFORM = HERE.parent / "src" / "libraries" / "Platform" / "src" / "platform_esp32.h"

MAIN = r"""
int main() {
  AsyncWebSocketClient& c = g_clients[0];
  c._id = 1; wsTrackConnect(&c, 1000);
  std::printf("default=%d ", g_nagle);
  std::printf("bad=%d ", restKnobSet(g_restKnobs, "wsnagle", "2"));
  c._id = 2; wsTrackConnect(&c, 1000);
  std::printf("after_bad=%d ", g_nagle);
  std::printf("set=%d ", restKnobSet(g_restKnobs, "WSNAGLE", "1"));
  c._id = 3; wsTrackConnect(&c, 1000);
  std::printf("on=%d cap=%u\n", g_nagle, c.tcp.pcbObj.sndCap);
  return 0;
}
"""


def text(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


class Knob(unittest.TestCase):
    def test_the_real_connect_code_follows_the_knob(self):
        ws = text(FW / "webSocketStuff.ino")
        block = ws[ws.index("// --- wsTrack begin"):ws.index("// --- wsTrack end")]
        pre = reap.PRE[:reap.PRE.index("@CODE@")]
        head = ('#define _VERSION_PRERELEASE beta\n#include "restGateDiag.h"\n' + pre +
                "static RestGateKnobs g_restKnobs;\nstatic int g_nagle = 0;\n"
                "static void platformTcpEnableNagle(tcp_pcb* p) { if (p) g_nagle++; }\n")
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "restGateDiag.h").write_text(text(FW / "restGateDiag.h"), encoding="utf-8")
            (d / "k.cpp").write_text(head + block + MAIN, encoding="utf-8")
            exe = compile_cpp(d / "k.cpp", d / "k.exe")
            if exe is None:
                self.skipTest("no host C++ compiler")
            r = subprocess.run([str(exe)], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "default=0 bad=-1 after_bad=0 set=1 on=1 cap=2872", r.stderr)


class Source(unittest.TestCase):
    def test_the_shims_hold_the_core_lock(self):
        s = text(PLATFORM)
        for sig, act in (("inline void platformTcpEnableNagle(", "tcp_nagle_enable(pcb);"),
                         ("inline uint16_t platformTcpMaxQueuedPbufs(", "tcp_active_pcbs")):
            b = s[s.index(sig):]
            b = b[:b.index("\n}\n")]
            self.assertLess(b.index("LOCK_TCPIP_CORE();"), b.index(act), sig)
            self.assertLess(b.index(act), b.index("UNLOCK_TCPIP_CORE();"), sig)

    def test_only_the_ws_connect_uses_it(self):
        users = [p.name for p in sorted(FW.glob("*.ino")) + sorted(FW.glob("*.h")) if "platformTcpEnableNagle(" in text(p)]
        self.assertEqual(users, ["webSocketStuff.ino"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
