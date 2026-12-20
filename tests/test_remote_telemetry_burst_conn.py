#!/usr/bin/env python3
"""TASK-3615 (ADR-353 rule 7, AC5 of TASK-3516): one reused TLS connection per upload burst.

ADR-353 rule 7: while the ring holds a backlog the unit may send up to B = 5 records back to back, at least 300 ms apart,
"on one reused TLS connection", and a burst ends at the first failure, when the heap gate refuses or when a REST request
is waiting ("at most B records, then close").

Compiles the REAL upload path of src/OTGW-firmware/RemoteTelemetryDevice.h: remoteTelemetryConnect (with the real heap
gate), remoteTelemetryReadStatus, the base64 writer, remoteTelemetryUpload, remoteTelemetryMayUpload, the send step of
remoteTelemetryTask (cut out of the loop by its condition) and remoteTelemetrySendBurst when it exists, with the REAL
RemoteTelemetryPolicy.h (token bucket, classifyReply). Only the environment is a stub: the TLS connection is a fake that
counts connects, stops and live connections and answers like a collection point; the ring holds N records; the clock
moves with the 500 ms task loop and with platformTaskDelay.

The live-connection count is checked at every connect and after every loop pass: a connection that survives a pass could
overlap the token refresh (its own fresh connection) or outlive an Off, a stop or a lost network.
Run: python tests/test_remote_telemetry_burst_conn.py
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

PRE = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include <string>
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#define strncasecmp _strnicmp
#else
#include <strings.h>
#endif
#include "@POLICY@"
#include "@GATE@"
class __FlashStringHelper;
#define F(x) (reinterpret_cast<const __FlashStringHelper *>(x))
#define PSTR(x) (x)
#define PROGMEM
#define DebugTf(...) do {} while (0)
#define DebugTln(...) do {} while (0)
namespace rtel { static const size_t REC_MAX_BYTES = 64; }

// ---- clock, heap, scheduler
static uint32_t g_now = 1000000;
static uint32_t millis() { return g_now; }
static int g_delays = 0;
static void platformTaskDelay(uint32_t ms) { g_now += ms; g_delays++; }
static uint32_t g_heap = 100000, g_block = 60000;
static uint32_t platformFreeHeap() { return g_heap; }
static uint32_t platformMaxFreeBlock() { return g_block; }
static uint32_t platformMinFreeHeap() { return g_heap; }
#define MALLOC_CAP_SPIRAM 0
static uint32_t heap_caps_get_free_size(int) { return 4000000; }
#define MBEDTLS_X509_BADCERT_NOT_TRUSTED 0x08
static int g_rest = 0;
static int restInFlightNow() { return g_rest; }
static bool g_net = true;
static bool isNetworkUp() { return g_net; }
typedef int *PlatformMutex;
static int g_lockObj;
static PlatformMutex remoteTelemetryRingLock = &g_lockObj;
static bool platformMutexLock(PlatformMutex, uint32_t) { return true; }
static void platformMutexUnlock(PlatformMutex) {}

// ---- state the real functions read
enum { SVC_OFF, SVC_PROBE, SVC_UP, SVC_BACKOFF, SVC_UID_TAKEN };
static int remoteTelemetrySvc = SVC_UP;
static volatile bool remoteTelemetryStopped = false;
struct RemoteTelemetryConfig { char host[32]; uint16_t port; };
static RemoteTelemetryConfig remoteTelemetryCfg = {"collect.example", 443};
static char remoteTelemetryToken[400] = "tok";
static char remoteTelemetryDevId[24] = "dev1";
static uint8_t remoteTelemetrySendBuf[64];
static char remoteTelemetryResp[256];
static uint32_t remoteTelemetrySent = 0, remoteTelemetryFailed = 0, remoteTelemetryDuplicates = 0;
static bool remoteTelemetryRefusalLogged = false;
static uint32_t remoteTelemetryLastStatus = 0, remoteTelemetryLastMs = 0;
static uint32_t remoteTelemetryHeapLow = 0xFFFFFFFFu, remoteTelemetryBlockLow = 0xFFFFFFFFu;
static uint32_t remoteTelemetryConnHeap = 0, remoteTelemetryConnBlock = 0, remoteTelemetryConnPsram = 0;
static uint32_t remoteTelemetryHeapSkips = 0;
static uint32_t remoteTelemetryConnects = 0, remoteTelemetryConnectFails = 0, remoteTelemetryFailHeap = 0, remoteTelemetryFailBlock = 0;
#define snprintf_P snprintf
static bool remoteTelemetryLastSkipped = false;
static int remoteTelemetryTlsErr = 0, remoteTelemetryTlsFlags = 0;
static uint32_t remoteTelemetryResumes = 0, remoteTelemetryFullHandshakes = 0;
static void remoteTelemetryMute(bool) {}
struct EspAppDesc { uint8_t app_elf_sha256[32]; };
static EspAppDesc g_desc = {};
static const EspAppDesc *esp_app_get_description() { return &g_desc; }

// ---- the fake connection and the collection point
// Events fire after the server answered request number g_evAt (1-based, over all connections).
enum { EV_NONE, EV_REST, EV_HEAP, EV_STOP, EV_NET, EV_OFF };
static int g_evAt = -1, g_ev = EV_NONE;
static int g_failAt = -1;          // this request gets a plain 503 (OUT_DOWN)
static int g_authAt = -1;          // this request gets a 401 (token expired)
static int g_closeHdr = 0;         // every reply says Connection: close
static int g_idleCloseMs = -1;     // the server closes a socket idle this long (no answer to the next request)
static int g_connects = 0, g_stops = 0, g_live = 0, g_maxLive = 0, g_overlap = 0, g_logins = 0, g_requests = 0;
static int g_stored[64]; static int g_storedN = 0;
static int g_connOf[64];           // connection number that carried each stored seq

static void fireEvent() {
  if (g_requests != g_evAt) return;
  if (g_ev == EV_REST) g_rest = 1;
  else if (g_ev == EV_HEAP) { g_heap = 1000; g_block = 500; }
  else if (g_ev == EV_STOP) remoteTelemetryStopped = true;
  else if (g_ev == EV_NET) g_net = false;
  else if (g_ev == EV_OFF) remoteTelemetrySvc = SVC_OFF;
}

class RemoteTelemetryTls {
 public:
  ~RemoteTelemetryTls() { stop(); }
  void setTimeout(uint32_t) {}
  bool connected() const { return open_; }
  bool connect(const char *, uint16_t) {
    if (g_live > 0) g_overlap++;
    g_connects++; id_ = g_connects; open_ = true; dead_ = false; g_live++;
    if (g_live > g_maxLive) g_maxLive = g_live;
    last_ = g_now;
    return true;
  }
  void stop(bool = false) { if (!open_) return; open_ = false; g_live--; g_stops++; }
  size_t write(uint8_t b) { return write(&b, 1); }
  size_t write(const uint8_t *b, size_t n) { if (!open_) return 0; out_.append((const char *)b, n); return n; }
  size_t print(const char *s) { return write((const uint8_t *)s, strlen(s)); }
  size_t print(const __FlashStringHelper *s) { return print((const char *)s); }
  size_t readBytesUntil(char t, char *buf, size_t n) {
    serve();
    size_t k = 0;
    while (k < n && rp_ < in_.size()) { char ch = in_[rp_++]; if (ch == t) break; buf[k++] = ch; }
    return k;
  }
  size_t readBytes(char *buf, size_t n) {
    serve();
    size_t k = 0;
    while (k < n && rp_ < in_.size()) buf[k++] = in_[rp_++];
    return k;
  }
 private:
  void serve() {
    if (out_.empty() || !open_) return;
    std::string req; req.swap(out_);
    in_.clear(); rp_ = 0;
    if (dead_ || (g_idleCloseMs >= 0 && served_ > 0 && (int)(g_now - last_) >= g_idleCloseMs)) { dead_ = true; return; }   // idle socket closed: no answer
    served_++; g_requests++; last_ = g_now;
    int st = 200;
    std::string body = "{\"id\":\"r1\"}";
    if (req.find("/api/collections/batches/records") != std::string::npos) {
      if (g_requests == g_failAt) { st = 503; body = "{\"message\":\"Service Unavailable\"}"; }
      else if (g_requests == g_authAt) { st = 401; body = "{\"message\":\"expired\"}"; }
      else {
        size_t p = req.find("\"seq\":");
        int seq = p == std::string::npos ? -1 : atoi(req.c_str() + p + 6);
        bool dup = false;
        for (int i = 0; i < g_storedN; i++) if (g_stored[i] == seq) dup = true;
        if (dup) { st = 400; body = "{\"data\":{\"seq\":{\"code\":\"validation_not_unique\"}}}"; }
        else if (g_storedN < 64) { g_connOf[g_storedN] = id_; g_stored[g_storedN++] = seq; }
      }
    }
    char head[160];
    snprintf(head, sizeof(head), "HTTP/1.1 %d X\r\nContent-Type: application/json\r\n%sContent-Length: %u\r\n\r\n", st,
             g_closeHdr ? "Connection: close\r\n" : "", (unsigned)body.size());
    in_ = std::string(head) + body;
    fireEvent();
  }
  bool open_ = false, dead_ = false;
  int id_ = 0, served_ = 0;
  uint32_t last_ = 0;
  std::string out_, in_;
  size_t rp_ = 0;
};

static int remoteTelemetryLogin(RemoteTelemetryTls &c, bool &blocked) {
  blocked = false; g_logins++;
  c.print("POST /api/collections/devices/auth-with-password HTTP/1.1\r\n\r\n{}");
  char b[64]; c.readBytesUntil('\n', b, sizeof(b));       // the fake answers 200; the rest of the reply is not needed here
  strcpy(remoteTelemetryToken, "tok2");
  return 200;
}
static bool remoteTelemetryLocSyncSend(RemoteTelemetryTls &, bool * = nullptr) { return false; }

// ---- the ring: N records, the oldest unsent one is held until released
namespace rtel { struct RecRing { struct UpCopy { uint8_t fmt = 0; uint16_t len = 0; uint64_t seq = 0; int64_t t0 = 0; bool held = false; }; }; }
struct FakeRing {
  rtel::RecRing::UpCopy up;
  int total = 0, next = 0;
  bool upLoad(uint8_t *buf, size_t) {
    if (next >= total) return false;
    for (int i = 0; i < 20; i++) buf[i] = (uint8_t)(next + i);
    up.fmt = 5; up.len = 20; up.seq = (uint64_t)next + 1; up.t0 = 0; up.held = true;
    return true;
  }
  void upRelease() { next++; up.held = false; }
  uint32_t unsentCount() const { return (uint32_t)(total - next); }
};
static FakeRing remoteTelemetryRing;
static int g_doneFail = 0;
static void remoteTelemetryUploadDone(uint64_t, rtel::Outcome o, bool) {
  if (o == rtel::OUT_OK || o == rtel::OUT_DUPLICATE) remoteTelemetryRing.upRelease();
  else g_doneFail++;                                     // the record stays held; the next pass sends it again
}
"""

