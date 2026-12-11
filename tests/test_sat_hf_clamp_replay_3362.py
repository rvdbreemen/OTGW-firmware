#!/usr/bin/env python3
"""TASK-3362: CS held at the maximum for hours while the heating-failure flag is raised window after window.

What the field run (a unit whose thermostat never asks for heat, SAT target 23.0 from MQTT, maximum setpoint 55.0) showed,
and what this test pins with the REAL code, nothing re-implemented:

  1. satDiagEventsStep() (SATcontrol.ino, cut between the "satDiagEvents begin/end" markers) is driven tick by tick (30 s) and
     gives one SATEVENT line per 15 minute window; a room that rises less than 0.5 C per window while the request sits above the
     maximum flags every window, and the flag is RAISED once (iHfEvents) however many windows follow.
  2. satApplyContinuous() (cut out of SATcontrol.ino) keeps CS at the clamped request: request 55 = maximum, previous CS 55,
     flow 54..57 -> CS 55. The two clamp statements of satControlLoopRun() that make the request 55 are pinned on the source
     (that function cannot be sliced), including that the clamp comes before the overshoot switch reads the request.
  3. satCycleCheckOvershootSwitch() (SATcycles.ino, the same cut as test_sat_overshoot_sustain.py) compares the flow with the
     CLAMPED request plus the switch margin (3.0 C): request 55, flow 57 never switches to PWM, flow 58 does after 60 s.
  4. The flag changes nothing in control: the only readers of state.sat.bHeatingFailure outside the diagnostic block are the REST
     snapshot, the MQTT publish and the self-tune tick input (ti.diagEvent), and satCurveTuneNoteTick() returns at once while the
     tuner is not running (self-tune OFF). Pinned on the source, so a new reader that acts on the flag turns this test red.

Field replay (optional, never in the repo): OTGW_3362_TICKS = a decoded sat_ticks.log (SATTICK lines, UTC), OTGW_3362_EVENTS =
the unit's debugfacts.json (key "sat_events", the logged SATEVENT lines). Without them the replay cases are skipped LOUDLY;
the synthetic cases always run. The replay window is 12:40:00 to 16:41:00 UTC on the day of the ticks file (13:40 to 17:40
CET); the reboot at 13:23:26 UTC (a hole of 88.8 s in the ticks) is a fresh process, so the replay starts a new exe there.

Mutants (the test must go red on each): SAT_HF_MIN_RISE_C 0.5 -> 0.05; the max clamp of the request removed; a new reader of
the flag that sets the final setpoint.

    python tests/test_sat_hf_clamp_replay_3362.py
    OTGW_SATCONTROL_INO=<other SATcontrol.ino> python tests/test_sat_hf_clamp_replay_3362.py     # other code
"""
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
from test_sat_published_curve import compile_cpp  # noqa: E402
import test_sat_diag_events as DE  # noqa: E402  (cut(): the real satDiagEvents block + SatDiagIn)
import test_sat_overshoot_sustain as OS  # noqa: E402  (extract(), STUBS, MAIN: the real SATcycles cut)

FW = TESTS.parent / "src" / "OTGW-firmware"
SAT_INO = Path(os.environ.get("OTGW_SATCONTROL_INO", FW / "SATcontrol.ino"))
TICKS = os.environ.get("OTGW_3362_TICKS")
EVENTS = os.environ.get("OTGW_3362_EVENTS")


def read(p):
    return Path(p).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")


# --------------------------------------------------------------------------------------------------------------------
# harness 1: the real satDiagEventsStep, input rows on stdin
HF_HARNESS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include <string>
#define PSTR(s) (s)
typedef const char* PGM_P;
struct { struct { bool bNoIgnition = false, bHeatingFailure = false; float fHfRoomStart = 0, fHfRoomEnd = 0;
                  uint32_t iHfEvents = 0, iNoIgnitionEvents = 0; } sat; } state;
