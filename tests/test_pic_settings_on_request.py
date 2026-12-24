#!/usr/bin/env python3
"""TASK-3444 (1.x, GH #715): GET /api/v2/pic/settings reads the PIC settings also with a port 25238 client connected.

Compiles the real readout functions, cut from OTGW-Core.ino, and calls the function that the real sendPICsettings()
calls. The PIC, the clock and the client count are stand-ins. On beta.2 a request with a client connected sends no PR=.
Needs g++ or clang++ (skipped otherwise). OTGW_SRC_DIR points at another copy of src/OTGW-firmware (old-vs-fix).
Run: python tests/test_pic_settings_on_request.py
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SRC = Path(os.environ.get("OTGW_SRC_DIR", Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"))

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>
#define F(x) x
#define PSTR(x) x
#define snprintf_P snprintf
#define OTGWDebugTln(x) ((void)0)
#define OTGWDebugTf(...) ((void)0)
static int g_clients = 0; static uint32_t g_ms = 1000; static std::vector<std::string> g_sent;
struct { int connectedCount() { return g_clients; } } OTGWstream;
struct { struct { bool bESPactive = false, bPICactive = false; } flash; } state;
static uint32_t millis() { return g_ms; }
static bool isPICEnabled() { return true; }
static bool isGatewayFirmware() { return true; }
static bool isStatusBurstActive() { return false; }
static bool dripDueWithinMs(uint32_t) { return false; }
static void addOTWGcmdtoqueue(const char* c, int, bool) { g_sent.push_back(c); }
"""

MAIN = r"""
static int run(int ticks) {              // what the 3 s task does; returns the number of PR= commands sent
  g_sent.clear();
  for (int i = 0; i < ticks; i++) { g_ms += 3000; if (picSettingsCycleActive) queryNextPICsetting(); }
  return (int)g_sent.size();
}
int main() {
  g_clients = 1;
  triggerPICsettingsReadout(); printf("automatic_held %d\n", run(20));
  ask();                       printf("asked_with_client %d\n", run(20));
  printf("all_different %d\n", [] { for (size_t i = 0; i < g_sent.size(); i++) for (size_t j = 0; j < i; j++) if (g_sent[i] == g_sent[j]) return 0; return 1; }());
  int again = 0; for (int i = 0; i < 40; i++) { ask(); again += run(1); }   // an open page, 2 minutes more
  printf("open_page_again %d\n", again);
  g_ms += 300000; ask();       printf("asked_after_5_min %d\n", run(20));
  triggerPICsettingsReadout(); printf("automatic_held_after %d\n", run(20));
  g_clients = 0;               printf("resumes_without_client %d\n", run(20));
  ask();                       printf("asked_without_client %d\n", run(20));
  // a client connects right after a readout without a client: the first request does not wait
  g_ms += 300000; ask(); run(20);
  g_clients = 1; ask();        printf("first_after_connect %d\n", run(20));
  // the same client leaves and returns within the 5 minutes: the limit stays, the values are that fresh
  g_clients = 0; run(1); g_clients = 1; ask(); printf("reconnect_within_5_min %d\n", run(20));
  // the 5 minutes run across the moment millis() starts again at 0
  g_ms = 0xFFFFFFFFu - 100000u; ask(); printf("before_wrap %d\n", run(20));
  ask();                       printf("after_wrap_too_soon %d\n", run(20)); printf("wrapped %d\n", (int)(g_ms < 1000000u));
  g_ms += 200000; ask();       printf("after_wrap_5_min %d\n", run(20));
}
"""


def fn(text, signature):
    i = text.index(signature)
    return text[i:text.index("\n}\n", i) + 3]


class OnRequest(unittest.TestCase):
    def test_readout(self):
        cc = shutil.which("g++") or shutil.which("clang++")
        if not cc:
            self.skipTest("no g++/clang++ on PATH")
        core = (SRC / "OTGW-Core.ino").read_text(encoding="utf-8")
        rest = fn((SRC / "restAPI.ino").read_text(encoding="utf-8"), "void sendPICsettings()\n{")
        call = re.search(r"\b(\w+PICsettingsReadout)\(\);", rest).group(1)
        a = core.index("bool            picSettingsCycleActive = false;")
        code = (PRE + fn(core, "static bool otgwStreamClientHoldsPIC() {") + core[a:core.index("//====", a)]
                + fn(core, "void queryNextPICsetting() {") + "static void ask() { " + call + "(); }\n" + MAIN)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "t.cpp").write_text(code, encoding="utf-8")
            r = subprocess.run([cc, "-std=gnu++17", "-w", str(Path(d) / "t.cpp"), "-o", str(Path(d) / "t")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            out = subprocess.run([str(Path(d) / "t")], capture_output=True, text=True, timeout=20).stdout
        got = {k: int(v) for k, v in (ln.split() for ln in out.splitlines())}
        self.assertEqual(got, {"automatic_held": 0, "asked_with_client": 15, "all_different": 1, "open_page_again": 0,
                               "asked_after_5_min": 15, "automatic_held_after": 0, "resumes_without_client": 15,
                               "asked_without_client": 15, "first_after_connect": 15,
                               "reconnect_within_5_min": 0, "before_wrap": 15,
                               "after_wrap_too_soon": 0, "wrapped": 1, "after_wrap_5_min": 15})


if __name__ == "__main__":
    unittest.main(verbosity=2)
