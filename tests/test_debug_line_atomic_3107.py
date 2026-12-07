#!/usr/bin/env python3
"""TASK-3107: a telnet debug line from DebugTf/DebugTln reaches the telnet layer in ONE write.

Defect: DebugTf = _debugBOLX() (write 1: the timestamp prefix) then _debugVPrintf() (write 2: the body). Each write takes the
telnet lock on its own, so another task's line can land between the two and the prefix sits at the end of a foreign line
(bench .63, TASK-3104 sweep). _debugBOLX also formats into function statics (_bol, cachedPrefix) shared by every task.

What runs on the host: the REAL debugStuff.ino (everything before enableDebugForPrerelease) and the REAL Debug / Debugln / Debugf /
DebugT / DebugTln / DebugTf macro text of debugStuff.h in the shipped configuration (HAS_REMOTE_TELEMETRY 1, so Debug/Debugln go
through remoteTelemetryTee; only the GNU statement-expression wrapper is swapped for do/while so MSVC compiles it). The telnet layer
is a stub whose write() is atomic like the real one (one lock per call); the telemetry tee forwards every print() to it in one
write, like RemoteTelemetryTee does; the recorder hooks (remoteTelemetryBol / remoteTelemetryPrintf) only count. Four threads write
tagged lines; the output is split on CRLF and every line must be exactly: prefix, then the body of the SAME thread and sequence.

NOT run here: the real AsyncSimpleTelnet, the ESP32 tasks, the stack depth of the real tasks on the device, the recorder's own
event stream (the recorder gets the same calls as before: this test counts them).

OTGW_FW_DIR points at another copy of src/OTGW-firmware for old-vs-fix runs.
Run: python tests/test_debug_line_atomic_3107.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FW = Path(os.environ.get("OTGW_FW_DIR", REPO / "src" / "OTGW-firmware"))

STUBS = r"""
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include <cstdint>
#include <ctime>
#include <string>
#include <vector>
#include <mutex>
#include <atomic>
#include <thread>
#include <chrono>
#include <cmath>
#ifdef _MSC_VER
#include <io.h>
#include <fcntl.h>
#endif
#define HAS_REMOTE_TELEMETRY 1
typedef const char* PGM_P;
class __FlashStringHelper;
class Print {
public:
  virtual ~Print() {}
  virtual size_t write(uint8_t) = 0;
  virtual size_t write(const uint8_t*, size_t) = 0;
  size_t print(const char* s) { return write((const uint8_t*)s, strlen(s)); }
  size_t print(const __FlashStringHelper* s) { return print((const char*)s); }
  size_t println(const char* s) { std::string t(s); t += "\r\n"; return write((const uint8_t*)t.data(), t.size()); }
  size_t println(const __FlashStringHelper* s) { return println((const char*)s); }
  size_t println() { return write((const uint8_t*)"\r\n", 2); }
};
#define PSTR(s) s
#define F(s) ((const __FlashStringHelper*)(s))
#define snprintf_P snprintf
#define vsnprintf_P vsnprintf
#define strlen_P strlen
#define CSTR(x) (x)
#ifdef _MSC_VER
struct timeval_ { long tv_sec; long tv_usec; };
#define timeval timeval_
static int gettimeofday(timeval* tv, void*) {
  auto us = std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::system_clock::now().time_since_epoch()).count();
  tv->tv_sec = (long)(us / 1000000); tv->tv_usec = (long)(us % 1000000); return 0;
}
#else
#include <sys/time.h>
#endif
typedef int portMUX_TYPE;
#define portMUX_INITIALIZER_UNLOCKED 0
static std::mutex g_dbgCrit;                      // the portMUX critical section: one lock, held for a few bytes
#define portENTER_CRITICAL(x) g_dbgCrit.lock()
#define portEXIT_CRITICAL(x) g_dbgCrit.unlock()
#define pgm_read_byte(p) (*(const uint8_t*)(p))
#define memcpy_P memcpy
struct TimeZone { int z = 0; bool isError() const { return false; } };
struct ZonedDateTime { int h, m, s; int hour() const { return h; } int minute() const { return m; } int second() const { return s; }
  static ZonedDateTime forUnixSeconds64(time_t t, TimeZone) { return { (int)((t / 3600) % 24), (int)((t / 60) % 60), (int)(t % 60) }; } };
struct TZM { TimeZone createForZoneName(const char*) { return TimeZone(); } } timezoneManager;
struct { struct { const char* sTimezone = "UTC"; } ntp; } settings;
static unsigned platformFreeHeap() { return 123456; }
static unsigned platformMaxFreeBlock() { return 65432; }

