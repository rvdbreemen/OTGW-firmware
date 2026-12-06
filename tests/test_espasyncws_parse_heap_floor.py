#!/usr/bin/env python3
"""TASK-3285: host test for the ESPAsyncWebServer 3.11.2 request-parse heap floor patch.

The code under test is the real AsyncWebServerRequest::_onData(), cut out of WebRequest.cpp and compiled with a host C++ compiler.
Stubs replace the members it touches. _parseLine() stands for the header-list allocation of the 09:12:47 .76 crash: when the
simulated largest free block is smaller than a list node plus its exception object (NODE_NEED), it records TERMINATE, which is
what std::terminate did on the unit (terminate <- __cxa_allocate_exception <- operator new <- list::emplace_back <- _parseReqHeader).
Checked per case (the contract, not a code shape):
  - while the parse is before the body and the largest block is under the floor: the connection is aborted, the refusal is counted,
    _parseLine() is never reached, so no terminate;
  - while the parse is before the body and the block is above the floor: the parse runs, nothing is refused;
  - while a body is in progress (an upload) with a low block: nothing is aborted by the floor.

Which source:
  OTGW_ESPASYNCWS_CPP set -> that WebRequest.cpp as it is (red on plain 3.11.2, green on the patched file).
  not set                 -> .pio/libdeps/esp32-combo/ESPAsyncWebServer/src/WebRequest.cpp; if that is still plain 3.11.2, the
                             stored patch is applied in memory first, so the test checks what the build will compile.
SelfCheck rebuilds plain 3.11.2 by applying the patch in reverse and asserts it goes red, so every run proves the test sees the
defect. HashGate checks scripts/espasyncws_parse_patch.ensure_patched(). Without a compiler or without the libdeps copy the
compile cases are skipped, they do not pass silently.

What this does NOT prove: the real heap behaviour of the unit. The real _parseLine() and the real allocator are not in the harness;
the bench (.76, the 4-tab load) closes that (TASK-3285 AC3).

Run: python tests/test_espasyncws_parse_heap_floor.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "scripts"))
from test_sat_pwm_override import compile_cpp  # noqa: E402
import espasyncws_parse_patch as pp  # noqa: E402

LIBDEPS = pp.libdeps_cpp(REPO, "esp32-combo")
if not LIBDEPS.is_file():   # a lane worktree has no .pio of its own: fall back to the main tree next to it
    alt = REPO.parent / "OTGW-firmware" / ".pio" / "libdeps" / "esp32-combo" / "ESPAsyncWebServer" / "src" / "WebRequest.cpp"
    LIBDEPS = alt if alt.is_file() else LIBDEPS
ENV_SRC = os.environ.get("OTGW_ESPASYNCWS_CPP")

HARNESS = r"""
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#define async_ws_log_d(...) ((void)0)
#define async_ws_log_e(...) ((void)0)
/*MIN_BLOCK*/
enum { PARSE_REQ_START, PARSE_REQ_HEADERS, PARSE_REQ_BODY, PARSE_REQ_END, PARSE_REQ_FAIL };
enum { CHUNK_NONE = 0 };
static const char *T_app_xform_urlencoded = "application/x-www-form-urlencoded";
static const char *T_text_plain = "text/plain";
static inline bool isParamChar(char c) { return c && c != '{' && c != '[' && c != '&' && c != '='; }

static uint32_t g_maxBlock = 0;                    // what ESP.getMaxAllocHeap() reports
struct { uint32_t getMaxAllocHeap() { return g_maxBlock; } } ESP;
static const uint32_t NODE_NEED = 160;             // a list node plus the bad_alloc object: under this the unit terminated
static bool g_terminate = false;
static int g_parseLine = 0, g_aborts = 0, g_bodyCalls = 0;

struct HStr {
  std::string s;
  size_t length() const { return s.size(); }
  bool reserve(size_t n) { s.reserve(n); return true; }
  void concat(const char *c) { s += c; }
  void concat(char c) { s += c; }
  void trim() { while (!s.empty() && (s.back() == '\r' || s.back() == ' ')) s.pop_back(); }
  bool startsWith(const char *p) const { return s.rfind(p, 0) == 0; }
  bool operator==(const char *p) const { return s == p; }
};
struct Handler {
  bool isRequestHandlerTrivial() { return false; }
  template <class R> void handleBody(R *, uint8_t *, size_t, size_t, size_t) { g_bodyCalls++; }
};
uint32_t otgw_asyncws_parse_refused = 0;
struct AsyncWebServerRequest {
  int _parseState = PARSE_REQ_START;
  int _chunkedParseState = CHUNK_NONE;
  HStr _temp, _contentType;
  Handler *_handler = nullptr;
  size_t _contentLength = 0, _parsedLength = 0;
  bool _isMultipart = false, _isPlainPost = false;
  void _onData(void *buf, size_t len);
  void abort() { g_aborts++; }
  void _parseLine() { g_parseLine++; if (g_maxBlock < NODE_NEED) g_terminate = true; _temp.s.clear(); }
  bool _parseChunkedBytes(uint8_t *, size_t) { return false; }
  void _parseMultipartPostByte(uint8_t, bool) {}
  void _parsePlainPostChar(uint8_t) {}
  void _runMiddlewareChain() {}
  void _send() {}
};