static std::string g_log;
static void DebugTf(const char* f, ...) { char b[256]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); g_log += b; }
#define F(s) (s)
static void DebugTln(const char* s) { g_log += s; g_log += "\n"; }
static void satNarratef_P(const char* f, ...) { char b[256]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); g_log += "N:"; g_log += b; g_log += "\n"; }
@@CUT@@
int main() {
  // row: now_ms atMax chAsked bandOff flame flowAboveCs roomValid room cs max duty
  unsigned long now; int atMax, ch, band, flame, fa, rv; float room, cs, mx, duty;
  int flagged = 0;
  while (scanf("%lu %d %d %d %d %d %d %f %f %f %f", &now, &atMax, &ch, &band, &flame, &fa, &rv, &room, &cs, &mx, &duty) == 11) {
    SatDiagIn d; d.now = (uint32_t)now; d.intervalMs = 30000; d.chAsked = ch; d.bandOff = band; d.flame = flame; d.flowAboveCs = fa;
    d.atMax = atMax; d.roomValid = rv; d.room = room; d.cs = cs; d.maxSetpoint = mx; d.duty = duty;
    satDiagEventsStep(d);
  }
  printf("events=%u active=%d\n", (unsigned)state.sat.iHfEvents, (int)state.sat.bHeatingFailure);
  printf("LOG\n%s", g_log.c_str());
  return 0;
}
"""

HF_LINE = re.compile(r"SATEVENT heating_failure=(\d) room_start=([-\d.]+) room_end=([-\d.]+) rise=([-\d.]+) window_s=(\d+) cs=([\d.]+) max=([\d.]+)")


def build_hf(src_ino):
    block = DE.cut(src_ino)
    tmp = tempfile.TemporaryDirectory()
    cpp = Path(tmp.name) / "t.cpp"
    cpp.write_text(HF_HARNESS.replace("@@CUT@@", block), encoding="utf-8")
    exe = compile_cpp(cpp, Path(tmp.name) / "t.exe")
    return tmp, exe


def run_hf(exe, rows):
    text = "\n".join(" ".join(str(x) for x in r) for r in rows) + "\n"
    out = subprocess.run([str(exe)], input=text, capture_output=True, text=True, check=True).stdout
    head, log = out.split("LOG\n", 1)
    kv = dict(p.split("=") for p in head.split())
    lines = [m.groups() for m in HF_LINE.finditer(log)]
    return int(kv["events"]), int(kv["active"]), lines


def synth_rows(rise_per_window, minutes=225, start_room=20.8, atmax=True, t0=100000):
    """30 s ticks; room rises linearly; CH asked, flame on, request above the maximum 55."""
    rows, room = [], start_room
    for i in range(minutes * 2):
        room += rise_per_window / 30.0
        rows.append((t0 + i * 30000, int(atmax), 1, 0, 1, 0, 1, "%.2f" % room, "55.0", "55.0", "0.00"))
    return rows


# --------------------------------------------------------------------------------------------------------------------
# harness 2: the real satApplyContinuous (same cut as test_sat_previous_cs_clamp.py)
CS_STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
struct SatSettings { float fFlowOffset = 2.0f; };
struct Settings { SatSettings sat; };
static Settings settings;
static bool g_flame = true; static float g_flow = 55.0f;
static bool satIsFlameOn() { return g_flame; }
static float satGetFlowTemp() { return g_flow; }
@SPAN@
int main(int argc, char** argv) {
  g_flame = atoi(argv[1]) != 0; g_flow = (float)atof(argv[2]);
  float prev = (float)atof(argv[3]), req = (float)atof(argv[4]);
  printf("%.1f\n", satApplyContinuous(req, prev));
  return 0;
}
"""


def build_cs(src):
    a = src.index("static float satApplyContinuous(")
    b = src.index("//=== Get Room Temperature", a)
    b = src.rindex("//=====", a, b)
    part2 = src.find("\n// TASK-1924 Part 2: the continuous CS.", a, b)
    if part2 != -1:
        b = part2 + 1
    tmp = tempfile.TemporaryDirectory()
    cpp = Path(tmp.name) / "t.cpp"
    cpp.write_text(CS_STUBS.replace("@SPAN@", src[a:b]), encoding="utf-8")
    return tmp, compile_cpp(cpp, Path(tmp.name) / "t.exe")


# --------------------------------------------------------------------------------------------------------------------
# source pins on satControlLoopRun() (it cannot be sliced)
def loop_text(src):
    a = src.index("static void satControlLoopRun()")
    return src[a:]


