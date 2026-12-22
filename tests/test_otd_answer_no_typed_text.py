#!/usr/bin/env python3
"""TASK-3210 (ADR-302 decision 8): RM=, RS= and DP= on OT-Direct answer with the checked value only, never with free typed text.

The answer of a command goes to telnet, MQTT and the remote telemetry recorder. These three passed the typed argument on unchanged, so
text behind a valid value (RS=HBS<text>, RM=1:0<text>) or any text at all (DP=<text>) was recorded, up to 43 characters.

The forms of DP= and RS= are those of the PIC (other-projects/otgw-6.6/gateway.asm):
  SetDebugPtr  :4269  2 or 3 hex digits, else SE; answers 3 upper-case hex digits
  ResetCounter :4942  exactly H or W, B or P, S or H, else SE; answers those 3 letters
RM= does not exist on the PIC: a valid RM= keeps the answer it had, anything behind the number is refused with BV.

The REAL branches of handleOTDirectCommand() are cut from OTDirect.ino and compiled on the host; the queue, the modifier table and the
replies are recorded. OTGW_OTD_INO points at another copy, for old against new. Host evidence only, not bench.
Run: python tests/test_otd_answer_no_typed_text.py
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
from test_sat_pwm_override import compile_cpp  # noqa: E402

OTD_INO = Path(os.environ.get("OTGW_OTD_INO", REPO / "src" / "OTGW-firmware" / "OTDirect.ino"))
SRC = OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n")

PRE = r"""
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define F(s) (s)
#define PSTR(s) (s)
#define snprintf_P snprintf
#define siscanf sscanf          // the code before the fix used it
#define OTDDebugTf(...) ((void)0)
enum class OpenThermMessageType { WRITE_DATA = 1 };
enum class OpenThermMessageID { None = 0 };
struct OpenTherm { static unsigned long buildRequest(OpenThermMessageType, OpenThermMessageID id, unsigned) { return (unsigned long)id; } };
static bool otdWriteRefused = false;
static int g_sent = -1; static char g_mod[16] = "-", g_reply[64] = "";
static bool otCmdEnqueue(unsigned long id) { g_sent = (int)id; return true; }
static void setResponseModifier(uint8_t id, uint16_t v) { snprintf(g_mod, sizeof(g_mod), "%u=%04X", (unsigned)id, (unsigned)v); }
static void synthesizeResponse(const char* cmd, const char* v) { snprintf(g_reply, sizeof(g_reply), "%c%c: %s", cmd[0], cmd[1], v); }
static void otDirectBridgeProcessStatus(const char* s) { snprintf(g_reply, sizeof(g_reply), "%s", s); }
static bool run(const char* buf) {
  const char cmd0 = buf[0], cmd1 = buf[1];
  const char* value = buf + 3;
  char rspBuf[16]; (void)rspBuf;
  if (false) {}
"""
MAIN = r"""
  return !otdWriteRefused;
}
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    g_sent = -1; strcpy(g_mod, "-"); g_reply[0] = 0;
    bool ok = run(argv[i]);
    printf("%d|%d|%s|%s\n", ok ? 1 : 0, g_sent, g_mod, g_reply);
  }
  return 0;
}
"""


def branch(c0, c1):
    i = SRC.index("else if (cmd0 == '%s' && cmd1 == '%s') {" % (c0, c1))
    j = SRC.index("{", i)
    depth = 0
    for k in range(j, len(SRC)):
        depth += {"{": 1, "}": -1}.get(SRC[k], 0)
        if depth == 0:
            return SRC[i:k + 1]
    raise AssertionError(c0 + c1)


class AnswerHasNoTypedText(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(PRE + "\n".join(branch(*c) for c in ("RM", "RS", "DP")) + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("t.exe" if os.name == "nt" else "t"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if self.exe is None:
            self.skipTest("no host C++ compiler")

    def check(self, expect):
        out = subprocess.run([str(self.exe), *expect], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(len(out), len(expect))
        for (cmd, want), got in zip(expect.items(), out):
            with self.subTest(cmd=cmd):
                self.assertEqual(got, want)

    # each row: accepted | MsgID sent to the boiler | modifier stored | answer
    def test_dp_takes_two_or_three_hex_digits_like_the_pic(self):
        self.check({"DP=00": "1|-1|-|DP: 000", "DP=1f": "1|-1|-|DP: 01F", "DP=F8C": "1|-1|-|DP: F8C",
                    "DP=hello": "0|-1|-|SE", "DP=0": "0|-1|-|SE", "DP=1234": "0|-1|-|SE", "DP=1g": "0|-1|-|SE", "DP=12 ": "0|-1|-|SE"})

    def test_rs_takes_exactly_a_counter_code(self):
        codes = {"HBS": 116, "HPS": 117, "WPS": 118, "WBS": 119, "HBH": 120, "HPH": 121, "WPH": 122, "WBH": 123}
        self.check({"RS=" + c: "1|%d|-|RS: %s" % (n, c) for c, n in codes.items()})
        self.check({"RS=HBShello": "0|-1|-|SE", "RS=HBS ": "0|-1|-|SE", "RS=hello": "0|-1|-|SE", "RS=HB": "0|-1|-|SE", "RS=hbs": "0|-1|-|SE"})

    def test_rm_keeps_its_valid_answer(self):
        self.check({"RM=12:0000": "1|-1|12=0000|RM: 12:0000", "RM=1:3c00": "1|-1|1=3C00|RM: 1:3c00", "RM=127:FFFF": "1|-1|127=FFFF|RM: 127:FFFF",
                    "RM=5:1": "1|-1|5=0001|RM: 5:1"})

    def test_rm_refuses_text_behind_the_number(self):
        self.check({"RM=1:0hello": "0|-1|-|BV", "RM=1:3C00 x": "0|-1|-|BV", "RM=1:3C00F": "0|-1|-|BV", "RM=128:0": "0|-1|-|BV",
                    "RM=1:-3C0": "0|-1|-|BV", "RM=1:0x1F": "0|-1|-|BV", "RM=1: 3C0": "0|-1|-|BV", "RM=+1:3C0": "0|-1|-|BV", "RM= 1:3C0": "0|-1|-|BV",
                    "RM=0012:0": "0|-1|-|BV", "RM=:3C00": "0|-1|-|BV", "RM=1;3C00": "0|-1|-|BV", "RM=hello": "0|-1|-|BV", "RM=1": "0|-1|-|BV", "RM=1:": "0|-1|-|BV"})

    def test_no_other_command_answers_with_the_raw_argument(self):
        # RM= and RS= may pass it on, after their check; a new command that does so needs a row above
        users = [m.start() for m in re.finditer(r"synthesizeResponse\(buf, value\)", SRC)]
        allowed = [branch(*c) for c in ("RM", "RS")]
        self.assertEqual(len(users), sum(b.count("synthesizeResponse(buf, value)") for b in allowed))


if __name__ == "__main__":
    unittest.main(verbosity=2)
