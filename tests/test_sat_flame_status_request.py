#!/usr/bin/env python3
"""TASK-3440: SAT flame status must count the 5 min no-flame time inside the current heat request.

Found on a 53 h remote telemetry pull: 89 `sat/flame_status=STUCK_OFF` publishes, 88 of them inside a PWM ON phase,
median 30 s after the phase start, with the tick showing pwm=1, cs=55 and flame=0; 78 HEALTHY publishes within 180 s
of a phase start. Cause: `satUpdateFlameStatus()` counted `now - satCycleGetFlameOffStartMs() > 300000`, and the
flame-off edge is set once per flame-off (SATcycles.ino:1123) and keeps running through the whole PWM OFF phase, so
the first sample of an ON phase already saw more than 5 min.

The real code is NOT re-implemented: the flame-status block (`_flame_lastUpdateMs` up to, excluding, the
"Initialize SAT" banner) is cut out of src/OTGW-firmware/SATcontrol.ino and compiled with a host C++ compiler,
as tests/test_sat_pwm_override.py does. The device (flame, timestamps, last-sent command cache) is simulated by stubs.

The rule under test (TASK-3440): a heat request starts when the last command SAT put on the bus has CH=1 and a CS
above the cold cutoff, and the 5 min count inside it uses the later of the request start and the flame-off edge
(wrap-safe ages). A hot-water draw breaks the request (the DHW branch calls satFlameRequestBreak()).

Old vs fix: `OTGW_SAT_INO` points at another copy, e.g.
  git show HEAD:src/OTGW-firmware/SATcontrol.ino > /tmp/sat_head.ino
  OTGW_SAT_INO=/tmp/sat_head.ino python tests/test_sat_flame_status_request.py
On HEAD the cases A, B, C, E and F and the source-level checks fail; the code has no request clock.

Run: python tests/test_sat_flame_status_request.py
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

SAT_INO = Path(os.environ.get("OTGW_SAT_INO", REPO / "src" / "OTGW-firmware" / "SATcontrol.ino"))

START = "static uint32_t _flame_lastUpdateMs  = 0;"
END = "//=== Initialize SAT ==="

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>

// SATFlameStatus, copied in order from src/OTGW-firmware/SATtypes.h
enum { SAT_FS_INSUFFICIENT_DATA = 0, SAT_FS_HEALTHY, SAT_FS_IDLE_OK,
       SAT_FS_STUCK_ON, SAT_FS_STUCK_OFF, SAT_FS_PWM_SHORT, SAT_FS_SHORT_CYCLING };
// SATCycleClass: only NONE and SHORT are read here
enum { SAT_CYCLE_NONE = 0, SAT_CYCLE_SHORT };
enum { SAT_MODE_OFF = 0, SAT_MODE_CONTINUOUS, SAT_MODE_PWM };

struct SatState {
  bool     bActive        = true;
  bool     bSafetyTripped = false;
  int      eControlMode   = SAT_MODE_PWM;
  float    fPwmDutyCycle  = 0.5f;
  float    fFinalSetpoint = 10.0f;
  bool     bLastSentValid = true;
  float    fLastSentCS    = 10.0f;
  int      iLastSentCH    = 0;
  int      eFlameStatus   = SAT_FS_INSUFFICIENT_DATA;
};
struct State { SatState sat; };
static State state;

static uint32_t g_ms = 1000000;
static bool  g_flame = false;
static uint32_t g_flameOffStart = 0;
static int   g_cycleClass = SAT_CYCLE_NONE;
static float g_cold = 28.2f;

static uint32_t millis() { return g_ms; }
static bool satIsFlameOn() { return g_flame; }
static uint32_t satCycleGetFlameOffStartMs() { return g_flameOffStart; }
static int satReportedLastCycleClass(const SatState&, uint32_t) { return g_cycleClass; }
static float satColdThreshold() { return g_cold; }
// TASK-1570: the per-command CH validity flag satResetCmdCache() clears and a satSendCH() sets
static bool _sat_chSentValid = true;
static bool satOwnChOn() { return state.sat.iLastSentCH != 0; }   // TASK-3780: no frost guard here
"""