def check_clamp_order(src):
    """The request is clamped to the effective maximum BEFORE the overshoot switch and the final clamp read it."""
    t = loop_text(src)
    for needle in ("if (pidOutput > maxSetpoint) pidOutput = maxSetpoint;", "satCycleCheckOvershootSwitch(pidOutput, _sat_tickMs)",
                   "if (finalSetpoint > maxSetpoint) finalSetpoint = maxSetpoint;"):
        assert needle in t, "missing in satControlLoopRun(): " + needle
    c1 = t.index("if (pidOutput > maxSetpoint) pidOutput = maxSetpoint;")
    ov = t.index("satCycleCheckOvershootSwitch(pidOutput, _sat_tickMs)")
    c2 = t.index("if (finalSetpoint > maxSetpoint) finalSetpoint = maxSetpoint;")
    assert c1 < ov, "the request is not clamped before the overshoot switch reads it"
    assert "_sat_requestedSetpoint = pidOutput;" in t[c1:c1 + 400]
    assert c2 > c1
    assert "const bool atMax = (pidOutput > maxSetpoint);" in t[:c1], "atMax must be read from the unclamped request"


READERS_OK = (
    'je.field(F("heating_failure"),',                       # REST snapshot
    'publishIfChangedB(F("sat/heating_failure"),',           # MQTT publish
    "ti.diagEvent = state.sat.bNoIgnition || state.sat.bHeatingFailure;",   # self-tune tick input
)


def reader_lines(src):
    a = src.find("// --- satDiagEvents begin")
    b = src.find("// --- satDiagEvents end")
    rest = src[:a] + "\n" + src[b:]
    return [l.strip() for l in rest.split("\n") if "bHeatingFailure" in l and not l.strip().startswith("//")]


def check_readers(src):
    lines = reader_lines(src)
    assert len(lines) == len(READERS_OK), "readers of bHeatingFailure changed: %r" % lines
    for want in READERS_OK:
        assert any(l.startswith(want) or want in l for l in lines), "missing reader %s in %r" % (want, lines)
    # no other source file reads or writes it (declaration in SATtypes.h only)
    for p in FW.glob("*"):
        if p.suffix in (".ino", ".cpp", ".h") and p.name != SAT_INO.name:
            for l in read(p).split("\n"):
                if "bHeatingFailure" in l:
                    assert p.name == "SATtypes.h" and "bool" in l, "%s reads bHeatingFailure: %s" % (p.name, l.strip())
    # the tuner ignores ticks while it is not running (self-tune OFF)
    i = src.index("static void satCurveTuneNoteTick(const SatTuneTickIn& in)")
    assert "if (!_sat_tuneRunning) return;" in src[i:i + 200]
    assert "if (in.diagEvent)                             return SATT_DIAG_EVENT;" in src


def check_step_is_read_only(src):
    block = DE.cut(src)
    for banned in ("satSend", "addCommandToQueue", "satSetControlMode", "finalSetpoint", "_sat_lastControlCS", "fFinalSetpoint"):
        assert banned not in block, "the diagnostic step touches %s" % banned


# --------------------------------------------------------------------------------------------------------------------
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = read(SAT_INO)
        cls.hf_tmp, cls.hf = build_hf(cls.src)
        cls.cs_tmp, cls.cs = build_cs(cls.src)

    @classmethod
    def tearDownClass(cls):
        cls.hf_tmp.cleanup()
        cls.cs_tmp.cleanup()

    def need(self, exe):
        if exe is None:
            self.skipTest("no host C++ compiler")


class SyntheticHeatingFailureWindows(Base):
    def test_slow_rise_flags_every_window_raises_once(self):
        self.need(self.hf)
        ev, active, lines = run_hf(self.hf, synth_rows(0.05))   # 0.2 C per hour = 0.05 C per 15 min
        self.assertEqual(len(lines), 14, "225 min of ticks = 14 closed 15 min windows (the first tick only opens the first one)")
        self.assertTrue(all(l[0] == "1" for l in lines))
        self.assertEqual(ev, 1, "the flag is raised once; the SATEVENT line repeats every window")
        self.assertEqual(active, 1)
        self.assertTrue(all(l[5] == "55.0" and l[6] == "55.0" for l in lines), "CS 55.0 = max 55.0 on every line")

    def test_rise_over_the_limit_flags_nothing(self):
        self.need(self.hf)
        ev, active, lines = run_hf(self.hf, synth_rows(0.6))
        self.assertEqual((ev, active), (0, 0))
        self.assertTrue(lines and all(l[0] == "0" for l in lines))

    def test_below_the_maximum_clears_and_flags_nothing(self):
        self.need(self.hf)
        ev, active, lines = run_hf(self.hf, synth_rows(0.05, atmax=False))
        self.assertEqual((ev, active, lines), (0, 0, []))


