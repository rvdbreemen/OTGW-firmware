#!/usr/bin/env python3
"""TASK-3893, ADR-418: a record is ticked off only when the collection point proves that it has it; after a refusal the upload waits
5 to 6 minutes, after a second one 9 to 10, and the third refusal drops the record and counts it as lost.

Compiles the REAL code of src/OTGW-firmware/RemoteTelemetryDevice.h: remoteTelemetryReadStatus, remoteTelemetryUpload, the send
step of the telemetry task, remoteTelemetrySendBurst, remoteTelemetryOutcomeKeeps, remoteTelemetryUploadDone,
remoteTelemetryBackoff and remoteTelemetryResume, with the REAL RemoteTelemetryPolicy.h. Stubs: clock, connection, ring and login.
The collection point is a script: per offered record it stores, refuses, says nothing, or answers without an id.

The code before ADR-418: OTGW_SRC_DIR=<old src/OTGW-firmware> runs the same cases on it.
NOT proven here: a real TLS connection, and the answers of the real collection point (the bench does that).
Run: python tests/test_telemetry_refused_record_waits_3893.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_remote_telemetry_burst_conn as burst  # noqa: E402
from test_remote_telemetry_local_start_leak import extract  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("OTGW_SRC_DIR", HERE.parent / "src" / "OTGW-firmware")).resolve()
MIN = 60000

SERVER = r"""
#ifdef _MSC_VER
#define __atomic_fetch_add(p, v, o) (*(p) += (v))
#endif
#define __ATOMIC_RELAXED 0
#include <vector>
#include <set>
static uint8_t remoteTelemetryBackoffStep = 0;
static uint32_t remoteTelemetryNextProbe = 0, remoteTelemetryRefusedLost = 0, remoteTelemetryLostRecordsPending = 0;
static bool remoteTelemetryWanted = true, remoteTelemetryActive = true;
static volatile bool remoteTelemetryBlockedNow = false;
static const uint32_t REMOTE_TELEMETRY_SKIP_RETRY_MS = 30000;
static char remoteTelemetryUid[16] = "testunit01";
static void remoteTelemetryPause(bool) {}
static void remoteTelemetryUpdateActive() {}
static void remoteTelemetryEvUploadPause(bool, const char *) {}
static void remoteTelemetryBlocked() { printf("BLOCKED\n"); }
static uint32_t remoteTelemetryCapMs() { return rtel::BACKOFF_MAX_MS; }
static uint32_t g_rnd = 0;
static uint32_t remoteTelemetryRandom() { return g_rnd; }

static const uint32_t T0 = 1000000;
static const char *g_case = "";
static std::set<int> g_have;                 // what the collection point holds
static int g_offers3 = 0;                    // offers of record 3
static bool is(const char *c) { return !strcmp(g_case, c); }
static const char *const REFUSED = "{\"data\":{},\"message\":\"Failed to create record.\",\"status\":400}";
static const char *const DUP = "{\"data\":{\"seq\":{\"code\":\"validation_not_unique\"}}}";

// The answer to one offered record: status (0 = none), body, and how the end of the body is told: L length, C chunks, X close.
static int answer(int seq, std::string &body, char &how) {
  const uint32_t t = g_now - T0;
  const bool third = seq == 3;
  if (third) g_offers3++;
  if (is("window") && t < 10u * 60000u) { body = REFUSED; return 400; }
  if (is("one") && third) { body = REFUSED; return 400; }
  if (is("silent") && third) { if (g_offers3 == 2) return 0; body = REFUSED; return 400; }
  if (is("noid") && third && g_offers3 == 1) { g_have.insert(seq); body = "<html>ok</html>"; return 200; }     // stored, but the answer does not say so
  if (is("emptyid") && third && g_offers3 == 1) { body = "{\"id\":\"\"}"; return 200; }
  if (is("chunked")) how = 'C';
  if (is("close")) how = 'X';
  if ((is("chunked") || is("close")) && third && g_offers3 == 1) g_have.insert(seq);                              // a resend: it has this one
  if (g_have.count(seq)) { body = DUP; return 400; }
  g_have.insert(seq);
  body = "{\"id\":\"r1\"}";
  return 200;
}

