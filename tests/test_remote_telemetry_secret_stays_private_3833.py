#!/usr/bin/env python3
"""TASK-3833, criteria 3 and 4: making the telemetry ID starts nothing, and the login secret goes only to the collection point.

  - The REAL remoteTelemetryLogin() and remoteTelemetryWriteJson() run on every answer of the server (logged in, enrolled first, refused,
    blocked, no answer). Everything that is sent and everything that goes to the debug text is kept. The secret must be in the body of the
    login and of the enrolment, and nowhere else.
  - Every place in the firmware that names the secret must be a place that is known here. A new one makes this test red.
  - remoteTelemetryMakeId() calls only the functions listed here: none of them makes a connection, a buffer or a secret.
Every check is also run on code with a fault put in, and must then fail.
Stand-ins: the connection, the answers, the parsing of the answers. NOT covered: the real network, and the text of a crash dump.
Run: python tests/test_remote_telemetry_secret_stays_private_3833.py
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hostcc  # noqa: E402  (tests/hostcc.py picks the compiler)

FW = HERE.parent / "src" / "OTGW-firmware"
DEVICE = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
SECRET = "5ec2e75ec2e75ec2e75ec2e75ec2e700"
LOGIN = "/api/collections/devices/auth-with-password"
ENROL = "/api/collections/devices/records?fields=id"
HEADS = ("static void remoteTelemetryWriteJson(", "static int remoteTelemetryLogin(")

PRELUDE = r"""
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <cstdarg>
#include <string>
#define PSTR(s) (s)
#define F(s) (s)
#define snprintf_P snprintf
#define _VERSION "2.0.0"
static std::string g_debug;
static void DebugTf(const char *f, ...) { char b[600]; va_list a; va_start(a, f); vsnprintf(b, sizeof(b), f, a); va_end(a); g_debug += b; }
#define DebugTln(x) DebugTf("%s\n", x)
struct RemoteTelemetryTls { std::string out; void print(const char *s) { out += s; } };
static struct { char host[64]; } remoteTelemetryCfg = {"host.invalid"};
static char remoteTelemetryUid[18] = "abcdefghij", remoteTelemetrySecret[33] = "@SECRET@";
static char remoteTelemetryResp[2048], remoteTelemetryToken[900] = "tok", remoteTelemetryDevId[20] = "dev";
static bool remoteTelemetryFwSynced = false;
static uint32_t remoteTelemetryLastRefresh = 0;
static uint32_t millis() { return 1; }
static const char *hardwareTypeName() { return "board"; }
static int g_answer[4], g_at = 0; static bool g_block = false;
static int remoteTelemetryReadStatus(RemoteTelemetryTls &, char *, size_t) { return g_answer[g_at++]; }
static bool remoteTelemetryTakeAuth() { return true; }
static void remoteTelemetryApplyRemote() {}
namespace rtel {
enum { OUT_OK, OUT_BLOCKED };
static int classifyReply(int, const char *) { return g_block ? OUT_BLOCKED : OUT_OK; }
static int parseRemote(const char *) { return 0; }
}
static int remoteTelemetryRemote = 0;
"""

MAIN = r"""
static void go(const char *name, int a, int b, int c, int d, bool block) {
  g_answer[0] = a; g_answer[1] = b; g_answer[2] = c; g_answer[3] = d; g_at = 0; g_block = block; g_debug.clear(); remoteTelemetryFwSynced = false;
  RemoteTelemetryTls t; bool bl = false;
  int st = remoteTelemetryLogin(t, bl);
  printf("@@%s %d %d\n%s\n##\n%s\n", name, st, (int)bl, t.out.c_str(), g_debug.c_str());
}
int main() {
  go("login", 200, 200, 0, 0, false); go("enrol", 400, 200, 200, 200, false); go("othersecret", 400, 400, 0, 0, false);
  go("enrolfails", 400, 500, 0, 0, false); go("secondfails", 400, 200, 500, 0, false); go("blocked", 403, 0, 0, 0, true); go("noanswer", 0, 0, 0, 0, false);
  return 0;
}
"""


def cut(text, head):
    i = text.index(head)
    return text[i:text.index("\n}\n", i) + 3]


def code(text):
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", text, flags=re.S))


def run(text):
    """{case: (status, blocked, sent, debug)} of the real login, or None without a host compiler."""
    work = Path(tempfile.mkdtemp(prefix="sec3833_"))
    try:
        src = PRELUDE.replace("@SECRET@", SECRET) + "".join(cut(text, h) for h in HEADS) + MAIN
        (work / "main.cpp").write_text(src, encoding="utf-8")
        exe = hostcc.compile_cpp(work / "main.cpp", work / "t.exe", std="c++20")
        if exe is None:
            return None
        out = subprocess.run([str(exe)], capture_output=True, timeout=60).stdout.decode().replace("\r", "")
        res = {}
        for part in out.split("@@")[1:]:
            head, rest = part.split("\n", 1)
            name, st, bl = head.split()
            sent, debug = rest.split("\n##\n", 1)
            res[name] = (int(st), int(bl), sent, debug)
        return res
    finally:
        shutil.rmtree(work, ignore_errors=True)


def leaks(res):
    """Requests other than login and enrolment that carry the secret, and debug text that does. Also a header or path with it."""
    bad = []
    for name, (_, _, sent, debug) in res.items():
        if SECRET in debug:
            bad.append((name, "debug"))
        for req in re.split(r"(?=(?:POST|PATCH|GET|PUT) /)", sent)[1:]:
            head, _, body = req.partition("\n\n")
            path = head.split()[1]
            if SECRET in head or (SECRET in body and path not in (LOGIN, ENROL)):
                bad.append((name, path))
    return bad


def owner(text, pos):
    """The name of the function that holds this position, or 'file' for a line outside every function."""
    if not text[text.rfind("\n", 0, pos) + 1].isspace():
        return "file"
    start = text.rfind("\n}\n", 0, pos)
    m = [x for x in re.finditer(r"^(?:static )?[\w:<> *&]+?(\w+)\([^;{}]*\) \{$", text[max(start, 0):pos], re.M)]
    return m[-1][1] if m else "file"


def places(files):
    found = set()
    for name, text in files.items():
        t = code(text)
        found |= {(name, owner(t, m.start())) for m in re.finditer(r"\bremoteTelemetrySecret\b", t)}
        found |= {(name, "key in " + owner(t, m.start())) for m in re.finditer(r'"secret"', t)}
    return found


def firmware():
    return {p.name: p.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
            for p in sorted(FW.iterdir()) if p.suffix in (".ino", ".h", ".cpp")}


KNOWN = {
    ("RemoteTelemetryDevice.h", "file"),                                # the variable itself
    ("RemoteTelemetryDevice.h", "remoteTelemetryLogin"),
    ("RemoteTelemetryDevice.h", "remoteTelemetryIdentity"),             # reads, makes and stores it
    ("RemoteTelemetryDevice.h", "key in remoteTelemetryIdentity"),
    ("RemoteTelemetryDevice.h", "key in remoteTelemetryApplyResetId"),  # removes it
    ("RemoteTelemetryDevice.h", "remoteTelemetryTask"),                 # only: is there one
    ("localRecording.h", "key in diagNameIsSecret"),                     # a word that masks other keys
}
MAKE_ID_CALLS = {"platformGetMacAddress", "sizeof", "nvs_open", "nvs_get_blob", "nvs_set_blob", "nvs_commit", "nvs_close",
                 "platformHardwareRandom", "memcpy", "DebugTf", "PSTR", "mbedtls_sha256", "telemetryIdFromDigest", "if", "for"}


def calls(text):
    body = code(cut(text, "static bool remoteTelemetryMakeId() {"))
    return set(re.findall(r"\b(\w+)\s*\(", re.sub(r'"[^"\n]*"', '""', body.split("{", 1)[1])))


class SecretStaysPrivate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run(DEVICE)
        cls.fw = firmware()

    def need(self):
        if self.r is None:
            self.skipTest("no host C++ compiler")

    def test_1_the_cases_do_what_they_say(self):
        self.need()
        self.assertEqual({k: v[:2] for k, v in self.r.items()},
                         {"login": (200, 0), "enrol": (200, 0), "othersecret": (409, 0), "enrolfails": (500, 0),
                          "secondfails": (500, 0), "blocked": (403, 1), "noanswer": (0, 0)})
        self.assertIn(SECRET, self.r["login"][2])
        self.assertEqual(self.r["enrol"][2].count(SECRET), 4)            # login 1, enrolment 2, login 1
        self.assertIn("enrolled as", self.r["enrol"][3])                 # the debug text is really kept
        self.assertIn("PATCH /api/collections/devices/records/dev", self.r["login"][2])

    def test_2_the_secret_goes_only_to_login_and_enrolment(self):
        self.need()
        self.assertEqual(leaks(self.r), [])

    def test_3_a_leak_is_found(self):
        self.need()
        for old, new in (('DebugTf(PSTR("telemetry: enrolled as %s\\r\\n"), remoteTelemetryUid);', 'DebugTf(PSTR("%s"), body);'),
                         ("  c.print(body);\n", "  c.print(body); DebugTf(PSTR(\"%s\"), body);\n"),
                         ("_VERSION, (const char *)hardwareTypeName()", "_VERSION, remoteTelemetrySecret")):
            self.assertEqual(DEVICE.count(old), 1, old)
            self.assertNotEqual(leaks(run(DEVICE.replace(old, new))), [], new)

    def test_4_every_place_with_the_secret_is_known(self):
        self.assertEqual(places(self.fw), KNOWN)

    def test_5_a_new_place_is_found(self):
        more = dict(self.fw)
        more["restAPI.ino"] += "\nstatic void leak() {\n  sendJson(remoteTelemetrySecret);\n}\n"
        self.assertEqual(places(more) - KNOWN, {("restAPI.ino", "leak")})

    def test_6_the_task_only_asks_whether_there_is_a_secret(self):
        t = code(cut(DEVICE, "static void remoteTelemetryTask(void *) {"))
        self.assertEqual(re.findall(r"[^\n]*remoteTelemetrySecret[^\n]*", t), ["      if (!remoteTelemetrySecret[0]) continue;"])

    def test_7_making_the_id_calls_nothing_else(self):
        self.assertEqual(calls(DEVICE) - MAKE_ID_CALLS, set())
        self.assertEqual(calls(DEVICE.replace("  uint8_t salt[16];\n", "  uint8_t salt[16]; remoteTelemetryStart();\n", 1)) - MAKE_ID_CALLS,
                         {"remoteTelemetryStart"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