class ClampKeepsCsAtTheMaximum(Base):
    def run_cs(self, flame, flow, prev, req):
        self.need(self.cs)
        return float(subprocess.run([str(self.cs), str(flame), str(flow), str(prev), str(req)],
                                    capture_output=True, text=True, check=True).stdout)

    def test_flow_54_to_57_with_request_and_previous_cs_55_gives_55(self):
        for flow in (54.0, 55.0, 56.0, 57.0):
            self.assertEqual(self.run_cs(1, flow, 55.0, 55.0), 55.0, "flow %.1f" % flow)

    def test_source_clamp_order(self):
        check_clamp_order(self.src)


class OvershootSwitchReadsTheClampedRequest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = read(OS.CYCLES_INO)
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        flag, body = OS.extract(src)
        cpp.write_text(flag + OS.STUBS + body + OS.MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def switch_t(self, toks):
        if self.exe is None:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe), *toks], capture_output=True, text=True, check=True).stdout
        return int(dict(kv.split("=") for kv in out.split())["t"])

    def test_flow_57_against_request_55_never_switches_flow_58_does(self):
        self.assertEqual(self.switch_t(["30000:g55,57"] * 480), -1, "4 h at flow 57: 57 < 55 + 3.0")
        self.assertGreater(self.switch_t(["30000:g55,58"] * 10), 0, "flow 58 = 55 + 3.0 switches after 60 s")


class FlagChangesNothingInControl(Base):
    def test_readers_are_diagnostic_only(self):
        check_readers(self.src)

    def test_step_is_read_only(self):
        check_step_is_read_only(self.src)


# --------------------------------------------------------------------------------------------------------------------
def load_ticks(path):
    rows = []
    for l in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r"(\S+) SATTICK (.*)", l)
        if not m:
            continue
        d = dict(kv.split("=", 1) for kv in m.group(2).split())
        d["t"] = datetime.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S.%fZ")
        rows.append(d)
    return rows


def field_rows(ticks, start, end):
    w = [r for r in ticks if start <= r["t"] <= end]
    segs, cur = [], []
    for r in w:
        if cur and (r["t"] - cur[-1]["t"]).total_seconds() > 45:
            segs.append(cur)
            cur = []
        cur.append(r)
    if cur:
        segs.append(cur)
    out = []
    for seg in segs:
        t0 = seg[0]["t"]
        rows = []
        for r in seg:
            ms = int((r["t"] - t0).total_seconds() * 1000) + 100000
            cs, flow = float(r["cs"]), float(r["flow"])
            rows.append((ms, int(float(r["praw"]) > 55.0), int(r["ch"]), 0, int(r["flame"]), int(flow >= cs),
                         int(r["rv"]), r["room"], r["cs"], "55.0", r["duty"]))
        out.append((seg, rows))
    return out


@unittest.skipUnless(TICKS and EVENTS and Path(TICKS).exists() and Path(EVENTS).exists(),
                     "SKIPPED LOUDLY: set OTGW_3362_TICKS and OTGW_3362_EVENTS to the local field files for the replay")
