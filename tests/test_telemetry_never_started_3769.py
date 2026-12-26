#!/usr/bin/env python3
"""TASK-3769 (ADR-263): the login token and the GET counters of remote telemetry are in the block that is allocated when telemetry starts.
Every way through the firmware that runs without that block must leave it alone.

Cut out of src/OTGW-firmware/RemoteTelemetryDevice.h and compiled: the stored opt-in, the answer and the reset of the ID, start, stop,
the local recording, health and the REST counters, with the real RecRing.h, RemoteTelemetryCodec.h, RemoteTelemetryPolicy.h,
RemoteTelemetryClaim.h and RemoteTelemetryLocSync.h. Stubs: locks, clock, the preferences, memory and the creation of a task.

  no        never asked, the answer is No: remoteTelemetryStop() runs, there is no block
  off       opted in, but the block could not be allocated at boot; then switched off in Settings
  reset     a new telemetry ID while telemetry never ran
  status    the health answer, the status and the download of a local recording, a counted GET, all before any start
  nopsram   a board without PSRAM: a Yes and a local recording are refused and take no memory
  nomemory  PSRAM for the ring, none for the block: no telemetry, no crash
  on        control: with telemetry on the token and the counters work, and an Off empties the token

Red without the check in remoteTelemetryStop(): no and off (the mutant below). NOT proven here: two cores at the same time, a unit.
Run: python tests/test_telemetry_never_started_3769.py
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
from test_remote_telemetry_local_start_leak import extract  # noqa: E402
from test_rtel_ring_eviction_chain_3217 import PRE  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("OTGW_SRC_DIR", HERE.parent / "src" / "OTGW-firmware")).resolve()
CHECK = "  if (remoteTelemetryBufs) remoteTelemetryToken[0] = 0;"
HEADERS = ("RecRing.h", "RemoteTelemetryCodec.h", "RemoteTelemetryPolicy.h", "RemoteTelemetryClaim.h", "RemoteTelemetryLocSync.h")

STUBS = r"""
#include <csignal>
#include <ctime>
#include <map>
#include <new>
#include <string>
#include "RemoteTelemetryClaim.h"
#include "RemoteTelemetryLocSync.h"
#define PSTR(x) x
#define DebugTln(x) ((void)0)
#define DebugTf(...) ((void)0)
#define _SEMVER_CORE "2.0.0"
#define _VERSION_PRERELEASE beta.1
#define MALLOC_CAP_INTERNAL 1
#define MALLOC_CAP_8BIT 2
#define MALLOC_CAP_SPIRAM 4
#define HTTP_GET 1
enum { DIAG_START_OK = 0, DIAG_START_ALREADY = 1, DIAG_REFUSED_HEAP = 2, DIAG_REFUSED_ALLOC = 3, DIAG_REFUSED_NO_PSRAM = 4 };
static const size_t DIAG_FILL_TRY_AGAIN = (size_t)-1;
static rtel::LocSync remoteTelemetryLoc = {1, 0, false, 0};
static const uint32_t REMOTE_TELEMETRY_TASK_STACK = 10240, REMOTE_TELEMETRY_RING_HEAP = 8192, REMOTE_TELEMETRY_RING_PSRAM = 1536u * 1024u,
  REMOTE_TELEMETRY_PSRAM_SPARE = 160u * 1024u, REMOTE_TELEMETRY_RING_OTHERS = 64u * 1024u, REMOTE_TELEMETRY_RING_MIN = 256u * 1024u;
enum { RING_WHY_NONE = 0, RING_WHY_FLOOR = 1, RING_WHY_ALLOC = 2 };
static uint8_t remoteTelemetryLocalLastStart = DIAG_START_OK, *remoteTelemetryRingPsram = nullptr, *remoteTelemetryRingHeap = nullptr;
static uint32_t remoteTelemetryRingPsramCap = 0, remoteTelemetryNextProbe = 0;
static bool remoteTelemetryTaskStarted = false, remoteTelemetryUploadPaused = true;
static struct { bool stopped; } remoteTelemetryRemote = {true};