MAIN = r"""
static int g_fails = 0;
static void expect(const char* name, bool ok) {
  std::printf("CASE %s %s\n", name, ok ? "PASS" : "FAIL");
  if (!ok) g_fails++;
}
// The tracker's own 10 s gate: every evaluation advances the simulated clock by 10 s.
static void eval10() { g_ms += 10000; satUpdateFlameStatus(); }
static void prime() { for (int i = 0; i < 6; i++) eval10(); }   // 6 samples of warm-up: INSUFFICIENT_DATA
static void burn(float cs, int ch) {   // the last command SAT put on the bus
  state.sat.bLastSentValid = true; state.sat.fLastSentCS = cs; state.sat.iLastSentCH = ch;
  state.sat.fFinalSetpoint = cs; _sat_chSentValid = true;
}

int main(int argc, char** argv) {
  if (argc < 2) { std::printf("scenario?\n"); return 2; }
  const char* c = argv[1];
  state.sat.eFlameStatus = SAT_FS_INSUFFICIENT_DATA;

  if (c[0] == 'A') {   // ON phase after a long OFF phase: fresh 5 min, then STUCK_OFF
    g_flame = false; g_flameOffStart = g_ms - 900000; burn(10.0f, 0);
    prime();
    burn(55.0f, 1);                     // ON phase: CS above the cold cutoff, CH=1
    eval10();
    expect("A_no_stuck_off_at_phase_start", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
    g_ms += 270000; eval10();           // 280 s into the request
    expect("A_not_yet_at_280s", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
    eval10(); eval10(); eval10();       // 310 s into the request
    expect("A_stuck_off_after_5min", state.sat.eFlameStatus == SAT_FS_STUCK_OFF);
  } else if (c[0] == 'B') {   // band pause: CS high but CH=0, no request, no STUCK_OFF
    g_flame = false; g_flameOffStart = g_ms - 900000; burn(45.0f, 0);
    prime();
    eval10(); g_ms += 590000; eval10();   // 10 min with no flame and CH=0
    expect("B_band_pause_no_stuck_off", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
  } else if (c[0] == 'C') {   // a request above the cold cutoff but below 30 C counts too
    g_flame = false; g_flameOffStart = g_ms - 900000; burn(29.0f, 1);
    prime();
    eval10(); g_ms += 290000;           // 300 s into the request
    expect("C_not_yet_at_300s", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
    g_ms += 30000; eval10();            // 330 s
    expect("C_stuck_off_above_cold_cutoff", state.sat.eFlameStatus == SAT_FS_STUCK_OFF);
  } else if (c[0] == 'D') {   // flame-out inside a request counts from the flame-off edge
    g_flame = true; g_flameOffStart = g_ms - 900000; burn(45.0f, 1);
    prime();
    eval10();
    g_flame = false; g_flameOffStart = g_ms;   // FLAME OFF during the request
    eval10();
    expect("D_not_immediately", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
    g_ms += 280000; eval10();           // 290 s after the flame-off
    expect("D_not_yet_at_290s", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
    g_ms += 30000; eval10();            // 320 s after the flame-off
    expect("D_stuck_off_after_flame_off", state.sat.eFlameStatus == SAT_FS_STUCK_OFF);
  } else if (c[0] == 'E') {   // the request ends, then a new request gets a fresh 5 min
    g_flame = false; g_flameOffStart = g_ms - 900000; burn(45.0f, 1);
    prime();                              // the clock runs during the warm-up: 60 s into the request
    eval10(); g_ms += 190000; eval10();   // 250 s into the request
    expect("E_not_yet", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
    burn(10.0f, 0); eval10();             // PWM OFF phase / heater off: CS=10, CH=0
    g_ms += 300000; eval10();             // 5 min later, still off: no STUCK_OFF
    expect("E_end_clears_request", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
    burn(55.0f, 1); eval10();             // new ON phase
    expect("E_new_request_fresh", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
    g_ms += 280000; eval10();             // 290 s into the new request
    expect("E_new_request_not_yet", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
    g_ms += 30000; eval10();              // 320 s
    expect("E_new_request_stuck_off", state.sat.eFlameStatus == SAT_FS_STUCK_OFF);
  } else if (c[0] == 'F') {   // a hot-water draw breaks the request; no STUCK_OFF on the tick after it
    g_flame = false; g_flameOffStart = g_ms - 900000; burn(45.0f, 1);
    prime();
    eval10(); g_ms += 110000; eval10();   // 120 s into the request
    // the DHW branch: no tick, no command, and satFlameRequestBreak() (present from TASK-3440 on)
#ifdef HAS_REQSTART
    satFlameRequestBreak();
#endif
    g_ms += 900000;                       // a 15 min draw, the tracker is not called
    eval10();
    expect("F_dhw_break_no_stuck_off", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
  } else if (c[0] == 'G') {   // a real stuck-off: no flame from the request start
    g_flame = false; g_flameOffStart = g_ms - 900000; burn(55.0f, 1);
    prime();                              // the clock runs during the warm-up: 60 s into the request
    eval10(); g_ms += 230000; eval10();   // 290 s
    expect("G_not_yet_at_290s", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
    g_ms += 30000; eval10();              // 320 s
    expect("G_stuck_off", state.sat.eFlameStatus == SAT_FS_STUCK_OFF);
  } else if (c[0] == 'H') {   // a cache reset drops the CH validity: a stale CH=1 is not a request
    g_flame = false; g_flameOffStart = g_ms - 900000; burn(45.0f, 1);
    _sat_chSentValid = false;   // satResetCmdCache(): no CH= on the bus
    state.sat.bLastSentValid = true;   // a later MM= sets the shared flag again
    prime();
    eval10(); g_ms += 590000; eval10();   // 10 min
    expect("H_stale_ch_after_reset_no_stuck_off", state.sat.eFlameStatus != SAT_FS_STUCK_OFF);
  } else {
    std::printf("unknown scenario %s\n", c); return 2;
  }
  std::printf("failures=%d\n", g_fails);
  return g_fails ? 1 : 0;
}
"""

