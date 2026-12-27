#!/usr/bin/env python3
"""TASK-3908 (GH #715), port of 1.x TASK-3444: a PIC settings readout that somebody asks for also runs with a port 25238 client.

The host program holds the real otgwStreamClientHoldsPIC() and the real PIC settings block of OTGW-Core.ino (trigger, request,
queryNextPICsetting, pollPICsettingsQuery), and the lines of fwupgradedone() that read the settings again. ask() calls the function that the real sendPICsettings() in restAPI.ino calls first.
Stubs: millis, the PIC and flash state, the number of clients, addCommandToQueue (records each PR=).
Not covered: that the web server runs in another task, and what a real client does with the answers (bench).

Old-vs-fix: OTGW_FW_DIR points at an older src/OTGW-firmware; there "asked_with_client" is 0.
Run: python tests/test_pic_settings_on_request.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_pic_settings_cycle_drip import braced, read  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>
#define F(x) x
#define PSTR(x) x
#define snprintf_P snprintf
#define OTDebugTln(x) ((void)0)
#define OTDebugTf(...) ((void)0)
static int g_clients = 0; static uint32_t g_ms = 1000; static std::vector<std::string> g_sent;
struct { int connectedCount() { return g_clients; } } OTGWstream;
struct { struct { bool bESPactive = false, bPICactive = false; } flash; } state;
struct { struct { bool bLegacyPort25238Enabled = true; } mqtt; } settings;
static uint32_t millis() { return g_ms; }
static bool isPICEnabled() { return true; }
static bool isGatewayFirmware() { return true; }
static bool isStatusBurstActive() { return false; }
static bool dripDueWithinMs(uint32_t) { return false; }
static void addCommandToQueue(const char* c, int, bool) { g_sent.push_back(c); }
"""

MAIN = r"""
static int run(int ticks) {              // the loop, one pass per 3 s; returns the number of PR= commands sent
  g_sent.clear();
  for (int i = 0; i < ticks; i++) { g_ms += 3000; pollPICsettingsQuery(); }
  return (int)g_sent.size();
}
int main() {
  g_clients = 1;
  triggerPICsettingsReadout(); printf("automatic_held %d\n", run(20));
  ask();                       printf("asked_with_client %d\n", run(20));
  int same = 0; for (size_t i = 0; i < g_sent.size(); i++) for (size_t j = 0; j < i; j++) same += g_sent[i] == g_sent[j];
  printf("asked_twice_for_a_value %d\n", same);
  int again = 0; for (int i = 0; i < 40; i++) { ask(); again += run(1); }   // an open page, 2 minutes more
  printf("open_page_again %d\n", again);
  g_ms += 300000; ask();       printf("asked_after_5_min %d\n", run(20));
  triggerPICsettingsReadout(); printf("automatic_held_after %d\n", run(20));
  g_clients = 0;               printf("resumes_without_client %d\n", run(20));
  ask();                       printf("asked_without_client %d\n", run(20));
  g_clients = 1;               printf("no_request_left_over %d\n", run(20));
  // the first request after a readout without a client does not wait
  g_ms += 300000; ask();       printf("first_after_connect %d\n", run(20));
  // the same client leaves and returns within the 5 minutes: the limit stays
  g_clients = 0; run(1); g_clients = 1; ask(); printf("reconnect_within_5_min %d\n", run(20));
  // an automatic cycle that stopped halfway because a client came: the request reads all 15 again
  g_ms += 300000; g_clients = 0; run(20); triggerPICsettingsReadout(); run(7); g_clients = 1;
  printf("halfway_held %d\n", run(5));
  ask();                       printf("asked_halfway %d\n", run(20));
  // a PIC flash during a readout on request: the readout after the flash is automatic, so it waits for the client
  g_ms += 300000; ask(); run(5); after_flash(); printf("after_flash_held %d\n", run(20));
  g_clients = 0;               printf("after_flash_without_client %d\n", run(20)); g_clients = 1;
  // the 5 minutes run across the moment millis() starts again at 0
  g_ms = 0xFFFFFFFFu - 100000u; ask(); printf("before_wrap %d\n", run(20));
  ask();                       printf("after_wrap_too_soon %d\n", run(20)); printf("wrapped %d\n", (int)(g_ms < 1000000u));
  g_ms += 200000; ask();       printf("after_wrap_5_min %d\n", run(20));
}
"""


class OnRequest(unittest.TestCase):
    def test_readout(self):
        core = read("OTGW-Core.ino")
        call = re.search(r"\nvoid sendPICsettings\(\)\n\{\s*(\w+PICsettingsReadout)\(\);", read("restAPI.ino")).group(1)
        flashed = re.search(r"DebugTln\(F\(\"\*\*\* UPGRADE SUCCESSFUL.*?(picSettingsCycleActive = false;.*?triggerPICsettingsReadout\(\);)", core, re.S)
        a = core.index("bool            picSettingsCycleActive")
        code = (PRE + braced(core, r"static bool otgwStreamClientHoldsPIC\(\) \{") + "\n" + core[a:core.index("//===================[ handlePRresponse")]
                + "\nstatic void ask() { " + call + "(); }\nstatic void after_flash() {\n" + flashed.group(1) + "\n}\n" + MAIN)
        tmp = Path(tempfile.mkdtemp(prefix="pic_request_"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        (tmp / "t.cpp").write_text(code, encoding="utf-8")
        exe = compile_cpp(tmp / "t.cpp", tmp / ("t.exe" if os.name == "nt" else "t"))
        if not exe:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True, timeout=20).stdout
        got = {k: int(v) for k, v in (ln.split() for ln in out.splitlines())}
        self.assertEqual(got, {"automatic_held": 0, "asked_with_client": 15, "asked_twice_for_a_value": 0, "open_page_again": 0,
                               "asked_after_5_min": 15, "automatic_held_after": 0, "resumes_without_client": 15,
                               "asked_without_client": 15, "no_request_left_over": 0, "first_after_connect": 15,
                               "reconnect_within_5_min": 0, "halfway_held": 0, "asked_halfway": 15,
                               "after_flash_held": 0, "after_flash_without_client": 15, "before_wrap": 15,
                               "after_wrap_too_soon": 0, "wrapped": 1, "after_wrap_5_min": 15})


if __name__ == "__main__":
    unittest.main(verbosity=2)