static int g_allocs = 0;                   // blocks taken, in PSRAM or in internal RAM
static bool g_blockFits = true;            // the block of the telemetry buffers fits
static size_t g_blockSize = 0;
static void *take(size_t n) { if (n == g_blockSize && !g_blockFits) return nullptr; g_allocs++; return calloc(1, n); }
static void *platformPsramAllocOnce(size_t n) { return g_psram ? take(n) : nullptr; }
static void *heap_caps_malloc(size_t n, int) { return take(n); }
static size_t heap_caps_get_largest_free_block(int) { return g_psram ? 1930000 : 0; }
static PlatformMutex platformMutexCreate() { return new Mutex(); }
static int64_t remoteTelemetryNowUs() { return (int64_t)g_now * 1000; }
static uint32_t remoteTelemetryEpochNow() { return 1796638741u; }
static int g_identity = 0;
static void remoteTelemetryIdentity() { g_identity++; }
static void remoteTelemetryTask(void *) {}
static void remoteTelemetryStoreTask(void *) {}
static bool platformTaskCreatePinnedPsramStack(void (*)(void *), const char *, uint32_t, void *, unsigned) { return true; }
static bool platformTaskCreatePinnedPsramStackOnly(void (*)(void *), const char *, uint32_t, void *, unsigned) { return true; }
static void remoteTelemetryUpdateActive() { remoteTelemetryActive = remoteTelemetryLocalOn || remoteTelemetrySvc != SVC_OFF; }

typedef int esp_err_t;
#define ESP_OK 0
namespace statshare { static esp_err_t forgetReported() { return ESP_OK; } }
static std::map<std::string, std::string> g_nvs;
struct Preferences {
  bool begin(const char *, bool) { return true; }
  void end() {}
  bool isKey(const char *k) { return g_nvs.count(k) > 0; }
  bool remove(const char *k) { return g_nvs.erase(k) > 0; }
  uint32_t getULong(const char *k, uint32_t d) { return isKey(k) ? (uint32_t)strtoul(g_nvs[k].c_str(), nullptr, 10) : d; }
  uint8_t getUChar(const char *k, uint8_t d) { return (uint8_t)getULong(k, d); }
  size_t putULong(const char *k, uint32_t v) { g_nvs[k] = std::to_string((unsigned long)v); return 4; }
  size_t putUChar(const char *k, uint8_t v) { return putULong(k, v); }
  size_t getString(const char *k, char *b, size_t n) { copyText(b, g_nvs[k].c_str(), n); return strlen(b); }
  size_t putString(const char *k, const char *v) { g_nvs[k] = v; return strlen(v); }
};

struct RemoteTelemetryEv {                 // an event: only what the counters put in it
  struct { size_t n; } b = {0};
  uint8_t m[256];
  void u8(uint8_t v) { m[b.n++] = v; }
  void u(uint64_t v) { m[b.n++] = (uint8_t)v; }
  void send(int type) { printf("event%d=", type == rtel::EV_REST_GETS ? 1 : 0); for (size_t i = 0; i < b.n; i++) printf("%u.", m[i]); printf("\n"); }
};
typedef RemoteTelemetryEv RemoteTelemetryEvS;
"""

MAIN = r"""
static void crash(int) { printf("CRASH=1\n"); fflush(stdout); _Exit(4); }
static void answer(bool on, uint8_t source) { remoteTelemetryRequestOptIn(on, source); remoteTelemetryApplyPendingOptIn(); }
static void health() {
  RemoteTelemetryHealth h;
  memset(&h, 0, sizeof h);
  remoteTelemetryHealthRead(h);
  printf("optin=%u\nenabled=%d\nstack=%u\n", h.optin, (int)h.enabled, h.storeStackFree);
}

