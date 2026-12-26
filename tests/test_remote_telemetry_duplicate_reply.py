#!/usr/bin/env python3
"""TASK-3199: the collection point's reply to a resent batch is a DUPLICATE, not a refusal.

The replies are the real bodies of PocketBase 0.40.6 (OTGW-field-data/_comms/pb_duplicate_400_2026-12-07.md, taken
from a local server with the repo migrations, same request form as the firmware). The real
src/OTGW-firmware/RemoteTelemetryPolicy.h is compiled into a small program; nothing is re-implemented here.

  1. 400 with "seq":{"code":"validation_not_unique"} is OUT_DUPLICATE.
  2. The other real 400 bodies (payload too large, payload missing, empty data) stay OUT_REFUSED.
  3. A not-unique code on another field only (uid), or no body, stays OUT_REFUSED: the key is seq.
  4. The same body with another status keeps its old class (403 blocked, 500 down, 200 ok).
  5. Text pins on the device code, which cannot be compiled on the host: a duplicate is counted in its own
     counter and not as sent, a refused 400 is counted as failed, and the health output names the counter.
"""
import os, re, subprocess, tempfile, unittest

import hostcc  # noqa: E402  (tests/hostcc.py picks the compiler)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FW = os.path.join(ROOT, "src", "OTGW-firmware")

BODIES = {
    "dup": '{"data":{"device":{"code":"validation_not_unique","message":"Value must be unique."},'
           '"seq":{"code":"validation_not_unique","message":"Value must be unique."},'
           '"stream":{"code":"validation_not_unique","message":"Value must be unique."}},'
           '"message":"Failed to create record.","status":400}',
    "toobig": '{"data":{"payload":{"code":"validation_max_text_constraint","message":"Must be no more than 65536 '
              'character(s).","params":{"max":65536}}},"message":"Failed to create record.","status":400}',
    "missing": '{"data":{"payload":{"code":"validation_required","message":"Cannot be blank."}},'
               '"message":"Failed to create record.","status":400}',
    "empty": '{"data":{},"message":"Failed to create record.","status":400}',
    "uidonly": '{"data":{"uid":{"code":"validation_not_unique","message":"Value must be unique."}},'
               '"message":"Failed to create record.","status":400}',
}


BS = chr(92)


