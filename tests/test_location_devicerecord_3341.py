"""TASK-3341 slice B (ADR-337): the location reaches the remote telemetry device record, in its own PATCH, confirmed by its echo.

What this runs (host, real code cut out of the firmware sources; nothing is re-implemented here):
  * RemoteTelemetryLocSync.h, compiled as it is: generation pair, PATCH body, record parser, echo check, reply classification.
  * From RemoteTelemetryDevice.h by name: remoteTelemetryLocRead(), remoteTelemetryLocSyncSend(), remoteTelemetryLocationChanged(),
    remoteTelemetryJsonString() and remoteTelemetryTakeAuth() (the login and the token refresh both end in TakeAuth).
  * diagLocationTenth() of localRecording.h (TASK-3423 P4, otgw-poc-dev): the ONE rounding rule for a location in every output.
    The lane that holds it sits below this one in the stack. Until then OTGW_LOCREC_H points at a copy (git show of that commit).
    The transport (remoteTelemetryWriteJson, remoteTelemetryReadStatus) is a scripted stub: it records the request and answers
    with the status and body the test scripts.

Cases (ADR-337 Verification, failure cases): a confirmed echo marks the generation that was read BEFORE the send; no answer, 5xx and 401
keep it unsynced; every other status (400, 403, 404, 408, 422, 429 ...), and a 200 without the sent values, count loc_sync_fail and wait
for the next login or refresh; a login or refresh reply with equal values sends no PATCH and one with other (or missing) values triggers one; a
change during a running PATCH is sent afterwards; telemetry off sends nothing; 0,0 and an opted-out gateway send null.

Mutants (each must be caught): the synced generation read after the send, a 200 without echo accepted, no fail latch, a 4xx retried
like a network error, telemetry off ignored, the login compare ignored, no null body.

Run: python tests/test_location_devicerecord_3341.py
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
from test_sat_pwm_override import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FW = REPO / "src" / "OTGW-firmware"
HDR = FW / "RemoteTelemetryLocSync.h"
DEV = FW / "RemoteTelemetryDevice.h"
POLICY = FW / "RemoteTelemetryPolicy.h"


def read(p):
    return Path(p).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")


def function_text(src, header_regex):
    """A top-level function: from its header line to the first line that is only '}' (optionally with a // comment)."""
    m = re.search(header_regex + r".*?^\}[^\n]*\n", src, re.S | re.M)
    return m.group(0) if m else ""


def locrec_path():
    env = os.environ.get("OTGW_LOCREC_H")
    if env:
        return Path(env)
    own = FW / "localRecording.h"
    if "diagLocationTenth" in read(own):
        return own
    raise RuntimeError("localRecording.h of this stack has no diagLocationTenth (TASK-3423 P4, otgw-poc-dev): put that lane below this "
                       "one, or set OTGW_LOCREC_H to a copy of that file")


PRELUDE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#define __ATOMIC_ACQUIRE 2
#define __atomic_load_n(p, order) (*(p))   // the host build is one thread: the order argument has nothing to order
#endif
#include "%POLICY%"
#include "%LOCREC%"
#include "%HDR%"
#define PSTR(x) x
#define snprintf_P snprintf
static int g_debug = 0;
static char g_dbg[256] = "";   // the last debug line, for the scenarios
#define DebugTf(...) do { g_debug++; snprintf(g_dbg, sizeof g_dbg, __VA_ARGS__); } while (0)
static void remoteTelemetryMute(bool) {}
struct RemoteTelemetryTls {};
struct LocS { float fLat = 0.0f, fLon = 0.0f; };
struct UiS { bool bLocationOptOut = false; };
struct Sett { LocS location; UiS ui; };
static Sett settings;
static char remoteTelemetryDevId[16] = "abcdefghijklmno";
static char remoteTelemetryToken[300] = "TOK";
static char remoteTelemetryResp[2048];
static bool remoteTelemetryFwSynced = false;
static const char _VERSION[] = "2.0.0-test";
static volatile bool remoteTelemetryWanted = true;
static rtel::LocSync remoteTelemetryLoc = {1, 0, false, 0};
static std::string g_method, g_path, g_body;
static int g_writes = 0;
static bool g_auth = false;
static void remoteTelemetryWriteJson(RemoteTelemetryTls&, const char* method, const char* path, const char* body, bool auth) {
  g_method = method; g_path = path; g_body = body; g_writes++; g_auth = auth;
}
static int g_status = 200;
static std::string g_reply;
static bool g_midbump = false;
static int remoteTelemetryReadStatus(RemoteTelemetryTls&, char* body, size_t cap, bool* = nullptr) {
  if (g_midbump) { rtel::locBump(remoteTelemetryLoc); g_midbump = false; }   // a setter on the loop task, while the PATCH runs
  if (body && cap) { strncpy(body, g_reply.c_str(), cap - 1); body[cap - 1] = 0; }
  return g_status;
}
%DEVCODE%
static void state(const char* tag, bool blocked, const char* lb, const char* cls) {
  char dbg[256]; size_t k = 0;
  for (const char* p = g_dbg; *p && k + 1 < sizeof dbg; p++) dbg[k++] = (*p == ' ' || *p == '\r' || *p == '\n') ? '_' : *p;
  dbg[k] = 0;
  printf("S tag=%s gen=%u synced=%u failed=%d fails=%u due=%d writes=%d method=%s path=%s body=%s auth=%d token=%s blocked=%d lb=%s cls=%s dbg=%s\n",
         tag, (unsigned)remoteTelemetryLoc.gen, (unsigned)remoteTelemetryLoc.synced, (int)remoteTelemetryLoc.failed,
         (unsigned)remoteTelemetryLoc.failCount, (int)rtel::locDue(remoteTelemetryLoc, remoteTelemetryWanted), g_writes,
         g_method.c_str(), g_path.c_str(), g_body.c_str(), (int)g_auth, remoteTelemetryToken, (int)blocked, lb, cls, dbg);
}
int main(int argc, char** argv) {
  RemoteTelemetryTls c;
  bool blocked = false;
  std::string lb = "", cls = "";
  for (int i = 1; i < argc; i++) {
    std::string a = argv[i];
    size_t q = a.find('=');
    std::string op = a.substr(0, q), arg = q == std::string::npos ? "" : a.substr(q + 1);
    if (op == "loc") { float la = 0, lo = 0; int o = 0; sscanf(arg.c_str(), "%f,%f,%d", &la, &lo, &o); settings.location.fLat = la; settings.location.fLon = lo; settings.ui.bLocationOptOut = o != 0; }
    else if (op == "on") remoteTelemetryWanted = arg == "1";
    else if (op == "bump") remoteTelemetryLocationChanged();
    else if (op == "reply") { size_t b = arg.find('|'); g_status = atoi(arg.substr(0, b).c_str()); g_reply = b == std::string::npos ? "" : arg.substr(b + 1); }
    else if (op == "midbump") g_midbump = true;
    else if (op == "tok") strncpy(remoteTelemetryToken, arg.c_str(), sizeof remoteTelemetryToken - 1);
    else if (op == "send") blocked = remoteTelemetryLocSyncSend(c);
    else if (op == "auth") { strncpy(remoteTelemetryResp, arg.c_str(), sizeof remoteTelemetryResp - 1); remoteTelemetryResp[sizeof remoteTelemetryResp - 1] = 0; remoteTelemetryTakeAuth(); }
    else if (op == "body") { char b[96]; rtel::locBody(b, sizeof b, remoteTelemetryLocRead()); lb = b; }
    else if (op == "cls") {
      size_t b = arg.find('|'); int st = atoi(arg.substr(0, b).c_str()); std::string body = b == std::string::npos ? "" : arg.substr(b + 1);
      rtel::LocResult r = rtel::locClassify(st, body.c_str(), remoteTelemetryLocRead());
      cls = r == rtel::LOC_SYNCED ? "SYNCED" : r == rtel::LOC_LATER ? "LATER" : "FAIL";
    }
    state(op.c_str(), blocked, lb.c_str(), cls.c_str());
  }
  return 0;
}
"""

DEV_FUNCS = (r"^static bool remoteTelemetryJsonString\(", r"^static bool remoteTelemetryTakeAuth\(", r"^static rtel::LocNow remoteTelemetryLocRead\(",
             r"^static bool remoteTelemetryLocSyncSend\(", r"^void remoteTelemetryLocationChanged\(")

_tmp = None
_exe = None
_counter = [0]


def dev_code(mutate=None):
    src = read(DEV)
    parts = []
    for rx in DEV_FUNCS:
        t = function_text(src, rx)
        parts.append(t if t else "// not in the source: %s\n" % rx)
    # LocRead has to come first (TakeAuth and SyncSend call it), JsonString before TakeAuth
    order = [2, 0, 1, 3, 4]
    text = "\n".join(parts[i] for i in order)
    return mutate(text) if mutate else text


def build(mutate_dev=None, mutate_hdr=None):
    _counter[0] += 1
    n = _counter[0]
    hdr = HDR
    if mutate_hdr:
        hdr = _tmp / ("hdr%d.h" % n)
        hdr.write_text(mutate_hdr(read(HDR)), encoding="utf-8")
    prog = (PRELUDE.replace("%POLICY%", POLICY.as_posix()).replace("%LOCREC%", locrec_path().as_posix())
            .replace("%HDR%", hdr.as_posix()).replace("%DEVCODE%", dev_code(mutate_dev)))
    cpp = _tmp / ("p%d.cpp" % n)
    cpp.write_text(prog, encoding="utf-8")
    exe = _tmp / ("p%d.exe" % n if os.name == "nt" else "p%d" % n)
    return compile_cpp(cpp, exe)


def run(exe, *tokens):
    r = subprocess.run([str(exe), *tokens], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return [dict(re.findall(r"(\w+)=(\S*)", l[2:])) for l in r.stdout.splitlines() if l.startswith("S ")]


def last(*tokens):
    return run(_exe, *tokens)[-1]


def must_replace(text, old, new):
    assert text.count(old) == 1, "mutant anchor not found exactly once: %r (%d)" % (old[:80], text.count(old))
    return text.replace(old, new)


LOC_READ_RX = r"^static rtel::LocNow remoteTelemetryLocRead\("
GEN_LOAD = "__atomic_load_n(&remoteTelemetryLoc.gen, __ATOMIC_ACQUIRE)"


def acquire_before_coordinates(text):
    """True when the generation is an acquire load that comes before the first read of the coordinates."""
    g = text.find(GEN_LOAD)
    c = text.find("settings.location.fLat")
    return g >= 0 and c >= 0 and g < c


def setUpModule():
    global _tmp, _exe
    _tmp = Path(tempfile.mkdtemp(prefix="locdev3341_"))
    _exe = build()
    if _exe is None:
        raise unittest.SkipTest("no host C++ compiler")


def tearDownModule():
    if _tmp:
        shutil.rmtree(_tmp, ignore_errors=True)


PLACE = "loc=52.37,4.89,0"
OK_ECHO = 'reply=200|{"id":"abcdefghijklmno","lat":52.4,"lon":4.9}'
AUTH_ZERO = 'auth={"record":{"id":"r","lat":0,"lon":0},"token":"T"}'   # a login whose record holds no place: unsynced again


class Body(unittest.TestCase):
    """The PATCH body: one decimal through the one rounding rule, or null."""

    def test_one_decimal(self):
        self.assertEqual(last(PLACE, "body")["lb"], '{"lat":52.4,"lon":4.9}')

    def test_half_away_from_zero_on_the_float32_of_a_two_decimal_value(self):
        # 52.05 is the float32 52.0499992: printf("%.1f") would give 52.0, the one rule gives 52.1
        self.assertEqual(last("loc=52.05,4.95,0", "body")["lb"], '{"lat":52.1,"lon":5.0}')

    def test_negative_values(self):
        self.assertEqual(last("loc=-33.86,151.21,0", "body")["lb"], '{"lat":-33.9,"lon":151.2}')

    def test_minus_zero_is_gone(self):
        self.assertEqual(last("loc=-0.04,0.03,0", "body")["lb"], '{"lat":0.0,"lon":0.0}')

    def test_zero_zero_is_null(self):
        self.assertEqual(last("loc=0,0,0", "body")["lb"], '{"lat":null,"lon":null}')

    def test_opted_out_is_null_whatever_the_place(self):
        self.assertEqual(last("loc=52.37,4.89,1", "body")["lb"], '{"lat":null,"lon":null}')

    def test_one_axis_zero_is_a_place(self):
        self.assertEqual(last("loc=0,4.89,0", "body")["lb"], '{"lat":0.0,"lon":4.9}')


class Classify(unittest.TestCase):
    """What a reply to the PATCH means."""

    def cls(self, status_body, loc=PLACE):
        return last(loc, "cls=" + status_body)["cls"]

    def test_the_echo_of_the_sent_values_is_a_sync(self):
        self.assertEqual(self.cls('200|{"id":"a","lat":52.4,"lon":4.9}'), "SYNCED")

    def test_a_200_without_the_values_is_a_failure(self):
        self.assertEqual(self.cls('200|{"id":"a"}'), "FAIL")
        self.assertEqual(self.cls("200|"), "FAIL")

    def test_a_200_with_other_values_is_a_failure(self):
        self.assertEqual(self.cls('200|{"id":"a","lat":48.0,"lon":2.0}'), "FAIL")
        self.assertEqual(self.cls('200|{"id":"a","lat":null,"lon":null}'), "FAIL")

    def test_null_and_zero_both_mean_unset_when_null_was_sent(self):
        self.assertEqual(self.cls('200|{"id":"a","lat":null,"lon":null}', "loc=0,0,0"), "SYNCED")
        self.assertEqual(self.cls('200|{"id":"a","lat":0,"lon":0}', "loc=0,0,0"), "SYNCED")
        self.assertEqual(self.cls('200|{"id":"a","lat":52.4,"lon":4.9}', "loc=0,0,0"), "FAIL")

    def test_a_zero_echo_is_the_echo_of_null_and_nothing_else(self):
        # a PocketBase number field has no null: a PATCH with null is stored and answered as 0, so 0/0 is what the echo of "no location" looks like
        self.assertEqual(self.cls('200|{"id":"a","lat":0,"lon":0}', "loc=0,0,0"), "SYNCED")
        self.assertEqual(self.cls('200|{"id":"a","lat":0.0,"lon":0.0}', "loc=52.37,4.89,1"), "SYNCED")     # opted out: null was sent
        self.assertEqual(self.cls('200|{"id":"a","lat":0,"lon":0}'), "FAIL", "a real place that comes back as 0/0 was not stored")
        self.assertEqual(self.cls('200|{"id":"a","lat":0,"lon":4.9}', "loc=0,0,0"), "FAIL", "one axis at zero is a place on the equator, not 'no location'")

    def test_a_real_place_on_the_equator_is_echoed_as_such(self):
        self.assertEqual(self.cls('200|{"id":"a","lat":0,"lon":4.9}', "loc=0.01,4.89,0"), "SYNCED")

    def test_no_answer_5xx_and_401_wait_for_the_next_upload(self):
        for st in (0, 500, 502, 503, 401):
            self.assertEqual(self.cls("%d|" % st), "LATER", st)

    def test_every_other_status_is_a_failure(self):
        # ADR-337 decision 4 and its Must Not: only no answer, 5xx and 401 are retried; 403, 404, 408 and 429 are refusals too
        for st in (400, 403, 404, 405, 408, 422, 429):
            self.assertEqual(self.cls("%d|" % st), "FAIL", st)


class Send(unittest.TestCase):
    """The real remoteTelemetryLocSyncSend(), with a scripted transport."""

    def test_boot_state_is_unsynced_and_off_sends_nothing(self):
        self.assertEqual(last(PLACE, "tok=TOK")["due"], "1")
        s = last(PLACE, "on=0", "send")
        self.assertEqual((s["due"], s["writes"]), ("0", "0"))

    def test_a_confirmed_patch_marks_synced_and_is_a_separate_patch_with_one_decimal(self):
        s = last(PLACE, OK_ECHO, "send")
        self.assertEqual(s["method"], "PATCH")
        self.assertEqual(s["path"], "/api/collections/devices/records/abcdefghijklmno?fields=id,lat,lon")
        self.assertEqual(s["body"], '{"lat":52.4,"lon":4.9}')
        self.assertEqual(s["auth"], "1")
        self.assertEqual((s["gen"], s["synced"], s["due"], s["fails"]), ("1", "1", "0", "0"))

    def test_nothing_is_sent_when_nothing_is_due(self):
        s = last(PLACE, OK_ECHO, "send", "send")
        self.assertEqual(s["writes"], "1")

    def test_a_change_after_a_sync_is_sent_again(self):
        s = last(PLACE, OK_ECHO, "send", "loc=48.1,2.2,0", "bump", 'reply=200|{"id":"a","lat":48.1,"lon":2.2}', "send")
        self.assertEqual((s["writes"], s["body"], s["due"]), ("2", '{"lat":48.1,"lon":2.2}', "0"))

    def test_no_answer_and_5xx_keep_it_unsynced_without_counting_a_failure(self):
        for st in (0, 500, 503):
            s = last(PLACE, "reply=%d|" % st, "send")
            self.assertEqual((s["synced"], s["due"], s["failed"], s["fails"]), ("0", "1", "0", "0"), st)

    def test_it_rides_on_the_next_upload_after_a_network_failure(self):
        s = last(PLACE, "reply=503|", "send", OK_ECHO, "send")
        self.assertEqual((s["writes"], s["synced"], s["due"]), ("2", "1", "0"))

    def test_401_clears_the_token_and_stays_unsynced(self):
        s = last(PLACE, "reply=401|", "send")
        self.assertEqual((s["token"], s["due"], s["fails"]), ("", "1", "0"))

    def test_a_blocked_gateway_is_reported_to_the_caller(self):
        s = last(PLACE, 'reply=403|{"message":"otgw-blocked"}', "send")
        self.assertEqual(s["blocked"], "1")

    def test_403_404_408_429_count_a_failure_and_are_not_retried_every_minute(self):
        # a 403 that is not a block keeps the token: clearing it would log in again, mark the PATCH due again and loop once per upload
        for st in (403, 404, 408, 429):
            s = last(PLACE, "reply=%d|" % st, "send", "send", "send")
            self.assertEqual((s["writes"], s["fails"], s["failed"], s["due"]), ("1", "1", "1", "0"), st)
            self.assertNotEqual(s["token"], "", "a %d must not clear the token" % st)

    def test_a_400_counts_a_failure_and_waits_for_the_next_refresh(self):
        s = last(PLACE, "reply=400|", "send")
        self.assertEqual((s["failed"], s["fails"], s["due"], s["synced"]), ("1", "1", "0", "0"))
        s = last(PLACE, "reply=400|", "send", "send", "send")
        self.assertEqual((s["writes"], s["fails"]), ("1", "1"), "a failed sync is not retried every minute")

    def test_a_change_while_failed_does_not_retry_before_the_refresh(self):
        s = last(PLACE, "reply=400|", "send", "loc=48.1,2.2,0", "bump", "send")
        self.assertEqual((s["writes"], s["due"]), ("1", "0"))

    def test_a_200_without_the_values_counts_a_failure(self):
        s = last(PLACE, 'reply=200|{"id":"abcdefghijklmno"}', "send")
        self.assertEqual((s["failed"], s["fails"], s["synced"], s["due"]), ("1", "1", "0", "0"))

    def test_a_200_with_other_values_counts_a_failure(self):
        s = last(PLACE, 'reply=200|{"id":"a","lat":1.0,"lon":2.0}', "send")
        self.assertEqual((s["failed"], s["fails"], s["synced"]), ("1", "1", "0"))

    def test_a_change_during_a_running_patch_is_sent_afterwards(self):
        s = last(PLACE, OK_ECHO, "midbump", "send")
        self.assertEqual((s["gen"], s["synced"], s["due"]), ("2", "1", "1"), "the reply may only mark the generation that was read before the send")
        s = last(PLACE, OK_ECHO, "midbump", "send", "send")
        self.assertEqual((s["writes"], s["synced"], s["due"]), ("2", "2", "0"))

    def test_zero_zero_sends_null_and_null_or_zero_confirms_it(self):
        s = last("loc=0,0,0", 'reply=200|{"id":"a","lat":null,"lon":null}', "send")
        self.assertEqual((s["body"], s["synced"], s["due"]), ('{"lat":null,"lon":null}', "1", "0"))
        s = last("loc=0,0,0", 'reply=200|{"id":"a","lat":0,"lon":0}', "send")
        self.assertEqual((s["synced"], s["due"]), ("1", "0"))

    def test_opted_out_sends_null(self):
        s = last("loc=52.37,4.89,1", 'reply=200|{"id":"a","lat":null,"lon":null}', "send")
        self.assertEqual(s["body"], '{"lat":null,"lon":null}')

    def test_telemetry_off_sends_nothing_even_after_changes(self):
        s = last(PLACE, "on=0", "bump", "send", "bump", "send")
        self.assertEqual((s["writes"], s["due"]), ("0", "0"))

    def test_switching_on_later_sends_the_current_location(self):
        s = last(PLACE, "on=0", "bump", "send", "loc=48.1,2.2,0", "bump", "on=1", 'reply=200|{"id":"a","lat":48.1,"lon":2.2}', "send")
        self.assertEqual((s["writes"], s["body"], s["synced"]), ("1", '{"lat":48.1,"lon":2.2}', s["gen"]))


class Auth(unittest.TestCase):
    """The login reply and every token refresh end in the real remoteTelemetryTakeAuth(): it compares the record with the current values."""

    @staticmethod
    def rec(inner):
        return '{"record":{"id":"rec1","fw":"x",%s},"token":"T1"}' % inner   # the real order: PocketBase sorts the keys, the token comes last

    def test_equal_values_mark_the_current_generation_synced_without_a_patch(self):
        s = last(PLACE, "auth=" + self.rec('"lat":52.4,"lon":4.9'))
        self.assertEqual((s["synced"], s["due"], s["writes"]), ("1", "0", "0"))

    def test_other_values_mark_it_unsynced(self):
        s = last(PLACE, OK_ECHO, "send", "auth=" + self.rec('"lat":48.0,"lon":2.0'))
        self.assertEqual(s["due"], "1", "drift between gateway and record heals within one refresh")
        s = last(PLACE, OK_ECHO, "send", "auth=" + self.rec('"lat":48.0,"lon":2.0'), OK_ECHO, "send")
        self.assertEqual((s["writes"], s["due"]), ("2", "0"))

    def test_a_record_without_the_fields_is_unsynced(self):
        s = last(PLACE, "auth=" + self.rec('"label":""'))
        self.assertEqual(s["due"], "1")

    def test_null_record_equals_no_location(self):
        self.assertEqual(last("loc=0,0,0", "auth=" + self.rec('"lat":null,"lon":null'))["due"], "0")
        self.assertEqual(last("loc=0,0,0", "auth=" + self.rec('"lat":0,"lon":0'))["due"], "0")
        self.assertEqual(last("loc=52.37,4.89,1", "auth=" + self.rec('"lat":null,"lon":null'))["due"], "0")

    def test_a_record_with_a_place_differs_from_no_location(self):
        self.assertEqual(last("loc=0,0,0", "auth=" + self.rec('"lat":52.4,"lon":4.9'))["due"], "1")

    def test_a_zero_record_differs_from_a_real_place(self):
        # the record holds no location (a number field answers 0 for it), the gateway has a place: it has to be sent
        self.assertEqual(last(PLACE, "auth=" + self.rec('"lat":0,"lon":0'))["due"], "1")

    def test_the_next_refresh_lets_a_failed_sync_try_again(self):
        s = last(PLACE, "reply=400|", "send", "auth=" + self.rec('"label":""'))
        self.assertEqual((s["failed"], s["due"], s["fails"]), ("0", "1", "1"))
        s = last(PLACE, "reply=400|", "send", "auth=" + self.rec('"label":""'), OK_ECHO, "send")
        self.assertEqual((s["writes"], s["synced"], s["fails"]), ("2", "1", "1"))

    def test_at_most_one_attempt_per_refresh_when_the_server_cannot_store_it(self):
        # a schema without the fields: every refresh finds no fields (unsynced), every send gets a 200 without them
        toks = [PLACE, 'reply=200|{"id":"a"}']
        for _ in range(4):
            toks += ["send", "send", "auth=" + self.rec('"label":""')]
        s = last(*toks)
        self.assertEqual((s["writes"], s["fails"]), ("4", "4"), "4 refreshes (an hour), 4 tries")


class Wiring(unittest.TestCase):
    """The real call sites: pins on the source, because the upload and the login need a TLS connection."""

    def test_the_patch_is_its_own_request_after_the_batch_on_the_same_connection(self):
        dev = read(DEV)
        up = dev[dev.index("static rtel::Outcome remoteTelemetryUpload("):]
        up = up[:up.index("\n}\n")]
        i_loop = up.index("for (int attempt")
        i_send = up.index("remoteTelemetryLocSyncSend(c")   # TASK-3615: (c, &reuse)
        i_stop = up.index("c.stop(st > 0)")
        self.assertTrue(i_loop < i_send < i_stop, "after the batch (and its 401 retry), before the connection closes")
        self.assertRegex(up[max(0, i_send - 80):i_send], r"o == rtel::OUT_OK", "only after a stored batch")

    def test_the_location_is_never_merged_into_the_label_firmware_board_patch(self):
        dev = read(DEV)
        i = dev.index('PSTR("{\\"label\\":\\"\\",\\"fw\\"')
        line = dev[i:i + 200]
        self.assertNotIn("lat", line.split("\n")[0])
        fn = function_text(dev, r"^static bool remoteTelemetryLocSyncSend\(")
        self.assertIn('"PATCH"', fn)
        self.assertIn("?fields=id,lat,lon", fn)
        self.assertNotIn("fw", fn.replace("fwd", ""))

    def test_the_login_and_the_refresh_compare_through_take_auth(self):
        dev = read(DEV)
        ta = function_text(dev, r"^static bool remoteTelemetryTakeAuth\(")
        self.assertIn("rtel::locOnAuth(", ta)
        self.assertIn("remoteTelemetryTakeAuth()", function_text(dev, r"^static int remoteTelemetryLogin\("))
        self.assertIn("remoteTelemetryTakeAuth()", function_text(dev, r"^static int remoteTelemetryRefresh\("))

    def test_switching_telemetry_on_bumps_the_generation(self):
        dev = read(DEV)
        st = function_text(dev, r"^static void remoteTelemetryStart\(")
        self.assertIn("rtel::locBump(remoteTelemetryLoc);", st)
        self.assertTrue(st.index("remoteTelemetryWanted = true;") < st.index("rtel::locBump(remoteTelemetryLoc);"))

    def test_the_setting_hook_declares_and_calls_the_generation_bump(self):
        ev = read(FW / "RemoteTelemetryEvents.h")
        self.assertEqual(ev.count("remoteTelemetryLocationChanged"), 2, "a declaration and a no-op for builds without remote telemetry")
        self.assertIn("remoteTelemetryLocationChanged();", function_text(read(FW / "settingStuff.ino"), r"^static void locationChangedApply\("))

    def test_the_failure_counter_is_in_the_telemetry_status(self):
        self.assertIn("uint32_t locSyncFail;", read(FW / "RemoteTelemetry.h"))
        self.assertIn("h.locSyncFail = ", read(DEV))
        self.assertIn('je.field(F("loc_sync_fail"), rt.locSyncFail);', read(FW / "restAPI.ino"))

    def test_the_consent_version_does_not_move_for_this_field(self):
        # ADR-337 decision 7: same category and same rounding as the weather location already in the record; the text version stays 1
        self.assertRegex(read(POLICY), r"static const uint8_t CONSENT_VER_CURRENT = 1;")

    def test_the_boot_state_is_unsynced_and_nothing_is_stored(self):
        dev = read(DEV)
        self.assertRegex(dev, r"static rtel::LocSync remoteTelemetryLoc = \{1, 0, false, 0\};")
        self.assertNotRegex(function_text(dev, r"^static bool remoteTelemetryLocSyncSend\("), r"Preferences|prefs\.")


class Order(unittest.TestCase):
    """TASK-3341 R2: the generation is read before the coordinates (ADR-337 decision 2). A plain volatile read does not order the float loads
    that follow it: xtensa-esp32s3-elf-g++ 14.2 moved them above it in an inlined copy of the function (notes of TASK-3341). The ordering itself
    cannot run on this single-threaded MSVC host build, so these are source pins on the real function, with the pin shown red on both defects."""

    def test_the_real_function_reads_the_generation_with_acquire_before_the_coordinates(self):
        text = function_text(read(DEV), LOC_READ_RX)
        self.assertTrue(text, "remoteTelemetryLocRead() not found")
        self.assertTrue(acquire_before_coordinates(text), text)

    def test_the_pin_is_red_on_a_plain_read(self):
        text = function_text(read(DEV), LOC_READ_RX)
        plain = text.replace(GEN_LOAD, "remoteTelemetryLoc.gen")
        self.assertNotEqual(plain, text)
        self.assertFalse(acquire_before_coordinates(plain))

    def test_the_pin_is_red_when_the_coordinates_come_first(self):
        text = function_text(read(DEV), LOC_READ_RX)
        gen_line = "  n.gen = " + GEN_LOAD + ";\n"
        coords = "  const float la = settings.location.fLat, lo = settings.location.fLon;\n"
        self.assertEqual(text.count(gen_line), 1)
        self.assertEqual(text.count(coords), 1)
        swapped = text.replace(gen_line, "").replace(coords, coords + gen_line)
        self.assertFalse(acquire_before_coordinates(swapped))


class DebugLine(unittest.TestCase):
    """TASK-3341 R3: the refusal debug line. A 200 whose reply does not echo the sent place holds the stored place (0.1 degree); that text stays
    out of the telnet log and of any capture made from it. Other refusals keep the first 80 characters of the server text."""

    ECHO_OTHER = 'reply=200|{"id":"abcdefghijklmno","lat":10.1,"lon":20.2}'

    def test_a_200_that_does_not_echo_the_sent_place_logs_status_and_length_only(self):
        s = last(PLACE, self.ECHO_OTHER, "send")
        self.assertEqual((s["fails"], s["failed"]), ("1", "1"))
        self.assertIn("HTTP_200", s["dbg"])
        self.assertIn("bytes", s["dbg"])
        for leak in ("10.1", "20.2", "lat", "lon", "abcdefghijklmno"):
            self.assertNotIn(leak, s["dbg"])

    def test_another_refusal_still_logs_the_server_text(self):
        s = last(PLACE, "reply=400|boom", "send")
        self.assertEqual(s["fails"], "1")
        self.assertIn("HTTP_400:_boom", s["dbg"])

    def test_the_fourth_unanswered_patch_says_no_answer_and_not_refused_http(self):
        s = run(_exe, PLACE, "reply=0|", *["send"] * 4)[-1]
        self.assertEqual(s["fails"], "1")
        self.assertIn("no_answer", s["dbg"])
        self.assertNotIn("refused", s["dbg"])
        self.assertNotIn("HTTP", s["dbg"])

    def test_a_fourth_5xx_still_says_refused_with_the_status_and_text(self):
        s = run(_exe, PLACE, "reply=502|oops", *["send"] * 4)[-1]
        self.assertEqual(s["fails"], "1")
        self.assertIn("HTTP_502:_oops", s["dbg"])


class Bound(unittest.TestCase):
    """TASK-3341 R1 (ADR-337 decision 4, bounded): a PATCH that is not answered (no answer, 5xx, 401) is retried with the next upload three times in
    a row; the fourth counts as a failure and waits for the next login or refresh. A server that answers the batch but never the PATCH
    would otherwise cost every upload the 10 s read timeout, unseen in loc_sync_fail. Real remoteTelemetryLocSyncSend() with a scripted transport."""

    def test_three_unanswered_patches_wait_and_the_fourth_is_a_failure(self):
        for reply in ("reply=0|", "reply=500|", "reply=502|oops", "reply=503|"):
            st = run(_exe, PLACE, reply, *["send"] * 4)[2:]
            for i in range(3):
                self.assertEqual((st[i]["failed"], st[i]["fails"], st[i]["due"]), ("0", "0", "1"), (reply, i))
            self.assertEqual((st[3]["failed"], st[3]["fails"], st[3]["due"], st[3]["writes"]), ("1", "1", "0", "4"), reply)

    def test_after_the_bound_nothing_is_sent_until_the_next_login(self):
        st = run(_exe, PLACE, "reply=0|", *["send"] * 6, AUTH_ZERO, OK_ECHO, "send")
        self.assertEqual((st[5]["fails"], st[5]["writes"]), ("1", "4"))
        self.assertEqual((st[7]["fails"], st[7]["writes"]), ("1", "4"), "a failed sync is not retried every upload")
        self.assertEqual((st[8]["failed"], st[8]["due"]), ("0", "1"), "the login lets it try again")
        self.assertEqual((st[10]["synced"], st[10]["gen"], st[10]["writes"]), (st[10]["gen"], st[10]["gen"], "5"))

    def test_an_answer_resets_the_run(self):
        st = run(_exe, PLACE, "reply=0|", "send", "send", OK_ECHO, "send", "loc=48.1,2.2,0", "bump", "reply=0|", "send", "send", "send", "send")
        self.assertEqual(st[5]["synced"], st[5]["gen"], "the echo synced it")
        self.assertEqual(st[11]["fails"], "0", "three unanswered after the answer are still allowed")
        self.assertEqual(st[12]["fails"], "1")

    def test_a_login_resets_the_run(self):
        st = run(_exe, PLACE, "reply=0|", "send", "send", "send", AUTH_ZERO, "send", "send", "send", "send")
        self.assertEqual((st[4]["fails"], st[5]["failed"]), ("0", "0"))
        self.assertEqual(st[8]["fails"], "0", "three unanswered after the login are still allowed")
        self.assertEqual(st[9]["fails"], "1")

    def test_a_persistent_401_on_the_patch_alone_never_reaches_the_bound(self):
        """KNOWN GAP, pinned as it is: every 401 clears the token, the next upload logs in, and the login resets the run. One login per upload
        stays; the bound does not cover it."""
        toks = [PLACE, "reply=401|"]
        for _ in range(5):
            toks += ["send", AUTH_ZERO]
        st = run(_exe, *toks)
        self.assertTrue(all(x["fails"] == "0" for x in st))
        self.assertEqual(st[-2]["writes"], "5")


class Mutants(unittest.TestCase):
    """Each mutant breaks one rule of ADR-337; some case above must fail on it, and none may on the real code."""

    SCENARIOS = [
        ("midbump", [PLACE, OK_ECHO, "midbump", "send"], lambda s: s["due"] == "1" and s["synced"] == "1"),
        ("noecho", [PLACE, 'reply=200|{"id":"a"}', "send"], lambda s: s["synced"] == "0" and s["fails"] == "1"),
        ("fail_latch", [PLACE, "reply=400|", "send", "send", "send"], lambda s: s["writes"] == "1"),
        ("4xx_not_network", [PLACE, "reply=400|", "send"], lambda s: s["fails"] == "1"),
        ("zero_echo_for_null", ["loc=0,0,0", 'reply=200|{"id":"a","lat":0,"lon":0}', "send"], lambda s: s["synced"] == "1" and s["fails"] == "0"),
        ("zero_echo_for_place", [PLACE, 'reply=200|{"id":"a","lat":0,"lon":0}', "send"], lambda s: s["synced"] == "0" and s["fails"] == "1"),
        ("zero_record_vs_place", [PLACE, 'auth={"record":{"id":"r","lat":0,"lon":0},"token":"T"}'], lambda s: s["due"] == "1"),
        ("429_is_a_refusal", [PLACE, "reply=429|", "send", "send"], lambda s: s["fails"] == "1" and s["writes"] == "1"),
        ("403_is_a_refusal", [PLACE, "reply=403|", "send", "send"], lambda s: s["fails"] == "1" and s["writes"] == "1" and s["token"] != ""),
        ("200_logs_the_reply", [PLACE, DebugLine.ECHO_OTHER, "send"], lambda s: "10.1" not in s["dbg"] and "HTTP_200" in s["dbg"]),
        ("later_bound", [PLACE, "reply=0|", "send", "send", "send", "send"], lambda s: s["fails"] == "1" and s["writes"] == "4"),
        ("answer_resets_run", [PLACE, "reply=0|", "send", "send", OK_ECHO, "send", "loc=48.1,2.2,0", "bump", "reply=0|", "send", "send", "send"],
         lambda s: s["fails"] == "0"),
        ("login_resets_run", [PLACE, "reply=0|", "send", "send", "send", AUTH_ZERO, "send", "send", "send"], lambda s: s["fails"] == "0"),
        ("off", [PLACE, "on=0", "send"], lambda s: s["writes"] == "0" and s["due"] == "0"),
        ("auth_equal", [PLACE, OK_ECHO, "send", 'auth={"record":{"id":"r","lat":48.0,"lon":2.0},"token":"T"}'], lambda s: s["due"] == "1"),
        ("null_body", [("loc=0,0,0"), "body"], lambda s: s["lb"] == '{"lat":null,"lon":null}'),
        ("round_rule", ["loc=52.05,4.95,0", "body"], lambda s: s["lb"] == '{"lat":52.1,"lon":5.0}'),
    ]

    def failures(self, exe):
        bad = []
        for name, toks, ok in self.SCENARIOS:
            try:
                if not ok(run(exe, *toks)[-1]):
                    bad.append(name)
            except Exception:   # noqa: BLE001
                bad.append(name)
        return bad

    def check(self, tag, mutate_dev=None, mutate_hdr=None):
        self.assertEqual(self.failures(_exe), [], "the real code must pass every scenario")
        exe = build(mutate_dev, mutate_hdr)
        self.assertIsNotNone(exe)
        self.assertTrue(self.failures(exe), "mutant %s was not caught" % tag)

    def test_mutant_synced_generation_read_after_the_send(self):
        self.check("late_gen", lambda t: must_replace(t, "remoteTelemetryLoc.synced = now.gen;", "remoteTelemetryLoc.synced = remoteTelemetryLoc.gen;"))

    def test_mutant_a_200_without_the_echo_counts_as_synced(self):
        self.check("noecho", mutate_hdr=lambda t: must_replace(t, "? LOC_SYNCED : LOC_FAIL;", "? LOC_SYNCED : LOC_SYNCED;"))

    def test_mutant_a_failure_does_not_latch(self):
        self.check("nolatch", lambda t: must_replace(t, "remoteTelemetryLoc.failed = true;", ";"))

    def test_mutant_a_4xx_is_retried_like_a_network_error(self):
        self.check("4xx_later", mutate_hdr=lambda t: must_replace(t, "return LOC_LATER;\n  return LOC_FAIL;", "return LOC_LATER;\n  return LOC_LATER;"))

    def test_mutant_429_is_retried(self):
        self.check("429_later", mutate_hdr=lambda t: must_replace(t, "status >= 500 || status == 401)", "status >= 500 || status == 401 || status == 429)"))

    def test_mutant_403_is_retried(self):
        self.check("403_later", mutate_hdr=lambda t: must_replace(t, "status >= 500 || status == 401)", "status >= 500 || status == 401 || status == 403)"))

    def test_mutant_a_zero_echo_never_counts_as_no_location(self):
        self.check("unset_off", mutate_hdr=lambda t: must_replace(t, "r.unset = fabsf(r.lat) < 0.05f && fabsf(r.lon) < 0.05f;", "r.unset = false;"))

    def test_mutant_a_zero_echo_counts_for_a_real_place(self):
        self.check("zero_matches_place", mutate_hdr=lambda t: must_replace(t, "return fabsf(rec.lat - now.lat) < 0.05f && fabsf(rec.lon - now.lon) < 0.05f;", "return rec.unset || (fabsf(rec.lat - now.lat) < 0.05f && fabsf(rec.lon - now.lon) < 0.05f);"))

    def test_mutant_a_200_without_the_echo_logs_the_reply(self):
        self.check("200_logs_reply", lambda t: must_replace(t, "if (st == 200) DebugTf(", "if (false) DebugTf("))

    def test_mutant_no_bound_on_unanswered_patches(self):
        self.check("bound_off", mutate_hdr=lambda t: must_replace(t, "if (s.laterRun >= LOC_LATER_MAX) return LOC_FAIL;", "if (false) return LOC_FAIL;"))

    def test_mutant_the_bound_is_one_too_high(self):
        self.check("bound_four", mutate_hdr=lambda t: must_replace(t, "LOC_LATER_MAX = 3;", "LOC_LATER_MAX = 4;"))

    def test_mutant_an_answer_does_not_reset_the_run(self):
        self.check("synced_no_reset", mutate_hdr=lambda t: must_replace(t, "if (r == LOC_SYNCED) { s.laterRun = 0; return r; }", "if (r == LOC_SYNCED) return r;"))

    def test_mutant_a_login_does_not_reset_the_run(self):
        self.check("auth_no_reset", mutate_hdr=lambda t: must_replace(t, "  s.laterRun = 0;\n  s.failed = false;\n", "  s.failed = false;\n"))

    def test_mutant_off_is_ignored(self):
        self.check("off_ignored", mutate_hdr=lambda t: must_replace(t, "return on && s.gen != s.synced && !s.failed;", "return s.gen != s.synced && !s.failed;"))

    def test_mutant_the_login_compare_is_ignored(self):
        self.check("auth_ignored", mutate_hdr=lambda t: must_replace(t, "s.synced = locSame(rec, now) ? now.gen : now.gen - 1u;", "s.synced = now.gen;"))

    def test_mutant_no_null_body(self):
        self.check("nonull", mutate_hdr=lambda t: must_replace(t, "if (now.wantNull) return snprintf", "if (false) return snprintf"))

    def test_mutant_printf_rounding_instead_of_the_one_rule(self):
        self.check("printf_round", lambda t: must_replace(t, "n.lat = diagLocationTenth(la);", "n.lat = la;"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