class RemoteTelemetryTls {
 public:
  void setTimeout(uint32_t) {}
  bool connected() const { return open_; }
  bool connect(const char *, uint16_t) { open_ = true; return true; }
  void stop(bool = false) { open_ = false; }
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
  size_t left() const { return in_.size() - rp_; }
 private:
  void serve() {
    if (out_.empty() || !open_) return;
    std::string req; req.swap(out_);
    in_.clear(); rp_ = 0;
    const size_t p = req.find("\"seq\":");
    if (p == std::string::npos) return;
    const int seq = atoi(req.c_str() + p + 6);
    std::string body; char how = 'L';
    const int st = answer(seq, body, how);
    printf("O %d %u %d\n", seq, (unsigned)(g_now - T0), st);
    if (!st) return;
    char head[200], len[48];
    if (how == 'L') snprintf(len, sizeof(len), "Content-Length: %u\r\n", (unsigned)body.size());
    else snprintf(len, sizeof(len), "%s", how == 'C' ? "Transfer-Encoding: chunked\r\n" : "Connection: close\r\n");
    snprintf(head, sizeof(head), "HTTP/1.1 %d X\r\nContent-Type: application/json\r\n%s", st, len);
    in_ = head;
    if (!strncmp(g_case, "long", 4)) {                 // a header line of N characters with its \r, and one more header after it
      std::string l = "X-Long: ";
      l.append((size_t)atoi(g_case + 4) - 1 - l.size(), 'x');
      in_ += l + "\r\nX-After: a line that is longer than the body of the answer\r\n";
    }
    in_ += "\r\n";
    if (how != 'C') { in_ += body; return; }
    for (size_t i = 0; i < body.size(); i += 7) {
      const std::string part = body.substr(i, 7);
      snprintf(len, sizeof(len), "%x\r\n", (unsigned)part.size());
      in_ += len + part + "\r\n";
    }
    in_ += "0\r\n\r\n";
  }
  bool open_ = false;
  std::string out_, in_;
  size_t rp_ = 0;
};

static int g_loginFails = 0;
static int remoteTelemetryLogin(RemoteTelemetryTls &, bool &blocked) {
  blocked = false;
  if (g_loginFails > 0) { g_loginFails--; strcpy(remoteTelemetryResp, REFUSED); return 400; }
  strcpy(remoteTelemetryToken, "tok2");
  return 200;
}
static int g_locations = 0;
static bool remoteTelemetryLocSyncSend(RemoteTelemetryTls &, bool * = nullptr) { g_locations++; return false; }