CASES = ["A", "B", "C", "D", "E", "F", "G", "H"]


def extract_block(src: str) -> str:
    start = src.find(START)
    end = src.find(END)
    if start < 0 or end < 0 or end <= start:
        raise AssertionError("flame-status block not found in SATcontrol.ino (markers moved)")
    return src[start:end]


class FlameStatusRequest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = SAT_INO.read_text(encoding="utf-8")
        cls.block = extract_block(cls.src)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.work = Path(cls.tmp.name)
        flag = "#define HAS_REQSTART 1\n" if "satFlameRequestBreak" in cls.block else ""
        cpp = cls.work / "flame.cpp"
        cpp.write_text(flag + STUBS + cls.block + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, cls.work / ("flame.exe" if os.name == "nt" else "flame"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, case):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        r = subprocess.run([str(self.exe), case], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, f"case {case} failed:\n{r.stdout}\n{r.stderr}")
        for line in r.stdout.splitlines():
            if line.startswith("CASE "):
                self.assertIn(" PASS", line, line)

    def test_a_onphase_after_long_off(self):
        self.run_case("A")

    def test_b_band_pause(self):
        self.run_case("B")

    def test_c_request_below_30(self):
        self.run_case("C")

    def test_d_flame_out_mid_request(self):
        self.run_case("D")

    def test_e_request_end_resets(self):
        self.run_case("E")

    def test_f_dhw_break(self):
        self.run_case("F")

    def test_g_real_stuck_off(self):
        self.run_case("G")

    def test_h_stale_ch_after_cache_reset(self):
        self.run_case("H")


class SourceLevel(unittest.TestCase):
    """The rule and its two callers must be in the real source, not only in the cut block."""

    def setUp(self):
        self.src = SAT_INO.read_text(encoding="utf-8")

    def test_helpers_exist(self):
        self.assertIn("satFlameRequestBreak", self.src)
        self.assertIn("_flame_heatRequestStartMs", self.src)

    def test_uses_cold_threshold_and_last_sent_ch(self):
        self.assertIn("satColdThreshold()", self.src)
        self.assertIn("_sat_chSentValid", self.src)
        self.assertIn("state.sat.iLastSentCH != 0", self.src)

    def test_dhw_bit_breaks_the_request_every_pass(self):
        # next to the every-pass dhwBitNow, so a draw between control ticks counts too
        i = self.src.find("const bool dhwBitNow =")
        self.assertGreater(i, 0)
        seg = self.src[i:i + 400]
        self.assertIn("satFlameRequestBreak()", seg, "the DHW bit must break the request (TASK-3440)")

    def test_init_resets_the_request(self):
        i = self.src.find("void initSAT()")
        self.assertGreater(i, 0)
        self.assertIn("satFlameRequestBreak()", self.src[i:i + 2000])

    def test_no_raw_flame_off_threshold_left(self):
        self.assertNotIn("(now - flameOffMs) > 300000UL", self.src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
