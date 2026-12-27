#!/usr/bin/env python3
"""TASK-3901: the reboot event of remote telemetry carries the reason why the firmware restarted itself.

REAL CODE, cut out of src/ and compiled on the host: the reason store of helperStuff.ino (between "TASK-1447 begin" and "TASK-1447 end"),
its use in updateRebootLog(), and remoteTelemetryEvBoot() of RemoteTelemetryDevice.h. The event writer is a stand-in that prints the fields.
Old-vs-new: nothing here names a function that only the new code has, so the old code compiles and its empty third field goes red.
The texts themselves: every call that can store a reason passes a fixed text, so no name, address or setting can be sent.
NOT COVERED: that the chip keeps the record over a restart, and the way to the collection point (bench).
Run: python tests/test_remote_telemetry_restart_reason_3901.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rtc_records_host import include_for  # noqa: E402
from test_reboot_reason import LOGFN, STUBS  # noqa: E402
from test_sat_published_curve import compile_cpp  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"

EVENT = r"""
namespace rtel { enum { EV_REBOOT = 21 }; }
static bool remoteTelemetryRebootSent = false, remoteTelemetryActive = true;
static struct { struct { unsigned iRebootCount = 7; } uptime; } state;
static void platformResetReason(char *b, size_t n) { snprintf(b, n, "%s", g_softReset ? "Software reset (3)" : "Other reset"); }
struct RemoteTelemetryEv {
  void u(unsigned v) { printf("|%u", v); }
  void textz(const char *s) { printf("|%s", s); }
  void send(int t) { printf("|EV%d\n", t); }
};
"""

MAIN = r"""
static void boot(const char *tag, bool soft, bool logFirst = true) {
  char line[160];
  g_softReset = soft;
  captureRebootReason();
  if (logFirst) buildLine(line, sizeof(line));     // updateRebootLog() runs long before telemetry starts
  remoteTelemetryRebootSent = false;
  printf("%s", tag);
  remoteTelemetryEvBoot();
  remoteTelemetryEvBoot();                         // a second start of the capture in the same boot sends nothing
}
int main() {
  memset(&g_rtcRebootReason, 0xA5, sizeof(g_rtcRebootReason));
  boot("poweron", false);
  storeRebootReason("[nightly] scheduled restart");
  boot("nightly", true);
  boot("no_reason_stored", true);
  storeRebootReason("[nightly] scheduled restart");
  boot("crash_in_shutdown", false);
  boot("after_the_crash", true);
  storeRebootReason("User reboot (/ReBoot)");
  boot("event_before_log", true, false);
  return 0;
}
"""


def cut(src, start):
    i = src.index(start)
    return src[i:src.index("\n}\n", i) + 3]


class RestartReasonInTheEvent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        helper = (FW / "helperStuff.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        store = helper[helper.index("// TASK-1447 begin"):helper.index("// TASK-1447 end")]
        i = helper.index("  // TASK-1447: the reason doRestart() stored")
        use = helper[i:helper.index("\n", helper.index("g_bootRestartReasonValid = false;", i)) + 1]
        dev = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        with tempfile.TemporaryDirectory() as t:
            cpp = Path(t) / "t.cpp"
            cpp.write_text(STUBS + include_for(store) + store + LOGFN % use + EVENT + cut(dev, "static void remoteTelemetryEvBoot() {") + MAIN, encoding="utf-8")
            exe = compile_cpp(cpp, Path(t) / "t.exe")
            if exe is None:
                raise unittest.SkipTest("no host C++ compiler")
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        cls.lines = out.splitlines()
        cls.rows = {x.split("|")[0]: x.split("|")[1:] for x in cls.lines}

    def test_a_restart_by_the_firmware_sends_its_reason(self):
        self.assertEqual(self.rows["nightly"], ["7", "Software reset (3)", "[nightly] scheduled restart", "EV21"])
        self.assertEqual(self.rows["event_before_log"][2], "User reboot (/ReBoot)")

    def test_any_other_reset_sends_no_reason(self):
        for tag in ("poweron", "no_reason_stored", "crash_in_shutdown", "after_the_crash"):
            self.assertEqual(self.rows[tag][2:], ["", "EV21"], tag)

    def test_one_event_per_boot(self):
        self.assertEqual(len(self.lines), 6, self.lines)


# The functions that hand a reason on: they may pass their own parameter or the stored text. Every other call must hold a fixed text.
PASS_ON = {
    ("FSexplorer.ino", "requestDeferredReboot", "rebootReason"): 2,                              # doRedirect(), its callers are checked too
    ("helperStuff.ino", "doRestart", "g_rebootReason"): 1,                                       # performDeferredReboot()
    ("helperStuff.ino", "storeRebootReason", "str"): 1,                                          # doRestart()
    ("helperStuff.ino", "storeRebootReason", "g_bootRestartReasonValid ? g_bootRestartReason : reason"): 1,
}
CALL = re.compile(r"\b(doRestart|requestDeferredReboot|storeRebootReasonUnlessPending|storeRebootReason|doRedirect)\s*\(")
TEXT = re.compile(r'"(?:[^"\\]|\\.)*"\Z')


def without_comments(src):
    return re.sub(r'("(?:[^"\\\n]|\\.)*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or " ", src, flags=re.S)


def reasons(files):
    """(file, function, last argument) of every call; a declaration or definition has a type before the parameter name and is left out."""
    for name, src in files:
        src = without_comments(src)
        inside = [m.span() for m in re.finditer(r'"(?:[^"\\\n]|\\.)*"', src)]                   # a log text can name one of the functions
        for m in CALL.finditer(src):
            if any(x < m.start() < y for x, y in inside):
                continue
            depth, quoted, args, k = 1, False, [""], m.end()
            while depth:
                c = src[k]
                if quoted and c == "\\":
                    args[-1] += src[k:k + 2]
                    k += 2
                    continue
                quoted ^= c == '"'
                depth += 0 if quoted else (c in "([{") - (c in ")]}")
                if c == "," and depth == 1 and not quoted:
                    args.append("")
                elif depth:
                    args[-1] += c
                k += 1
            last = " ".join(args[-1].split())
            if not re.match(r"const char ?\*", last):
                yield name, m.group(1), last


class OnlyFixedTexts(unittest.TestCase):
    def variable(self, files):
        found, left = [], dict(PASS_ON)
        for call in reasons(files):
            if TEXT.match(call[2]):
                found.append(call[2])
            elif left.get(call, 0) > 0:
                left[call] -= 1
            else:
                yield call
        self.found = found

    def files(self):
        return [(p.name, p.read_text(encoding="utf-8")) for p in sorted(FW.iterdir()) if p.suffix in (".ino", ".h", ".cpp")]

    def test_every_reason_is_a_fixed_text(self):
        self.assertEqual(list(self.variable(self.files())), [])
        self.assertGreaterEqual(len(self.found), 13, self.found)
        print("\n".join(sorted(set(self.found))))
        for t in self.found:
            self.assertNotIn("%", t)
            self.assertLessEqual(len(t) - 2, 80, t)

    def test_a_variable_text_is_noticed(self):
        for call in ("doRestart(settings.sHostname);", 'requestDeferredReboot(CSTR(String("x") + ip));', 'doRedirect("a, b", 1, "./", why);',
                     'doRestart("fixed" + name);'):
            self.assertEqual(len(list(self.variable(self.files() + [("x.ino", "void f() { %s }" % call)]))), 1, call)


if __name__ == "__main__":
    unittest.main(verbosity=2)
