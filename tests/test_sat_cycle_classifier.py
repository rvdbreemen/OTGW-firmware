#!/usr/bin/env python3
"""TASK-1387: host test for the end-of-cycle classifier against thermo-nova cycles/classifier.py.

Sergeant D entry 55 (docs/sat/decisions/sergeant-d-corrections.md, Q4 answer A): the firmware classifier must match
thermo-nova cycles/classifier.py (pin 7beaaf5) exactly, with these firmware deviations from the plan:
  - cold setpoint 28.2 (radiators, entry 11) through satGetColdSetpoint(), not COLD_SETPOINT 22;
  - overshoot margin settings.sat.fPwmSwitchMargin, default 3.0 = OVERSHOOT_MARGIN_CELSIUS (TASK-3151.3, ADR-306: one margin,
    a user setting; the 2.0 of entry 15 and its own setting are gone);
  - PWM underheat is labelled SAT_CYCLE_UNDERHEAT_PWM, continuous underheat SAT_CYCLE_UNDERHEAT;
  - controlSp <= 0 is the firmware stand-in for "flow_control_setpoint_error p50/p90 missing";
  - cycle kind from tracker.py:314-324, CH = master CH-enable bit (Statusflags & 0x0100) and not DHW,
    DHW = slave DHW bit (Statusflags & 0x04).

Nothing is re-implemented. The real code is cut out of src/OTGW-firmware/SATcycles.ino with regexes:
every SAT_* constant, every _cycle_/_flow_/_tail_/_sustain_/_ema_/_win4h globals, SATCycleRecord, and the
contiguous block from _flowPercentile() to the end of satCycleSample() (so _cycleDetectKind, _cycleRecord,
_cycleClassify, satCycleOnFlameChange and any helper the fix adds in that block come along). The real
SAT enums/structs (SATRuntimeSection, SATSection) come from SATtypes.h. Compiled with a host C++ compiler
(compile_cpp from test_sat_pwm_override); without one the compiled cases are skipped.

Seam contract (what the fix must keep reachable):
  - fFinalSetpoint (control setpoint) and _sat_requestedSetpoint (requested setpoint, also mirrored to
    state.sat.fPidOutput) are set before satCycleOnFlameChange(true) and stay constant over the cycle
    (a segment may change the control setpoint mid-cycle with its optional 6th field, TASK-1405; 0 = none).
  - Per 1 Hz sample: millis() += 1000, then flow, OTcurrentSystemState.Statusflags, state.sat.bDhwActive
    (= Statusflags & 0x04), state.sat.eControlMode and state.sat.bPwmFlameRequested are set and
    satCycleSample() is called. The cycle ends with satCycleOnFlameChange(false) at the last sample's time,
    so the duration in seconds equals the sample count.
  - "PWM ON at cycle end" = mode PWM and bPwmFlameRequested on the last sample. "PWM IDLE" =
    satPwmIsIdle() true. satPwmIsIdle() is always a stub returning a test-controlled flag (SATcontrol.ino is
    not compiled here); when SATcontrol.ino defines it, the regex only copies its return type. Case R4 so
    tests how the classifier reacts to the IDLE flag, not the idle detection itself.
  - The result is read from state.sat.eLastCycleClass / eLastCycleKind, written by the real _cycleRecord().
  - satPwmLastOnTimeMs() is the PWM on-time (stub).
  - settings.sat.bSimulation selects the simulation inputs of the kind count (DHW = bDhwActive, CH = CS above
    SAT_MIN_SETPOINT); SAT_MIN_SETPOINT is a stub copy of SATcontrol.ino's constant.
  - The oracle's tail follows tracker.py (warm-up exclusion included), not the firmware's 180 s ring.

An optional oracle (class ThermoNovaOracle) loads the real classifier.py without Home Assistant (stub
package with COLD_SETPOINT=28.2, the real types.py and cycles/const.py, OVERSHOOT_MARGIN_CELSIUS forced
to 2.0 on the loaded module) and checks the expected class of every case against it. The kind passed to
the oracle is computed from the scenario's flags with tracker.py:314-324's thresholds (mirrored here,
four comparisons); percentiles use percentile_interpolated (helpers.py:187) semantics.

OTGW_SATCYCLES_INO / OTGW_SAT_INO / OTGW_SATTYPES_H point at other copies (e.g. `git show HEAD:...`)
for old-vs-fix runs.

Run: python tests/test_sat_cycle_classifier.py
"""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import types as pytypes
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402  (shared compiler discovery)

FW = REPO / "src" / "OTGW-firmware"
CYCLES_INO = Path(os.environ.get("OTGW_SATCYCLES_INO", FW / "SATcycles.ino"))
SAT_INO = Path(os.environ.get("OTGW_SAT_INO", FW / "SATcontrol.ino"))
SATTYPES_H = Path(os.environ.get("OTGW_SATTYPES_H", FW / "SATtypes.h"))
TN = REPO / "other-projects" / "SAT-releases-thermo-nova" / "custom_components" / "sat"

# --- status flags ---------------------------------------------------------------------------------------
CH = 0x0100 | 0x02 | 0x08          # master CH enable + slave CH mode + flame
DHW = 0x04 | 0x08                  # slave DHW mode + flame, no master CH enable
CHDHW = CH | 0x04                  # CH enabled but the boiler is on DHW
NONE = 0x08                        # flame only: neither CH nor DHW
CONT, PWM = 1, 2
CLS = {"NONE": 0, "GOOD": 1, "OVERSHOOT": 2, "UNDERHEAT": 3, "SHORT": 4, "UNCERTAIN": 5,
       "UNDERHEAT_PWM": 6, "INSUFFICIENT": 7}
CLS_NAME = {v: k for k, v in CLS.items()}
KIND = {"UNKNOWN": 0, "CH": 1, "DHW": 2, "MIXED": 3}
KIND_NAME = {v: k for k, v in KIND.items()}