/*ON_DATA*/

static int fails = 0;
static void check(bool ok, const char *what) { if (!ok) { std::printf("FAIL %s\n", what); fails++; } }
static void reset(uint32_t block) { g_maxBlock = block; g_terminate = false; g_parseLine = 0; g_aborts = 0; g_bodyCalls = 0; otgw_asyncws_parse_refused = 0; }

static void header_case(const char *name, uint32_t block, bool expect_refused) {
  reset(block);
  AsyncWebServerRequest r;
  char line[] = "GET /api/v2/device/info HTTP/1.1\r\n";
  r._onData(line, std::strlen(line));
  char buf[200];
  std::snprintf(buf, sizeof buf, "%s: no terminate (block=%u parseLine=%d)", name, (unsigned)block, g_parseLine);
  check(!g_terminate, buf);
  if (expect_refused) {
    std::snprintf(buf, sizeof buf, "%s: connection aborted once and counted (aborts=%d counted=%u)", name, g_aborts, (unsigned)otgw_asyncws_parse_refused);
    check(g_aborts == 1 && otgw_asyncws_parse_refused == 1, buf);
    std::snprintf(buf, sizeof buf, "%s: parse never reached (parseLine=%d)", name, g_parseLine);
    check(g_parseLine == 0, buf);
    check(r._parseState == PARSE_REQ_FAIL, "state is FAIL after a refusal");
  } else {
    std::snprintf(buf, sizeof buf, "%s: parse runs, nothing refused (aborts=%d counted=%u parseLine=%d)", name, g_aborts, (unsigned)otgw_asyncws_parse_refused, g_parseLine);
    check(g_aborts == 0 && otgw_asyncws_parse_refused == 0 && g_parseLine == 1, buf);
  }
}

static void body_case(const char *name, uint32_t block) {
  reset(block);
  AsyncWebServerRequest r;
  Handler h; r._handler = &h;
  r._parseState = PARSE_REQ_BODY; r._contentLength = 1000; r._parsedLength = 0;
  char data[100]; std::memset(data, 'x', sizeof data);
  r._onData(data, sizeof data);
  char buf[160];
  std::snprintf(buf, sizeof buf, "%s: a body in progress is never cut by the floor (aborts=%d counted=%u body=%d)", name, g_aborts, (unsigned)otgw_asyncws_parse_refused, g_bodyCalls);
  check(g_aborts == 0 && otgw_asyncws_parse_refused == 0 && g_bodyCalls == 1, buf);
}