// The telnet layer: every write() is atomic (one lock per call), chunks stay in arrival order.
struct FakeTelnet : public Print {
  std::mutex m; std::string out; std::atomic<unsigned> writes{0};
  size_t write(uint8_t c) override { std::lock_guard<std::mutex> g(m); out += (char)c; writes++; return 1; }
  size_t write(const uint8_t* b, size_t n) override { std::lock_guard<std::mutex> g(m); out.append((const char*)b, n); writes++; return n; }
  void flush() {}
} debugTelnet;

// RemoteTelemetryTee: every print() of the Debug/Debugln macros is forwarded to debugTelnet in ONE write (a byte-for-byte tee).
struct FakeTee : public Print {
  size_t write(uint8_t c) override { return debugTelnet.write(c); }
  size_t write(const uint8_t* b, size_t n) override { return debugTelnet.write(b, n); }
} remoteTelemetryTee;
struct FakeRecOnly : public Print {   // RemoteTelemetryRecOnly: the recorder only, nothing on telnet
  std::atomic<unsigned> bytes{0};
  size_t write(uint8_t) override { bytes++; return 1; }
  size_t write(const uint8_t*, size_t n) override { bytes += (unsigned)n; return n; }
} remoteTelemetryRecOnly;
static std::atomic<unsigned> g_recBol{0}, g_recPrintf{0};
static void remoteTelemetryBol(const char*, int, int64_t, uint32_t, uint32_t) { g_recBol++; }
static void remoteTelemetryPrintf(const char*, va_list, const char*, size_t, bool) { g_recPrintf++; }
static bool remoteTelemetryRecords(uint16_t) { return false; }
"""

MAIN = r"""
static void worker(int id, int n) {
  for (int i = 0; i < n; i++) {
    if (i % 2) DebugTf(PSTR("tag=%d seq=%d end\r\n"), id, i);
    else       DebugTln(("tag=" + std::to_string(id) + " seq=" + std::to_string(i) + " end").c_str());
    if ((i & 7) == 0) std::this_thread::yield();
  }
}
int main(int argc, char** argv) {
#ifdef _MSC_VER
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  int threads = 4, n = 4000;
  std::vector<std::thread> t;
  for (int k = 0; k < threads; k++) t.emplace_back(worker, k, n);
  for (auto& x : t) x.join();
  // a long printf body stays one bounded line (cut, never an overflow)
  std::string big(600, 'x');
  DebugTf(PSTR("big=%s\r\n"), big.c_str());
  // a short DebugTln line: prefix + body + one CRLF
  DebugTln("tln-body");
  DebugTf(PSTR("exact=%d,%s" "\r\n"), 42, "ok");
  DebugTln(F("flash-body"));
  DebugTln();
  // a DebugTln line longer than the buffer
  std::string big2(500, 'y');
  DebugTln(big2.c_str());
  unsigned w = debugTelnet.writes.load();
  fwrite(debugTelnet.out.data(), 1, debugTelnet.out.size(), stdout);
  fprintf(stderr, "writes=%u recBol=%u recPrintf=%u\n", w, g_recBol.load(), g_recPrintf.load());
  return 0;
}
"""


def macro_text(header: str, name: str) -> str:
    """The replacement text of the FIRST #define of NAME (the shipped HAS_REMOTE_TELEMETRY branch), GNU wrapper swapped."""
    m = re.search(r"^#define\s+" + name + r"\(\.\.\.\)\s*(.*?)(?=^\S|\Z)", header, re.S | re.M)
    assert m, name + " not found in debugStuff.h"
    body = m.group(1).replace("\\\n", " ").strip()
    body = re.sub(r"\s+", " ", body)
    assert body.startswith("({") and body.rstrip().endswith("})"), "unexpected macro shape: " + body
    return "do { " + body[2:-2] + " } while (0)"


bs = chr(92)


