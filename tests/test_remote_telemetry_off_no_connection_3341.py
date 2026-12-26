#!/usr/bin/env python3
"""TASK-3341 AC5, first half: with remote telemetry off, nothing leaves the unit.

Compiles the REAL remoteTelemetryTask() of src/OTGW-firmware/RemoteTelemetryDevice.h with the real RemoteTelemetryPolicy.h and runs its
endless loop for an hour of stub time. The three functions through which the loop can open a connection (remoteTelemetrySendBurst,
remoteTelemetryProbe, remoteTelemetryRefresh) are counted stubs; so are the location changes.

off        the user never switched it on (SVC_OFF), the network is up, the clock is valid, the upload budget is free
off_local  the same with a local recording running: records are closed, still no connection
turned_off upload state left at SVC_UP while the opt-in is gone, no upload budget in that pass: the loop goes to SVC_OFF by itself
on         control: opted in, the same loop does connect. Without it a loop that never runs would pass too.
Mutant: the loop without its SVC_OFF stop connects while off; the test must see that.
NOT proven here: the functions outside this loop, the switch-off itself (remoteTelemetryStop) and the real network (bench, AC8).
Run: python tests/test_remote_telemetry_off_no_connection_3341.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402
import test_remote_telemetry_local_start_leak as leak  # noqa: E402

SRC = HERE.parent / "src" / "OTGW-firmware"
TASK = "static void remoteTelemetryTask(void *) {"
STOP = "    if (remoteTelemetrySvc == SVC_OFF) continue;"

PRE = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#define __ATOMIC_RELAXED 0
static uint32_t __atomic_exchange_n(uint32_t *p, uint32_t v, int) { const uint32_t o = *p; *p = v; return o; }
#endif
#include "@POLICY@"
#include "@GATE@"
class __FlashStringHelper;
#define F(x) (reinterpret_cast<const __FlashStringHelper *>(x))
@ENUM@
static uint32_t g_now = 1000000;
static uint32_t millis() { return g_now; }
static long time(void *) { return 1796638741L; }
static int g_passes = 0, g_burst = 0, g_probe = 0, g_refresh = 0, g_closed = 0;
static void finish();
static void platformTaskDelay(uint32_t ms) { g_now += ms; if (ms == 500 && ++g_passes > 7200) finish(); }   // one hour of passes
static bool isNetworkUp() { return true; }
typedef int *PlatformMutex;
static int g_lockObj;
static PlatformMutex remoteTelemetryLock = &g_lockObj;
static bool platformMutexLock(PlatformMutex, uint32_t) { return true; }
static void platformMutexUnlock(PlatformMutex) {}
static volatile bool remoteTelemetryActive = false, remoteTelemetryWanted = false, remoteTelemetryStopped = false;
static volatile RemoteTelemetrySvc remoteTelemetrySvc = SVC_OFF;
static uint32_t remoteTelemetryNextProbe = 0, remoteTelemetryLastRefresh = 0;
static char remoteTelemetrySecret[33] = "0123", remoteTelemetryToken[8] = "T";
static const uint32_t REMOTE_TELEMETRY_INTERVAL_MS = 10000UL, REMOTE_TELEMETRY_REFRESH_MS = 10UL * 60UL * 1000UL;
static bool g_budget = true;
static void remoteTelemetryUpdateActive() {}
static void remoteTelemetryEvMinute() {}
static int64_t remoteTelemetryNowUs() { return (int64_t)g_now * 1000; }
static void remoteTelemetryCloseLocked(int64_t) { g_closed++; }
static struct { void *storeTask; } g_bufs, *remoteTelemetryBufs = &g_bufs;   // ADR-417: no store task here
static void remoteTelemetryDrainStage() {}
static bool remoteTelemetryMayUpload(uint32_t) { return g_budget; }
static void remoteTelemetrySendBurst() { g_burst++; }
static int remoteTelemetryProbe(bool &b) { b = false; g_probe++; return 200; }
static int remoteTelemetryRefresh(bool &b) { b = false; g_refresh++; return 200; }
static void remoteTelemetryPause(bool) {}
static void remoteTelemetryEvUploadPause(bool, const char *) {}
static void remoteTelemetryApplyStop() {}
static void remoteTelemetryApplyRemote() {}
static void remoteTelemetryBlocked() {}
static void remoteTelemetryResume() { if (remoteTelemetryWanted) remoteTelemetrySvc = SVC_UP; }
static void remoteTelemetryBackoff(const __FlashStringHelper *, bool, uint32_t = 0) {}
"""