int main() {
  header_case("heap exhausted (64 B block)", 64, true);
  header_case("lowest block seen on .76 (1332 B)", 1332, true);
  header_case("healthy heap (8192 B block)", 8192, false);
  body_case("upload under a low block", 64);
  std::printf(fails ? "RESULT: FAIL (%d)\n" : "RESULT: PASS\n", fails);
  return fails ? 1 : 0;
}
"""


def slice_on_data(src):
    src = src.replace("\r\n", "\n")
    m = re.search(r"^void AsyncWebServerRequest::_onData\(void \*buf, size_t len\)\s*\{", src, re.M)
    if not m:
        raise AssertionError("AsyncWebServerRequest::_onData() not found in WebRequest.cpp")
    i, depth = m.end() - 1, 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
    raise AssertionError("unbalanced braces in _onData()")


def min_block_define(src):
    m = re.search(r"^#define OTGW_ASYNCWS_PARSE_MIN_BLOCK (\d+)\s*$", src.replace("\r\n", "\n"), re.M)
    return f"#define OTGW_ASYNCWS_PARSE_MIN_BLOCK {m.group(1)}" if m else ""


def reverse_patch(text):
    """Plain 3.11.2 from the patched text: the stored hunks applied backwards."""
    for old, new in pp._base._hunks(pp.PATCH_FILE.read_text(encoding="utf-8")):
        assert text.count(new) == 1, "patched block not found once"
        text = text.replace(new, old)
    return text


def run_harness(cpp_text):
    """Compile the harness around _onData() from cpp_text. Returns (returncode, output) or None."""
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "t.cpp"
        h = HARNESS.replace("/*MIN_BLOCK*/", min_block_define(cpp_text)).replace("/*ON_DATA*/", slice_on_data(cpp_text))
        src.write_text(h, encoding="utf-8")
        exe = compile_cpp(src, Path(d) / ("t.exe" if os.name == "nt" else "t"))
        if exe is None:
            return None
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        return r.returncode, r.stdout


def source_under_test():
    if ENV_SRC:
        return Path(ENV_SRC).read_text(encoding="utf-8").replace("\r\n", "\n"), f"{ENV_SRC} (as is)"
    if not LIBDEPS.is_file():
        return None, None
    text = LIBDEPS.read_text(encoding="utf-8").replace("\r\n", "\n")
    h = pp._base._sha(text)
    if h == pp.BASE_SHA256:
        return pp.apply_patch(text, pp.PATCH_FILE.read_text(encoding="utf-8")), "libdeps 3.11.2 + patch in memory"
    if h == pp.PATCHED_SHA256:
        return text, "libdeps, already patched"
    raise AssertionError(f"libdeps WebRequest.cpp is neither 3.11.2 nor patched (sha256 {h[:12]})")


class Contract(unittest.TestCase):
    def test_on_data_heap_floor_contract(self):
        text, label = source_under_test()
        if text is None:
            self.skipTest("no libdeps ESPAsyncWebServer copy (needs one esp32-combo build) and OTGW_ESPASYNCWS_CPP not set")
        res = run_harness(text)
        if res is None:
            self.skipTest("no host C++ compiler")
        rc, out = res
        print(f"[{label}]\n{out}")
        self.assertEqual(rc, 0, f"_onData() lets the parse allocate on an exhausted heap on {label}:\n{out}")


class SelfCheck(unittest.TestCase):
    def test_plain_3112_goes_red(self):
        text, _ = source_under_test()
        if text is None or ENV_SRC:
            self.skipTest("needs the libdeps copy and no OTGW_ESPASYNCWS_CPP")
        base = reverse_patch(text)
        self.assertEqual(pp._base._sha(base), pp.BASE_SHA256, "reverse patch does not give plain 3.11.2")
        res = run_harness(base)
        if res is None:
            self.skipTest("no host C++ compiler")
        rc, out = res
        self.assertNotEqual(rc, 0, "plain 3.11.2 passes, so the test does not detect the defect")
        self.assertIn("no terminate", out)

    def test_a_floor_below_the_observed_minimum_is_not_enough(self):
        """Mutant: a floor of 100 B lets the 1332 B and 64 B blocks through, the harness must fail on it."""
        text, _ = source_under_test()
        if text is None or ENV_SRC:
            self.skipTest("needs the libdeps copy and no OTGW_ESPASYNCWS_CPP")
        mutant = re.sub(r"(#define OTGW_ASYNCWS_PARSE_MIN_BLOCK )\d+", r"\g<1>100", text)
        self.assertNotEqual(mutant, text)
        res = run_harness(mutant)
        if res is None:
            self.skipTest("no host C++ compiler")
        rc, out = res
        self.assertNotEqual(rc, 0, "a floor of 100 B passes, so the test does not check the floor")


class CounterWiring(unittest.TestCase):
    """The counter the patch defines is the one restAPI.ino declares and shows (link contract, source level)."""

    def test_counter_defined_in_patch_and_shown_by_restgate_telnet_and_health(self):
        text, _ = source_under_test()
        if text is None:
            self.skipTest("needs the libdeps copy")
        self.assertRegex(text, r"(?m)^uint32_t otgw_asyncws_parse_refused = 0;", "the patched file must define the counter, not static")
        ino = (REPO / "src" / "OTGW-firmware" / "restAPI.ino").read_text(encoding="utf-8")
        self.assertRegex(ino, r"(?m)^extern uint32_t otgw_asyncws_parse_refused;")
        for needle in ('F("parse_refused")', 'F("hd_parse_refused")', "parse_refused=%lu"):
            self.assertIn(needle, ino, f"restAPI.ino does not show the counter: {needle}")


class HashGate(unittest.TestCase):
    def setUp(self):
        text, _ = source_under_test() if not ENV_SRC else (None, None)
        if text is None:
            self.skipTest("needs the libdeps copy")
        self.patched = text
        self.base = reverse_patch(text)
        self.d = tempfile.TemporaryDirectory()
        self.f = Path(self.d.name) / "WebRequest.cpp"

    def tearDown(self):
        self.d.cleanup()

    def test_base_is_patched_then_left_alone(self):
        self.f.write_bytes(self.base.encode("utf-8"))
        self.assertEqual(pp.ensure_patched(self.f), "applied")
        self.assertEqual(pp._base._sha(self.f.read_text(encoding="utf-8")), pp.PATCHED_SHA256)
        self.assertEqual(pp.ensure_patched(self.f), "already")

    def test_crlf_copy_keeps_crlf(self):
        self.f.write_bytes(self.base.replace("\n", "\r\n").encode("utf-8"))
        self.assertEqual(pp.ensure_patched(self.f), "applied")
        raw = self.f.read_bytes()
        self.assertIn(b"\r\n", raw)
        self.assertEqual(pp._base._sha(raw.decode("utf-8").replace("\r\n", "\n")), pp.PATCHED_SHA256)

    def test_unknown_file_stops_the_build(self):
        self.f.write_bytes((self.base + "// moved upstream\n").encode("utf-8"))
        with self.assertRaises(pp.PatchError):
            pp.ensure_patched(self.f)

    def test_missing_file_stops_the_build(self):
        with self.assertRaises(pp.PatchError):
            pp.ensure_patched(Path(self.d.name) / "missing.cpp")


if __name__ == "__main__":
    unittest.main(verbosity=2)