PRELUDE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
using std::isnan; using std::isfinite; using std::isinf;
#define F(x) x
#define PSTR(x) x
#define SATTraceTf(...) ((void)0)
#define SATTraceTln(x) ((void)0)
#define PROGMEM
#define PGM_P const char*
#define SAT_TAIL_SAMPLE_SIZE 180
#define SAT_FLOW_SAMPLE_SIZE 256
#define SAT_WIN4H_SIZE 360
#define HCR_DAYS 30
#define HCR_INTRADAY_SIZE 1440
#define SAT_BLE_MAX_ROSTER 8
#define SAT_MAX_ZONES 4
typedef uint16_t SAT_RING_IDX_T;
"""

STUBS = r"""
struct SatDebug { bool bSAT = false; };
struct State { SATRuntimeSection sat; SatDebug debug; };
@SETTINGS@
static State state;
struct OTSys { uint16_t Statusflags = 0; uint8_t MasterStatus = 0; uint8_t SlaveStatus = 0; float Tr = 20.0f; float Tboiler = 0; float Tret = 30.0f; };
static OTSys OTcurrentSystemState;
static uint32_t g_ms = 1000000UL; static float g_flow = 50.0f; static float g_cold = 28.2f;
static uint32_t g_onTimeMs = 0; static bool g_idle = false;
static float _sat_requestedSetpoint = 0.0f;
static const float SAT_MIN_SETPOINT = 10.0f;   // SATcontrol.ino:129
static uint32_t millis() { return g_ms; }
static float satGetFlowTemp() { return g_flow; }
static float satGetReturnTemp() { return 30.0f; }
static float satGetColdSetpoint() { return g_cold; }
static uint32_t satPwmLastOnTimeMs() { return g_onTimeMs; }
static uint32_t satPwmLastOffTimeMs() { return 0; }
static @IDLE_RET@ satPwmIsIdle() { return g_idle; }
static void sendWebSocketJSON(const char*) {}
#define satNarratef_P(...) ((void)0)
#define satNarrate_P(x) ((void)0)
// TASK-1331: the end-of-cycle switch (satCycleApplyEndOfCycle) reaches the PWM entry gate and the mode setter.
static int g_switches = 0;
static void satSetControlMode(SATControlMode m) { if (m != state.sat.eControlMode) g_switches++; state.sat.eControlMode = m; }
#define snprintf_P snprintf
static size_t strlcpy_P(char* d, const char* s, size_t n) { snprintf(d, n, "%s", s); return strlen(s); }
static void _hourCountRecord(uint32_t) {}
static uint8_t _hourCountGet(uint32_t) { return 1; }
static int g_dailyCalls = 0;
static void _dailyRecord(uint32_t, uint32_t, uint32_t, SATCycleClass, float) { g_dailyCalls++; }
#define SATDebugTln(x) ((void)0)
#define SATDebugTf(...) ((void)0)
#define SATDebugf(...) ((void)0)
"""

SETTINGS_REAL = "struct Settings { SATSection sat; };\nstatic Settings settings;\n"
SETTINGS_STUB = ("struct SatSettingsStub { float fPwmSwitchMargin = 3.0f; bool bPwmAutoSwitch = true; bool bSimulation = false; };\n"
                 "struct Settings { SatSettingsStub sat; };\nstatic Settings settings;\n")

MAIN = r"""
static const unsigned CHFLAGS = 0x0100 | 0x02 | 0x08;   // master CH enable + slave CH mode + flame
static void apply(float flow, unsigned flags, int mode, int pwmOn) {
  g_flow = flow;
  OTcurrentSystemState.Statusflags = (uint16_t)flags;
  OTcurrentSystemState.MasterStatus = (uint8_t)(flags >> 8);
  OTcurrentSystemState.SlaveStatus = (uint8_t)(flags & 0xFF);
  state.sat.bDhwActive = (flags & 0x04) != 0;
  state.sat.eControlMode = (SATControlMode)mode;
  state.sat.bPwmFlameRequested = pwmOn != 0;
}
// TASK-1409: two CH cycles with a 600 s off gap, run through the real satCycleOnFlameChange()/satCycleSample()
// and the real satGetWindow4hStats(). Prints what the real code stored after each flame-off.
static void report(int n) {
  const SATWindowRecord& w = _win4h[(_win4hHead + SAT_WIN4H_SIZE - 1) % SAT_WIN4H_SIZE];
  printf("c%d_off_ms=%lu c%d_on_ms=%lu c%d_duty=%.9g count=%d\n", n, (unsigned long)w.offDurationMs, n,
         (unsigned long)w.onDurationMs, n, (double)state.sat.fDutyRatio, (int)_win4hCount);
  satGetWindow4hStats();
  printf("c%d_4h_avg_off_s=%.9g c%d_4h_avg_on_s=%.9g c%d_4h_duty=%.9g c%d_4h_n=%d\n", n,
         (double)state.sat.f4hAvgOffSec, n, (double)state.sat.f4hAvgOnSec, n, (double)state.sat.f4hDutyRatio,
         n, (int)state.sat.i4hCycles);
}
static int twoCycle() {
  settings.sat.fPwmSwitchMargin = 3.0f;
  state.sat.fFinalSetpoint = 50.0f; _sat_requestedSetpoint = 50.0f; state.sat.fPidOutput = 50.0f;
  printf("init_ema_alpha=%.9g init_duty=%.9g\n", (double)EMA_ALPHA, (double)state.sat.fDutyRatio);
  for (int n = 1; n <= 2; n++) {
    if (n == 2) g_ms += 600000;                    // the 600 s off gap (flame off since cycle 1 ended)
    apply(50.0f, CHFLAGS, 1, 0); satCycleOnFlameChange(true);
    for (int k = 0; k < 300; k++) { g_ms += 1000; apply(50.0f, CHFLAGS, 1, 0); satCycleSample(); }
    satCycleOnFlameChange(false);                  // flame off at the last sample's time
    report(n);
  }
  return 0;
}
// argv: ctrlSp reqSp onTimeSec idle sim seg...   seg = count:flow:flags:mode:pwmOn[:ctrl[:req]]
// ctrl (TASK-1405) = the control setpoint (fFinalSetpoint) from this segment on; ctrlSp is the one at flame-on.
// req (TASK-1585) = the PID requested setpoint (_sat_requestedSetpoint) from this segment on (0 = none); reqSp is the one at flame-on.
// TASK-1588: a 300 s CH cycle, then a 0 s and a 1 s flame (flickers of 1 and 2 samples, 60 s apart). Prints every observable of the cycle record
// after the first cycle (a) and after the flickers (b); the real satCycleOnFlameChange()/satCycleSample() drive it.
static void snap(const char* tag) {
  satGetWindow4hStats();
  printf("%s count=%lu hist=%d win4h=%d daily=%d cls=%d dur=%.9g end=%lu ema_os=%.9g ema_uh=%.9g duty=%.9g n4h=%d avgon=%.9g\n", tag,
         (unsigned long)state.sat.iCycleCount, (int)_cycleHistoryCount, (int)_win4hCount, g_dailyCalls, (int)state.sat.eLastCycleClass,
         (double)state.sat.fLastCycleDuration, (unsigned long)state.sat.iLastCycleEndMs, (double)state.sat.fOvershootFraction,
         (double)state.sat.fUnderheatFraction, (double)state.sat.fDutyRatio, (int)state.sat.i4hCycles, (double)state.sat.f4hAvgOnSec);
}
static int flicker() {
  settings.sat.fPwmSwitchMargin = 3.0f;
  state.sat.fFinalSetpoint = 50.0f; _sat_requestedSetpoint = 50.0f; state.sat.fPidOutput = 50.0f;
  apply(50.0f, CHFLAGS, 1, 0); satCycleOnFlameChange(true);
  for (int k = 0; k < 300; k++) { g_ms += 1000; apply(50.0f, CHFLAGS, 1, 0); satCycleSample(); }
  satCycleOnFlameChange(false);
  snap("a");
  for (int secs = 0; secs <= 1; secs++) {
    g_ms += 60000;
    apply(50.0f, CHFLAGS, 1, 0); satCycleOnFlameChange(true);
    for (int k = 0; k < secs; k++) { g_ms += 1000; apply(50.0f, CHFLAGS, 1, 0); satCycleSample(); }
    satCycleOnFlameChange(false);
  }
  snap("b");
  return 0;
}
int main(int argc, char** argv) {
  if (argc > 1 && strcmp(argv[1], "twocycle") == 0) return twoCycle();
  if (argc > 1 && strcmp(argv[1], "flicker") == 0) return flicker();
  if (argc < 6) return 2;
  settings.sat.fPwmSwitchMargin = 3.0f;
  const float ctrlSp = (float)atof(argv[1]), reqSp = (float)atof(argv[2]);
  g_onTimeMs = (uint32_t)(atof(argv[3]) * 1000.0 + 0.5);
  g_idle = atoi(argv[4]) != 0;
  settings.sat.bSimulation = atoi(argv[5]) != 0;   // SAT simulation: no OT status flags (TASK-1387 review)
  state.sat.fFinalSetpoint = ctrlSp;
  _sat_requestedSetpoint = reqSp;
  state.sat.fPidOutput = reqSp;
  int first = 1;
  for (int i = 6; i < argc; i++) {
    unsigned cnt = 0, flags = 0; float flow = 0, segCtrl = 0, segReq = 0; int mode = 1, pwmOn = 0;
    int segHo = -1;
    int nf = sscanf(argv[i], "%u:%f:%i:%d:%d:%f:%f:%d", &cnt, &flow, &flags, &mode, &pwmOn, &segCtrl, &segReq, &segHo);
    if (nf != 5 && nf != 6 && nf != 7 && nf != 8) return 3;
    if (first) { apply(flow, flags, mode, pwmOn); satCycleOnFlameChange(true); first = 0; }
    // a negative control or requested setpoint is "unchanged from the segment before" (only used to reach the 8th field)
    if (nf >= 6 && segCtrl >= 0.0f) state.sat.fFinalSetpoint = segCtrl;
    if (nf >= 7 && segReq >= 0.0f) { _sat_requestedSetpoint = segReq; state.sat.fPidOutput = segReq; }
#ifdef OTGW_HAS_HEATING_OFF
    // TASK-3311 (entry 604): 8th field = the heating-off marker of the control tick (SATRuntimeSection::bHeatingOff) from this segment on
    if (nf == 8) state.sat.bHeatingOff = segHo != 0;
#endif
    for (unsigned k = 0; k < cnt; k++) {
      g_ms += 1000;
      apply(flow, flags, mode, pwmOn);
      satCycleSample();
    }
  }
  if (first) { apply(50.0f, 0x010A, 1, 0); satCycleOnFlameChange(true); }   // no samples: zero-length cycle
  satCycleOnFlameChange(false);
  printf("cls=%d kind=%d count=%lu mode=%d switches=%d\n", (int)state.sat.eLastCycleClass, (int)state.sat.eLastCycleKind,
         (unsigned long)state.sat.iCycleCount, (int)state.sat.eControlMode, g_switches);
  return 0;
}
"""


def _grab(pattern, src, what):
    m = re.search(pattern, src, re.S | re.M)
    if not m:
        raise AssertionError("%s not found" % what)
    return m


def extract_types(src: str, real_settings: bool) -> str:
    """The SAT enums and structs from SATtypes.h, up to the end of SATRuntimeSection (and SATSection)."""
    a = src.index("enum SATHeatingSystem")
    b = _grab(r"^struct SATRuntimeSection\b.*?^\};", src, "struct SATRuntimeSection").end()
    out = src[a:b] + "\n"
    if "SatTuneProgress" in out:   # TASK-1881: state.sat holds the self-tune progress, its type lives in SATcurveTune.h
        hdr = SATTYPES_H.with_name("SATcurveTune.h").read_text(encoding="utf-8").replace("#pragma once", "")
        out = hdr + "\n" + out
    if real_settings:
        sec = _grab(r"^struct SATSection\b.*?^\};", src, "struct SATSection").group(0)
        # TASK-3269: defaults the settings struct reads (#define SAT_..._DEFAULT in SATtypes.h) that the slice above does not carry
        for m in re.finditer(r"^#define (SAT_\w+)[ \t]+[^\n]+$", src, re.M):
            if re.search(r"\b%s\b" % m.group(1), sec) and not re.search(r"^#define %s\b" % m.group(1), out, re.M):
                out += m.group(0) + "\n"
        out += sec + "\n"
    return out


def extract_cycles(src: str) -> str:
    src = src.replace("\r\n", "\n")
    consts = re.findall(r"^static const \w+\s+(?:SAT_\w+|EMA_ALPHA)\s*=[^;\n]*;", src, re.M)
    globs = re.findall(r"^static (?:const )?\w+\s+(?:_cycle|_flow|_tail|_sustain|_ema|_win4h)\w*(?:\[[^\]]*\])?[^;\n(]*;",
                       src, re.M)
    rec = _grab(r"^struct SATCycleRecord\s*\{.*?^\};", src, "struct SATCycleRecord").group(0)
    guards = _grab(r"^void satCycleResetSustainGuards\(\)\s*\{.*?^\}", src, "satCycleResetSustainGuards").group(0)
    win = _grab(r"^void satGetWindow4hStats\(\)\s*\{.*?^\}", src, "satGetWindow4hStats").group(0)   # TASK-1409
    a = _grab(r"^static float _flowPercentile\(", src, "_flowPercentile").start()
    b = _grab(r"^void satCycleSample\(\)\s*\{.*?^\}", src, "satCycleSample").end()
    # Entries 428/429: the per-flame helpers that satCycleOnFlameChange() calls (absent in older copies)
    burn = "\n".join(m.group(0) for m in re.finditer(
        r"^(?:void satCycleNoteBurnEnd\(\)|bool satCycleCountPwmStartThisFlame\(bool flameOn\))\s*\{.*?^\}", src, re.S | re.M))
    return ("\n".join(consts) + "\n" + rec + "\n" + "\n".join(globs) + "\n" + burn + "\n" + guards + "\n" + src[a:b] + "\n"
            + win + "\n")


def idle_return_type(sat_src: str) -> str:
    m = re.search(r"^(?:static\s+)?(?:inline\s+)?(\w+)\s+satPwmIsIdle\s*\(\s*(?:void)?\s*\)\s*\{", sat_src, re.M)
    return m.group(1) if m else "bool"


def build(wd: Path):
    cycles = CYCLES_INO.read_text(encoding="utf-8")
    sat = SAT_INO.read_text(encoding="utf-8")
    types_src = SATTYPES_H.read_text(encoding="utf-8").replace("\r\n", "\n")
    body = extract_cycles(cycles)
    last_err = None
    for real in (True, False):   # the real SATSection first; a hand-written settings stub as fallback
        stubs = (STUBS.replace("@SETTINGS@", SETTINGS_REAL if real else SETTINGS_STUB)
                 .replace("@IDLE_RET@", idle_return_type(sat)))
        cpp = wd / ("t_real.cpp" if real else "t_stub.cpp")
        has_ho = "bHeatingOff" in types_src   # TASK-3311: the seam exists only in a copy that has the marker (old-vs-fix runs)
        cpp.write_text(("#define OTGW_HAS_HEATING_OFF 1\n" if has_ho else "") + PRELUDE + extract_types(types_src, real) + stubs + body + MAIN,
                       encoding="utf-8")
        try:
            exe = compile_cpp(cpp, wd / ("t_real.exe" if real else "t_stub.exe"))
            return exe, ("real SATSection" if real else "settings stub")
        except (AssertionError, subprocess.CalledProcessError) as e:
            last_err = e
    raise AssertionError("host compile failed for both settings variants:\n%s" % last_err)


# --- scenarios ------------------------------------------------------------------------------------------
# seg(count, flow, flags=CH, mode=CONT, pwmOn=0)
def seg(n, flow, flags=CH, mode=CONT, on=0, ctrl=None, req=None, ho=None):
    if ho is not None:   # TASK-3311: heating-off marker from this segment on; -1.0 = control / requested setpoint unchanged
        return (n, flow, flags, mode, on, -1.0 if ctrl is None else ctrl, -1.0 if req is None else req, 1 if ho else 0)
    if req is not None:
        assert ctrl is not None, "a segment with a requested setpoint also states the control setpoint"
        return (n, flow, flags, mode, on, ctrl, req)
    return (n, flow, flags, mode, on) if ctrl is None else (n, flow, flags, mode, on, ctrl)


def seg_arg(s):
    """One command-line segment: count:flow:flags:mode:pwmOn[:ctrl[:req[:heatingOff]]]"""
    out = "%d:%r:0x%X:%d:%d" % s[:5]
    if len(s) >= 6: out += ":%r" % s[5]
    if len(s) >= 7: out += ":%r" % s[6]
    if len(s) >= 8: out += ":%d" % s[7]
    return out


class Case:
    def __init__(self, segs, expect, ctrl=50.0, req=50.0, on_time=0.0, idle=False, kind=None, oracle=True, sim=False):
        self.segs, self.expect, self.ctrl, self.req, self.on_time, self.idle = segs, expect, ctrl, req, on_time, idle
        self.kind, self.oracle, self.sim = kind, oracle, sim


CASES = {
    # R1 tracker.py:98-100 (TASK-1588, entry 249): fewer than 3 samples (here the flame-on sample only) -> no cycle is recorded
    # at all ("NONE" = the class register stays untouched, count 0). cls:19-20 (duration <= 0 with >= 3 samples) is not reachable
    # in a running firmware, so no case reaches INSUFFICIENT any more. Oracle off: the drop happens in tracker.py, not in classifier.py.
    "R1": Case([], "NONE", oracle=False),
    # F1/F2 (TASK-1588): this harness takes a sample at the flame-off time too, so seg(1) = samples t=0,1 (2: dropped) and
    # seg(2) = t=0,1,2 (3 = the minimum: recorded, GOOD). The flame-on sample counts (tracker.py:71-72).
    "F1_two_samples_dropped": Case([seg(1, 50.0)], "NONE", oracle=False),
    "F2_three_samples_recorded": Case([seg(2, 50.0)], "GOOD", oracle=False),
    # K80 (TASK-1588): 10 samples t=0..9, t=0 and t=9 without CH enable, t=1..8 CH: 8 of 10 = 0.8 is not > 0.8 -> kind UNKNOWN ->
    # UNCERTAIN (without the flame-on sample it was 8 of 9 -> CH -> GOOD). seg(0) lights the flame with NONE flags and takes no
    # further sample.
    "K80_flame_on_sample_counts": Case([seg(0, 50.0, NONE), seg(8, 50.0), seg(1, 50.0, NONE)], "UNCERTAIN"),
    # R2 cls:22-23 kind UNKNOWN -> UNCERTAIN (no CH-enable, no DHW: both fractions 0, tracker.py:314-324)
    "R2": Case([seg(300, 50.0, NONE)], "UNCERTAIN"),
    # R3 cls:25-26 hot water in the tail -> UNCERTAIN (DHW in the last 10 s only: kind stays CH)
    "R3": Case([seg(290, 50.0), seg(10, 50.0, CHDHW)], "UNCERTAIN"),
    # R3 warm-up (tracker.py:113-116): a 100 s cycle has tail_start = max(min(60, 25), 100 - 180) = 25 s.
    # DHW at second 5 is in the warm-up, not in the tail -> classified (GOOD); DHW at second 30 is in it -> UNCERTAIN.
    "R3_warmup_out": Case([seg(4, 50.0), seg(1, 50.0, CHDHW), seg(95, 50.0)], "GOOD"),
    "R3_warmup_in": Case([seg(29, 50.0), seg(1, 50.0, CHDHW), seg(70, 50.0)], "UNCERTAIN"),
    # R2 with the slave in CH mode but the master CH-enable bit (8) clear: thermo-nova's central_heating is
    # the master CH enable (coordinator/serial/__init__.py:53-55), so the kind is UNKNOWN -> UNCERTAIN (correct)
    "R2_slave_ch_only": Case([seg(300, 50.0, 0x0A)], "UNCERTAIN"),
    # R2 at 75 % CH: ch 0.75 is not > 0.8 and dhw 0 is not > 0.1 -> UNKNOWN (tracker.py:314-324) -> UNCERTAIN.
    # A PWM cycle whose flame outlasts the CH=1 command (entry 5) lands here.
    "R2_ch75": Case([seg(225, 50.0, CH, PWM, 0), seg(75, 50.0, NONE, PWM, 0)], "UNCERTAIN", on_time=300),
    # SAT simulation: no OT status flags (0x08 = flame only); the commanded CS (> 10) stands in for the CH enable,
    # so the kind is CH and the cycle is classified. Oracle off: thermo-nova has no simulation input.
    "SIM_ch": Case([seg(300, 50.0, NONE)], "GOOD", sim=True, oracle=False),
    "SIM_ch_off": Case([seg(300, 50.0, NONE)], "UNCERTAIN", ctrl=10.0, sim=True, oracle=False),
    # R4 cls:28-29 PWM enabled and IDLE -> UNCERTAIN
    "R4": Case([seg(300, 50.0, CH, PWM, 0)], "UNCERTAIN", on_time=300, idle=True),
    # P1 cls:42-43 PWM requested-setpoint error p50/p90 missing -> UNCERTAIN (stand-in: _sat_requestedSetpoint <= 0)
    "P1": Case([seg(300, 50.0, CH, PWM, 1)], "UNCERTAIN", req=0.0, on_time=300, oracle=False),
    # P2 cls:45-54 PWM requested error p90 <= -3, requested >= cold -> UNDERHEAT (firmware UNDERHEAT_PWM)
    "P2": Case([seg(300, 45.0, CH, PWM, 1)], "UNDERHEAT_PWM", on_time=300),
    # K5.1.0 (point k, Alexwijn/SAT 5.1.0 cycles/classifier.py:47-49, 9c2fad9; the pin 7beaaf5 has no such test, so the oracle is off):
    # a PWM cycle shorter than HEATER_STARTUP_TIMEFRAME 180 s whose p90 requested error is <= -3.0 is UNCERTAIN, not UNDERHEAT_PWM.
    # 179 s: UNCERTAIN; 180 s (not < 180): UNDERHEAT_PWM as before; the continuous branch has no duration test (5.1.0 :83-91).
    "K51_pwm_underheat_179s": Case([seg(179, 45.0, CH, PWM, 1)], "UNCERTAIN", on_time=300, oracle=False),
    "K51_pwm_underheat_180s": Case([seg(180, 45.0, CH, PWM, 1)], "UNDERHEAT_PWM", on_time=300, oracle=False),
    "K51_pwm_underheat_60s": Case([seg(60, 45.0, CH, PWM, 1)], "UNCERTAIN", on_time=300, oracle=False),
    "K51_continuous_underheat_60s_stays_underheat": Case([seg(60, 45.0)], "UNDERHEAT", oracle=False),
    # P2cold cls:50-51 PWM underheat with requested 25 < cold 28.2 -> UNCERTAIN
    "P2cold": Case([seg(300, 20.0, CH, PWM, 1)], "UNCERTAIN", req=25.0, on_time=300),
    # P3 cls:57-61 PWM ON with on-time <= 0 -> SHORT_CYCLING (no 60 s fallback)
    "P3": Case([seg(300, 50.0, CH, PWM, 1)], "SHORT", on_time=0),
    # P4 cls:63-64 PWM ON, duration 100 < 0.8 * 300 -> SHORT_CYCLING
    "P4": Case([seg(100, 50.0, CH, PWM, 1)], "SHORT", on_time=300),
    # P5 cls:63-66 PWM ON, on-time 25 s, duration 25 s >= 20 -> GOOD (no 30 s floor; HEAD gives SHORT)
    "P5": Case([seg(25, 50.0, CH, PWM, 1)], "GOOD", on_time=25),
    # P6 cls:56 PWM OFF phase at cycle end: no SHORT check -> GOOD even at 20 s with on-time 300 s
    "P6": Case([seg(20, 50.0, CH, PWM, 0)], "GOOD", on_time=300),
    # P7 cls:66 PWM has no OVERSHOOT branch: flow 54 over a 50 setpoint -> GOOD
    "P7": Case([seg(300, 54.0, CH, PWM, 1)], "GOOD", on_time=300),
    # C1 cls:71-72 continuous control error missing (controlSp <= 0 stand-in) -> UNCERTAIN
    "C1": Case([seg(300, 50.0)], "UNCERTAIN", ctrl=0.0),
    # C2 cls:74-78 continuous control error p90 >= margin -> OVERSHOOT
    "C2": Case([seg(300, 54.0)], "OVERSHOOT"),
    # C2 boundary: p90 error exactly 2.0 >= 2.0 and no overshoot-seconds gate (HEAD counts only flow > 52)
    "C2_boundary": Case([seg(300, 53.0)], "OVERSHOOT"),
    # C2order (a): OVERSHOOT before any duration rule: 40 s continuous overshooting cycle -> OVERSHOOT
    "C2order_short": Case([seg(40, 54.0)], "OVERSHOOT"),
    # C2order (b): OVERSHOOT before UNDERHEAT: tail p90 53 (err +3), p50 45 (err -5) -> OVERSHOOT
    "C2order_underheat": Case([seg(220, 45.0), seg(80, 53.0)], "OVERSHOOT"),
    # C3 cls:80-88 continuous control error p50 <= -3, requested >= cold -> UNDERHEAT
    "C3": Case([seg(300, 45.0)], "UNDERHEAT"),
    # C3cold cls:85-86 continuous underheat with requested 25 < cold 28.2 -> UNCERTAIN
    "C3cold": Case([seg(300, 45.0)], "UNCERTAIN", req=25.0),
    # C4a cls:33-36 continuous, no rule fires -> GOOD
    "C4a": Case([seg(300, 50.0)], "GOOD"),
    # C4b no continuous SHORT and no blanket < 120 s UNCERTAIN (AC#2): 40 s and 90 s -> GOOD
    "C4b_40s": Case([seg(40, 50.0)], "GOOD"),
    "C4b_90s": Case([seg(90, 50.0)], "GOOD"),
    # kind (tracker.py:314-324): 15 % DHW, 15 % CH-only, 70 % neither -> MIXED (HEAD: CH, dhwFrac < 0.2)
    # TASK-1405 (entry 36, tracker.py:267-271): the tail error uses each sample's own control setpoint.
    # T1: setpoint 50 at flame-on, raised to 54 after 100 s; flow 54 throughout. Per cycle (HEAD) the error
    # is +4 -> OVERSHOOT; per sample the whole tail is on 54: error 0 -> GOOD.
    "T1_raised_setpoint": Case([seg(100, 54.0), seg(200, 54.0, ctrl=54.0)], "GOOD"),
    # T2: mirror: flow 50 on a setpoint that rises to 54 after 100 s. Per cycle error 0 -> GOOD;
    # per sample the tail error is -4 -> UNDERHEAT.
    "T2_raised_setpoint_underheat": Case([seg(100, 50.0), seg(200, 50.0, ctrl=54.0)], "UNDERHEAT"),
    # T3: the setpoint changes only inside the warm part of the cycle, before the 180 s tail: the tail
    # is constant at 50, flow 54 -> OVERSHOOT, same as a constant setpoint.
    "T3_change_before_tail": Case([seg(100, 54.0, ctrl=46.0), seg(200, 54.0, ctrl=50.0)], "OVERSHOOT", ctrl=46.0),
    # T4: the first half of the tail has no control setpoint (0 = none) and flow 58; those seconds are left
    # out, the rest is error 0 -> GOOD. HEAD compares all flows with the cycle setpoint 54: p90 error +4 -> OVERSHOOT.
    "T4_missing_samples_left_out": Case([seg(120, 54.0), seg(90, 58.0, ctrl=0.0), seg(90, 54.0, ctrl=54.0)], "GOOD", ctrl=54.0),
    # T5: no sample in the tail has a control setpoint -> p50/p90 missing -> UNCERTAIN (cls:71-72)
    "T5_all_missing": Case([seg(300, 50.0, ctrl=0.0)], "UNCERTAIN", ctrl=50.0),
    # TASK-1584 (entry 244, Q-PARITY-3 A): the tail starts after the effective warm-up min(60, 0.25 * duration)
    # (tracker.py:113-116, :237-241). Samples are at t = 1..N s, so those with t < warm-up are out, t >= warm-up in.
    # Burn 120 s: warm-up 30 s. 29 samples at +12 K (t < 30) are out -> GOOD (the 180 s ring alone gave OVERSHOOT).
    "W120_warmup_out": Case([seg(29, 62.0), seg(91, 50.0)], "GOOD"),
    # ... and the same 60 samples at +12 K from t = 30 on are in the tail -> OVERSHOOT.
    "W120_from_warmup_in": Case([seg(29, 50.0), seg(60, 62.0), seg(31, 50.0)], "OVERSHOOT"),
    # Burn 239 s: warm-up 59.75 s, ring of 180 holds t = 60..239; high samples t <= 59 are out.
    "W239_warmup_out": Case([seg(59, 62.0), seg(180, 50.0)], "GOOD"),
    "W239_from_warmup_in": Case([seg(59, 50.0), seg(60, 62.0), seg(120, 50.0)], "OVERSHOOT"),
    # Burn 240 s: warm-up 60 s = end - 180, so both rules start the tail at t = 60.
    "W240_warmup_out": Case([seg(59, 62.0), seg(181, 50.0)], "GOOD"),
    "W240_from_warmup_in": Case([seg(59, 50.0), seg(61, 62.0), seg(120, 50.0)], "OVERSHOOT"),
    # Burn 600 s: warm-up capped at 60 s, the tail is the last 180 s, the warm-up is long gone from the ring.
    "W600_warmup_out": Case([seg(59, 62.0), seg(541, 50.0)], "GOOD"),
    "W600_tail_in": Case([seg(420, 50.0), seg(60, 62.0), seg(120, 50.0)], "OVERSHOOT"),
    # TASK-1585 (entry 245, Q-PARITY-5 A): the requested setpoint is recorded per tail sample (tracker.py:273-277).
    # The PWM underheat test uses the p90 of flow - requested per sample (classifier.py:45), the cold check the tail p50
    # of the requested setpoint (classifier.py:48-49, :81-86). Port-only (oracle=False): the parity test
    # (test_sat_classifier_parity.py) runs the same shapes against the real tracker.py + classifier.py.
    # RQ1: requested raised from 50 to 60 for the last 100 s, flow 50: tail errors 0 x80, -10 x100, p90 = 0 -> GOOD
    # (a snapshot at flame-off gave 50 - 60 = -10 -> UNDERHEAT_PWM).
    "RQ1_pwm_requested_raised_in_tail": Case([seg(200, 50.0, CH, PWM, 1, 50.0, 50.0), seg(100, 50.0, CH, PWM, 1, 50.0, 60.0)],
                                             "GOOD", on_time=300, oracle=False),
    # RQ2: requested missing (0) for the last 100 s: those seconds are left out, the rest has error 0 -> GOOD
    # (a snapshot at flame-off read 0 and called the percentiles missing -> UNCERTAIN).
    "RQ2_pwm_requested_missing_last_third": Case([seg(200, 50.0, CH, PWM, 1, 50.0, 50.0), seg(100, 50.0, CH, PWM, 1, 50.0, 0.0)],
                                                 "GOOD", on_time=300, oracle=False),
    # RQ3: continuous underheat (flow 45 under control 50), requested 50 until the last 50 s then 20: tail p50 = 50 >= cold
    # -> UNDERHEAT (a snapshot gave 20 < 28.2 -> UNCERTAIN).
    "RQ3_cold_check_uses_tail_p50_not_last": Case([seg(250, 45.0, CH, CONT, 0, 50.0, 50.0), seg(50, 45.0, CH, CONT, 0, 50.0, 20.0)],
                                                  "UNDERHEAT", oracle=False),
    # RQ4: the mirror: requested 20 for 100 of the 180 tail seconds, 50 at the end: tail p50 = 20 < cold -> UNCERTAIN
    # (a snapshot gave 50 -> UNDERHEAT).
    "RQ4_cold_check_low_p50_high_last": Case([seg(120, 45.0, CH, CONT, 0, 50.0, 50.0), seg(100, 45.0, CH, CONT, 0, 50.0, 20.0),
                                              seg(80, 45.0, CH, CONT, 0, 50.0, 50.0)], "UNCERTAIN", oracle=False),
    # RQ5: no tail second has a requested setpoint: the cold check falls back to the control setpoint at flame-on
    # (the port's fallback; thermo-nova's device_state.setpoint is the refuted Q-PARITY-6). 40 >= cold -> UNDERHEAT, 20 -> UNCERTAIN.
    "RQ5_fallback_control_sp_warm": Case([seg(300, 30.0)], "UNDERHEAT", ctrl=40.0, req=0.0, oracle=False),
    "RQ5_fallback_control_sp_cold": Case([seg(300, 10.0)], "UNCERTAIN", ctrl=20.0, req=0.0, oracle=False),
    # RQ6: warm-up alignment (TASK-1584 trim): 200 s burn (point k: a PWM burn under 180 s is UNCERTAIN, 5.1.0 classifier.py:47-49, so the burn was
    # 120 s before), the first 29 samples (warm-up min(60, 0.25 x 200) = 50 s) have requested 10 (error +40), the 171 later samples requested 50
    # with flow 46 (error -4). Trimmed tail: p90 = -4 -> UNDERHEAT_PWM; with the warm-up in, 29 of 200 samples (14.5 %) at +40 put p90 at +40 -> GOOD.
    "RQ6_warmup_excluded_from_requested_error": Case([seg(29, 50.0, CH, PWM, 1, 50.0, 10.0), seg(171, 46.0, CH, PWM, 1, 50.0, 50.0)],
                                                     "UNDERHEAT_PWM", on_time=300, oracle=False),
    # TASK-1586 (entry 248, Q-PARITY-1 A): the tail percentiles interpolate between the two neighbouring sorted values
    # (helpers.py:185-202). Burn 239 s, so the 180-sample ring is exactly the tail (warm-up 59.75 s: t = 60..239).
    # IP1: tail errors +2.5 x162, +8 x18 (control 50): p90 position 161.1 -> 2.5 + 5.5 * 0.1 = 3.05 >= margin 3.0 -> OVERSHOOT
    # (the lower neighbour gave 2.5 -> GOOD). TASK-3151.3: the margin is 3.0, the errors were +1.5 / 2.15 against 2.0 before.
    "IP1_p90_between_neighbours_overshoot": Case([seg(221, 52.5), seg(18, 58.0)], "OVERSHOOT"),
    # IP2: tail errors -5 x90 (t = 60..149), 0 x90: p50 position 89.5 -> -2.5 > -3 -> GOOD (the lower neighbour gave -5 -> UNDERHEAT).
    "IP2_p50_between_neighbours_good": Case([seg(149, 45.0), seg(90, 50.0)], "GOOD"),
    "kind_mixed": Case([seg(45, 50.0, DHW), seg(45, 50.0, CH), seg(210, 50.0, NONE)], None, kind="MIXED", oracle=False),
}


# TASK-1331: end-of-cycle switch scenarios. The tests assert the control mode and the switch count after the cycle.
END_CASES = {
    "E1_continuous_overshoot": Case([seg(300, 54.0)], "OVERSHOOT", oracle=False),
    "E2_continuous_good": Case([seg(300, 50.0)], "GOOD", oracle=False),
    "E3_pwm_underheat": Case([seg(300, 45.0, CH, PWM, 1)], "UNDERHEAT_PWM", on_time=300, oracle=False),
    "E4_pwm_good": Case([seg(20, 50.0, CH, PWM, 0)], "GOOD", on_time=300, oracle=False),
    "E5_continuous_underheat": Case([seg(300, 45.0)], "UNDERHEAT", oracle=False),
    "E6_continuous_uncertain": Case([seg(300, 54.0, NONE)], "UNCERTAIN", oracle=False),
    "E7_mode_off_overshoot": Case([seg(300, 54.0, CH, 0, 0)], "OVERSHOOT", oracle=False),
    "E8_switch_out_of_pwm_mid_burn": Case([seg(100, 60.0, CH, PWM, 1, 30.0), seg(200, 60.0, CH, CONT, 0, 60.0)],
                                          "GOOD", ctrl=30.0, req=60.0, on_time=300, oracle=False),
    # TASK-1998, entry 416: indigo_light's short hot-water burn (beta.350, 15:44:35, 16 s, flow 70-73 C) in continuous mode.
    # E9 is that burn on the DHW bit; E9_ch the same burn as a CH burn, so the test shows the flow alone would switch to PWM.
    "E9_dhw_burn_16s": Case([seg(16, 73.0, DHW)], "UNCERTAIN", oracle=False),
    "E9_ch_twin_16s": Case([seg(16, 73.0, CH)], "OVERSHOOT", oracle=False),
}


# TASK-3311 (entry 604, Sergeant D answer C, release 2.0.0 by entry 607): the end-of-cycle verdict leaves out the flame seconds after a
# heating-off. HOFL = flags after CH=0 reached the boiler (master CH-enable bit clear, slave CH mode + flame), as in the 29 Nov field
# capture (Request-to-boiler status 0x02 after the tick). ho=True is the control tick's heating-off marker, ctrl=10 the setpoint it sends.
HOFL = 0x02 | 0x08
HO_CASES = {
    # V1: the field case: 280 s on the control setpoint, then 20 s of flame with SAT sending 10 (flow 55 -> error +45 per second).
    # 20 of 180 tail seconds (11 %) put p90 at +45: OVERSHOOT on the old code; the heating-off seconds are left out -> GOOD, no switch.
    "V1_false_overshoot_after_heating_off": Case([seg(280, 55.0), seg(20, 55.0, HOFL, CONT, 0, 10.0, ho=True)], "GOOD", ctrl=55.0, req=55.0, oracle=False),
    # V2: a real overshoot before the cutoff: 150 s at flow 65 on control 55 (+10), then 20 s heating-off. Overshoot on both codes.
    "V2_real_overshoot_before_cutoff": Case([seg(100, 55.0), seg(150, 65.0), seg(20, 65.0, HOFL, CONT, 0, 10.0, ho=True)],
                                            "OVERSHOOT", ctrl=55.0, req=55.0, oracle=False),
    # V3: the high flow only comes after the heating-off (flow 70 for 20 s on control 10, marker on).
    "V3_high_flow_only_after_heating_off": Case([seg(200, 55.0), seg(20, 70.0, HOFL, CONT, 0, 10.0, ho=True)], "GOOD", ctrl=55.0, req=55.0, oracle=False),
    # V4: nothing left to judge: every control second after the warm-up carries the marker -> no control error is known -> UNCERTAIN.
    "V4_nothing_left_is_uncertain": Case([seg(300, 54.0, CH, CONT, 0, 10.0, ho=True)], "UNCERTAIN", ctrl=50.0, req=50.0, oracle=False),
    # V5 (end edge): heating returns in the same burn: the seconds after the marker is cleared count again (real +10 for 120 s).
    "V5_heating_returns_in_the_same_burn": Case([seg(100, 55.0), seg(10, 55.0, HOFL, CONT, 0, 10.0, ho=True),
                                                 seg(120, 65.0, CH, CONT, 0, 55.0, ho=False)], "OVERSHOOT", ctrl=55.0, req=55.0, oracle=False),
    # V6a/V6b: a control setpoint of 10 WITHOUT the marker is no heating-off (the PWM OFF phase sends 10 too, entry 230): it is judged like
    # any other setpoint. 6b is the same burn on setpoint 12; the two must get the same class.
    "V6a_unmarked_10": Case([seg(270, 55.0), seg(30, 55.0, CH, CONT, 0, 10.0)], "OVERSHOOT", ctrl=55.0, req=55.0, oracle=False),
    "V6b_unmarked_12": Case([seg(270, 55.0), seg(30, 55.0, CH, CONT, 0, 12.0)], "OVERSHOOT", ctrl=55.0, req=55.0, oracle=False),
}
HO_SWITCHES = {"V1_false_overshoot_after_heating_off": (CONT, 0), "V2_real_overshoot_before_cutoff": (PWM, 1),
               "V3_high_flow_only_after_heating_off": (CONT, 0), "V4_nothing_left_is_uncertain": (CONT, 0),
               "V5_heating_returns_in_the_same_burn": (PWM, 1)}


def run_ho_case(exe, name):
    c = HO_CASES[name]
    args = [str(exe), repr(c.ctrl), repr(c.req), repr(float(c.on_time)), "0", "0"] + [seg_arg(s) for s in c.segs]
    r = subprocess.run(args, capture_output=True, text=True, timeout=20)
    m = re.match(r"cls=(\d+) kind=(\d+) count=\d+ mode=(\d+) switches=(\d+)", r.stdout)
    assert r.returncode == 0 and m, r.stdout + r.stderr[-300:]
    return CLS_NAME[int(m.group(1))], KIND_NAME[int(m.group(2))], int(m.group(3)), int(m.group(4))


class CycleClassifier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe, cls.variant = build(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, name, cases=None):
        if self.exe is None:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")
        c = (cases or CASES)[name]
        args = [str(self.exe), repr(c.ctrl), repr(c.req), repr(float(c.on_time)), "1" if c.idle else "0", "1" if c.sim else "0"]
        args += [seg_arg(s) for s in c.segs]
        r = subprocess.run(args, capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-300:])
        m = re.match(r"cls=(\d+) kind=(\d+) count=(\d+)(?: mode=(\d+) switches=(\d+))?", r.stdout)
        self.assertTrue(m, r.stdout)
        self.last_count = int(m.group(3))
        self.last_mode = int(m.group(4)) if m.group(4) is not None else None
        self.last_switches = int(m.group(5)) if m.group(5) is not None else None
        return int(m.group(1)), int(m.group(2))

    def check(self, name):
        cls_, _ = self.run_case(name)
        exp = CASES[name].expect
        self.assertEqual(CLS_NAME.get(cls_, cls_), exp, "%s: expected %s, firmware gave %s" % (name, exp, CLS_NAME.get(cls_, cls_)))

    def test_R1_fewer_than_3_samples_is_not_recorded(self):
        self.check("R1")
        self.assertEqual(self.last_count, 0)

    def test_task1588_three_samples_is_the_minimum_and_the_flame_on_sample_counts(self):
        self.check("F1_two_samples_dropped")
        self.assertEqual(self.last_count, 0)
        self.check("F2_three_samples_recorded")
        self.assertEqual(self.last_count, 1)
        self.check("K80_flame_on_sample_counts")

    def test_task1588_flickers_leave_the_cycle_record_untouched(self):
        """A 300 s cycle (a), then a flame that is lit and out again at once (1 sample) and a 1 s flame (2 samples), 60 s apart (b).
        Count, history, the 4 h window, the daily window, the EMAs, the duty ratio and every last-cycle value stay as after (a)."""
        if self.exe is None:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")
        r = subprocess.run([str(self.exe), "flicker"], capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-300:])
        lines = {ln.split()[0]: dict(tok.split("=") for tok in ln.split()[1:]) for ln in r.stdout.splitlines() if ln[:2] in ("a ", "b ")}
        self.assertEqual(lines["a"]["count"], "1")
        self.assertEqual(lines["a"]["daily"], "1")
        self.assertEqual(lines["b"], lines["a"], "a flicker changed the cycle record")

    def test_R2_kind_unknown_is_uncertain(self):
        self.check("R2")

    def test_R3_dhw_in_tail_is_uncertain(self):
        self.check("R3")

    def test_R3_dhw_in_the_warm_up_is_not_in_the_tail(self):
        with self.subTest("DHW at 5 s of a 100 s cycle: warm-up, classified"):
            self.check("R3_warmup_out")
        with self.subTest("DHW at 30 s of a 100 s cycle: in the tail, UNCERTAIN"):
            self.check("R3_warmup_in")

    def test_R2_master_ch_enable_decides_the_kind(self):
        with self.subTest("slave CH mode, master CH enable clear"):
            self.check("R2_slave_ch_only")
        with self.subTest("75 % CH, 25 % neither"):
            self.check("R2_ch75")

    def test_simulation_takes_ch_from_the_commanded_setpoint(self):
        with self.subTest("CS 50: CH"):
            self.check("SIM_ch")
        with self.subTest("CS 10 (CH=0): neither, UNCERTAIN"):
            self.check("SIM_ch_off")

    def test_R4_pwm_idle_is_uncertain(self):
        self.check("R4")

    def test_P1_pwm_requested_error_missing_is_uncertain(self):
        # Firmware stand-in for "flow_requested_setpoint_error p50/p90 missing" (cls:42-43):
        # _sat_requestedSetpoint <= 0 at flame-off. Not checked against the oracle (oracle=False):
        # classifier.py has no "requested setpoint 0" case, only None.
        self.check("P1")

    def test_P2_pwm_underheat(self):
        self.check("P2")

    def test_K51_pwm_underheat_shorter_than_180s_is_uncertain(self):
        # Prepared case for point (k): red on 313c4ba (no duration test in _cycleClassify), green once the 5.1.0 rule is adopted.
        self.check("K51_pwm_underheat_179s")
        self.check("K51_pwm_underheat_60s")

    def test_K51_pwm_underheat_at_180s_and_continuous_are_unchanged(self):
        self.check("K51_pwm_underheat_180s")
        self.check("K51_continuous_underheat_60s_stays_underheat")

    def test_P2cold_pwm_underheat_below_cold_setpoint_is_uncertain(self):
        self.check("P2cold")

    def test_P3_pwm_on_with_zero_on_time_is_short(self):
        self.check("P3")

    def test_P4_pwm_on_shorter_than_80pct_on_time_is_short(self):
        self.check("P4")

    def test_P5_pwm_on_25s_cycle_with_25s_on_time_is_good(self):
        self.check("P5")

    def test_P6_pwm_off_phase_has_no_short_check(self):
        self.check("P6")

    def test_P7_pwm_has_no_overshoot(self):
        self.check("P7")

    def test_C1_control_setpoint_missing_is_uncertain(self):
        self.check("C1")

    def test_C2_continuous_overshoot(self):
        with self.subTest("flow 54"):
            self.check("C2")
        with self.subTest("p90 error exactly at the 3.0 margin, no overshoot-seconds gate"):
            self.check("C2_boundary")

    def test_C2order_overshoot_before_duration_and_underheat(self):
        with self.subTest("40 s overshooting continuous cycle is OVERSHOOT, not SHORT"):
            self.check("C2order_short")
        with self.subTest("p90 over margin and p50 under -3: OVERSHOOT wins"):
            self.check("C2order_underheat")

    def test_C3_continuous_underheat(self):
        self.check("C3")

    def test_C3cold_continuous_underheat_below_cold_setpoint_is_uncertain(self):
        self.check("C3cold")

    def test_C4a_continuous_good(self):
        self.check("C4a")

    def test_C4b_short_continuous_cycle_is_good(self):
        with self.subTest("40 s (HEAD: SHORT)"):
            self.check("C4b_40s")
        with self.subTest("90 s (HEAD: blanket < 120 s UNCERTAIN)"):
            self.check("C4b_90s")

    def test_task1405_tail_error_uses_the_per_sample_control_setpoint(self):
        for name in ("T1_raised_setpoint", "T2_raised_setpoint_underheat", "T3_change_before_tail",
                     "T4_missing_samples_left_out", "T5_all_missing"):
            with self.subTest(name):
                self.check(name)

    def test_task1586_tail_percentiles_interpolate_between_the_neighbours(self):
        # each case also agrees with the real classifier.py + helpers.percentile_interpolated through ThermoNovaOracle
        for name in ("IP1_p90_between_neighbours_overshoot", "IP2_p50_between_neighbours_good"):
            with self.subTest(name):
                self.check(name)

    def test_task1584_tail_excludes_the_effective_warm_up(self):
        # warm-up 30 / 59.75 / 60 / 60 s for burns of 120 / 239 / 240 / 600 s; each case also agrees with
        # thermo-nova's classifier.py through ThermoNovaOracle.test_expected_classes_match_classifier_py
        for name in ("W120_warmup_out", "W120_from_warmup_in", "W239_warmup_out", "W239_from_warmup_in",
                     "W240_warmup_out", "W240_from_warmup_in", "W600_warmup_out", "W600_tail_in"):
            with self.subTest(name):
                self.check(name)

    def test_task1585_requested_setpoint_is_recorded_per_tail_sample(self):
        for name in ("RQ1_pwm_requested_raised_in_tail", "RQ2_pwm_requested_missing_last_third",
                     "RQ3_cold_check_uses_tail_p50_not_last", "RQ4_cold_check_low_p50_high_last",
                     "RQ5_fallback_control_sp_warm", "RQ5_fallback_control_sp_cold",
                     "RQ6_warmup_excluded_from_requested_error"):
            with self.subTest(name):
                self.check(name)

    def test_task1585_requested_setpoint_ring_costs_two_bytes_per_sample(self):
        src = CYCLES_INO.read_text(encoding="utf-8")
        if "_tail_reqSp" not in src:
            self.skipTest("no per-sample requested setpoint ring in this copy")
        self.assertRegex(src, r"static int16_t\s+_tail_reqSp\[SAT_TAIL_SAMPLE_SIZE\];")

    def test_task1405_tail_buffer_costs_two_bytes_per_sample(self):
        # static RAM of the per-sample control error ring: SAT_TAIL_SAMPLE_SIZE x int16
        src = CYCLES_INO.read_text(encoding="utf-8")
        if "_tail_ctrlErr" not in src:
            self.skipTest("no per-sample control error ring in this copy")
        self.assertRegex(src, r"static int16_t\s+_tail_ctrlErr\[SAT_TAIL_SAMPLE_SIZE\];")

    def test_task1409_off_gap_and_duty_come_from_the_previous_flame_off_edge(self):
        """Cycle 1: 300 s on, then 600 s off, cycle 2: 300 s on. The stored off gap of cycle 2 is 600 s and its
        duty is 300 / 900. HEAD zeroed the gap (flameOffStart was overwritten before use) and gave duty 1.0."""
        if self.exe is None:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")
        r = subprocess.run([str(self.exe), "twocycle"], capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-300:])
        v = dict(tok.split("=") for tok in r.stdout.split())
        alpha, duty0 = float(v["init_ema_alpha"]), float(v["init_duty"])
        # Cycle 1 is the first one after init and the flame was never seen off: its off gap is unknown (entry 266, thermo-nova
        # None, tracker.py:144-145), stored as SAT_OFF_GAP_UNKNOWN and left out of the duty EMA, which keeps its start value.
        self.assertEqual(int(v["c1_off_ms"]), 0xFFFFFFFF, "cycle 1 (first after init) off gap is unknown")
        self.assertAlmostEqual(float(v["c1_duty"]), duty0, places=5, msg="cycle 1 is not in the duty EMA (unknown gap)")
        # Cycle 2
        self.assertEqual(int(v["c2_on_ms"]), 300000, "cycle 2 on time")
        with self.subTest("stored off gap"):
            self.assertEqual(int(v["c2_off_ms"]), 600000, "cycle 2 stored off gap (ms)")
        with self.subTest("per-cycle duty (EMA)"):
            want = alpha * (300.0 / 900.0) + (1.0 - alpha) * float(v["c1_duty"])   # c1_duty = the start value
            self.assertAlmostEqual(float(v["c2_duty"]), want, places=5,
                                   msg="cycle 2 EMA duty must use 300 s on / 900 s since the previous flame-off")
        # Rolling 4 h window over both cycles: on 300 + 300 s, one known gap of 600 s.
        self.assertEqual(int(v["c2_4h_n"]), 2)
        self.assertAlmostEqual(float(v["c2_4h_avg_on_s"]), 300.0, places=3)
        with self.subTest("4h average off time"):
            self.assertAlmostEqual(float(v["c2_4h_avg_off_s"]), 600.0, places=3, msg="4h avg off time: the n is the known gaps")
        with self.subTest("4h duty ratio"):
            self.assertAlmostEqual(float(v["c2_4h_duty"]), 600.0 / 14400.0, places=5, msg="4h duty = flame-on seconds / 4 h (entry 268)")

    # --- TASK-1331: the verdict switches PWM on or off at flame off (thermo-nova pwm.py:219-227, entries 15, 18, 36, 37) ---
    def end_of_cycle(self, name, expect_mode, expect_switches):
        self.run_case(name, cases=END_CASES)
        self.assertEqual((self.last_mode, self.last_switches), (expect_mode, expect_switches),
                         "%s: mode/switches after the cycle (0 off, 1 continuous, 2 PWM)" % name)

    def test_task1331_continuous_overshoot_cycle_enables_pwm(self):
        self.end_of_cycle("E1_continuous_overshoot", PWM, 1)

    def test_task1331_continuous_good_cycle_changes_nothing(self):
        self.end_of_cycle("E2_continuous_good", CONT, 0)

    def test_task1331_pwm_underheat_cycle_disables_pwm(self):
        self.end_of_cycle("E3_pwm_underheat", CONT, 1)

    def test_task1331_pwm_good_cycle_changes_nothing(self):
        self.end_of_cycle("E4_pwm_good", PWM, 0)

    def test_task1998_short_dhw_burn_is_counted_marked_hot_water_and_switches_nothing(self):
        # Entry 416 (Q-1998b C, as thermo-nova): counted as a cycle, kind DOMESTIC_HOT_WATER (tracker.py:315-316), classified
        # UNCERTAIN on hot water in the tail (classifier.py:25-26), so the end-of-cycle verdict changes no mode. Works as designed
        # on the code of 2026-11-18; this guards it. A burn of fewer than SAT_CYCLE_MIN_SAMPLES samples (indigo's 1 s burns) is
        # not a cycle at all (tracker.py:98-100, entry 249; test_R1_fewer_than_3_samples_is_not_recorded).
        cls_, kind = self.run_case("E9_dhw_burn_16s", cases=END_CASES)
        self.assertEqual(self.last_count, 1, "the hot-water burn is counted as a cycle")
        self.assertEqual(KIND_NAME.get(kind, kind), "DHW", "the burn is marked as hot water")
        self.assertEqual(CLS_NAME.get(cls_, cls_), "UNCERTAIN")
        self.assertEqual((self.last_mode, self.last_switches), (CONT, 0), "a hot-water burn must not switch to PWM")
        with self.subTest("control: the same burn on the CH bit overshoots and switches"):
            self.end_of_cycle("E9_ch_twin_16s", PWM, 1)

    def test_task1331_other_continuous_verdicts_change_nothing(self):
        # continuous UNDERHEAT is not the PWM branch; UNCERTAIN (no CH enable) is neutral too
        self.end_of_cycle("E5_continuous_underheat", CONT, 0)
        self.end_of_cycle("E6_continuous_uncertain", CONT, 0)

    def test_task3151_the_overshoot_verdict_has_no_msgid3_gate(self):
        # ADR-305 decision 8 (Robert 2026-11-28): the MsgID 3 veto (satPwmEntryAllowed) is gone, as in thermo-nova. The verdict
        # switches to PWM whatever the boiler says about low-off, and the cut-out block no longer asks for a permission: a
        # reintroduced call fails here and, because the stub is gone, at the host compile of every case above.
        code = [l for l in CYCLES_INO.read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("//")]
        self.assertFalse([l for l in code if "satPwmEntryAllowed" in l], "a MsgID 3 permission is asked again")
        self.end_of_cycle("E1_continuous_overshoot", PWM, 1)
        self.end_of_cycle("E3_pwm_underheat", CONT, 1)

    def test_task1331_mode_off_is_left_alone(self):
        self.end_of_cycle("E7_mode_off_overshoot", 0, 0)

    def test_task1331_a_switch_out_of_pwm_mid_burn_does_not_come_back_as_overshoot(self):
        """Entry 36: PWM holds a low control setpoint (30) for 100 s, the underheat exit then returns to continuous (setpoint 60,
        flow 60). Per-sample setpoints give a tail error 0: GOOD, the mode stays continuous. A classifier that measures against the
        setpoint at flame-on (30) would see +30, call it OVERSHOOT and enable PWM again at flame off (the ping-pong)."""
        self.end_of_cycle("E8_switch_out_of_pwm_mid_burn", CONT, 0)

    def test_task1331_the_ping_pong_test_goes_red_on_a_per_cycle_setpoint(self):
        """Mutant: the tail error against the flame-on setpoint (what entry 36 retired). The ping-pong case must go red."""
        global CYCLES_INO
        src = CYCLES_INO.read_text(encoding="utf-8")   # universal newlines: CRLF arrives as LF
        needle = "const float sp = state.sat.fFinalSetpoint;"
        self.assertIn(needle, src)
        if "satCycleApplyEndOfCycle" not in src:
            self.skipTest("no end-of-cycle hook in this copy")
        saved = CYCLES_INO
        with tempfile.TemporaryDirectory() as td:
            mutant = Path(td) / "SATcycles_mutant.ino"
            mutant.write_text(src.replace(needle, "const float sp = _cycle_setpointAtStart;"), encoding="utf-8")
            CYCLES_INO = mutant
            try:
                exe, _ = build(Path(td))
            finally:
                CYCLES_INO = saved
            c = END_CASES["E8_switch_out_of_pwm_mid_burn"]
            args = [str(exe), repr(c.ctrl), repr(c.req), "0.0", "0", "0"]
            args += [("%d:%r:0x%X:%d:%d" % s[:5]) + ("" if len(s) < 6 else ":%r" % s[5]) for s in c.segs]
            r = subprocess.run(args, capture_output=True, text=True, timeout=20)
            m = re.match(r"cls=(\d+) kind=\d+ count=\d+ mode=(\d+) switches=(\d+)", r.stdout)
            self.assertTrue(m, r.stdout)
            self.assertEqual(CLS_NAME[int(m.group(1))], "OVERSHOOT")
            self.assertEqual((int(m.group(2)), int(m.group(3))), (PWM, 1), "the mutant must ping-pong back into PWM")

    # --- TASK-3311 (entry 604, answer C): the flame seconds after a heating-off are left out of the verdict ---
    def ho(self, name):
        if self.exe is None:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")
        return run_ho_case(self.exe, name)

    def test_task3311_heating_off_seconds_are_left_out_of_the_verdict(self):
        # V1 and V3 are red on the code before the fix (the 10 C seconds count as flow - 10 and p90 lifts above the margin); V2, V5
        # hold on both (a real overshoot still switches to PWM), V4 needs the marker (nothing left -> UNCERTAIN).
        for name, (mode, switches) in HO_SWITCHES.items():
            with self.subTest(name):
                cls_, _kind, m, sw = self.ho(name)
                self.assertEqual((cls_, m, sw), (HO_CASES[name].expect, mode, switches),
                                 "%s: class, mode (1 continuous, 2 PWM) and switches" % name)

    def test_task3311_a_control_setpoint_of_10_without_the_marker_is_judged_like_any_other(self):
        # The PWM OFF phase sends 10 too (entry 230): only the heating-off marker may exclude seconds. Not a requirement on the class:
        # the same burn on setpoint 12 must get the same class as on 10.
        self.assertEqual(self.ho("V6a_unmarked_10")[0], self.ho("V6b_unmarked_12")[0])

    def mutant_ho(self, old, new, name):
        """Build a copy of SATcycles.ino with one text edit and run one heating-off case on it."""
        global CYCLES_INO
        src = CYCLES_INO.read_text(encoding="utf-8")
        if "bHeatingOff" not in src:
            self.skipTest("no heating-off marker in this copy of SATcycles.ino")
        self.assertIn(old, src)
        saved = CYCLES_INO
        with tempfile.TemporaryDirectory() as td:
            mutant = Path(td) / "SATcycles_mutant.ino"
            mutant.write_text(src.replace(old, new), encoding="utf-8")
            CYCLES_INO = mutant
            try:
                exe, _ = build(Path(td))
            finally:
                CYCLES_INO = saved
            return run_ho_case(exe, name)

    MARKER_EXPR = "&& !state.sat.bHeatingOff"

    def test_task3311_mutant_marker_ignored_goes_red(self):
        cls_, *_ = self.mutant_ho(self.MARKER_EXPR, "", "V1_false_overshoot_after_heating_off")
        self.assertEqual(cls_, "OVERSHOOT", "without the marker test the false overshoot is back")

    def test_task3311_mutant_value_10_instead_of_the_marker_goes_red(self):
        a, *_ = self.mutant_ho(self.MARKER_EXPR, "&& sp > SAT_MIN_SETPOINT", "V6a_unmarked_10")
        b, *_ = self.mutant_ho(self.MARKER_EXPR, "&& sp > SAT_MIN_SETPOINT", "V6b_unmarked_12")
        self.assertNotEqual(a, b, "a test on the value 10 hides a 10 that is no heating-off")

    def test_task3311_mutant_excluded_seconds_as_error_zero_goes_red(self):
        # An excluded second must be 'no control setpoint' (left out), not an error of 0: with every second excluded V4 would be GOOD.
        cls_, *_ = self.mutant_ho("isfinite(flowTemp) && !state.sat.bHeatingOff)\n        ? (int16_t)lroundf(fmaxf(-300.0f, fminf(300.0f, flowTemp - sp)) * 100.0f)",
                                  "isfinite(flowTemp))\n        ? (int16_t)lroundf(fmaxf(-300.0f, fminf(300.0f, state.sat.bHeatingOff ? 0.0f : flowTemp - sp)) * 100.0f)",
                                  "V4_nothing_left_is_uncertain")
        self.assertEqual(cls_, "GOOD")

    def test_kind_mixed(self):
        _, kind = self.run_case("kind_mixed")
        self.assertEqual(KIND_NAME.get(kind, kind), "MIXED")


# --- thermo-nova oracle -----------------------------------------------------------------------------------
def _load_classifier():
    """Real cycles/classifier.py with a stub package (no Home Assistant). Returns (classifier module, types)."""
    pkg = "_tn_sat"
    for name in list(sys.modules):
        if name == pkg or name.startswith(pkg + "."):
            del sys.modules[name]
    root = pytypes.ModuleType(pkg); root.__path__ = [str(TN)]; sys.modules[pkg] = root
    const = pytypes.ModuleType(pkg + ".const"); const.COLD_SETPOINT = 28.2; sys.modules[pkg + ".const"] = const

    def load(modname, path):
        spec = importlib.util.spec_from_file_location(modname, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[modname] = mod
        old = sys.dont_write_bytecode
        sys.dont_write_bytecode = True     # other-projects/ is read-only: no __pycache__ in the thermo-nova copy
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.dont_write_bytecode = old
        return mod
    tntypes = load(pkg + ".types", TN / "types.py")
    cyc = pytypes.ModuleType(pkg + ".cycles"); cyc.__path__ = [str(TN / "cycles")]; sys.modules[pkg + ".cycles"] = cyc
    load(pkg + ".cycles.const", TN / "cycles" / "const.py")
    clf = load(pkg + ".cycles.classifier", TN / "cycles" / "classifier.py")
    clf.OVERSHOOT_MARGIN_CELSIUS = 2.0     # firmware margin (entry 15); `from .const import *` copied 3.0 in
    return clf, tntypes


def _pct(values, q):
    """percentile_interpolated (helpers.py:187-205)."""
    if not values:
        return None
    s = sorted(values)
    if len(s) == 1:
        return float(s[0])
    pos = (len(s) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def _kind(samples, tntypes):
    """tracker.py:101-108 + 314-324 (thresholds mirrored)."""
    n = len(samples)
    if n == 0:
        return tntypes.CycleKind.UNKNOWN
    dhw = sum(1 for _, f in samples if f & 0x04) / n
    ch = sum(1 for _, f in samples if not (f & 0x04) and (f & 0x0100)) / n
    if dhw > 0.8 and ch < 0.2:
        return tntypes.CycleKind.DOMESTIC_HOT_WATER
    if ch > 0.8 and dhw < 0.2:
        return tntypes.CycleKind.CENTRAL_HEATING
    if dhw > 0.1 and ch > 0.1:
        return tntypes.CycleKind.MIXED
    return tntypes.CycleKind.UNKNOWN


def oracle(c: Case):
    clf, T = _load_classifier()
    samples = [(flow, flags) for (n, flow, flags, _m, _o, *_c) in c.segs for _ in range(n)]
    # the flame-on sample (t = 0) counts (tracker.py:71-72): it has the first segment's flow and flags and the initial setpoint
    # (the harness applies a segment's own control setpoint only after the flame-on call)
    if c.segs:
        samples.insert(0, (c.segs[0][1], c.segs[0][2]))
    # per-sample control setpoint (tracker.py:267-271, a None setpoint leaves the sample out)
    ctrls, cur = [c.ctrl], c.ctrl
    for sg in c.segs:
        if len(sg) > 5:
            cur = sg[5]
        ctrls += [cur] * sg[0]
    # tracker.py:113-116, :237-241: sample k (0-based, the flame-on sample is k = 0) at start + k s, the cycle ends at the last sample;
    # the tail is every sample at or after max(start + min(60, 0.25 * duration), end - 180). The firmware's
    # flow percentiles skip the warm-up exclusion (a recorded deviation); no case has a non-uniform flow in it.
    dur = float(len(samples) - 1)
    tail_start = max(min(60.0, 0.25 * dur), dur - 180.0)
    tail = [s_ for k, s_ in enumerate(samples) if k >= tail_start]
    tail_ctrl = [x for k, x in enumerate(ctrls) if k >= tail_start]
    flows = [f for f, _ in tail]
    errs = [f - sp for f, sp in zip(flows, tail_ctrl) if sp > 0]
    P = T.Percentiles
    ctrl_err = P(_pct(errs, .5), _pct(errs, .9)) if errs else P()
    req_err = P(_pct([f - c.req for f in flows], .5), _pct([f - c.req for f in flows], .9))
    tm = pytypes.SimpleNamespace(flow_control_setpoint_error=ctrl_err, flow_requested_setpoint_error=req_err,
                                 requested_setpoint=P(c.req, c.req),
                                 hot_water_active_fraction=(sum(1 for _, f in tail if f & 0x04) / len(tail)) if tail else 0.0)
    last = c.segs[-1] if c.segs else (0, 0, 0, CONT, 0)
    enabled = last[3] == PWM
    status = T.PWMStatus.IDLE if c.idle else (T.PWMStatus.ON if last[4] else T.PWMStatus.OFF)
    pwm = pytypes.SimpleNamespace(enabled=enabled, status=status, on_time_seconds=float(c.on_time))
    dev = pytypes.SimpleNamespace(setpoint=c.ctrl)   # device-setpoint fallback (cls:81-83)
    res = clf.CycleClassifier.classify(device_state=dev, duration_seconds=dur, kind=_kind(samples, T),
                                       pwm_state=pwm, tail_metrics=tm)
    name = {"insufficient_data": "INSUFFICIENT", "short_cycling": "SHORT"}.get(res.value.lower(), res.name)
    if name == "UNDERHEAT" and enabled:
        name = "UNDERHEAT_PWM"
    return name


class ThermoNovaOracle(unittest.TestCase):
    """The expected class of each case equals what the real classifier.py says for the same inputs."""

    @classmethod
    def setUpClass(cls):
        if not (TN / "cycles" / "classifier.py").exists():
            raise unittest.SkipTest("thermo-nova reference not present")

    def test_expected_classes_match_classifier_py(self):
        for name, c in CASES.items():
            if not c.oracle:
                continue
            with self.subTest(name):
                self.assertEqual(oracle(c), c.expect)

    def test_kind_mixed_matches_tracker(self):
        _, T = _load_classifier()
        c = CASES["kind_mixed"]
        samples = [(flow, flags) for (n, flow, flags, _m, _o, *_c) in c.segs for _ in range(n)]
        self.assertEqual(_kind(samples, T), T.CycleKind.MIXED)


if __name__ == "__main__":
    unittest.main(verbosity=2)
