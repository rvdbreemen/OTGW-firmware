#!/usr/bin/env python3
"""TASK-3339 (register entry 703): the time of the gateway's own first message to the boiler exists in a stable build too, and a passed-on
frame of the thermostat does not set it.

In beta.813 otdOwnFirstFrameMs() read the timing statistics. Those exist only when _VERSION_PRERELEASE is defined, so a stable build did
not compile. They also count a frame of the thermostat, so a thermostat that spoke first and left could end the silence of SAT too early.

REAL CODE, from src/OTGW-firmware/OTDirect.ino: the "RMT frame count" block with otdBootSend(), the send part of sendMasterRequestAsync(),
otdThermostatServed() and otdOwnFirstFrameMs(); version.h as on dev and as the release flow leaves it. The stubs (line, clock, frame bridge)
are those of tests/test_ot_timing_rmt_frames_3522.py; the timing variables stand behind the same guard as in the firmware.
LIMIT: only these pieces are compiled without the define, not a whole stable image.

Red on the old code: OTGW_OTD_INO=<OTDirect.ino of 55ce1c423> python tests/test_own_first_frame_stable_3339.py
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_ot_timing_rmt_frames_3522 as R  # noqa: E402
from test_ot_timing_stable_route_3522 import prerelease_version, stable_version  # noqa: E402

VERSION = prerelease_version((R.FW / "version.h").read_text(encoding="utf-8").replace("\r\n", "\n"))
RMT = "#define OPENTHERM_TX_RMT\n"


def between(begin, end, text):
    a = text.index(begin)
    return text[a:text.index(end, a)]


def one(text, old, new):
    assert text.count(old) == 1, "expected once: %r" % old
    return text.replace(old, new)


def program(otd, stable, rmt=True):
    p = R.program(otd)
    p = one(p, "#define _VERSION_PRERELEASE beta.0\n", stable_version(VERSION) if stable else VERSION)
    if not rmt:
        p = one(p, RMT, "")
    stats = between("static OTTimingStats otdTiming = {};", "enum OTDirectRequestOrigin", p)
    p = one(p, stats, "#if defined(_VERSION_PRERELEASE)\n" + stats + "#endif\n")
    p = one(p, '#include "%s"\n' % R.HDR.as_posix(), '#if defined(_VERSION_PRERELEASE)\n#include "%s"\n#endif\n' % R.HDR.as_posix())
    p = p[:p.index("// tokens: t<us> clock;")]
    return p + ("static struct { struct { bool bThermostatConnected; } otd; } state;\nstatic bool otThermostatSeen = false;\n"
                + between("// --- otdThermostatServed begin", "// --- otdThermostatServed end", otd)
                + between("// --- otdOwnFirstFrameMs begin", "// --- otdOwnFirstFrameMs end", otd) + r"""
// t<ms> clock; g own frame; h thermostat frame, o the same with an override; b boot handshake; timer; busy / free; fail / ok; in / out thermostat
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    const char* a = argv[i];
    if (!strcmp(a, "timer")) otMaster.rmt = false;
    else if (!strcmp(a, "busy")) otMaster.ready = false;
    else if (!strcmp(a, "free")) otMaster.ready = true;
    else if (!strcmp(a, "fail")) otMaster.fail = true;
    else if (!strcmp(a, "ok")) otMaster.fail = false;
    else if (!strcmp(a, "in")) state.otd.bThermostatConnected = otThermostatSeen = true;
    else if (!strcmp(a, "out")) state.otd.bThermostatConnected = false;
    else if (a[0] == 't') g_us = (uint32_t)strtoul(a + 1, 0, 10) * 1000U;
    else if (a[0] == 'g') sendPart(0, OT_DIRECT_ORIGIN_GATEWAY);
    else if (a[0] == 'h') sendPart(0, OT_DIRECT_ORIGIN_THERMOSTAT);
    else if (a[0] == 'o') sendPart(0, OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN);
    else if (a[0] == 'b') otdBootSend(0);
    else return 2;
  }
  printf("own=%lu\n", (unsigned long)otdOwnFirstFrameMs());
  return 0;
}
""")


def build(otd, tmp, stable, rmt=True):
    cpp = Path(tmp) / "t.cpp"
    cpp.write_text(program(otd, stable, rmt), encoding="utf-8")
    exe = R.compile_cpp(cpp, Path(tmp) / "t.exe")
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    return exe


class Cases:
    STABLE = RMT_BUILT = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.error = None
        try:
            cls.exe = build(R.OTD, cls.tmp.name, cls.STABLE, cls.RMT_BUILT)
        except AssertionError as e:      # the old code in a stable build: each case reports the compiler message
            cls.error = str(e)

    def own(self, *tokens):
        self.assertIsNone(self.error, self.error)
        return R.run(self.exe, *tokens)["own"]

    def both(self, want, *tokens):
        for line in ([], ["timer"]) if self.RMT_BUILT else (["timer"],):
            self.assertEqual(self.own(*line, *tokens), want, "%s %s" % (line, tokens))

    def test_the_first_own_frame_counts_and_later_ones_do_not(self):
        self.both(0)
        self.both(2500, "t2500", "g", "t9000", "g")

    def test_the_boot_handshake_counts_from_its_start(self):
        self.both(800, "t800", "b", "t1900", "g")

    def test_a_frame_that_did_not_start_does_not_count(self):
        self.both(3000, "t1000", "busy", "g", "b", "t2000", "free", "fail", "g", "t3000", "ok", "g")

    def test_a_thermostat_that_leaves_does_not_start_the_clock(self):
        for frame in ("h", "o"):
            self.both(0, "in", "t1000", frame, "t9000", "out")
            self.both(9500, "in", "t1000", frame, "t9000", "out", "t9500", "g")

    def test_nothing_while_a_thermostat_is_served(self):
        self.both(0, "in", "t1000", "g")


class StableRmt(Cases, unittest.TestCase):
    STABLE, RMT_BUILT = True, True


class StableTimer(Cases, unittest.TestCase):
    STABLE, RMT_BUILT = True, False


class Prerelease(Cases, unittest.TestCase):
    STABLE, RMT_BUILT = False, True


class Mutants(unittest.TestCase):
    def test_every_frame_counts(self):
        old = "    if (origin == OT_DIRECT_ORIGIN_GATEWAY) otdNoteOwnFrame(millis());"
        self.assertEqual(R.OTD.count(old), 1, "mutation anchor moved, or code before the repair")
        with tempfile.TemporaryDirectory() as t:
            exe = build(R.OTD.replace(old, "    otdNoteOwnFrame(millis());"), t, True)
            self.assertEqual(R.run(exe, "in", "t1000", "h", "t9000", "out", "t9500", "g")["own"], 1000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
