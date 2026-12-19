#!/usr/bin/env python3
"""TASK-3578 (2.x port of 1.x TASK-3474, GH #710): a command answer between T and R no longer breaks the (T,R) pairing.

Uses the harness of test_ot_log_order.py: the real processOT(), processOTnonFrameLine() and the park helpers from
OTGW-Core.ino, compiled on the host. The stub reportOTGWEvent() records the line, so command answers show up in the
stream in order.

S1 (GH #710): GW=1 with a CS override. The thermostat writes TSet=0 (T1), the PIC prints "CS: 55.00" (answer to the
CS= refresh), then the gateway writes TSet=55 to the boiler (R1). The T1 frame must be marked <ignored> (substituted,
not published as canonical TSet) and the log must keep PIC order: T1, CS answer, R1.
On origin/dev before the fix T1 is printed as a real value when the CS answer arrives (the bug).
S2: a line parked behind a T whose R never comes is handled by serviceDeferredOTlines() once 500 ms passed, after the
T frame, and the T frame is then a normal (not ignored) frame.
OTGW_CORE_INO points at another copy of OTGW-Core.ino (old-vs-fix). Run: python tests/test_ot_pairing_deferred_lines.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_ot_log_order as h  # noqa: E402

PRE = h.PRE.replace("static void reportOTGWEvent(...) {}",
                    "static void reportOTGWEvent(const char* s, char, bool) { g_stream.push_back(std::string(\"EVENT \") + s); }")

MAIN = r'''
static void feed(const char* s, unsigned at) { g_clock_ms = at; processOT(s, (int)strlen(s), false, false, false); }
int main(int argc, char** argv) {
  if (argv[1][0] == '1') {
    feed("T10010000", 10000);   // thermostat: Write TSet = 0.00
    feed("CS: 55.00", 10010);   // PIC answer to CS=, no OT frame
    feed("R10013700", 10050);   // gateway: Write TSet = 55.00 to the boiler
    feed("B50013700", 10300);   // boiler: Write-Ack 55.00
    feed("T00000300", 11000);
    feed("B40000300", 11100);
  } else {
    feed("B40000300", 9000);    // something held before
    feed("T10010000", 10000);   // thermostat frame, no R will follow
    feed("CS: 55.00", 10010);   // parked behind it
    g_clock_ms = 10200; SERVICE();   // still inside the window: nothing happens
    g_stream.push_back("MARK");      // what was handled before the window closed sits above this line
    g_clock_ms = 10600; SERVICE();   // window closed: T printed, then the line
  }
  for (auto& l : g_stream) printf("%s\n", l.c_str());
  return 0;
}
'''


def run(scenario):
    body = h.region(h.CORE.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "t.cpp"
        has = "void serviceDeferredOTlines()" in body   # absent before the fix: S1 then fails on behaviour, not on compile
        svc = "#define SERVICE() serviceDeferredOTlines()\n" if has else "#define SERVICE() ((void)0)\n"
        cpp.write_text(PRE + body + svc + MAIN, encoding="utf-8")
        exe = h.compile_cpp(cpp, Path(d) / "t.exe")
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return subprocess.run([str(exe), scenario], capture_output=True, text=True, check=True).stdout.splitlines()


class Pairing(unittest.TestCase):
    def test_s1_answer_between_t_and_r(self):
        lines = run("1")
        t1 = [i for i, l in enumerate(lines) if "T10010000" in l]
        cs = [i for i, l in enumerate(lines) if l.startswith("EVENT CS: 55.00")]
        r1 = [i for i, l in enumerate(lines) if "R10013700" in l]
        self.assertEqual((len(t1), len(cs), len(r1)), (1, 1, 1), "\n".join(lines))
        self.assertIn("<ignored>", lines[t1[0]], "T1 was published as a real TSet (GH #710):\n" + "\n".join(lines))
        self.assertLess(t1[0], cs[0], "\n".join(lines))
        self.assertLess(cs[0], r1[0], "\n".join(lines))
        self.assertIn("00:00:10.000", lines[t1[0]])   # per-frame arrival stamp kept (TASK-3234)

    def test_s2_window_closes(self):
        lines = run("2")
        mark = lines.index("MARK")
        before = lines[:mark]
        self.assertFalse(any("T10010000" in l or "CS: 55.00" in l for l in before), "\n".join(lines))
        after = [l for l in lines if "T10010000" in l or "CS: 55.00" in l]
        self.assertEqual(len(after), 2, "\n".join(lines))
        self.assertIn("T10010000", after[0])
        self.assertNotIn("<ignored>", after[0])
        self.assertTrue(after[1].startswith("EVENT CS: 55.00"), "\n".join(lines))


if __name__ == "__main__":
    if "--print" in sys.argv:
        print("\n".join(run(sys.argv[-1])))
    else:
        unittest.main()
