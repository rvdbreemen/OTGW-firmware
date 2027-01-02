#!/usr/bin/env python3
"""TASK-3601: host test for satCsNotDeliveredDecide(), cut out of SATcontrol.ino between its markers and
compiled as it is, and for satCsDeliveryWatch(), the function around it that decides when SAT watches at all,
plus the wiring that carries the verdict to REST, MQTT, the web UI and telnet.

Background (GH 709): on a PIC board the PIC acknowledges CS= on the serial link but only puts the value into a
MsgID 1 write the thermostat sends (gateway.asm:2799-2811). A thermostat that sends MsgID 1 only during its own
heat demand leaves SAT with CH enable alone. The firmware sees every MsgID 1 frame to (R) and from (B) the boiler;
no such frame for 120 s while SAT holds CH=1 and a CS of 8 C or more means its setpoint does not reach the boiler.

The harness reads a timeline on stdin, one line per loop pass: "<now_ms> <watching 0/1> <last_frame_ms>"
(last_frame_ms 0 = none since boot), and prints "<now_ms> <verdict> <since_s>" per line. The watch start is kept
inside the harness between lines, as the firmware keeps it between loop passes.

OTGW_SAT_INO points at another copy (e.g. `git show HEAD~1:src/OTGW-firmware/SATcontrol.ino`) for old-vs-fix.
OTGW_CS_TIMELINE points at a local timeline file (for example one made from a field capture) to replay it.

Run: python tests/test_sat_cs_delivery.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = REPO / "src" / "OTGW-firmware"
SAT_INO = Path(os.environ.get("OTGW_SAT_INO", SRC / "SATcontrol.ino"))

MAIN = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
@BODY@
int main() {
  uint32_t watchSince = 0;
  unsigned long now, last; int watching;
  while (scanf("%lu %d %lu", &now, &watching, &last) == 3) {
    uint32_t since = 0;
    bool r = satCsNotDeliveredDecide(watching != 0, (uint32_t)now, (uint32_t)last, watchSince, since);
    printf("%lu %d %lu\n", now, r ? 1 : 0, (unsigned long)(since / 1000UL));
  }
  return 0;
}
"""