class DebugLineAtomic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        hdr = (FW / "debugStuff.h").read_text(encoding="utf-8")
        ino = (FW / "debugStuff.ino").read_text(encoding="utf-8")
        ino = ino[: ino.index("void enableDebugForPrerelease")]   # the rest reaches into the settings/state of the whole firmware
        decls = ""
        for d in re.findall(r"^void\s+_debug\w+\([^;]*\);", hdr, re.M):
            decls += d + "\n"
        decls += "template <typename T> inline void _debugTln(const char *fn, int line, const T &v);\n"
        # the generic template body of the header, as written there
        tm = re.search(r"^template <typename T> inline void _debugTln\(const char \*fn, int line, const T &v\) \{.*?\}$", hdr, re.M)
        tmpl = (tm.group(0) + "\n") if tm else ""
        defs = "".join("#define %s(...) %s\n" % (n, macro_text(hdr, n)) for n in ("Debug", "Debugln", "Debugf", "DebugT", "DebugTln", "DebugTf"))
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(STUBS + decls + defs + tmpl + ino + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")
        cls._out = None

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_exe(self):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        if DebugLineAtomic._out is None:
            r = subprocess.run([str(self.exe)], capture_output=True, timeout=180)
            self.assertEqual(r.returncode, 0)
            DebugLineAtomic._out = (r.stdout.decode("latin-1"), r.stderr.decode("latin-1"))
        return DebugLineAtomic._out

    PREFIX = r"\d\d:\d\d:\d\d\.\d{6} \( *\d+\| *\d+\) \S.{0,11}\( *\d+\): "

    def test_every_line_is_one_prefix_then_its_own_body(self):
        out, _ = self.run_exe()
        lines = [x for x in out.split("\r\n") if x != ""]
        ok = bad = 0
        pat = re.compile("^" + self.PREFIX + r"tag=(\d+) seq=(\d+) end$")
        seen = {}
        for ln in lines:
            m = pat.match(ln)
            if m:
                ok += 1
                seen.setdefault(m.group(1), []).append(int(m.group(2)))
            elif "tag=" in ln:
                bad += 1
        total = 4 * 4000
        print("\nintact %d, split or garbled %d, of %d tagged lines" % (ok, bad, total))
        self.assertEqual(bad, 0, "lines with a detached or foreign prefix: %d of %d" % (bad, total))
        self.assertEqual(ok, total)
        for tag, seqs in seen.items():
            self.assertEqual(seqs, sorted(seqs), "thread %s out of order" % tag)

    def test_long_printf_body_is_one_bounded_line_with_the_marker(self):
        out, _ = self.run_exe()
        big = [x for x in out.split("\r\n") if "big=" in x]
        self.assertEqual(len(big), 1, "the long line must be one line, not split into several")
        self.assertRegex(big[0], "^" + self.PREFIX + "big=x+~$")   # cut at the buffer end, marker '~', the CRLF kept
        self.assertLess(len(big[0]), 400)
        # the line after it starts on its own line (before the fix its prefix glued onto the cut line)
        self.assertRegex(out, "~" + bs + "r" + bs + "n" + self.PREFIX + "tln-body")

    def test_long_tln_line_is_cut_with_the_marker_and_keeps_its_crlf(self):
        out, _ = self.run_exe()
        rows = [x for x in out.split("\r\n") if "yyyyyyyyyy" in x]
        self.assertEqual(len(rows), 1)
        self.assertRegex(rows[0], "^" + self.PREFIX + "y+~$")
        self.assertLess(len(rows[0]), 400)

    def test_dtln_is_prefix_body_crlf(self):
        out, _ = self.run_exe()
        self.assertRegex(out, self.PREFIX + r"tln-body\r\n")

    def test_exact_bytes_of_the_short_forms_and_one_write_per_line(self):
        out, err = self.run_exe()
        # byte-for-byte what the old two-part path printed: prefix, body, CRLF (the prefix is the same text as before)
        self.assertRegex(out, self.PREFIX + "exact=42,ok" + bs + "r" + bs + "n")
        self.assertRegex(out, self.PREFIX + "flash-body" + bs + "r" + bs + "n")
        self.assertRegex(out, self.PREFIX + bs + "r" + bs + "n")          # DebugTln() = the prefix and an empty line
        m = re.search(r"writes=(" + bs + "d+) ", err)
        lines = len([x for x in out.split(chr(13) + chr(10)) if x != ""])   # the empty-body DebugTln() is a line too: the prefix alone
        # every line is ONE telnet write (before: two): 16000 tagged + big + tln-body + big2 + exact + flash-body + the empty-body line
        self.assertEqual(int(m.group(1)), lines, "one write per line, got %s writes for %d lines" % (m.group(1), lines))

    def test_the_recorder_gets_the_same_hooks_as_before(self):
        # the recorder hooks stay: one prefix event per line, one printf event per DebugTf line (the text goes to the tee)
        _, err = self.run_exe()
        m = re.search(r"writes=(\d+) recBol=(\d+) recPrintf=(\d+)", err)
        self.assertTrue(m, err)
        rec_bol, rec_printf = int(m.group(2)), int(m.group(3))
        # 4 threads x 4000: odd i = DebugTf (prefix + printf), even i = DebugTln; plus big (Tf), tln-body, big2 (Tln)
        self.assertEqual(rec_bol, 4 * 4000 + 6)
        self.assertEqual(rec_printf, 4 * 2000 + 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