MAIN = r"""
static void finish() {
  printf("passes=%d burst=%d probe=%d refresh=%d closed=%d svc_off=%d\n", g_passes, g_burst, g_probe, g_refresh, g_closed,
         (int)(remoteTelemetrySvc == SVC_OFF));
  fflush(stdout);
  exit(0);
}
int main(int argc, char **argv) {
  const char *c = argc > 1 ? argv[1] : "";
  if (!strcmp(c, "off")) {}
  else if (!strcmp(c, "off_local")) remoteTelemetryActive = true;
  else if (!strcmp(c, "turned_off")) { remoteTelemetrySvc = SVC_UP; g_budget = false; }
  else if (!strcmp(c, "on")) { remoteTelemetryWanted = true; remoteTelemetryActive = true; remoteTelemetrySvc = SVC_PROBE; }
  else return 2;
  remoteTelemetryTask(nullptr);
  return 3;
}
"""


def source(dev):
    i = dev.index("enum RemoteTelemetrySvc")
    pre = PRE.replace("@ENUM@", dev[i:dev.index("\n", i)])
    for tag, name in (("@POLICY@", "RemoteTelemetryPolicy.h"), ("@GATE@", "RemoteTelemetryHeapGate.h")):
        pre = pre.replace(tag, (SRC / name).as_posix())
    return pre + leak.extract(dev, TASK) + MAIN


class TelemetryOff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = cls.build(cls.dev, "off")

    @classmethod
    def build(cls, dev, name):
        cpp = Path(cls.tmp.name) / (name + ".cpp")
        cpp.write_text(source(dev), encoding="utf-8")
        exe = compile_cpp(cpp, Path(cls.tmp.name) / (name + (".exe" if os.name == "nt" else "")))
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        return exe

    def go(self, case, exe=None):
        out = subprocess.run([str(exe or self.exe), case], capture_output=True, text=True, check=True, timeout=60).stdout
        r = {k: int(v) for k, v in (x.split("=") for x in out.split())}
        self.assertGreater(r["passes"], 7000, "the loop did not run: %r" % r)
        return r

    def connections(self, r):
        return r["burst"] + r["probe"] + r["refresh"]

    def test_off_opens_no_connection_in_an_hour(self):
        self.assertEqual(self.connections(self.go("off")), 0)

    def test_off_with_a_local_recording_records_but_opens_no_connection(self):
        r = self.go("off_local")
        self.assertGreater(r["closed"], 0, "the local recording must go on: %r" % r)
        self.assertEqual(self.connections(r), 0)

    def test_an_upload_state_without_the_opt_in_ends_as_off_without_a_connection(self):
        r = self.go("turned_off")
        self.assertEqual((self.connections(r), r["svc_off"]), (0, 1))

    def test_control_the_same_loop_connects_when_it_is_on(self):
        r = self.go("on")
        self.assertGreater(r["probe"], 0)
        self.assertGreater(r["burst"], 0)
        self.assertGreater(r["refresh"], 0)

    def test_mutant_a_loop_without_the_off_stop_is_caught(self):
        self.assertEqual(self.dev.count(STOP), 1)
        exe = self.build(self.dev.replace(STOP, "    if (false) continue;"), "mutant")
        self.assertGreater(self.connections(self.go("off", exe)), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
