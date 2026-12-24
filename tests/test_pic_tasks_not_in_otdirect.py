#!/usr/bin/env python3
"""The PIC serial task and its two queues exist only on a board that is not in OT-Direct mode.

The test cuts the REAL setupPICQueues() and startPICSerialTask() out of OTGW-Core.ino and the REAL [boot-net-order] block
out of OTGW-firmware.ino, compiles them on the host with stubs for the platform calls, and runs each board kind.
What it pins:
  - OT-Direct: no task, no queues;
  - a Classic with a PIC, and a Classic whose PIC did not answer (degraded): task and both queues. The degraded one needs
    them for the PR=A probe that finds a late PIC, so the gate may not be isPICEnabled();
  - a PIC banner that arrives late: ignored in OT-Direct mode, where the UART is closed and it would switch the running
    board to PIC mode; a Classic that missed its PIC at boot still gets it back that way;
  - a Classic with a persisted board mode (1 or 3) gets its queues before WiFi, as before this change.
NOT proven here: the heap that is saved on a unit, and that a late PIC is found again on real hardware (bench).
Run: python tests/test_pic_tasks_not_in_otdirect.py   (OTGW_INO and OTGW_CORE_INO point at other copies)
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402
from test_eth_switch_clears_ap_fallback_3630 import braced  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
INO = Path(os.environ.get("OTGW_INO", FW / "OTGW-firmware.ino"))
CORE = Path(os.environ.get("OTGW_CORE_INO", FW / "OTGW-Core.ino"))
START, END = "// [boot-net-order:start]", "// [boot-net-order:end]"

PROG = r"""
#include <cstdio>
#include <cstring>
#define F(s) (s)
#define PSTR(s) (s)
#define HAS_RUNTIME_HW_DETECT 1
#define HAS_DIRECT_OT 1
#define HAS_PIC 1
#define OT_TX_QUEUE_DEPTH 32
#define OT_RAW_QUEUE_DEPTH 16
struct OTTxMsg { char b[1]; }; struct OTRawMsg { char b[1]; };
typedef void* PlatformQueue; typedef void* PlatformTask;
static char g_log[64]; static void L(const char* s) { strcat(g_log, s); }
static PlatformQueue platformQueueCreate(int depth, size_t) { L(depth == 32 ? "t" : "r"); return (void*)1; }
static void picSerialTaskBody(void*) {}
static PlatformTask platformTaskCreatePinned(void (*)(void*), const char*, int, void*, int) { L("T"); return (void*)1; }
static void DebugTln(const char*) {}
struct { int iBoardMode; } settings;
enum { UNKNOWN, PIC, OTDIRECT, DEGRADED };
static int g_mode = UNKNOWN, g_resolved = UNKNOWN; static bool g_hwPossible;
static bool isOTDirectEnabled() { return g_mode == OTDIRECT; }
static bool isPICEnabled() { return g_mode == PIC; }
static bool isOtgw32HardwarePossible() { return g_hwPossible; }
static void bootStartWiFi(bool) { L("W"); }
static void resolveHardwareMode(bool) { L("R"); g_mode = g_resolved; }
static PlatformQueue otTxQueue, otRawQueue; static PlatformTask g_picSerialTask;
@@QUEUES@@
@@TASK@@
static void boot(const char* name, int boardMode, bool hwPossible, int resolved) {
  settings.iBoardMode = boardMode; g_hwPossible = hwPossible; g_resolved = resolved; g_mode = UNKNOWN;
  otTxQueue = otRawQueue = nullptr; g_picSerialTask = nullptr; g_log[0] = 0;
  const bool earlyI2c = false, forceWifiPortal = false; (void)isPICEnabled; (void)earlyI2c;
@@BLOCK@@
  L("|"); startPICSerialTask(); startPICSerialTask();
  printf("%s=%s ", name, g_log);
}
int main() {
  boot("otgw32auto", 0, true, OTDIRECT);  boot("otgw32forced", 2, true, OTDIRECT);  boot("diyless", 4, false, OTDIRECT);
  boot("classic", 1, false, PIC);         boot("classicpro", 3, false, PIC);        boot("degraded", 1, false, DEGRADED);
  boot("autoclassic", 0, false, PIC);     boot("autodegraded", 0, false, DEGRADED); boot("autopic", 0, true, PIC);
  return 0;
}
"""

BANNER = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define F(s) (s)
#define PSTR(s) (s)
#define snprintf_P snprintf
#define DebugT(...) ((void)0)
#define DebugTf(...) ((void)0)
static bool g_picBannerPending, g_picRxOverrunPending, g_picRxErrorPending;
static uint32_t g_picRxOverflowPending, g_picRawDropPending, g_picRawDropTotal;
static struct { unsigned errorBufferOverflow; } OTcurrentSystemState; static char cMsg[64];
static void reportOTGWEvent_P(const char*, char, bool) {} static void sendEventToWebSocket(char, const char*) {}
static void sendMQTTData(const char*, const char*) {} static void utoa(unsigned, char*, int) {}
enum { DEGRADED, PIC, OTDIRECT }; static int g_mode;
static bool isOTDirectEnabled() { return g_mode == OTDIRECT; }
static void applyPICBannerInfo() { g_mode = PIC; }   // the real one sets HW_MODE_PIC
@@REPORT@@
int main() {
  const int modes[] = {OTDIRECT, DEGRADED, PIC};
  for (int m : modes) { g_mode = m; g_picBannerPending = true; reportPendingPICRxErrors(); reportPendingPICRxErrors(); printf("%d%d ", g_mode, (int)g_picBannerPending); }
  return 0;
}
"""


