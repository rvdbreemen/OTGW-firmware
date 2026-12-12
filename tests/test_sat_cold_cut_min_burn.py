#!/usr/bin/env python3
"""TASK-3151.4 (ADR-305 decision 8, entry 519): the COLD CUTOFF acts at once; the tolerance BAND still waits for the 180 s minimum burn.

History: TASK-1652 (maintainer decision 2026-11-05, entry 275) let a latched cold cutoff wait until the lit PWM ON phase had burned 180 s
(satPwmColdCutWaitsForMinBurn() read by the cutoff). thermo-nova has no such wait: without heating demand PWM is disabled on that tick
(heating_control.py:229-234, pwm.disable()). ADR-305 decision 8 removes the wait for the cutoff ("the cold cutoff acts at once"); the
helper stays for the tolerance band only (ADR-250, ADR-253; entries 275 for the band, 376): a band stop clears CH after the running CH
burn has lasted 180 s, in PWM from the ignition anchor of the ON phase (satBandWaitsForMinBurn()), and leaves CS and PWM alone.

TASK-3422 (ADR-343, entry 650; Q-BAND5 option A): the minimum burn before a band stop is the larger of satGetMinOnTimeSec() and 180 s
(satMinBurnMs()): 600 s for a heat pump, 180 s for a gas boiler and a hybrid; the real satGetMinOnTimeSec() is cut from the source here
(the shared harness stubs it at 180) and the heating source is driven by the event `source` (2 heat pump, 3 hybrid; AUTO is the gas
boiler through satGetEffectiveHeatingSource(), pinned by a source check, not run). The wait guards the stop edge only: a young flame
never ends a band pause that is already running.

The code under test is NOT re-implemented: the real PWM block (shared cut of tests/test_sat_pwm_override.py), the real cold-cutoff state and
threshold (extract_cold_cut()) and the real control-tick segment of satControlLoopRun() from the solar offset to the CH command (fullTick(),
band included) are compiled with a host C++ compiler. satSendCS/satSendMM/satSendCH record what the tick sends. The DHW early return is
driven as the control loop does since D4 (cbec269e9): the tick segment is skipped while the DHW bit is set, but a PWM mode first runs the
real satPwmSchedule() with the last request. Not cut in: the other upstream early returns of satControlLoopRun() (fault skip, valves,
summer, safety); the cycle tracker's flame edge (the driver sets g_flameOnStart as tests/test_sat_pwm_anchors.py does). The band input
_sat_tolErr (target - room) is set by the driver (event `tol`, in hundredths of a degree). Only the host test touches firmware code.

The mutants edit the SATcontrol.ino text in memory: (1) the cutoff waits for the min burn again (the TASK-1652 rule), (2) the band no
longer waits (its stop acts at once). Each must turn the case that pins the rule red.

OTGW_SAT_INO points at another copy for old-vs-fix runs. Run: python tests/test_sat_cold_cut_min_burn.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_pwm_override as base  # noqa: E402

TICK_STUBS = r"""
static int g_sentCh = -1; static float g_sentCs = -1; static int g_sentMm = -1;
static void satSendCS(float cs) { g_sentCs = cs; }
static void satSendMM(int mm) { g_sentMm = mm; }
static void satSendCH(int ch) { g_sentCh = ch; state.sat.iLastSentCH = (uint8_t)ch; }   // as the real satSendCH() records it
enum { SAT_SRC_AUTO = 0, SAT_SRC_GAS_BOILER = 1, SAT_SRC_HEAT_PUMP = 2, SAT_SRC_HYBRID = 3 };
static uint8_t satGetEffectiveHeatingSource() { return SAT_SRC_GAS_BOILER; }   // tests/test_sat_tolerance_band.py shares these stubs; build() below swaps in the real mapper
static uint8_t satGetManufacturerQuirks() { return 0; }
#ifndef SAT_MM_T
#define SAT_MM_T 255
#endif
static uint8_t satReportedModulation(bool atMax, uint8_t mm) { return atMax ? 100 : mm; }
#define strlcpy otgw_test_strlcpy
static size_t strlcpy(char* d, const char* s, size_t n) { snprintf(d, n, "%s", s); return strlen(s); }
#define snprintf_P snprintf
"""

MAIN = r"""
#include <string>
#include <vector>
#include <iostream>
struct Ev { int sec; std::string kind; int val; };
int main() {
  std::vector<Ev> evs; std::string cmd; int dur = 0; int period = 30;
  while (std::cin >> cmd) {
    if (cmd == "ev") { Ev e; std::cin >> e.sec >> e.kind >> e.val; evs.push_back(e); }
    else if (cmd == "run") std::cin >> dur;
    else if (cmd == "period") std::cin >> period;   // control tick every `period` seconds (default 30)
  }
  settings = Settings(); state = State(); OTcurrentSystemState = OTSys();
  g_flame = false; g_flow = 50; g_ret = 30; g_due = true; g_hourLimit = false; g_hasOT = true; g_cold = 28.2f;
  const uint32_t base = 100000000UL; g_ms = base;
  g_flameOnStart = base - 1500000UL; g_flameOffStart = base - 1400000UL;   // last burn long ago
  satPwmReset();   // settings.sat.iHeatingSource starts at AUTO, the firmware default

  _pwm_effectiveBoilerTemp = 50.0f; _sat_lastControlCS = 0; _sat_thermalSafeActive = false;
  state.sat.eControlMode = SAT_MODE_PWM;
  _pwm_entryPending = true; _pwm_lastUpdateMs = base;     // PWM just entered: the first tick starts ON (entry 43)
  _sat_tolErr = 0.5f;                                      // the room is below target: the band wants heat
  float pid = 35.0f;                                       // duty (35-27.2)/(50-27.2) = 0.34: range 3, on 308 s
  bool prevDhw = false;
  for (int sec = 0; sec <= dur; sec++) {
    g_ms = base + (uint32_t)sec * 1000UL;
    for (auto& e : evs) {
      if (e.sec != sec) continue;
      if (e.kind == "flame" && (e.val != 0) != g_flame) {
        g_flame = e.val != 0;
        if (g_flame) g_flameOnStart = g_ms; else g_flameOffStart = g_ms;   // what satCycleOnFlameChange() records
      } else if (e.kind == "pid") pid = (float)e.val;
      else if (e.kind == "tol") _sat_tolErr = (float)e.val / 100.0f;   // the band input: target - room
      else if (e.kind == "dhw") state.sat.bDhwActive = e.val != 0;
      else if (e.kind == "source") settings.sat.iHeatingSource = (uint8_t)e.val;   // TASK-3422: 0 auto, 1 gas boiler, 2 heat pump, 3 hybrid
      else if (e.kind == "mode") state.sat.eControlMode = e.val;  // 1 continuous, 2 PWM
    }
    if (sec % period != 0) continue;                      // control tick
    if (state.sat.bDhwActive) {                           // hot water: satControlLoopRun() returns before the tick segment, but first
      // runs the PWM schedule with the request of the last tick (TASK-3151.4, D4); nothing is sent from there
      if (state.sat.eControlMode == SAT_MODE_PWM && pid > satColdThreshold()) satPwmSchedule(pid);
      printf("T %d ch=- cs=- mode=%d on=%d flame=%d\n", sec, state.sat.eControlMode, (int)state.sat.bPwmFlameRequested, (int)g_flame);
      continue;
    }
    _sat_tickMs = g_ms; g_sentCh = -1; g_sentCs = -1;
    state.sat.fPidOutput = pid;
    fullTick(pid);
    printf("T %d ch=%d cs=%.1f mode=%d on=%d flame=%d age=%d fage=%d\n", sec, g_sentCh, g_sentCs, state.sat.eControlMode,
           (int)state.sat.bPwmFlameRequested, (int)g_flame,
           _pwm_flameOnMs ? (int)((g_ms - _pwm_flameOnMs) / 1000UL) : -1,   // seconds since the ignition anchor of the ON phase
           g_flame ? (int)((g_ms - g_flameOnStart) / 1000UL) : -1);          // seconds since the flame-on edge
  }
  return 0;
}
"""


def extract_full_tick(src: str) -> str:
    """The real segment of satControlLoopRun() from the solar offset to the CH command, compiled as fullTick()."""
    src = src.replace("\r\n", "\n")
    loop = src[src.index("void satControlLoopRun"):]
    a = loop.find("  // --- Solar gain compensation on the requested setpoint")
    if a < 0:
        a = loop.index("  // --- Clamp to valid range ---")
    ch = loop.index("satSendCH(satChEnableDecide(", a)
    end = loop.index("\n", ch) + 1
    seg = loop[a:end]
    # TASK-1882: the diagnostic block reads tick locals from before this segment and sends nothing; it has its own
    # test (tests/test_sat_diag_events.py), so it is left out of this compiled segment
    seg = re.sub(r"\n  // TASK-1882: diagnostic events from what this tick decided.*?satDiagEventsStep\(d\);\n  \}\n", "\n", seg,
                 flags=re.S)
    return "\nstatic float fullTick(float pidOutput) {\n" + seg + "  }\n  return state.sat.fFinalSetpoint;\n}\n"


def build(workdir: Path, edits=()):
    src = base.SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
    for old, new in edits:
        assert src.count(old) == 1, "edit target must occur exactly once: %r (%d)" % (old, src.count(old))
        src = src.replace(old, new)
    body = base.extract(src)
    pre = ""
    for name, stub in (("satCurveTuneNoteNotControlling", "static void satCurveTuneNoteNotControlling(){ }"),):
        if name not in body:
            pre += stub + "\n"
    cycles = "static uint32_t satPwmLastOffTimeMs() { return _pwm_lastOffTimeMs; }\n" + base.extract_cycles()
    flag = "#define HAS_REQSP 1\n" if "_sat_requestedSetpoint" in body else ""
    stubs = (base.STUBS.replace("@FORCEFIELD@", "uint8_t iHeatingSource = 0;").replace("@AUTOFIELD@", "")
             .replace("@CHENABLE@", (base.REPO / "src" / "OTGW-firmware" / "SATchEnable.h").as_posix()))
    # TASK-3422: the shared stubs fix satGetMinOnTimeSec() at 180; the real one (600 for a heat pump) is cut from the source instead
    const_stub = "static uint32_t satGetMinOnTimeSec() { return 180; }"
    assert stubs.count(const_stub) == 1, "the shared harness no longer stubs satGetMinOnTimeSec() as expected"
    stubs = stubs.replace(const_stub, "")
    source_stub = "static uint8_t satGetEffectiveHeatingSource() { return SAT_SRC_GAS_BOILER; }"
    assert TICK_STUBS.count(source_stub) == 1
    tick_stubs = TICK_STUBS.replace(source_stub, "")
    real_min_on = re.search(r"static uint32_t satGetMinOnTimeSec\(\)\n\{.*?\n\}\n", src, re.S)
    assert real_min_on, "satGetMinOnTimeSec() not found in the source"
    real_source = re.search(r"static uint8_t satGetEffectiveHeatingSource\(\)\n\{.*?\n\}\n", src, re.S)   # the real AUTO mapping runs too
    assert real_source, "satGetEffectiveHeatingSource() not found in the source"
    workdir.mkdir(exist_ok=True)
    cpp = workdir / "cc.cpp"
    cpp.write_text(flag + stubs + tick_stubs + real_source.group(0) + real_min_on.group(0) + pre + body + cycles + extract_full_tick(src) + MAIN, encoding="utf-8")
    return base.compile_cpp(cpp, workdir / "cc.exe")


class ColdCutMinBurn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    def run_sc(self, events, dur=420, exe=None, period=30):
        script = "period %d\n" % period + "".join("ev %d %s %d\n" % e for e in events) + "run %d\n" % dur
        res = subprocess.run([str(exe or self.exe)], input=script, capture_output=True, text=True, check=True)
        out = res.stdout
        self.narr = [ln[2:] for ln in res.stderr.splitlines() if ln.startswith("N ")]   # the SAT log lines of this run
        rows = {}
        for line in out.splitlines():
            if line.startswith("T "):
                parts = line.split()
                rows[int(parts[1])] = dict(kv.split("=") for kv in parts[2:])
        return rows

    @staticmethod
    def first_cut(rows):
        """Second of the first tick that sends CH=0 with CS=10 (the cutoff), or None."""
        for sec in sorted(rows):
            if rows[sec]["ch"] == "0" and float(rows[sec]["cs"]) == 10.0:
                return sec
        return None

    @staticmethod
    def first_ch_off(rows):
        """Second of the first tick that sends CH=0, whatever the CS, or None."""
        for sec in sorted(rows):
            if rows[sec]["ch"] == "0":
                return sec
        return None

    # ---- the cold cutoff acts at once (ADR-305 decision 8) ----
    def test_cutoff_of_a_lit_phase_acts_at_once(self):
        # ON starts at tick 0 without a flame, ignition at 40 s (anchor at the 60 s tick), request drops below cold at 85 s. The old rule
        # waited until 240 (180 s after the anchor); thermo-nova suspends PWM on the next tick (heating_control.py:229-234, pwm.suspend; TASK-3255): 90.
        rows = self.run_sc([(40, "flame", 1), (85, "pid", 20)])
        self.assertEqual(rows[60]["on"], "1", rows[60])
        self.assertEqual(rows[60]["ch"], "1", rows[60])
        self.assertEqual(self.first_cut(rows), 90, rows)
        self.assertEqual(rows[90]["mode"], "2", rows[90])        # PWM paused, not left (TASK-3255, entry 593)
        self.assertEqual(rows[90]["on"], "0", rows[90])          # the lit ON phase ended by the pause
        self.assertEqual(rows[120]["ch"], "0", rows[120])        # the latched cutoff holds afterwards
        self.assertEqual(rows[240]["ch"], "0", rows[240])

    def test_unlit_phase_is_cut_at_once(self):
        # Still waiting for the first flame when the request drops: cut on the next tick (unchanged).
        rows = self.run_sc([(85, "pid", 20)])
        self.assertEqual(self.first_cut(rows), 90, rows)

    def test_flame_lost_inside_the_first_180s_changes_nothing(self):
        # Lit at 40 s, cold at 85 s, the flame goes out at 125 s: the cutoff was already taken at 90.
        rows = self.run_sc([(40, "flame", 1), (85, "pid", 20), (125, "flame", 0)])
        self.assertEqual(self.first_cut(rows), 90, rows)

    def test_cutoff_after_the_180s_is_immediate(self):
        # Request drops after the phase has burnt 180 s (anchor 60 s, cold at 265 s): cut on the next tick, as before.
        rows = self.run_sc([(40, "flame", 1), (265, "pid", 20)])
        self.assertEqual(self.first_cut(rows), 270, rows)

    def test_cutoff_during_a_draw_is_taken_on_the_first_tick_after_it(self):
        # Lit at 40 s, draw 100..155 s with the request dropping below cold at 105 s. The DHW ticks (120, 150) send nothing; the first tick
        # after the draw (180) sees the cold request and cuts, with or without a flame (no wait, no post-draw rule).
        rows = self.run_sc([(40, "flame", 1), (100, "dhw", 1), (105, "pid", 20), (155, "dhw", 0)])
        self.assertEqual(rows[90]["ch"], "1", rows[90])
        self.assertEqual(rows[120]["ch"], "-", rows[120])
        self.assertEqual(self.first_cut(rows), 180, rows)

    # ---- the tolerance band keeps its 180 s minimum burn (ADR-250, entries 275, 376) ----
    def test_band_stop_waits_180s_from_the_ignition_and_keeps_pwm_running(self):
        # ON starts at 0 without a flame, ignition at 40 s (anchor at the 60 s tick), the room rises 0.3 above target at 85 s (target - room
        # = -0.3, past the +0.1 stop). The CH bit stays on until 240 (60 + 180); the stop clears CH only: CS stays the PWM setpoint, the mode stays PWM.
        rows = self.run_sc([(40, "flame", 1), (85, "tol", -30)], 330)
        for sec in (90, 120, 150, 180, 210):
            self.assertEqual(rows[sec]["ch"], "1", (sec, rows[sec]))
        self.assertEqual(self.first_ch_off(rows), 240, rows)
        self.assertEqual(rows[240]["mode"], "2", rows[240])
        self.assertGreater(float(rows[240]["cs"]), 10.0, rows[240])

    def test_band_stop_acts_at_once_when_the_flame_is_dark(self):
        # The same stop with the flame lost at 125 s: nothing left to protect, CH goes off on the next tick (150); PWM stays.
        rows = self.run_sc([(40, "flame", 1), (85, "tol", -30), (125, "flame", 0)], 330)
        self.assertEqual(rows[120]["ch"], "1", rows[120])
        self.assertEqual(self.first_ch_off(rows), 150, rows)
        self.assertEqual(rows[150]["mode"], "2", rows[150])

    def test_band_stop_of_an_unlit_phase_acts_at_once(self):
        rows = self.run_sc([(85, "tol", -30)], 200)
        self.assertEqual(self.first_ch_off(rows), 90, rows)

    # ---- ADR-343 (entry 650): the minimum burn before a band stop is 600 s for a heat pump, 180 s for every other source ----
    # 1 s ticks, so the figures are read exactly: `age` is the seconds since the ignition anchor of the PWM ON phase, `fage` the seconds
    # since the flame-on edge (continuous mode). The stop is a room 0.3 above target from second 85 on.
    def stop_row(self, rows):
        sec = self.first_ch_off(rows)
        self.assertIsNotNone(sec, "CH never went off")
        return sec, rows[sec], rows[sec - 1]

    def test_heat_pump_band_stop_waits_600s_in_pwm(self):
        # pid 40: the ON phase of a heat pump lasts as long as its minimum burn hold, anchor + 600 s (the hold is the same figure, ADR-343),
        # so the ON phase ends on the very tick the band stop may act: the CH=0 at age 600 can not be told apart from the end of the ON
        # phase. What the band term decides is the time before that: with CH=1 and the ON phase still running, the old rule stopped
        # at an age of 180 s. The stop tick is therefore pinned at anchor + 600 s and CH=1 on every tick before it.
        rows = self.run_sc([(0, "source", 2), (0, "pid", 40), (40, "flame", 1), (85, "tol", -30)], 720, period=1)
        sec, at, before = self.stop_row(rows)
        self.assertEqual((before["ch"], int(before["age"]), before["on"], before["mode"]), ("1", 599, "1", "2"), (sec, before))
        self.assertEqual((sec, at["ch"], at["mode"]), (640, "0", "2"), (sec, at))   # anchor at the 40 s flame edge, plus 600 s; PWM stays
        self.assertEqual({rows[t]["ch"] for t in rows if t < sec}, {"1"}, "a heat pump keeps CH=1 at 179 s, at 180 s and on to 599 s of burn")

    def test_heat_pump_band_stop_waits_600s_in_continuous(self):
        rows = self.run_sc([(0, "mode", 1), (0, "source", 2), (0, "pid", 49), (40, "flame", 1), (85, "tol", -30)], 720, period=1)
        sec, at, before = self.stop_row(rows)
        self.assertEqual((before["ch"], int(before["fage"])), ("1", 599), (sec, before))
        self.assertEqual(int(at["fage"]), 600, (sec, at))
        self.assertEqual(at["mode"], "1", at)
        self.assertEqual({rows[t]["ch"] for t in rows if t < sec}, {"1"}, "a heat pump keeps CH=1 at 179 s, at 180 s and on to 599 s of burn")
        self.assertIn("Heating pause waits for the 600 s minimum burn", self.narr)   # TASK-3422 AC7: the line names the real figure
        self.assertNotIn("Heating pause waits for the 180 s minimum burn", self.narr)

    def test_auto_gas_boiler_and_hybrid_keep_180s_in_pwm_and_continuous(self):
        for source in (0, 1, 3):                                 # AUTO (the real mapper turns it into the gas boiler), gas boiler, hybrid (entries 188, 197)
            rows = self.run_sc([(0, "source", source), (40, "flame", 1), (85, "tol", -30)], 400, period=1)
            sec, at, before = self.stop_row(rows)
            self.assertEqual((before["ch"], int(before["age"]), before["on"]), ("1", 179, "1"), (source, "pwm", sec, before))
            self.assertEqual((at["ch"], at["on"]), ("0", "1"), (source, "pwm", sec, at))
            rows = self.run_sc([(0, "mode", 1), (0, "source", source), (0, "pid", 49), (40, "flame", 1), (85, "tol", -30)], 400, period=1)
            sec, at, before = self.stop_row(rows)
            self.assertEqual((before["ch"], int(before["fage"]), int(at["fage"])), ("1", 179, 180), (source, "continuous", sec, at))
            self.assertIn("Heating pause waits for the 180 s minimum burn", self.narr, source)   # TASK-3422 AC7
            self.assertNotIn("Heating pause waits for the 600 s minimum burn", self.narr, source)

    def test_heat_pump_minimum_ch_off_counts_from_the_ch_off_after_the_burn(self):
        # ADR-253: after the stop the 600 s minimum CH-off counts from the moment CH goes off (after the 600 s burn), also when the
        # room falls far below target meanwhile (from second 700: target - room = +0.5)
        rows = self.run_sc([(0, "mode", 1), (0, "source", 2), (0, "pid", 49), (40, "flame", 1), (85, "tol", -30), (700, "tol", 50)],
                           1400, period=1)
        off = self.first_ch_off(rows)
        self.assertEqual(int(rows[off]["fage"]), 600, rows[off])
        for sec in (off + 1, 700, off + 599):
            self.assertEqual(rows[sec]["ch"], "0", (sec, rows[sec]))
        self.assertEqual(rows[off + 600]["ch"], "1", rows[off + 600])

    # ---- Q-BAND5 option A: the wait guards the stop edge only; a young flame never ends a running pause ----
    def test_a_young_flame_does_not_end_a_running_band_pause(self):
        # Continuous: flame from 40 s, the room 0.3 above target from 85 s: the stop waits and acts at tick 240 (180 s of burn).
        # The flame goes out at 250 and relights at 800 while the room is still above target. The 600 s minimum CH-off is over at 840;
        # with a flame younger than 180 s the old rule ended the pause there (CH=1), the stop-edge-only rule keeps CH=0.
        rows = self.run_sc([(0, "mode", 1), (0, "pid", 49), (40, "flame", 1), (85, "tol", -30), (250, "flame", 0), (800, "flame", 1)], 1100)
        self.assertEqual(self.first_ch_off(rows), 240, rows)
        self.assertEqual(rows[840]["fage"], "40", rows[840])
        late = [(sec, rows[sec]["ch"]) for sec in sorted(rows) if sec >= 240]
        self.assertTrue(all(ch == "0" for _, ch in late), late)

    def test_a_young_flame_does_not_end_a_running_band_pause_for_a_heat_pump(self):
        # Heat pump: the stop waits 600 s of burn (flame from 40 s, so the stop tick is 660), the flame goes out at 670 and relights at
        # 1300. The 600 s minimum CH-off is over at 1260; at tick 1320 the flame is 20 s old (under 600 s), the room is still above
        # target, nobody asks for heat: the pause must stay (entry 659), while the flame is young for the 600 s figure.
        rows = self.run_sc([(0, "mode", 1), (0, "source", 2), (0, "pid", 49), (40, "flame", 1), (85, "tol", -30), (670, "flame", 0), (1300, "flame", 1)], 1700)
        self.assertEqual(self.first_ch_off(rows), 660, rows)
        self.assertEqual(rows[1320]["fage"], "20", rows[1320])
        late = [(sec, rows[sec]["ch"]) for sec in sorted(rows) if sec >= 660]
        self.assertTrue(all(ch == "0" for _, ch in late), late)
        self.assertFalse([n for n in self.narr if n.startswith("Heating resumes")], self.narr)   # no resume line either

    def test_a_young_flame_does_not_end_a_pause_that_began_with_ch_already_off(self):
        # The room is above target from the first tick, CH was never on: the band turns nothing off, the 600 s minimum counts as passed
        # at once (SATcontrol.ino, "tolNowMs - SAT_TOL_MIN_OFF_MS"). A CH flame that lights later and is still young (gas under 180 s,
        # heat pump under 600 s) must not end that pause either, and no "Heating resumes" line is logged.
        for source, light, until in ((1, 100, 270), (2, 100, 690)):
            rows = self.run_sc([(0, "mode", 1), (0, "source", source), (0, "pid", 49), (0, "tol", -30), (light, "flame", 1)], until)
            self.assertEqual({r["ch"] for r in rows.values()}, {"0"}, (source, rows))
            lit = [r for r in rows.values() if r["flame"] == "1"]
            self.assertTrue(lit and all(int(r["fage"]) < (180 if source == 1 else 600) for r in lit), (source, lit))
            self.assertFalse([n for n in self.narr if n.startswith("Heating resumes")], (source, self.narr))

    # PWM mode, the running-pause case of entry 659 in the ON phase: the band stops, CH stays off for the 600 s minimum and on, then a
    # later ON phase lights a flame while the room is still above target. The flame is younger than the minimum burn (gas 180 s, heat
    # pump 600 s) and nobody asks for heat: the pause must stay. Timelines read from the harness at 1 s ticks:
    # (source, pid, CH-off tick, first flame goes out, next ON phase starts, its flame lights, run until)
    PWM_PAUSE = ((1, 35, 220, 250, 941, 960, 1300), (2, 40, 640, 650, 1109, 1130, 1500))

    @staticmethod
    def pwm_pause_events(source, pid, flame_off, flame2_on):
        return [(0, "source", source), (0, "pid", pid), (40, "flame", 1), (85, "tol", -30), (flame_off, "flame", 0), (flame2_on, "flame", 1)]

    def test_a_young_pwm_on_phase_flame_does_not_end_a_running_band_pause(self):
        for source, pid, stop, flame_off, on2, flame2, until in self.PWM_PAUSE:
            rows = self.run_sc(self.pwm_pause_events(source, pid, flame_off, flame2), until, period=1)
            self.assertEqual(self.first_ch_off(rows), stop, (source, rows[stop]))
            young = 180 if source == 1 else 600
            lit = [t for t in sorted(rows) if t >= on2 and rows[t]["flame"] == "1" and rows[t]["on"] == "1" and 0 <= int(rows[t]["age"]) < young]
            self.assertTrue(lit, (source, "no tick of a young ON-phase flame was reached"))
            self.assertEqual([t for t in rows if t >= stop and rows[t]["ch"] != "0"][:3], [], source)   # CH never comes back
            self.assertFalse([n for n in self.narr if n.startswith("Heating resumes")], (source, self.narr))

    # ---- mutants: each rule must be able to fail ----
    def test_mutant_cutoff_waits_for_the_min_burn_again(self):
        # the TASK-1652 rule: a latched cutoff is deferred while the ON phase's flame is younger than 180 s
        exe = build(Path(self.tmp.name) / "m1", edits=[(
            "  _sat_coldCut = satColdCutoffLatched(pidOutput, satGetColdSetpoint(), _sat_coldCut, satGetColdHysteresis());",
            "  _sat_coldCut = satColdCutoffLatched(pidOutput, satGetColdSetpoint(), _sat_coldCut, satGetColdHysteresis()) && !satPwmColdCutWaitsForMinBurn();   // MUTANT")])
        rows = self.run_sc([(40, "flame", 1), (85, "pid", 20)], exe=exe)
        self.assertNotEqual(self.first_cut(rows), 90, "the mutant must delay the cutoff, got %r" % self.first_cut(rows))
        print("\nMUTANT cutoff-waits RED: first cut at %r instead of 90" % self.first_cut(rows))

    def test_mutant_band_stop_does_not_wait(self):
        exe = build(Path(self.tmp.name) / "m2", edits=[(
            "    bool bandOff = !_sat_tolDemand && !satBandWaitsForMinBurn();",
            "    bool bandOff = !_sat_tolDemand;   // MUTANT")])
        rows = self.run_sc([(40, "flame", 1), (85, "tol", -30)], 330, exe=exe)
        self.assertNotEqual(self.first_ch_off(rows), 240, "the mutant must stop CH at once, got %r" % self.first_ch_off(rows))
        print("\nMUTANT band-no-wait RED: CH off at %r instead of 240" % self.first_ch_off(rows))

    def test_mutant_heat_pump_figure_dropped_in_pwm(self):
        exe = build(Path(self.tmp.name) / "m3", edits=[(
            "  return (millis() - _pwm_flameOnMs) < satMinBurnMs();",
            "  return (millis() - _pwm_flameOnMs) < PWM_HEATER_STARTUP_MS;   // MUTANT")])
        rows = self.run_sc([(0, "source", 2), (0, "pid", 40), (40, "flame", 1), (85, "tol", -30)], 720, exe=exe, period=1)
        sec = self.first_ch_off(rows)
        self.assertNotEqual(sec, 640, "the mutant must stop a heat pump after 180 s of burn")
        print("\nMUTANT hp-figure-dropped (PWM) RED: CH off at tick %s (an age of %s s) instead of 640 (600 s)" % (sec, rows[sec - 1]["age"]))

    def test_mutant_heat_pump_figure_dropped_in_continuous(self):
        exe = build(Path(self.tmp.name) / "m4", edits=[(
            "  return (uint32_t)(millis() - satCycleGetFlameOnStartMs()) < satMinBurnMs();",
            "  return (uint32_t)(millis() - satCycleGetFlameOnStartMs()) < PWM_HEATER_STARTUP_MS;   // MUTANT")])
        rows = self.run_sc([(0, "mode", 1), (0, "source", 2), (0, "pid", 49), (40, "flame", 1), (85, "tol", -30)], 720, exe=exe, period=1)
        self.assertNotEqual(int(rows[self.first_ch_off(rows)]["fage"]), 600, "the mutant must stop a heat pump after 180 s")
        print("\nMUTANT hp-figure-dropped (continuous) RED: CH off at an age of %s s instead of 600" % rows[self.first_ch_off(rows)]["fage"])

    def test_mutant_auto_source_maps_to_the_heat_pump(self):
        exe = build(Path(self.tmp.name) / "m6", edits=[(
            "  if (settings.sat.iHeatingSource == SAT_SRC_AUTO)\n    return SAT_SRC_GAS_BOILER;",
            "  if (settings.sat.iHeatingSource == SAT_SRC_AUTO)\n    return SAT_SRC_HEAT_PUMP;   // MUTANT")])
        rows = self.run_sc([(0, "source", 0), (40, "flame", 1), (85, "tol", -30)], 400, exe=exe, period=1)
        sec = self.first_ch_off(rows)
        self.assertTrue(sec is None or int(rows[sec - 1]["age"]) != 179, "the mutant must keep an AUTO unit burning past 180 s")
        print("\nMUTANT auto-to-heat-pump RED: the first CH-off is %r (a gas boiler stops at an age of 180 s)" % sec)

    def test_mutant_stop_edge_guard_dropped(self):
        exe = build(Path(self.tmp.name) / "m5", edits=[(
            "  if (_sat_tolBandOff) return false;\n", "")])
        rows = self.run_sc([(0, "mode", 1), (0, "pid", 49), (40, "flame", 1), (85, "tol", -30), (250, "flame", 0), (800, "flame", 1)], 1100, exe=exe)
        late = [sec for sec in sorted(rows) if sec >= 240 and rows[sec]["ch"] == "1"]
        self.assertTrue(late, "the mutant must let a young flame end the running pause")
        print("\nMUTANT stop-edge-guard-dropped RED: the pause ends at %r" % late[0])
        rows = self.run_sc(self.pwm_pause_events(1, 35, 250, 960), 1300, exe=exe, period=1)   # the PWM ON-phase flame, gas
        late = [sec for sec in sorted(rows) if sec >= 941 and rows[sec]["ch"] == "1"]
        self.assertTrue(late, "the mutant must let a young ON-phase flame end the running pause in PWM too")
        print("MUTANT stop-edge-guard-dropped RED in PWM: the pause ends at %r" % late[0])


class ColdCutMinBurnSource(unittest.TestCase):
    """The min-burn helper is read by the tolerance band only, never by the cold cutoff (decision 8)."""

    def setUp(self):
        self.src = base.SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_the_cutoff_latch_does_not_read_the_helper(self):
        self.assertNotIn("_sat_coldCutDeferred", self.src)
        line = [ln for ln in self.src.splitlines() if "_sat_coldCut = satColdCutoffLatched(" in ln]
        self.assertEqual(len(line), 1, line)
        self.assertNotIn("WaitsForMinBurn", line[0])

    def test_the_band_wait_and_the_on_phase_hold_share_one_figure(self):
        # ADR-343 Must: one figure, so the two cannot drift apart again
        self.assertIn("const uint32_t minBurnMs = satMinBurnMs();", self.src)
        self.assertEqual(self.src.count("< satMinBurnMs();"), 2, "both branches of the band wait compare with satMinBurnMs()")
        self.assertNotIn("< PWM_HEATER_STARTUP_MS;", self.src)
        self.assertIn("  if (_sat_tolBandOff) return false;\n  if (state.sat.eControlMode == SAT_MODE_PWM) return satPwmColdCutWaitsForMinBurn();", self.src)

    def test_only_the_band_helper_calls_the_pwm_helper(self):
        users = [ln.strip() for ln in self.src.splitlines() if "satPwmColdCutWaitsForMinBurn()" in ln and not ln.lstrip().startswith("//")]
        self.assertEqual(users, ["static bool satPwmColdCutWaitsForMinBurn()",
                                 "if (state.sat.eControlMode == SAT_MODE_PWM) return satPwmColdCutWaitsForMinBurn();"], users)
        callers = [ln.strip() for ln in self.src.splitlines() if "satBandWaitsForMinBurn()" in ln and not ln.lstrip().startswith("//")]
        self.assertEqual(callers, ["static bool satBandWaitsForMinBurn()",
                                   "bool bandOff = !_sat_tolDemand && !satBandWaitsForMinBurn();"], callers)


if __name__ == "__main__":
    unittest.main(verbosity=2)