int main(int, char **argv) {
  const std::string c = argv[1];
  signal(SIGSEGV, crash);
  g_blockSize = sizeof(RemoteTelemetryBufs);
  if (c == "off" || c == "on" || c == "nomemory" || c == "nopsram") {
    g_nvs["optin"] = c == "nopsram" ? "0" : "1";
    g_nvs["consent_ver"] = std::to_string((int)rtel::CONSENT_VER_CURRENT);
  }
  if (c == "nopsram") g_psram = false;
  if (c == "off" || c == "nomemory") g_blockFits = false;
  if (c == "off" || c == "on" || c == "nomemory") { (void)remoteTelemetryOptIn(); remoteTelemetryStart(); remoteTelemetryUpdateActive(); }   // the boot

  if (c == "no") answer(false, rtel::OFFSRC_PROMPT);
  if (c == "off") answer(false, rtel::OFFSRC_SETTINGS);
  if (c == "reset") {
    g_nvs["idsalt"] = "1"; g_nvs["secret"] = "2";
    printf("asked=%d\n", (int)remoteTelemetryRequestResetId());
    remoteTelemetryApplyResetId();
    printf("salt=%d\nidentity=%d\n", (int)g_nvs.count("idsalt"), g_identity);
  }
  if (c == "status") {
    RemoteTelemetryLocalStatus st;
    memset(&st, 0, sizeof st);
    remoteTelemetryLocalStatusRead(st);
    rtel::RingCursor cur;
    uint8_t buf[64];
    printf("hasdata=%d\nfill=%u\n", (int)st.hasData, (unsigned)remoteTelemetryLocalFill(cur, buf, sizeof buf));
    remoteTelemetryEvRest(3, HTTP_GET, 200);
    remoteTelemetryEvRest(3, HTTP_GET, 503);
    printf("stop=%d\n", (int)remoteTelemetryLocalStop());
  }
  if (c == "nopsram") {
    answer(true, rtel::OFFSRC_PROMPT);
    remoteTelemetryStart();
    printf("local=%u\n", remoteTelemetryLocalStart());
  }
  if (c == "nomemory") printf("local=%u\n", remoteTelemetryLocalStart());
  if (c == "on") {
    printf("room=%u\ncounters=%u\nempty=%d\n", (unsigned)sizeof(remoteTelemetryToken), (unsigned)(sizeof(remoteTelemetryGets) / sizeof(uint32_t)),
           (int)!remoteTelemetryToken[0]);
    copyText(remoteTelemetryToken, "tok", sizeof(remoteTelemetryToken));
    for (int i = 0; i < 3; i++) remoteTelemetryEvRest(5, HTTP_GET, 200);
    remoteTelemetryEvRest(95, HTTP_GET, 200);
    remoteTelemetryFlushGets();
    remoteTelemetryFlushGets();                            // nothing counted since: no event
    answer(false, rtel::OFFSRC_SETTINGS);
    printf("token=%s.\n", remoteTelemetryToken);
  }
  health();
  printf("svc_off=%d\nblock=%d\nallocs=%d\nlocks=%d\nEND=1\n", (int)(remoteTelemetrySvc == SVC_OFF), (int)(remoteTelemetryBufs != nullptr), g_allocs,
         (int)((remoteTelemetryLock && remoteTelemetryLock->held) || (remoteTelemetryRingLock && remoteTelemetryRingLock->held)));
  return 0;
}
"""


def once(text, old, new):
    if text.count(old) != 1:
        raise AssertionError("this text is there %d times: %r" % (text.count(old), old[:80]))
    return text.replace(old, new)


def struct(text, name):
    i = text.index("struct %s {" % name)
    return text[i:text.index("\n};\n", i) + 4]


def source(dev, top):
    pre = PRE
    for name in ("OptIn", "Ask", "ConsentVersion", "ConsentEpoch"):        # the real ones run here
        pre, n = re.subn(r"static \w+ remoteTelemetry%s\(\) \{[^\n]*\n" % name, "", pre)
        if n != 1:
            raise AssertionError("the stub of %s in test_rtel_ring_eviction_chain_3217.py changed" % name)
    pre = once(pre, "static struct { uint32_t failCount; } remoteTelemetryLoc;\n", "")
    pre = once(pre, "static bool platformHasPsram() { return true; }", "static bool g_psram = true;\nstatic bool platformHasPsram() { return g_psram; }")
    pre = once(pre, "remoteTelemetryStageCount = REMOTE_TELEMETRY_STAGE;", "remoteTelemetryStageCount = 0;")
    pre = once(pre, "remoteTelemetryLock = &g_recLock, remoteTelemetryRingLock = &g_ringLock;", "remoteTelemetryLock = nullptr, remoteTelemetryRingLock = nullptr;")
    pre = once(pre, "static int remoteTelemetrySvc = SVC_UP;", "static int remoteTelemetrySvc = SVC_OFF;")
    pre = once(pre, "remoteTelemetryActive = true, remoteTelemetryWanted = true,", "remoteTelemetryActive = false, remoteTelemetryWanted = false,")
    stack = next(line for line in dev.split("\n") if line.startswith("static const uint32_t REMOTE_TELEMETRY_STORE_STACK"))
    heads = ["static bool remoteTelemetryRingEnsure() {", "static bool remoteTelemetrySeqPeek(uint64_t &out) {",
             "static bool remoteTelemetryUpStartFresh() {", "static bool remoteTelemetryInitCore() {",
             "uint8_t remoteTelemetryLocalStart() {", "bool remoteTelemetryLocalStop() {",
             "void remoteTelemetryLocalStatusRead(RemoteTelemetryLocalStatus &st) {",
             "size_t remoteTelemetryLocalFill(rtel::RingCursor &c, uint8_t *buf, size_t cap) {",
             "void remoteTelemetryEvRest(uint8_t route, uint8_t method, int status) {", "static void remoteTelemetryFlushGets() {"]
    after = ["static void remoteTelemetryDropCaptured() {", "static void remoteTelemetryStart() {", "static void remoteTelemetryStop() {"]
    span = lambda a, b: dev[dev.index(a):dev.index(b)]  # noqa: E731
    return (pre + STUBS + struct(top, "RemoteTelemetryLocalStatus") + struct(top, "RemoteTelemetryHealth")
            + span("struct RemoteTelemetryBufs {", "// TASK-3217 (ADR-315): the PSRAM ring") + stack + "\n"
            + "".join(extract(dev, h) for h in heads)
            + span("// ---- optin state begin", "// ---- optin state end")
            + "static volatile bool remoteTelemetryStartRetry = false;\n" + "".join(extract(dev, h) for h in after)
            + span("// ---- optin apply begin", "// ---- optin apply end") + span("// ---- reset id begin", "// ---- reset id end")
            + extract(dev, "void remoteTelemetryHealthRead(") + MAIN)


class TelemetryNeverStarted(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = lambda n: (SRC / n).read_text(encoding="utf-8").replace("\r\n", "\n")  # noqa: E731
        cls.dev, cls.top = text("RemoteTelemetryDevice.h"), text("RemoteTelemetry.h")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        for h in HEADERS:
            (Path(cls.tmp.name) / h).write_text(text(h), encoding="utf-8")
        cls.exe = cls.build(cls.dev, "real")

    @classmethod
    def build(cls, dev, name):
        cpp = Path(cls.tmp.name) / (name + ".cpp")
        cpp.write_text(source(dev, cls.top), encoding="utf-8")
        exe = compile_cpp(cpp, Path(cls.tmp.name) / (name + ".exe"))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return exe

    def go(self, case, exe=None):
        r = subprocess.run([str(exe or self.exe), case], capture_output=True, text=True, timeout=60)
        return dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)

    def fine(self, case, **want):
        r = self.go(case)
        self.assertEqual((r.get("CRASH"), r.get("END"), r.get("locks")), (None, "1", "0"), "%s: the gateway would restart here: %r" % (case, r))
        self.assertEqual({k: r.get(k) for k in want}, want, case)
        return r

    def test_the_answer_no_without_telemetry_ever_started(self):
        self.fine("no", block="0", allocs="0", optin="0", svc_off="1", enabled="0")

    def test_an_off_after_a_boot_without_memory_for_the_block(self):
        self.fine("off", block="0", optin="0", svc_off="1")

    def test_a_reset_of_the_id_without_telemetry_ever_started(self):
        self.fine("reset", block="0", allocs="0", asked="1", salt="0", identity="1")

    def test_the_answers_of_the_page_before_any_start(self):
        r = self.fine("status", block="0", allocs="0", hasdata="0", fill="0", stop="1", optin="2", stack="0")
        self.assertFalse([k for k in r if k.startswith("event")], "nothing is recorded")

    def test_a_board_without_psram_takes_no_memory(self):
        self.fine("nopsram", block="0", allocs="0", local="4", svc_off="1", optin="0")

    def test_no_room_for_the_block_means_no_telemetry(self):
        self.fine("nomemory", block="0", local="3", svc_off="1", enabled="0")

    def test_control_with_telemetry_on(self):
        self.fine("on", block="1", room="400", counters="96", empty="1", event1="2.5.3.95.1.", token=".", svc_off="1", optin="0")

    def test_nothing_of_the_block_is_static(self):
        self.assertNotRegex(self.dev, r"(?m)^static\s+(char\s+remoteTelemetryToken|uint32_t\s+remoteTelemetryGets)\b")

    def test_mutant_without_the_check_the_answer_no_is_caught(self):
        self.assertEqual(self.dev.count(CHECK), 1)
        exe = self.build(self.dev.replace(CHECK, "  remoteTelemetryToken[0] = 0;"), "mutant")
        for case in ("no", "off"):
            r = self.go(case, exe)
            self.assertNotIn("END", r, "%s goes on without the block: %r" % (case, r))
        self.assertEqual(self.go("on", exe).get("END"), "1", "the mutant changes nothing with telemetry on")


if __name__ == "__main__":
    unittest.main(verbosity=2)