def cstr(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


SRC = r'''
#include <cstdio>
#ifdef _MSC_VER   // MSVC has no __builtin_ string functions
#include <cstring>
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#endif
#include "@HDR@"
int main() {
@LINES@
  printf("N dup-null %d\n", (int)(rtel::classifyReply(400, nullptr) == 5));
  printf("N blocked403 %d\n", (int)rtel::classifyReply(403, "{\"message\":\"Gateway blocked (otgw-blocked)\"}"));
  return 0;
}
'''


def build():
    lines = []
    for name, body in BODIES.items():
        for st in (400, 403, 500, 200):
            lines.append('  printf("B ' + name + ' ' + str(st) + ' dup=%d class=%d' + BS + 'n", (int)(rtel::classifyReply(' + str(st) + ', ' + cstr(body) + ') == 5), (int)rtel::classifyReply(' + str(st) + ', ' + cstr(body) + '));')
    hdr = os.path.join(FW, "RemoteTelemetryPolicy.h").replace("\\", "/")
    return SRC.replace("@HDR@", hdr).replace("@LINES@", "\n".join(lines))


def run():
    d = tempfile.mkdtemp(prefix="crdup-")
    src = os.path.join(d, "p.cpp")
    open(src, "w").write(build())
    exe = hostcc.compile_cpp(src, os.path.join(d, "p"), gcc_flags=("-Wall", "-Wextra", "-Werror"))
    return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split("\n") if exe else None


OUT = run()
REFUSED, AUTH, DOWN, BLOCKED, OK = 1, 2, 3, 4, 0


@unittest.skipIf(OUT is None, "no C++ compiler")
class DuplicateReplyTest(unittest.TestCase):
    def row(self, name, st):
        for l in OUT:
            m = re.match(r"B (\S+) (\d+) dup=(\d) class=(\d+)", l)
            if m and m.group(1) == name and int(m.group(2)) == st:
                return int(m.group(3)), int(m.group(4))
        raise AssertionError((name, st))

    def test_real_duplicate_body(self):
        self.assertEqual(self.row("dup", 400)[0], 1)

    def test_other_real_400_bodies_stay_refused(self):
        for name in ("toobig", "missing", "empty", "uidonly"):
            dup, cls = self.row(name, 400)
            self.assertEqual((name, dup, cls), (name, 0, REFUSED))

    def test_no_body_is_refused(self):
        self.assertIn("N dup-null 0", OUT)

    def test_other_status_keeps_class(self):
        self.assertEqual(self.row("dup", 403), (0, AUTH))
        self.assertEqual(self.row("dup", 500), (0, DOWN))
        self.assertEqual(self.row("dup", 200), (0, OK))
        self.assertIn("N blocked403 %d" % BLOCKED, OUT)


def read(name):
    with open(os.path.join(FW, name), encoding="utf-8", newline="") as f:
        return f.read()


COUNT_SRC = r'''
#include <cstdio>
#include <cstdint>
#ifdef _MSC_VER   // MSVC has no __builtin_ string functions
#include <cstring>
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#endif
#include "@HDR@"
static uint32_t remoteTelemetrySent = 0, remoteTelemetryFailed = 0, remoteTelemetryDuplicates = 0;
static char remoteTelemetryResp[1536];
static uint32_t remoteTelemetryLastStatus = 0, remoteTelemetryLastMs = 0;
static uint32_t millis() { return 0; }
template <class C> static bool remoteTelemetryLocSyncSend(C &, bool *) { return false; }   // ADR-337: the location request, not the subject
// The counting lines of remoteTelemetryUpload(), cut out of the real RemoteTelemetryDevice.h by the Python side.
static void tally(int st, bool blocked) {
  // TASK-3615: the cut also holds the burst connection hand-off (reusable, c.stop); stubbed here, the counters are the subject.
  bool reuse = false, reusable = false;
  const bool loginFailed = false; const uint32_t t = 0;   // ADR-418: a failed login is test_telemetry_refused_record_waits_3893.py
  struct { void stop(bool) {} } c;
  (void)reuse; (void)reusable; (void)c;
@LINES@
  (void)blocked;
}
static void run(const char *name, int st, const char *body, bool blocked) {
  remoteTelemetrySent = remoteTelemetryFailed = remoteTelemetryDuplicates = 0;
  snprintf(remoteTelemetryResp, sizeof(remoteTelemetryResp), "%s", body);
  tally(st, blocked);
  printf("T %s sent=%u failed=%u dup=%u\n", name, (unsigned)remoteTelemetrySent, (unsigned)remoteTelemetryFailed, (unsigned)remoteTelemetryDuplicates);
}
int main() {
  run("ok200", 200, "{\"id\":\"x\"}", false);
  run("dup400", 400, @DUP@, false);
  run("refused400", 400, @TOOBIG@, false);
  run("blocked403", 403, "{\"message\":\"otgw-blocked\"}", true);
  run("down500", 500, "", false);
  run("auth401", 401, "", false);
  return 0;
}
'''


def count_lines():
    """The slice between two markers of remoteTelemetryUpload(). A moved or renamed marker, or a slice that lacks one of the three counters, is a hard error: the test fails, it never passes on an empty cut."""
    src = read("RemoteTelemetryDevice.h")
    a, b = "rtel::Outcome o = loginFailed ?", "// TASK-2901: telnet only"
    if src.count(a) != 1 or src.count(b) != 1:
        raise AssertionError("counting-line markers not found exactly once in RemoteTelemetryDevice.h: " + repr((src.count(a), src.count(b))))
    i = src.index(a)
    j = src.index(b, i)
    cut = src[i:j]
    for need in ("remoteTelemetrySent++", "remoteTelemetryFailed++", "remoteTelemetryDuplicates++"):
        if need not in cut:
            raise AssertionError("the cut counting lines lack " + need)
    return cut


def run_count():
    hdr = os.path.join(FW, "RemoteTelemetryPolicy.h").replace("\\", "/")
    code = (COUNT_SRC.replace("@HDR@", hdr).replace("@LINES@", count_lines())
            .replace("@DUP@", cstr(BODIES["dup"])).replace("@TOOBIG@", cstr(BODIES["toobig"])))
    d = tempfile.mkdtemp(prefix="crcnt-")
    src = os.path.join(d, "c.cpp")
    open(src, "w").write(code)
    exe = hostcc.compile_cpp(src, os.path.join(d, "c"), gcc_flags=("-Wall", "-Wextra"))
    return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split(chr(10)) if exe else None


class DeviceWiringTextPin(unittest.TestCase):
    """Text pins: the device code cannot be compiled on the host (TLS client, FreeRTOS); the bench check is AC 4."""

    def test_duplicate_counted_apart_and_refused_is_failed(self):
        t = read("RemoteTelemetryDevice.h")
        self.assertRegex(t, r"remoteTelemetryDuplicates\+\+")
        self.assertRegex(t, r"classifyReply\(st, remoteTelemetryResp\)")
        m = re.search(r"if \(o == rtel::OUT_OK[^\n]*\n", t)
        self.assertTrue(m, "the counting line is gone")
        self.assertNotIn("OUT_REFUSED", m.group(0))                 # a refused 400 is no longer 'sent'

    def test_health_names_the_counter(self):
        self.assertIn("duplicates", read("RemoteTelemetry.h"))
        self.assertIn('F("duplicates")', read("restAPI.ino"))


@unittest.skipIf(OUT is None, "no C++ compiler")
class UploadCountingTest(unittest.TestCase):
    """The counting lines of remoteTelemetryUpload(), cut from the real source and compiled with the real policy header."""
    @classmethod
    def setUpClass(cls):
        cls.rows = {}
        for l in run_count():
            m = re.match(r"T (\S+) sent=(\d+) failed=(\d+) dup=(\d+)", l)
            if m:
                cls.rows[m.group(1)] = tuple(int(x) for x in m.groups()[1:])

    def test_duplicate_counts_apart(self):
        self.assertEqual(self.rows["dup400"], (0, 0, 1))

    def test_ok_is_sent(self):
        self.assertEqual(self.rows["ok200"], (1, 0, 0))

    def test_refused_400_is_failed_not_sent(self):
        self.assertEqual(self.rows["refused400"], (0, 1, 0))

    def test_blocked_down_auth_are_failed(self):
        for k in ("blocked403", "down500", "auth401"):
            self.assertEqual(self.rows[k], (0, 1, 0), k)


if __name__ == "__main__":
    unittest.main()