# A PIC that is missed at the start and found later (AC5). Real code: the queues, the task start, the park rule, the
# PR=A probe of doTaskEvery60s(), enqueuePICTx(), the TX part of the task and the banner step. Model: the queue, the
# UART, and a PIC that answers its first PR=A with a banner.
LATE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>
#define F(s) (s)
#define PSTR(s) (s)
#define strcmp_P strcmp
#define snprintf_P snprintf
#define DebugT(...) ((void)0)
#define DebugTf(...) ((void)0)
#define DebugTln(...) ((void)0)
#define HAS_PIC 1
#define OT_TX_QUEUE_DEPTH 32
#define OT_RAW_QUEUE_DEPTH 16
struct OTTxMsg { uint8_t bytes[132]; uint16_t len; }; struct OTRawMsg { uint8_t b[65]; };
typedef std::deque<OTTxMsg>* PlatformQueue; typedef void* PlatformTask;
static PlatformQueue otTxQueue, otRawQueue; static PlatformTask g_picSerialTask; static uint32_t otTxQueueDrops;
static PlatformQueue platformQueueCreate(int, size_t) { return new std::deque<OTTxMsg>(); }
static bool platformQueueSend(PlatformQueue q, const OTTxMsg* m) { q->push_back(*m); return true; }
static bool platformQueueSendToFront(PlatformQueue q, const OTTxMsg* m) { q->push_front(*m); return true; }
static bool platformQueueReceive(PlatformQueue q, OTTxMsg* m, int) { if (!q || q->empty()) return false; *m = q->front(); q->pop_front(); return true; }
static void picSerialTaskBody(void*) {}
static PlatformTask platformTaskCreatePinned(void (*)(void*), const char*, int, void*, int) { return (void*)1; }
enum { UNKNOWN, DEGRADED, PIC, OTDIRECT }; static int g_mode;
static bool isOTDirectEnabled() { return g_mode == OTDIRECT; }
static bool isPICEnabled() { return g_mode == PIC; }
static bool isFlashing() { return false; }
static struct { struct { bool bOTGWSimulation; } debug; struct { char sDeviceid[32]; } pic; } state;
static bool g_picResetInProgress, g_picBannerPending, g_picRxOverrunPending, g_picRxErrorPending;
static uint32_t g_picRxOverflowPending, g_picRawDropPending, g_picRawDropTotal;
static struct { unsigned errorBufferOverflow; } OTcurrentSystemState; static char cMsg[64];
static void reportOTGWEvent_P(const char*, char, bool) {} static void sendEventToWebSocket(char, const char*) {}
static void sendMQTTData(const char*, const char*) {} static void utoa(unsigned, char*, int) {}
static std::string g_uart;
static struct { int availableForWrite() { return 256; } void flush() {}
  void write(const uint8_t* b, size_t n) { g_uart.append((const char*)b, n); if (std::string((const char*)b, n) == "PR=A\r\n") g_picBannerPending = true; } } OTGWSerial;