MAIN = r"""
int main(int argc, char **argv) {
  const char *c = argc > 1 ? argv[1] : "A";
  int n = 5;
  if (c[0] == 'B') n = 10;
  if (c[0] == 'C') g_failAt = 3;
  if (c[0] == 'D') { g_evAt = 2; g_ev = EV_REST; }
  if (c[0] == 'E') { g_evAt = 2; g_ev = EV_HEAP; }
  if (c[0] == 'F') g_idleCloseMs = 250;
  if (c[0] == 'G') g_closeHdr = 1;
  if (c[0] == 'H') { g_evAt = 2; g_ev = EV_STOP; }
  if (c[0] == 'I') { g_evAt = 2; g_ev = EV_NET; }
  if (c[0] == 'J') { g_evAt = 2; g_ev = EV_OFF; }
  if (c[0] == 'K') g_authAt = 2;
  remoteTelemetryRing.total = n;
  int livePass = 0, passes = 0;
  for (; passes < 120 && remoteTelemetryRing.next < n; passes++) {
    g_now += 500;
    if (passes == 20) { g_rest = 0; g_heap = 100000; g_block = 60000; remoteTelemetryStopped = false; g_net = true; remoteTelemetrySvc = SVC_UP; }   // the cause is gone
    remoteTelemetrySendPass();
    if (g_live != 0) livePass++;
  }
  printf("R conn=%d stops=%d maxlive=%d overlap=%d livepass=%d logins=%d stored=%d released=%d fails=%d requests=%d\n",
         g_connects, g_stops, g_maxLive, g_overlap, livePass, g_logins, g_storedN, remoteTelemetryRing.next, g_doneFail, g_requests);
  printf("S");
  for (int i = 0; i < g_storedN; i++) printf(" %d:%d", g_stored[i], g_connOf[i]);
  printf("\n");
  return 0;
}
"""


