#!/usr/bin/env python3
"""TASK-3849: the firmware never turns Nagle on for the live connection of the web page (/ws). ADR-267, which wanted that, is Rejected.

Source checks, no compiler:
  - no code in src/OTGW-firmware or the Platform library turns Nagle on, except the one line for the debug console on telnet
    (TASK-1333), which has a server of its own;
  - the switch wsnagle is gone;
  - ESPAsyncWebServer turns Nagle off on its listening socket, and /ws takes over a connection of that server. Skipped when the
    library is not there; OTGW_ASYNCWS_DIR can point at a copy.

Red on the old code: OTGW_SRC_DIR points at an older src folder.
Run: python tests/test_ws_no_nagle_3849.py
"""
import os
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src"))
LIB = Path(os.environ.get("OTGW_ASYNCWS_DIR", REPO / ".pio" / "libdeps" / "esp32-combo" / "ESPAsyncWebServer"))
CONSOLE = "debugTelnet.setNoDelay(false);"
NAGLE = re.compile(r"tcp_nagle_enable|TF_NODELAY|TCP_NODELAY|setNoDelay\s*\(")


def code(path):
    s = path.read_text(encoding="utf-8", errors="replace")
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", s, flags=re.S))


def files():
    for top in (SRC / "OTGW-firmware", SRC / "libraries" / "Platform"):
        yield from (p for p in sorted(top.rglob("*")) if p.suffix in (".ino", ".h", ".cpp", ".c"))


class NoNagle(unittest.TestCase):
    def test_only_the_debug_console_changes_nagle(self):
        found = [(p.name, ln.strip()) for p in files() for ln in code(p).splitlines() if NAGLE.search(ln)]
        self.assertGreater(len(list(files())), 50)
        self.assertEqual(found, [("networkStuff.ino", CONSOLE)])

    def test_the_switch_is_gone(self):
        self.assertEqual([p.name for p in files() if "wsnagle" in code(p).lower()], [])

    def test_the_web_server_turns_nagle_off(self):
        cpp = LIB / "src" / "WebServer.cpp"
        if not cpp.is_file():
            self.skipTest("ESPAsyncWebServer is not in libdeps")
        self.assertIn("_server.setNoDelay(true);", code(cpp))
        ws = code(LIB / "src" / "AsyncWebSocket.cpp")
        self.assertIsNone(NAGLE.search(ws), "the library changes Nagle for /ws itself")


if __name__ == "__main__":
    unittest.main(verbosity=2)