class FieldReplay(Base):
    def test_hf_replay_matches_the_logged_satevents(self):
        self.need(self.hf)
        day = load_ticks(TICKS)[0]["t"].replace(hour=0, minute=0, second=0, microsecond=0)
        segs = field_rows(load_ticks(TICKS), day.replace(hour=12, minute=40), day.replace(hour=16, minute=41))
        self.assertEqual(len(segs), 2, "one reboot hole splits the window in two processes")
        got = []
        for seg, rows in segs:
            ev, active, lines = run_hf(self.hf, rows)
            got += lines
        logged = [HF_LINE.search(e[1]).groups() for e in json.load(open(EVENTS, encoding="utf-8"))["sat_events"] if HF_LINE.search(e[1])]
        # the 15 flagged windows of the afternoon run start at room_start 20.81 (entry [4] of the logged events)
        i = [k for k, g in enumerate(logged) if g[1] == "20.81"][0]
        logged = [g for g in logged[i:i + 15]]
        self.assertEqual(len(logged), 15)
        mine = [(g[0], g[1], g[2], g[3], g[4], g[5], g[6]) for g in got]
        want = [(g[0], g[1], g[2], g[3], g[4], g[5], g[6]) for g in logged]
        print("\nreplay windows %d, logged windows %d, identical %d" % (len(mine), len(want), sum(1 for a, b in zip(mine, want) if a == b)))
        self.assertEqual(mine, want)

    def test_cs_stays_at_55_and_no_switch_in_the_field_ticks(self):
        day = load_ticks(TICKS)[0]["t"].replace(hour=0, minute=0, second=0, microsecond=0)
        w = [r for r in load_ticks(TICKS) if day.replace(hour=12, minute=43) <= r["t"] <= day.replace(hour=16, minute=40)]
        self.assertGreater(len(w), 400)
        # every tick with CH asked and a lit flame: request after the clamp 55.0 and CS 55.0 (continuous, mode=1)
        run = [r for r in w if r["ch"] == "1" and r["flame"] == "1" and r["mode"] == "1"]
        off = [r for r in run if not (r["pid"] == "55.00" and r["cs"] == "55.0")]
        print("\nfield ticks with CH and flame in continuous: %d, of which not at 55.0: %d" % (len(run), len(off)))
        self.assertTrue(all(float(r["praw"]) > 55.0 for r in run))
        self.assertLessEqual(len(off), 3)
        self.assertLessEqual(max(float(r["flow"]) for r in run), 57.0)
        if self.cs is None:
            self.skipTest("no host C++ compiler")
        for flow in sorted({r["flow"] for r in run}):   # one run per distinct flow value
            self.assertEqual(float(subprocess.run([str(self.cs), "1", flow, "55.0", "55.00"], capture_output=True,
                                                  text=True, check=True).stdout), 55.0, "flow " + flow)


# --------------------------------------------------------------------------------------------------------------------
class Mutants(unittest.TestCase):
    """Each mutant of the source must turn one of the checks above red."""

    @classmethod
    def setUpClass(cls):
        cls.src = read(SAT_INO)

    def test_mutant_rise_limit_too_low_loses_the_flags(self):
        m = self.src.replace("SAT_HF_MIN_RISE_C      = 0.5f;", "SAT_HF_MIN_RISE_C      = 0.05f;")
        self.assertNotEqual(m, self.src)
        tmp, exe = build_hf(m)
        try:
            if exe is None:
                self.skipTest("no host C++ compiler")
            ev, active, lines = run_hf(exe, synth_rows(0.1))   # 0.1 C per window: flagged at 0.5, not at 0.05
            self.assertEqual((ev, active), (0, 0), "the mutant no longer flags a 0.1 C rise")
            tmp0, exe0 = build_hf(self.src)
            try:
                ev0, act0, _ = run_hf(exe0, synth_rows(0.1))
            finally:
                tmp0.cleanup()
            self.assertEqual((ev0, act0), (1, 1), "the real code flags it")
        finally:
            tmp.cleanup()

    def test_mutant_without_the_request_clamp_is_caught(self):
        m = self.src.replace("if (pidOutput > maxSetpoint) pidOutput = maxSetpoint;", "", 1)
        self.assertNotEqual(m, self.src)
        with self.assertRaises(AssertionError):
            check_clamp_order(m)

    def test_mutant_with_a_control_reader_is_caught(self):
        needle = "  state.sat.fFinalSetpoint = finalSetpoint;"
        self.assertIn(needle, self.src)
        m = self.src.replace(needle, needle + "\n  if (state.sat.bHeatingFailure) finalSetpoint = 40.0f;", 1)
        with self.assertRaises(AssertionError):
            check_readers(m)

    def test_mutant_step_that_sends_is_caught(self):
        m = self.src.replace("  _sat_hfSinceMs = in.now; _sat_hfRoomStart = in.room;   // next window",
                             "  _sat_hfSinceMs = in.now; _sat_hfRoomStart = in.room; satSetControlMode(SAT_MODE_PWM);", 1)
        self.assertNotEqual(m, self.src)
        with self.assertRaises(AssertionError):
            check_step_is_read_only(m)


if __name__ == "__main__":
    unittest.main(verbosity=2)
