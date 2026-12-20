#!/usr/bin/env python3
"""TASK-2905 AC1: a SATTICK line reaches the remote telemetry recorder with SAT debug off, goes to telnet only with SAT debug
on, and is never recorded twice.

Part A (compiled on the host): the REAL `#define SATTickTf` line cut from SATcontrol.ino, with DebugTf (telnet) and
remoteTelemetrySatTickf (recorder) replaced by counters. SAT debug on: 1 telnet, 0 recorder. SAT debug off: 0 telnet,
1 recorder. Every argument is evaluated once on either path.
Part B (text pins): the recorder only takes a tick whose format is one of rtel::SAT_FORMATS (RemoteTelemetryDevice.h,
remoteTelemetrySatTick: "if (fi < 0) return;" drops anything else silently), so every SATTickTf call site in SATcontrol.ino
must carry exactly one of those two literals; a drifted format would never reach the recorder.
Limit: this is host evidence of the routing and of the format link. It does not show a unit recording a SATTICK on a
bench (the real remoteTelemetrySatTickf and its ring are not compiled here); that stays a bench or field row.
Mutants (each must fail): branches swapped; both sinks always; recorder dropped; a call-site format changed (separate test).
Run: python tests/test_sat_tick_recorder_route_2905.py
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = HERE.parent / "src" / "OTGW-firmware"
SAT = (SRC / "SATcontrol.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
CODEC = (SRC / "RemoteTelemetryCodec.h").read_text(encoding="utf-8").replace("\r\n", "\n")

MACRO_RE = re.compile(r"^#define SATTickTf\(fmt, \.\.\.\).*$", re.M)

PRE = r'''
#include <cstdio>
#include <cstdarg>
struct { struct { bool bSAT = false; } debug; } state;
static int g_telnet = 0, g_rec = 0, g_evals = 0;
static void sink(const char *, ...) {}   // takes the arguments like the real printf-style sinks, so they are evaluated
#define DebugTf(fmt, ...) do { g_telnet++; sink(fmt, ##__VA_ARGS__); } while (0)
#define remoteTelemetrySatTickf(fmt, ...) do { g_rec++; sink(fmt, ##__VA_ARGS__); } while (0)
static int arg() { return ++g_evals; }
'''

MAIN = r'''
int main() {
  state.debug.bSAT = true;  g_telnet = g_rec = g_evals = 0;
  SATTickTf("x=%d y=%d", arg(), arg());
  printf("ON telnet=%d rec=%d evals=%d\n", g_telnet, g_rec, g_evals);
  state.debug.bSAT = false; g_telnet = g_rec = g_evals = 0;
  SATTickTf("x=%d y=%d", arg(), arg());
  printf("OFF telnet=%d rec=%d evals=%d\n", g_telnet, g_rec, g_evals);
  return 0;
}
'''


def run_macro(macro_line):
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "t.cpp"
        cpp.write_text(PRE + macro_line + "\n" + MAIN, encoding="utf-8")
        exe = compile_cpp(cpp, Path(d) / "t.exe")
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        import subprocess
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return dict((l.split()[0], l.split()[1:]) for l in r.stdout.splitlines())


def tick_sites(text):
    """The first string literal of every SATTickTf( call (PSTR("...") with its escapes left as written)."""
    return re.findall(r'SATTickTf\(PSTR\("((?:[^"\\]|\\.)*)"\)', text)


def sat_formats(text):
    block = text[text.index("SAT_FORMATS[2] = {"):]
    block = block[:block.index("};")]
    lits = re.findall(r'"((?:[^"\\]|\\.)*)"', block)
    # the first format is split over three adjacent literals: join them until a literal ends in \r\n
    out, cur = [], ""
    for s in lits:
        cur += s
        if cur.endswith("\\r\\n"):
            out.append(cur)
            cur = ""
    return out


class SatTickRoute(unittest.TestCase):
    def test_macro_routes_by_the_sat_debug_flag(self):
        m = MACRO_RE.search(SAT)
        self.assertIsNotNone(m)
        got = run_macro(m.group(0))
        self.assertEqual(got["ON"], ["telnet=1", "rec=0", "evals=2"])
        self.assertEqual(got["OFF"], ["telnet=0", "rec=1", "evals=2"])

    def test_mutants_of_the_macro_fail(self):
        m = MACRO_RE.search(SAT).group(0)
        mutants = {
            "branches swapped": m.replace("if (state.debug.bSAT)", "if (!state.debug.bSAT)"),
            "both sinks": m.replace("else remoteTelemetrySatTickf", "; remoteTelemetrySatTickf"),
            "recorder dropped": re.sub(r"else remoteTelemetrySatTickf\(fmt, ##__VA_ARGS__\);", ";", m),
        }
        ok = {"ON": ["telnet=1", "rec=0", "evals=2"], "OFF": ["telnet=0", "rec=1", "evals=2"]}
        for name, mm in mutants.items():
            self.assertNotEqual(mm, m, name)
            self.assertNotEqual(run_macro(mm), ok, name)

    def test_every_call_site_carries_a_recorder_format(self):
        formats = sat_formats(CODEC)
        self.assertEqual(len(formats), 2)
        sites = tick_sites(SAT)
        self.assertGreaterEqual(len(sites), 2)
        for s in sites:
            self.assertIn(s, formats, "a SATTICK format the recorder would drop: " + s[:60])
        self.assertEqual(set(sites), set(formats))   # and both recorder formats have a producer

    def test_a_drifted_call_site_format_is_caught(self):
        formats = sat_formats(CODEC)
        bad = SAT.replace("SATTICK target=%.1f mode=%d", "SATTICK target=%.2f mode=%d", 1)
        self.assertNotEqual(bad, SAT)
        self.assertTrue(any(s not in formats for s in tick_sites(bad)))

    def test_recorder_function_drops_unknown_formats_and_checks_active(self):
        dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        i = dev.index("void remoteTelemetrySatTickf(const char *fmt, ...) {")
        body = dev[i:dev.index("\n}\n", i)]
        self.assertIn("if (!remoteTelemetryActive) return;", body)
        self.assertIn("if (fi < 0) return;", body)
        self.assertIn("remoteTelemetry.satTick(tMs, fi, text)", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