namespace rtel { struct RecRing { struct UpCopy { uint8_t fmt = 0; uint16_t len = 0; uint64_t seq = 0; int64_t t0 = 0; bool held = false; }; }; }
struct FakeRing {
  rtel::RecRing::UpCopy up;
  int total = 0, next = 0;
  bool upLoad(uint8_t *buf, size_t) {
    if (next >= total) return false;
    memset(buf, next, 20);
    up.fmt = 5; up.len = 20; up.seq = (uint64_t)next + 1; up.held = true;
    return true;
  }
  void upRelease() { next++; up.held = false; }
};
static FakeRing remoteTelemetryRing;
"""

MAIN = r"""
int main(int argc, char **argv) {
  g_case = argv[1];
  g_rnd = (uint32_t)strtoul(argv[2], nullptr, 10);
  if (is("waits")) {
    for (int run = 1; run <= 2; run++) {
      uint32_t lo = 0xFFFFFFFFu, hi = 0;
      for (uint32_t r = 0; r < 200000u; r++) { const uint32_t w = rtel::refusedWaitMs((uint8_t)run, r * 21473u); if (w < lo) lo = w; if (w > hi) hi = w; }
      printf("W %d %u %u\n", run, (unsigned)lo, (unsigned)hi);
    }
    return 0;
  }
  if (is("login")) { remoteTelemetryToken[0] = 0; g_loginFails = 5; }
  if (is("reuse")) {                                   // a chunked answer is read to its last byte, so the connection can go on
    g_case = "chunked";
    RemoteTelemetryTls c; bool reuse = false; char body[64];
    c.connect("", 0); c.print("{\"seq\":1,");
    const int st = remoteTelemetryReadStatus(c, body, sizeof(body), &reuse);
    printf("R %d %d %u %s\n", st, (int)reuse, (unsigned)c.left(), body);
    return 0;
  }
  const uint32_t made = 12u * 60000u;                  // a new record every 3.1 s for twelve minutes
  for (int pass = 0; pass < 4 * 7200; pass++) {
    g_now += 500;
    const uint32_t t = g_now - T0;
    remoteTelemetryRing.total = (int)((t < made ? t : made) / 3100u) + 1;
    if (remoteTelemetrySvc == SVC_UP) remoteTelemetrySendPass();
    else if ((int32_t)(g_now - remoteTelemetryNextProbe) >= 0) remoteTelemetryResume();      // the login of the probe answers 200
    if (t > made && remoteTelemetryRing.next == remoteTelemetryRing.total) break;
  }
  printf("E made=%d passed=%d stored=%d lost=%u named=%u step=%u locations=%d\n", remoteTelemetryRing.total, remoteTelemetryRing.next, (int)g_have.size(),
         (unsigned)remoteTelemetryRefusedLost, (unsigned)remoteTelemetryLostRecordsPending, (unsigned)remoteTelemetryBackoffStep, g_locations);
  return 0;
}
"""

MUTANTS = {   # name: (file, old, new, check that must go red)
    "a 200 without an id is stored": ("RemoteTelemetryPolicy.h", "return id && id[6] && id[6] != '\"' ? OUT_OK : OUT_DOWN;", "(void)id; return OUT_OK;", "noid"),
    "the ordinary backoff after a refusal": ("RemoteTelemetryDevice.h", "if (o == rtel::OUT_REFUSED) remoteTelemetryBackoff(", "if (false) remoteTelemetryBackoff(", "window"),
    "the second wait is as short as the first": ("RemoteTelemetryPolicy.h", "(run <= 1 ? 5u : 9u)", "5u", "one"),
    "the rest of a long line is a line": ("RemoteTelemetryDevice.h", "while (c.readBytesUntil('\\n', rest, sizeof(rest)) == sizeof(rest)) {}", "(void)rest;", "long"),
    "the location after any 200": ("RemoteTelemetryDevice.h", "if (o == rtel::OUT_OK && !blocked && remoteTelemetryLocSyncSend", "if (st == 200 && !blocked && remoteTelemetryLocSyncSend", "noid"),
    "a refused login is a refused record": ("RemoteTelemetryDevice.h", "  if (loginFailed && o == rtel::OUT_REFUSED) o = rtel::OUT_AUTH;\n", "", "login"),
    "chunks are not read": ("RemoteTelemetryDevice.h", '"Transfer-Encoding: chunked", 26)) chunked = true;', '"Transfer-Encoding: chunked", 26)) chunked = false;', "chunked"),
    "an answer up to the close is not read": ("RemoteTelemetryDevice.h", "while (got < replyMax && take(1)) {}", "", "close"),
}


def build(tmp, name, mutant=None):
    text = {f: (SRC / f).read_text(encoding="utf-8").replace("\r\n", "\n") for f in ("RemoteTelemetryDevice.h", "RemoteTelemetryPolicy.h")}
    if mutant:
        f, old, new = mutant[:3]
        if text[f].count(old) != 1:
            raise AssertionError(f"{name}: the text to change is there {text[f].count(old)} times")
        text[f] = text[f].replace(old, new)
    dev = text["RemoteTelemetryDevice.h"]
    d = Path(tmp) / name.replace(" ", "_")
    d.mkdir()
    (d / "RemoteTelemetryPolicy.h").write_text(text["RemoteTelemetryPolicy.h"], encoding="utf-8")
    head = burst.PRE[:burst.PRE.index("// ---- the fake connection and the collection point")]
    head = head.replace("@POLICY@", "RemoteTelemetryPolicy.h").replace("@GATE@", str(SRC / "RemoteTelemetryHeapGate.h").replace("\\", "/"))
    new = "inline uint32_t refusedWaitMs(" in text["RemoteTelemetryPolicy.h"]
    if not new:
        head += "namespace rtel { static uint32_t refusedWaitMs(uint8_t, uint32_t) { return 0; } }\n"
    body = ""
    for line in dev.split("\n"):
        if line.startswith("static uint32_t remoteTelemetryReused"):
            body += line + "\n"
    for h in ("static int remoteTelemetryReadStatus(", "struct RemoteTelemetryB64 {", "static void remoteTelemetryB64Emit(",
              "static void remoteTelemetryB64Put(", "static void remoteTelemetryB64End(", "static void remoteTelemetryWriteHead(",
              "static bool remoteTelemetryConnect(", "static rtel::Outcome remoteTelemetryUpload("):
        body += dev[dev.index(h):dev.index("\n};\n", dev.index(h)) + 4] if h.startswith("struct") else extract(dev, h)
    a = dev.index("static const uint8_t REMOTE_TELEMETRY_REFUSE_MAX")
    body += dev[a:dev.index("static bool remoteTelemetryOutcomeKeeps(", a)]
    for h in ("static bool remoteTelemetryOutcomeKeeps(", "static void remoteTelemetryResume() {", "static void remoteTelemetryBackoff(",
              "static void remoteTelemetryUploadDone("):
        body += extract(dev, h)
    body += "static rtel::TokenBucket remoteTelemetryTokens;\n" + extract(dev, "static bool remoteTelemetryMayUpload(")
    body += extract(dev, "static void remoteTelemetrySendBurst(") + burst.send_block(dev)
    cpp = d / "refused.cpp"
    cpp.write_text(head + SERVER + body + MAIN, encoding="utf-8")
    return compile_cpp(cpp, d / ("refused.exe" if os.name == "nt" else "refused"))


def run(exe, case, rnd=0):
    p = subprocess.run([str(exe), case, str(rnd)], capture_output=True, text=True, timeout=60)
    if p.returncode:
        raise AssertionError(f"{case}: exit code {p.returncode}")
    offers, end = [], {}
    for line in p.stdout.splitlines():
        w = line.split()
        if w[0] == "O":
            offers.append(tuple(int(x) for x in w[1:]))
        elif w[0] == "E":
            end = {k: int(v) for k, v in (x.split("=") for x in w[1:])}
    return offers, end, p.stdout


def want(ok, what):
    if not ok:
        raise AssertionError(what)


def all_stored(end, what):
    want(end["passed"] == end["made"] == end["stored"] and end["lost"] == end["named"] == 0, f"{what}: {end}")


def in_order(offers):
    seqs = [s for s, _, _ in offers]
    want(seqs == sorted(seqs), "oldest first: no newer record passes the one that waits")


def check_window(exe):
    for rnd in (0, 30000, 60000):
        offers, end, _ = run(exe, "window", rnd)
        all_stored(end, "ten minutes of refusals cost no record")
        in_order(offers)


def check_one(exe):
    for rnd in (0, 60000):
        offers, end, _ = run(exe, "one", rnd)
        t = [x for s, x, _ in offers if s == 3]
        want(len(t) == 3, f"the refused record is offered three times: {t}")
        first, second = t[1] - t[0], t[2] - t[1]
        want(5 * MIN <= first <= 6 * MIN + 1500, f"first wait {first} ms")
        want(9 * MIN <= second <= 10 * MIN + 1500, f"second wait {second} ms")   # the task looks every 500 ms
        want(end["lost"] == end["named"] == 1 and end["passed"] == end["made"] == end["stored"] + 1, f"dropped and counted once, the others are stored: {end}")
        in_order(offers)


def check_silent(exe):
    offers, end, _ = run(exe, "silent")
    st = [x for s, _, x in offers if s == 3]
    want(st == [400, 0, 400, 400], f"no answer does not count and does not clear the count: {st}")
    want(end["lost"] == 1, f"{end}")


def check_noid(exe):
    offers, end, _ = run(exe, "noid")
    st = [x for s, _, x in offers if s == 3]
    want(st == [200, 400], f"a 200 without an id is offered again, the duplicate then proves it: {st}")
    all_stored(end, "stored, no loss")
    want(end["locations"] == end["made"] - 1, f"the location goes only to a server that proved to be the collection point: {end}")
    offers, end, _ = run(exe, "emptyid")
    want([x for s, _, x in offers if s == 3] == [200, 200], "an empty id is no id")
    all_stored(end, "stored at the second offer")


def check_framing(case):
    def check(exe):
        offers, end, _ = run(exe, case)
        all_stored(end, f"{case}: the id and the duplicate are read")
        want(len(offers) == end["made"], f"{case}: every record is offered once, {len(offers)} offers for {end['made']}")
    return check


def check_login(exe):
    offers, end, _ = run(exe, "login")
    all_stored(end, "five refused logins cost no record")
    in_order(offers)


def check_long(exe):
    for n in (158, 159, 160, 161, 190, 191, 192, 400):       # 159 fills the line buffer, 191 also the first part of the rest
        check_framing(f"long{n}")(exe)


CHECKS = {"long": check_long, "window": check_window, "one": check_one, "silent": check_silent, "noid": check_noid, "chunked": check_framing("chunked"),
          "close": check_framing("close"), "login": check_login}


class RefusedRecordWaits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(cls.tmp.name, "real")
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_ten_minutes_of_refusals_lose_nothing(self):
        check_window(self.exe)

    def test_one_record_always_refused_is_dropped_after_the_third(self):
        check_one(self.exe)

    def test_no_answer_in_between_does_not_count(self):
        check_silent(self.exe)

    def test_a_200_without_an_id_keeps_the_record(self):
        check_noid(self.exe)

    def test_a_chunked_answer_is_read(self):
        CHECKS["chunked"](self.exe)

    def test_an_answer_that_ends_with_the_connection_is_read(self):
        CHECKS["close"](self.exe)

    def test_a_long_header_line_does_not_end_the_headers(self):
        check_long(self.exe)

    def test_a_refused_login_is_no_refused_record(self):
        check_login(self.exe)

    def test_a_chunked_answer_leaves_the_connection_usable(self):
        result = [line for line in run(self.exe, "reuse")[2].splitlines() if line.startswith("R ")]      # the O line is the offer to the server
        self.assertEqual(result, ['R 200 1 0 {"id":"r1"}'])

    def test_no_wait_is_longer_than_ten_minutes(self):
        rows = [[int(x) for x in line.split()[1:]] for line in run(self.exe, "waits")[2].splitlines()]
        for (_, lo, hi), (a, b) in zip(rows, ((5, 6), (9, 10)), strict=True):
            self.assertGreaterEqual(lo, a * MIN)
            self.assertLessEqual(hi, b * MIN)
            self.assertGreater(hi - lo, MIN * 9 // 10, "spread at random, so units do not come back together")

    def test_mutants_go_red(self):
        for name, mutant in MUTANTS.items():
            with self.subTest(name):
                exe = build(self.tmp.name, name, mutant)
                self.assertIsNotNone(exe, "the mutant must compile, or its red proves nothing")
                with self.assertRaises(AssertionError) as e:
                    CHECKS[mutant[3]](exe)
                print(f"  red {name}: {str(e.exception)[:170]}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