# The real satCsDeliveryWatch() with stand-ins for what it reads and prints. Arguments: "name=value" for each state field that
# differs from "everything is right for the warning", and "seconds=<n>" for the length. One pass per second, 0 to 130 s, no MsgID 1 frame at all.
# Each telnet line is printed as "LOG <second> <line>", then the verdict, the second of the first warning, both line counts and the mark (TASK-3945).
WATCH_MAIN = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define PSTR(x) x
static uint32_t fakeNow = 1000;
static uint32_t millis() { return fakeNow; }
static int narrated = 0, debugLines = 0;
template<typename... A> static void satNarratef_P(const char* f, A... a) { narrated++; char b[200]; snprintf(b, sizeof b, f, a...); }
template<typename... A> static void SATDebugTf(const char* f, A... a) { debugLines++; char b[200]; snprintf(b, sizeof b, f, a...); printf("LOG %lu %s", (unsigned long)(fakeNow / 1000 - 1), b); }
struct { struct { bool bSimulation = false; } sat; } settings;
struct {
  struct { bool bActive = true, bLastSentValid = true, bCsNotDelivered = false, bCsNotDeliveredSeen = false; int iLastSentCH = 1; float fLastSentCS = 45.0f;
           uint32_t iCsBusFrameMs = 0, iCsWatchSinceMs = 0; } sat;
  struct { bool bGatewayModeKnown = true, bGatewayMode = true, bPSmode = false; } otBus;
} state;
static bool _sat_chSentValid = true;
static bool pic = true, otDirect = false;
static bool isPICEnabled() { return pic; }
static bool hasOTCommandInterface() { return pic || otDirect; }   // as in OTGW-firmware.h
@BODY@
int main(int argc, char** argv) {
  int seconds = 130;
  for (int i = 1; i < argc; i++) {
    char* eq = strchr(argv[i], '='); if (!eq) return 3;
    *eq = 0; const char* n = argv[i]; const double v = atof(eq + 1);
    if (!strcmp(n, "seconds"))              seconds = (int)v;
    else if (!strcmp(n, "otdirect"))             { otDirect = v != 0; pic = !otDirect; }
    else if (!strcmp(n, "active"))          state.sat.bActive = v != 0;
    else if (!strcmp(n, "simulation"))      settings.sat.bSimulation = v != 0;
    else if (!strcmp(n, "modeknown"))       state.otBus.bGatewayModeKnown = v != 0;
    else if (!strcmp(n, "gatewaymode"))     state.otBus.bGatewayMode = v != 0;
    else if (!strcmp(n, "psmode"))          state.otBus.bPSmode = v != 0;
    else if (!strcmp(n, "csvalid"))         state.sat.bLastSentValid = v != 0;
    else if (!strcmp(n, "chvalid"))         _sat_chSentValid = v != 0;
    else if (!strcmp(n, "ch"))              state.sat.iLastSentCH = (int)v;
    else if (!strcmp(n, "cs"))              state.sat.fLastSentCS = (float)v;
    else return 3;
  }
  int first = -1;
  for (int t = 0; t <= seconds; t++) {
    fakeNow = 1000 + (uint32_t)t * 1000;
    satCsDeliveryWatch();
    if (first < 0 && state.sat.bCsNotDelivered) first = t;
  }
  printf("%d %d %d %d %d\n", state.sat.bCsNotDelivered ? 1 : 0, first, narrated, debugLines, state.sat.bCsNotDeliveredSeen ? 1 : 0);
  return 0;
}
"""


def extract_watch(src: str) -> str:
    a = src.index("static uint32_t _sat_csndLogMs = 0;")
    b = src.index("\n}\n", src.index("static void satCsDeliveryWatch()", a)) + 3
    return extract(src) + src[a:b]


def extract(src: str) -> str:
    a = src.index("// --- satCsNotDeliveredDecide begin")
    b = src.index("// --- satCsNotDeliveredDecide end")
    return src[a:b]


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


class Decide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        cpp = d / "t.cpp"
        cpp.write_text(MAIN.replace("@BODY@", extract(_read(SAT_INO))))
        cls.exe = compile_cpp(cpp, d / "t.exe")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def run_timeline(self, rows):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        text = "".join("%d %d %d\n" % r for r in rows)
        out = subprocess.run([str(self.exe)], input=text, capture_output=True, text=True, check=True).stdout
        return [tuple(int(x) for x in ln.split()) for ln in out.split("\n") if ln.strip()]

    @staticmethod
    def timeline(t_end_s, frames_s, watch=lambda t: True, step_s=1, t0_ms=1000):
        """Loop passes every step_s; frames_s = frame times in s; returns harness rows."""
        rows, last, fi = [], 0, 0
        frames = sorted(frames_s)
        for t in range(0, t_end_s + 1, step_s):
            while fi < len(frames) and frames[fi] <= t:
                last = t0_ms + frames[fi] * 1000
                fi += 1
            rows.append((t0_ms + t * 1000, 1 if watch(t) else 0, last))
        return rows

    def verdict_at(self, out, t_s, t0_ms=1000):
        for now, v, _ in out:
            if now == t0_ms + t_s * 1000:
                return v
        raise KeyError(t_s)

    def test_regular_frames_never_warn(self):
        # A thermostat that sends MsgID 1 every second: never a warning, over 30 minutes.
        out = self.run_timeline(self.timeline(1800, range(0, 1801)))
        self.assertEqual(sum(v for _, v, _ in out), 0)

    def test_frames_every_100_s_never_warn(self):
        # A slow master (one MsgID 1 per 100 s) stays below the 120 s window.
        out = self.run_timeline(self.timeline(1800, range(0, 1801, 100)))
        self.assertEqual(sum(v for _, v, _ in out), 0)

    def test_frames_stop_warns_at_120_s_and_clears_on_next_frame(self):
        # GH 709 shape: MsgID 1 for the first 600 s, then none; one frame comes back at 1500 s.
        frames = list(range(0, 601)) + [1500]
        out = self.run_timeline(self.timeline(1600, frames))
        self.assertEqual(self.verdict_at(out, 719), 0)
        self.assertEqual(self.verdict_at(out, 720), 1)
        self.assertEqual(self.verdict_at(out, 1499), 1)
        self.assertEqual(self.verdict_at(out, 1500), 0)
        self.assertEqual(self.verdict_at(out, 1600), 0)

    def test_since_counts_seconds(self):
        out = self.run_timeline(self.timeline(900, range(0, 601)))
        since = {now: s for now, _, s in out}
        self.assertEqual(since[1000 + 900 * 1000], 300)

    def test_no_frame_ever_counts_from_watch_start(self):
        # SAT starts holding CH=1 at 300 s on a bus without any MsgID 1: warn 120 s later, not at once.
        out = self.run_timeline(self.timeline(600, [], watch=lambda t: t >= 300))
        self.assertEqual(self.verdict_at(out, 299), 0)
        self.assertEqual(self.verdict_at(out, 419), 0)
        self.assertEqual(self.verdict_at(out, 420), 1)

    def test_old_frame_before_watch_does_not_count(self):
        # Last frame at 0 s, watch starts at 1000 s (a PWM ON phase): the window starts at the watch, not at the frame.
        out = self.run_timeline(self.timeline(1200, [0], watch=lambda t: t >= 1000))
        self.assertEqual(self.verdict_at(out, 1119), 0)
        self.assertEqual(self.verdict_at(out, 1120), 1)

    def test_not_watching_clears_and_restarts_window(self):
        # PWM OFF phase (CH=0) between two ON phases resets the watch: each ON phase gets its own 120 s.
        watch = lambda t: (0 <= t < 200) or (t >= 400)
        out = self.run_timeline(self.timeline(600, [], watch=watch))
        self.assertEqual(self.verdict_at(out, 120), 1)
        self.assertEqual(self.verdict_at(out, 200), 0)
        self.assertEqual(self.verdict_at(out, 519), 0)
        self.assertEqual(self.verdict_at(out, 520), 1)

    def test_millis_wrap(self):
        t0 = 0xFFFFFFFF - 60000
        rows = [(t0 + s * 1000 & 0xFFFFFFFF, 1, (t0 & 0xFFFFFFFF)) for s in range(0, 200)]
        out = self.run_timeline(rows)
        self.assertEqual(out[119][1], 0)
        self.assertEqual(out[120][1], 1)

    def test_replay_local_timeline(self):
        # AC5: a local timeline file (never committed: it may come from a field capture) replays through the real function.
        # Format per line: "<now_ms> <watching> <last_frame_ms> <expected 0/1 or ->".
        path = os.environ.get("OTGW_CS_TIMELINE")
        if not path:
            self.skipTest("OTGW_CS_TIMELINE not set")
        rows, exp = [], []
        for ln in Path(path).read_text(encoding="utf-8").splitlines():
            p = ln.split()
            if len(p) < 3:
                continue
            rows.append((int(p[0]), int(p[1]), int(p[2])))
            exp.append(p[3] if len(p) > 3 else "-")
        out = self.run_timeline(rows)
        bad = [(o, e) for o, e in zip(out, exp) if e != "-" and str(o[1]) != e]
        print("replay: %d passes, %d warnings, %d mismatches" % (len(out), sum(o[1] for o in out), len(bad)))
        self.assertEqual(bad, [])


class Watch(unittest.TestCase):
    """The real satCsDeliveryWatch() over 130 s without a MsgID 1 frame (AC2): it warns, and with one thing different it does not."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        cpp = d / "w.cpp"
        cpp.write_text(WATCH_MAIN.replace("@BODY@", extract_watch(_read(SAT_INO))), encoding="utf-8")
        cls.exe = compile_cpp(cpp, d / "w.exe")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def lines(self, *changed):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        return subprocess.run([str(self.exe), *changed], capture_output=True, text=True, check=True).stdout.splitlines()

    def watch(self, *changed):
        """(warning at the end, second of the first warning or -1, narration lines, telnet lines, mark for option A)"""
        return tuple(int(x) for x in self.lines(*changed)[-1].split())

    def test_everything_right_warns_once_at_120_s(self):
        self.assertEqual(self.watch(), (1, 120, 1, 1, 1))

    def test_cs_of_8_is_the_border_and_warns(self):
        self.assertEqual(self.watch("cs=8.0"), (1, 120, 1, 1, 1))

    def test_one_thing_different_never_warns(self):
        for changed in ("otdirect=1", "active=0", "ch=0", "cs=7.9",                          # the four of AC2
                        "simulation=1", "modeknown=0", "gatewaymode=0", "psmode=1", "csvalid=0", "chvalid=0"):
            with self.subTest(changed):
                self.assertEqual(self.watch(changed), (0, -1, 0, 0, 0))

    def test_the_telnet_line_comes_back_every_60_s_and_shows_the_mark(self):   # TASK-3979 AC2, ADR-433: the log explains the setpoint of a pause
        log = [l.split(" ", 2)[1:] for l in self.lines("seconds=310") if l.startswith("LOG ")]
        self.assertEqual(log, [[str(t), "SATCSND state=1 since=%d cs=45.0 seen=1" % t] for t in (120, 180, 240, 300)])