static void applyPICBannerInfo() { g_mode = PIC; strcpy(state.pic.sDeviceid, "pic16f1847"); }
@@FNS@@
static void minute() {
@@PROBE@@
}
static void task() {
  if (g_picSerialTask == nullptr || picSerialTaskShouldPark()) return;
@@TX@@
}
int main() {
  for (int m : {DEGRADED, UNKNOWN, OTDIRECT}) {
    g_mode = m; otTxQueue = otRawQueue = nullptr; g_picSerialTask = nullptr; g_uart.clear(); g_picBannerPending = false;
    strcpy(state.pic.sDeviceid, "no pic found"); (void)isPICEnabled;
    setupPICQueues(); startPICSerialTask();
    minute(); task(); reportPendingPICRxErrors();
    const bool found = g_mode == PIC;
    g_uart.clear(); minute(); task(); const bool quiet = g_uart.empty();     // the probe stops once the PIC is known
    static const uint8_t cmd[] = {'T', 'T', '=', '0', '\r', '\n'};
    const bool sent = enqueuePICTx(cmd, sizeof(cmd)); task();
    printf("%d%d%d%d ", (int)found, (int)quiet, (int)sent, (int)(g_uart == "TT=0\r\n"));
  }
  return 0;
}
"""


EXPECT = {
    # R = hardware mode resolved, W = WiFi, t / r = TX and raw queue created, T = task created, | = start of the task step
    "otgw32auto": "RW|", "otgw32forced": "RW|", "diyless": "WR|",
    "classic": "trWR|T", "classicpro": "trWR|T", "degraded": "trWR|T",
    "autoclassic": "WRtr|T", "autodegraded": "WRtr|T", "autopic": "RtrW|T",
}


def read(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def run(ino, core, workdir, name):
    a, b = ino.find(START), ino.find(END)
    queues = braced(core, r"^void setupPICQueues\(\)\s*\{")
    task = braced(core, r"^void startPICSerialTask\(\)\s*\{")
    if a < 0 or b < a or queues is None or task is None:
        return None
    cpp = Path(workdir) / f"{name}.cpp"
    cpp.write_text(PROG.replace("@@QUEUES@@", queues).replace("@@TASK@@", task).replace("@@BLOCK@@", ino[a:b]), encoding="utf-8")
    exe = compile_cpp(cpp, Path(workdir) / (f"{name}.exe" if os.name == "nt" else name))
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    return dict(kv.split("=", 1) for kv in out.split())


def late_banner(core):
    report = braced(core, r"^static void reportPendingPICRxErrors\(\)\s*\{")
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "b.cpp"
        cpp.write_text(BANNER.replace("@@REPORT@@", report), encoding="utf-8")
        exe = compile_cpp(cpp, Path(d) / ("b.exe" if os.name == "nt" else "b"))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split()


class LateBanner(unittest.TestCase):
    # two digits per start mode (OT-Direct, degraded, PIC): the mode afterwards (0 degraded, 1 PIC, 2 OT-Direct), and still pending
    def test_a_late_banner_never_switches_ot_direct_to_pic(self):
        self.assertEqual(late_banner(read(CORE)), ["20", "10", "10"])

    def test_mutant_without_the_guard_goes_red(self):
        core = read(CORE)
        old = "if (!isOTDirectEnabled()) applyPICBannerInfo();"
        self.assertEqual(core.count(old), 1)
        self.assertEqual(late_banner(core.replace(old, "applyPICBannerInfo();"))[0], "10")


def cut(src, start, end):
    a = src.index(start)
    return src[a:src.index(end, a)]


def late_pic(core, ino):
    fns = [braced(core, sig) for sig in (r"^void setupPICQueues\(\)\s*\{", r"^bool picSerialTaskShouldPark\(\)\s*\{",
                                         r"^void startPICSerialTask\(\)\s*\{", r"^bool enqueuePICTx\(const uint8_t \*buf, size_t len\)\s*\{",
                                         r"^static void reportPendingPICRxErrors\(\)\s*\{")]
    probe = cut(ino, "  if (!isOTDirectEnabled() &&\n      ((strcmp_P(state.pic.sDeviceid", "#endif")
    drain = braced(core, r"^void picSerialDrainOnce\(\)\s*\{")
    tx = drain[drain.index("  OTTxMsg tx;"):drain.rindex("}")]
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "l.cpp"
        cpp.write_text(LATE.replace("@@FNS@@", "\n".join(fns)).replace("@@PROBE@@", probe).replace("@@TX@@", tx), encoding="utf-8")
        exe = compile_cpp(cpp, Path(d) / ("l.exe" if os.name == "nt" else "l"))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split()


class LatePic(unittest.TestCase):
    # per start mode (degraded, unknown, OT-Direct): PIC found, probe stops, command accepted, command on the UART
    def test_a_pic_missed_at_the_start_is_found_and_takes_a_command(self):
        self.assertEqual(late_pic(read(CORE), read(INO)), ["1111", "1111", "0100"])

    def test_mutant_no_queues_without_a_pic_answer_goes_red(self):
        core = read(CORE)
        body = braced(core, r"^void setupPICQueues\(\)\s*\{")
        old = "if (isOTDirectEnabled()) return;"
        self.assertEqual(body.count(old), 1)
        got = late_pic(core.replace(body, body.replace(old, "if (!isPICEnabled()) return;")), read(INO))
        self.assertEqual([g[0] for g in got[:2]], ["0", "0"])


class PicTasks(unittest.TestCase):
    def go(self, ino=None, core=None):
        with tempfile.TemporaryDirectory() as d:
            return run(ino or read(INO), core or read(CORE), d, "t")

    def test_each_board_kind(self):
        got = self.go()
        self.assertIsNotNone(got, "setupPICQueues() is not in OTGW-Core.ino")
        self.assertEqual(got, EXPECT)

    def test_the_early_setup_does_not_create_the_pic_queues(self):
        early = braced(read(CORE), r"^void setupOTConcurrency\(\)\s*\{")
        self.assertIn("otFrameQueue", early)
        self.assertNotIn("otTxQueue", early)
        self.assertNotIn("otRawQueue", early)

    def test_the_queues_exist_before_the_web_server_mqtt_and_the_task(self):
        s = read(INO)
        s = s[s.index("void setup() {"):]
        last = s.rindex("setupPICQueues();")
        for later in ("startWebserver();", "startMQTT();", "startPICStream();", "startPICSerialTask();"):
            self.assertLess(last, s.index(later), later)

    def test_mutant_gate_on_the_pic_answer_goes_red(self):
        core = read(CORE)
        for fn in ("setupPICQueues", "startPICSerialTask"):
            body = braced(core, r"^void %s\(\)\s*\{" % fn)
            core = core.replace(body, body.replace("if (isOTDirectEnabled()) return;", "if (!isPICEnabled()) return;"))
        self.assertNotEqual(self.go(core=core)["autodegraded"], EXPECT["autodegraded"])

    def test_mutant_no_gate_goes_red(self):
        core = read(CORE)
        body = braced(core, r"^void startPICSerialTask\(\)\s*\{")
        self.assertNotEqual(self.go(core=core.replace(body, body.replace("if (isOTDirectEnabled()) return;", "")))["otgw32auto"],
                            EXPECT["otgw32auto"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