def send_block(dev):
    """The send step of remoteTelemetryTask: the if-block that starts with the upload condition, wrapped as a function."""
    task = leak.extract(dev, "static void remoteTelemetryTask(void *) {")
    i = task.index("    if (remoteTelemetrySvc == SVC_UP && !remoteTelemetryStopped")
    depth, j = 0, task.index("{", i)
    while True:
        ch = task[j]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    return "static void remoteTelemetrySendPass() {\n" + task[i:j + 1] + "\n}\n"


def harness_source(dev):
    heads = ["static int remoteTelemetryReadStatus(", "struct RemoteTelemetryB64 {", "static void remoteTelemetryB64Emit(",
             "static void remoteTelemetryB64Put(", "static void remoteTelemetryB64End(", "static void remoteTelemetryWriteHead(", "static bool remoteTelemetryConnect(",
             "static rtel::Outcome remoteTelemetryUpload("]
    body = ""
    for h in heads:
        part = leak.extract(dev, h)
        if h.startswith("struct"):
            part = dev[dev.index(h):dev.index("\n};\n", dev.index(h)) + 4]
        body += part
    body += "static rtel::TokenBucket remoteTelemetryTokens;\n" + leak.extract(dev, "static bool remoteTelemetryMayUpload(")
    for h in ["static uint32_t remoteTelemetryReused", "static void remoteTelemetrySendBurst("]:   # TASK-3615, when present
        if h in dev:
            part = dev[dev.index(h):dev.index("\n", dev.index(h)) + 1] if h.endswith("Reused") else leak.extract(dev, h)
            body += part
    policy = str(SRC / "RemoteTelemetryPolicy.h").replace("\\", "/")
    gate = str(SRC / "RemoteTelemetryHeapGate.h").replace("\\", "/")
    return PRE.replace("@POLICY@", policy).replace("@GATE@", gate) + body + send_block(dev) + MAIN