class Wiring(unittest.TestCase):
    """The verdict reaches its consumers (source checks: the live paths are bench work)."""

    def assertIn(self, needle, hay, msg=None):   # short failure text: the haystacks are whole source files
        if needle not in hay:
            self.fail("missing: %r%s" % (needle, (" (%s)" % msg) if msg else ""))

    @classmethod
    def setUpClass(cls):
        cls.sat = _read(SRC / "SATcontrol.ino")
        cls.core = _read(SRC / "OTGW-Core.ino")

    def test_frame_hook_in_processot(self):
        self.assertIn("satOnBoilerCsFrame();", self.core)
        self.assertIn("void satOnBoilerCsFrame()", _read(SRC / "OTGW-firmware.h"))

    def test_gates_match_pm25(self):
        # PIC in gateway mode, not PS=1, not simulation: the frames that the watch needs are there.
        body = self.sat[self.sat.index("static void satCsDeliveryWatch()"):]
        body = body[:body.index("\n}\n")]
        for gate in ("isPICEnabled()", "state.otBus.bGatewayMode", "!state.otBus.bPSmode", "!settings.sat.bSimulation",
                     "state.sat.iLastSentCH == 1", "8.0f"):
            self.assertIn(gate, body)

    def test_rest_mqtt_reset(self):
        self.assertIn('je.field(F("cs_not_delivered"),', self.sat)
        self.assertIn('publishIfChangedB(F("sat/cs_not_delivered"),', self.sat)
        self.assertIn("memset(&s_core_cs_not_delivered, 0,", self.sat)
        self.assertIn("state.sat.bCsNotDelivered = false;", self.sat)   # SAT off clears it

    def test_docs(self):
        self.assertIn("`sat/cs_not_delivered`", _read(REPO / "docs" / "api" / "MQTT.md"))

    def test_web_ui_hint(self):
        html = _read(SRC / "data" / "v2.html")
        js = _read(SRC / "data" / "v2.js")
        self.assertIn('id="satCsNotDelivered"', html)
        self.assertIn("d.cs_not_delivered", js)
        self.assertIn('"sat_cs_not_delivered"', js)
        for lang in ("nl", "de", "it", "el"):
            self.assertIn('"sat_cs_not_delivered"', _read(REPO / "i18n" / ("%s.json" % lang)), lang)


if __name__ == "__main__":
    unittest.main(verbosity=2)