def build(dev, tmp, name):
    cpp = Path(tmp) / f"{name}.cpp"
    cpp.write_text(harness_source(dev), encoding="utf-8")
    return compile_cpp(cpp, Path(tmp) / (f"{name}.exe" if os.name == "nt" else name))


def run(exe, case):
    out = subprocess.run([str(exe), case], capture_output=True, text=True, check=True).stdout
    r, s = {}, []
    for line in out.splitlines():
        p = line.split()
        if p[:1] == ["R"]:
            r = {k: int(v) for k, v in (x.split("=") for x in p[1:])}
        elif p[:1] == ["S"]:
            s = [tuple(int(v) for v in x.split(":")) for x in p[1:]]
    print(f"  {case}: {r} {s}")
    return r, s


class BurstConnection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(cls.dev, cls.tmp.name, "burst")
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def check_common(self, r, s, n):
        self.assertEqual(r["overlap"], 0, "a connect while another connection is live")
        self.assertLessEqual(r["maxlive"], 1)
        self.assertEqual(r["livepass"], 0, "a connection survived a loop pass (could overlap the token refresh)")
        self.assertEqual(r["stops"], r["conn"], "every connection is closed")
        self.assertEqual(sorted(x[0] for x in s), list(range(1, n + 1)), "every record stored once, none lost")
        self.assertEqual(r["released"], n)

    def test_a_burst_of_five_uses_one_connection(self):
        r, s = run(self.exe, "A")
        self.check_common(r, s, 5)
        self.assertEqual(r["conn"], 1, "ADR-353 rule 7: B = 5 records on one reused TLS connection")
        self.assertEqual(r["logins"], 0, "a valid token: no login in the burst")

    def test_b_after_the_burst_the_steady_rate_reconnects(self):
        r, s = run(self.exe, "B")
        self.check_common(r, s, 10)
        self.assertEqual({x[1] for x in s[:5]}, {s[0][1]}, "the first five share one connection")
        self.assertNotIn(s[0][1], {x[1] for x in s[5:]}, "at most B records, then close")

    def test_c_first_failure_ends_the_burst(self):
        r, s = run(self.exe, "C")
        self.check_common(r, s, 5)
        self.assertEqual(r["fails"], 1)
        conn_of = dict(s)
        self.assertEqual(conn_of[1], conn_of[2], "records before the failure share the connection")
        self.assertNotEqual(conn_of[3], conn_of[2], "after the failure the record goes on a fresh connection")

    def test_d_waiting_rest_request_ends_the_burst(self):
        r, s = run(self.exe, "D")
        self.check_common(r, s, 5)
        conn_of = dict(s)
        self.assertEqual(conn_of[1], conn_of[2], "the burst shares the connection until the event")
        self.assertNotEqual(conn_of[3], conn_of[2], "a REST request in flight closes the connection")

    def test_e_heap_gate_before_a_reused_record(self):
        r, s = run(self.exe, "E")
        self.check_common(r, s, 5)
        conn_of = dict(s)
        self.assertEqual(conn_of[1], conn_of[2], "the gate passed at connect and again before record 2")
        self.assertNotEqual(conn_of[3], conn_of[2], "the heap gate refused: the burst ends, the connection closes")

    def test_f_server_closed_idle_socket_keeps_the_record(self):
        r, s = run(self.exe, "F")
        self.check_common(r, s, 5)     # every record stored exactly once: none lost, none doubled
        self.assertEqual(r["fails"], 0, "an idle socket the server closed is no failure: no backoff step")
        self.assertGreater(r["conn"], 1, "the record after the idle close went on a fresh connection")

    def test_g_connection_close_reply_is_not_reused(self):
        r, s = run(self.exe, "G")
        self.check_common(r, s, 5)
        self.assertEqual(len({x[1] for x in s}), 5, "a reply with Connection: close is never followed on the same socket")

    def test_h_i_j_stop_network_off_end_the_burst(self):
        for case in "HIJ":
            r, s = run(self.exe, case)
            self.check_common(r, s, 5)
            conn_of = dict(s)
            self.assertEqual(conn_of[1], conn_of[2], case)
            self.assertNotEqual(conn_of[3], conn_of[2], case)

    def test_k_expired_token_on_a_reused_connection(self):
        r, s = run(self.exe, "K")
        self.check_common(r, s, 5)
        self.assertEqual(r["logins"], 1, "one login after the 401, then the resend")


if __name__ == "__main__":
    unittest.main(verbosity=2)
