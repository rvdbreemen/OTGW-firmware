#!/usr/bin/env python3
"""TASK-1525 (ADR-205): host test for the SAT heating curve self-tune.

The code under test is NOT re-implemented here. The test cuts the two marked blocks out of
src/OTGW-firmware/SATcontrol.ino and compiles them as they are with a host C++ compiler (g++, clang++ or MSVC cl via
vswhere):
  - "satCurveTune begin/end (pure)": the hour accumulation, the exclusions, the day close and the decision;
  - "satCurveTune glue begin/end":   the tuner clock (satCurveTuneService), the log records, the write of the
                                     coefficient through updateSetting() and the manual-change hook.
Only the surroundings are stubbed: settings/state structs, updateSetting() (which mirrors the SATcoefficient branch of
settingStuff.ino: clamp, count a write when the value changed, call satCurveTuneNoteManualChange()), the log sinks.
Without a compiler the tests are skipped, they do not pass silently.

OTGW_SAT_INO points at another copy, e.g. `git show HEAD:src/OTGW-firmware/SATcontrol.ino`, for the old-vs-fix run. HEAD has
no tuner, so setUpClass fails there (red).

Not reachable from here: the two call sites in satControlLoopRun() (they need the whole control loop). Source-level checks at
the end pin what they pass (signal = clamp(pidRaw) - curve, the hot-water hook); the bench run covers the rest.

TASK-1796 (ADR-228): phase split and agreement rule. Ticks without an explicit err= alternate between a warm-up error
(0.5 C) and a floating error (0.0 C), so every older scenario feeds both phases the same signal and keeps its old outcome;
the PhaseSplit tests set err= themselves. The err= token exists only when the header defines SAT_CT_PHASE_SPLIT, so the
pre-ADR-228 tuner (OTGW_SAT_INO + OTGW_SAT_HDR from HEAD) still compiles and fails on assertions, not on a build error.

Run: python tests/test_sat_curve_selftune.py
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import hostcc  # TASK-3645: tests/ is on sys.path (this file's own folder)

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src" / "OTGW-firmware"
SAT_INO = Path(os.environ.get("OTGW_SAT_INO", SRC / "SATcontrol.ino"))
SAT_HDR = Path(os.environ.get("OTGW_SAT_HDR", SAT_INO.with_name("SATcurveTune.h")))   # old-vs-fix: both files from one commit
# The compiled tuner keeps its window file at SATTUNE_FILE, else "sat_tune_test.json" in the cwd (STUBS). Every run here
# passes its own file; this default catches a run that does not (or a module that imports these stubs), so no file lands
# in the working tree.
os.environ.setdefault("SATTUNE_FILE", str(Path(tempfile.gettempdir()) / f"sat_tune_test_{os.getpid()}.json"))
os.environ.setdefault("SATTUNE_HIST_FILE", str(Path(tempfile.gettempdir()) / f"sat_tune_steps_test_{os.getpid()}.json"))

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdarg>
#include <cmath>
using std::isnan; using std::isfinite; using std::isinf;
#define F(x) x
#define PSTR(x) x
#define snprintf_P snprintf
typedef const char* PGM_P;
static bool g_onLoopTask = true;   // TASK-3741: the shared SAT text buffer refuses every other task
static bool platformOnLoopTask() { return g_onLoopTask; }
// TASK-1889 (ADR-260): a decision record every hour; 4 MB holds 70 simulated days, and a full log stops instead of overrunning
static char g_log[4000000]; static size_t g_logn = 0;
static void g_append(const char* prefix, const char* fmt, va_list ap) {
  if (g_logn + 1024 >= sizeof(g_log)) return;
  g_logn += (size_t)snprintf(g_log + g_logn, sizeof(g_log) - g_logn, "%s", prefix);
  g_logn += (size_t)vsnprintf(g_log + g_logn, sizeof(g_log) - g_logn, fmt, ap);
  if (g_logn > 0 && g_log[g_logn - 1] != '\n') { g_log[g_logn++] = '\n'; g_log[g_logn] = 0; }
}
static void g_logf(const char* fmt, ...) { va_list ap; va_start(ap, fmt); g_append("", fmt, ap); va_end(ap); }
static void satNarratef_P(PGM_P fmt, ...) { va_list ap; va_start(ap, fmt); g_append("NARR ", fmt, ap); va_end(ap); }
#define SATDebugTf(...) g_logf(__VA_ARGS__)
#define SATDebugTln(s) g_logf("%s", s)
#define strlcpy otgw_test_strlcpy   // TASK-3020: musl declares strlcpy extern in <string.h>
static size_t strlcpy(char* d, const char* s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy_P strlcpy
#ifndef strcmp_P
#define strcmp_P strcmp   // TASK-3518
#endif

#ifndef SAT_SRC_HEAT_PUMP
#define SAT_SRC_AUTO 0
#define SAT_SRC_GAS_BOILER 1
#define SAT_SRC_HEAT_PUMP 2
#define SAT_SRC_HYBRID 3
#endif
struct SatSettings { bool bCurveSelfTune = true, bSimulation = false; float fHeatingCurveCoeff = 2.0f; uint32_t iControlInterval = 3600;
                     uint8_t iHeatingSource = 1; };   // TASK-1551: 0 AUTO, 1 gas, 2 heat pump, 3 hybrid
struct Settings { SatSettings sat; };
static Settings settings;
// Mirrors satGetEffectiveHeatingSource() (SATcontrol.ino, TASK-943): AUTO resolves to the gas boiler. SourceChecks pins the real one.
static uint8_t satGetEffectiveHeatingSource() {
  return settings.sat.iHeatingSource == SAT_SRC_AUTO ? (uint8_t)SAT_SRC_GAS_BOILER : settings.sat.iHeatingSource;
}
struct SatState { bool bActive = true, bSafetyTripped = false; float fPidI = 7.5f, fPidD = -1.25f; };
struct State { SatState sat; };
static State state;
static bool g_satEnabled = true;
static bool satIsEnabled() { return g_satEnabled; }
static int g_writes = 0;
void satCurveTuneNoteManualChange();
// The window file: a real file named by the environment, so a second run of the exe is a reboot on the same flash.
static int g_fileWrites = 0, g_fileRemoves = 0;
static const char* g_tuneFile() { const char* p = getenv("SATTUNE_FILE"); return p ? p : "sat_tune_test.json"; }
static bool satTuneFileRead(char* buf, size_t n) {
  FILE* f = fopen(g_tuneFile(), "rb"); if (!f) return false;
  size_t len = fread(buf, 1, n - 1, f); buf[len] = 0; fclose(f); return true;
}
// TASK-3237 (ADR-320): the local clock the day-part comes from. g_clockHour = local hour (0-23) of the START of the hour that
// closes now; -1 = no valid clock. The real satTuneLocalHourOfStart() (SATcontrol.ino, outside the blocks) reads isNTPtimeSet()/localtime_r.
// g_clockHour = local hour in which the closing hour STARTED when read at its start; g_clockMin = minutes past the full hour it
// started at (HM: token), so a midpoint read can fall in the next hour. agoMs = how long ago the read instant was.
static int g_clockHour = -1, g_clockMin = 0;
static bool satTuneLocalHourOfStart(uint32_t agoMs, uint8_t& h) {
  if (g_clockHour < 0) return false;
  const int64_t day = 24LL * 3600000LL;
  int64_t nowLocal = ((int64_t)g_clockHour * 3600000LL) + (int64_t)g_clockMin * 60000LL + 3600000LL;   // close instant: start + 1 h
  int64_t at = ((nowLocal - (int64_t)agoMs) % day + day) % day;
  h = (uint8_t)(at / 3600000LL); return true;
}
static void satTuneFileWrite(const char* json) { FILE* f = fopen(g_tuneFile(), "wb"); if (!f) return; fputs(json, f); fclose(f); g_fileWrites++; }
static void satTuneFileRemove() { if (remove(g_tuneFile()) == 0) g_fileRemoves++; }
// TASK-3508: the step history file (a real file named by the environment, so a second run is a reboot) and the wall clock of a step
static int g_histWrites = 0;
static uint32_t g_epoch = 0;   // E:n token; 0 = no clock
static const char* g_histFile() { const char* p = getenv("SATTUNE_HIST_FILE"); return p ? p : "sat_tune_steps_test.json"; }
static bool satTuneHistFileRead(char* buf, size_t n) {
  FILE* f = fopen(g_histFile(), "rb"); if (!f) return false;
  size_t len = fread(buf, 1, n - 1, f); buf[len] = 0; fclose(f); return true;
}
static void satTuneHistFileWrite(const char* json) { FILE* f = fopen(g_histFile(), "wb"); if (!f) return; fputs(json, f); fclose(f); g_histWrites++; }
static uint32_t satTuneNowEpoch() { return g_epoch; }
// Mirrors the SATcoefficient branch of settingStuff.ino updateSetting(): clamp 0.1..5.0; a changed value is one
// (debounced) settings.ini write and, unless the tuner is writing, empties the self-tune window.
static void updateSetting(const char* field, const char* v) {
  if (strcmp(field, "SATcoefficient")) return;
  float before = settings.sat.fHeatingCurveCoeff;
  float x = (float)atof(v); if (x < 0.1f) x = 0.1f; if (x > 5.0f) x = 5.0f;
  settings.sat.fHeatingCurveCoeff = x;
  if (x != before) { g_writes++; satCurveTuneNoteManualChange(); }
}
"""

MAIN = r"""
static uint32_t g_now = 0;
static SatTuneTickIn g_def() {
  SatTuneTickIn t; memset(&t, 0, sizeof(t));
  t.satActive = true; t.sunValid = true; t.sunElevation = 5.0f; t.chOn = true; t.flameOn = true;
  t.relMod = 40.0f; t.minMod = 20.0f; t.signal = 1.5f;
  return t;
}
static int g_alt = 0;
static void tick(const char* spec) {
  SatTuneTickIn t = g_def();
#ifdef SAT_CT_PHASE_SPLIT
  t.error = (g_alt++ & 1) ? 0.0f : 0.5f;   // default: alternate warm-up / floating (ADR-228), see the module docstring
#endif
#ifdef SAT_CT_SETTLE_STEP_C   // TASK-3575: a constant target unless the tick names one
  t.target = 20.0f; t.nowMs = g_now;
#endif
  char buf[256]; strncpy(buf, spec, sizeof(buf) - 1); buf[sizeof(buf) - 1] = 0;
  for (char* p = strtok(buf, ","); p; p = strtok(nullptr, ",")) {
    char* eq = strchr(p, '='); if (!eq) continue; *eq = 0; float v = (float)atof(eq + 1);
    if (!strcmp(p, "act")) t.satActive = v != 0; else if (!strcmp(p, "dhw")) t.dhw = v != 0;
    else if (!strcmp(p, "sunv")) t.sunValid = v != 0; else if (!strcmp(p, "sun")) t.sunElevation = v;
    else if (!strcmp(p, "pwm")) t.pwm = v != 0; else if (!strcmp(p, "ch")) t.chOn = v != 0;
    else if (!strcmp(p, "flame")) t.flameOn = v != 0; else if (!strcmp(p, "rm")) t.relMod = v;
    else if (!strcmp(p, "mm")) t.minMod = v; else if (!strcmp(p, "sig")) t.signal = v;
    else if (!strcmp(p, "room")) t.roomLost = v != 0;
    else if (!strcmp(p, "shape")) t.shape = v;   // TASK-3237: the unscaled curve value of the tick
    else if (!strcmp(p, "diag")) t.diagEvent = v != 0;   // TASK-1882
#ifdef SAT_CT_SETTLE_STEP_C
    else if (!strcmp(p, "tgt")) t.target = v;   // TASK-3575
#endif
#ifdef SAT_CT_PHASE_SPLIT
    else if (!strcmp(p, "err")) t.error = (float)atof(eq + 1);   // "nan" gives NaN
#endif
  }
  satCurveTuneNoteTick(t);
}
#ifdef SAT_CT_EXCL_COUNTERS
// TASK-1881: what REST/MQTT would show, from the real satCurveTuneGetProgress()
static void g_progress() {
  SatTuneProgress p; memset(&p, 0x5a, sizeof(p));   // poison: every field must be written
  satCurveTuneGetProgress(p);
  // TASK-1889 (ADR-260): cleanToday/hoursToday are gone (a one-hour block has no "today")
  g_logf("PROGRESS running=%d days=%u have_last=%d last_day=%lu last_decision=%d last_reason=%s",
         (int)p.running, (unsigned)p.days, (int)p.haveLast,
         (unsigned long)p.lastDay, (int)p.lastDecision, p.lastReason);
  for (uint8_t r = SATT_NONE + 1; r < SATT_COUNT; r++) g_logf("EXCL %s=%u", satTuneReasonName(r), (unsigned)p.exclHours[r]);
}
#endif
// tokens on stdin: T:k=v,.. tick | A:ms advance + service | S service | M:x manual coefficient (updateSetting) | C:x set
// coefficient silently | tune:0/1 | sim:0/1 | hourS:n | act:0/1 (state.sat.bActive) | sat:0/1 (SAT enabled)
int main() {
  char tok[300];
  while (scanf("%299s", tok) == 1) {
    if (tok[0] == 'T' && tok[1] == ':') tick(tok + 2);
    else if (!strncmp(tok, "A:", 2)) { g_now += (uint32_t)atol(tok + 2); satCurveTuneService(g_now); }
    else if (!strcmp(tok, "S")) satCurveTuneService(g_now);
    else if (!strncmp(tok, "M:", 2)) updateSetting("SATcoefficient", tok + 2);
    else if (!strncmp(tok, "C:", 2)) settings.sat.fHeatingCurveCoeff = (float)atof(tok + 2);
    else if (!strncmp(tok, "src:", 4)) settings.sat.iHeatingSource = (uint8_t)atoi(tok + 4);   // TASK-1551
    else if (!strncmp(tok, "tune:", 5)) settings.sat.bCurveSelfTune = atoi(tok + 5) != 0;
    else if (!strncmp(tok, "sim:", 4)) settings.sat.bSimulation = atoi(tok + 4) != 0;
    else if (!strncmp(tok, "hourS:", 6)) satCurveTuneSetHourS((uint32_t)atol(tok + 6));
    else if (!strncmp(tok, "act:", 4)) state.sat.bActive = atoi(tok + 4) != 0;
    else if (!strncmp(tok, "sat:", 4)) g_satEnabled = atoi(tok + 4) != 0;
    else if (!strncmp(tok, "int:", 4)) settings.sat.iControlInterval = (uint32_t)atol(tok + 4);
    else if (!strcmp(tok, "NC")) satCurveTuneNoteNotControlling();
    else if (!strncmp(tok, "HM:", 3)) g_clockMin = atoi(tok + 3);   // TASK-3237: minutes past the hour the closing hour started at
    else if (!strncmp(tok, "H:", 2)) g_clockHour = atoi(tok + 2);   // TASK-3237: local hour of the next closing hour's start, -1 = no clock
#if defined(SAT_CT_HIST_N) && !defined(OTGW_NO_HIST_PROBE)   // OTGW_NO_HIST_PROBE: a build of the code before TASK-3508
    else if (!strncmp(tok, "E:", 2)) g_epoch = (uint32_t)strtoul(tok + 2, nullptr, 10);   // TASK-3508: wall clock of the next step
    else if (!strcmp(tok, "HP")) {   // TASK-3508: the step history as REST/MQTT would show it (the real satCurveTuneGetProgress copy)
      SatTuneProgress p; memset(&p, 0x5a, sizeof(p)); satCurveTuneGetProgress(p);
      static char hb[SAT_CT_HIST_BUF]; satTuneHistFormat(p.hist, hb, sizeof(hb)); g_logf("HIST %s hw=%d", hb, g_histWrites);
    }
#endif
#ifdef SAT_CT_EXCL_COUNTERS
    else if (!strcmp(tok, "P")) g_progress();   // TASK-1881: progress record into the log at this point
#endif
  }
#ifdef SAT_CT_EXCL_COUNTERS
  g_progress();
#endif
  printf("RESULT coeff=%.2f writes=%d pidI=%.2f pidD=%.2f fw=%d fr=%d\n", settings.sat.fHeatingCurveCoeff, g_writes,
         state.sat.fPidI, state.sat.fPidD, g_fileWrites, g_fileRemoves);
  fputs(g_log, stdout);
  return 0;
}
"""

BLOCKS = (
    (r"// --- satCurveTune begin \(pure.*?\n(.*?)// --- satCurveTune end \(pure\)", "pure"),
    (r"// --- satCurveTune glue begin.*?\n(.*?)// --- satCurveTune glue end", "glue"),
)


def extract(src: str) -> str:
    # constants and types live in SATcurveTune.h (Arduino prototype hoisting); a pre-header copy of SATcontrol.ino
    # (OTGW_SAT_INO, old-vs-fix runs) still carries them inline, so the header is only added when the source lacks them
    hdr = SAT_HDR
    if "struct SatTune {" not in src and hdr.exists():
        src_hdr = hdr.read_text(encoding="utf-8").replace("#pragma once", "")
    elif "struct SatTune {" not in src:
        src_hdr = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "SATcurveTune.h").read_text(encoding="utf-8").replace("#pragma once", "")
    else:
        src_hdr = ""
    out = [src_hdr]
    for rx, name in BLOCKS:
        m = re.search(rx, src, re.S)
        if not m:
            raise AssertionError(f"no satCurveTune {name} block in {SAT_INO}: the tuner is not there")
        out.append(m.group(1))
    return "\n".join(out)


def _vcvars():   # TASK-3645: one place, tests/hostcc.py
    return hostcc.vcvars()


def compile_cpp(cpp: Path, exe: Path):
    # TASK-3645: the compiler choice lives in tests/hostcc.py (OTGW_HOST_CXX pins it)
    # TASK-3020: -O2: test_sat_tuner_convergence runs long simulations; unoptimised on the NAS it passed 900 s
    return hostcc.compile_cpp(cpp, exe, gcc_flags=("-O2",))


# TASK-1889 (ADR-260): the firmware decides every counted hour on a 12-hour window with a 0.05 step. The day-based scenarios
# below were written for the 24-hour day, the 3-day window and the 0.1 step; the window logic itself did not change, only
# these constants did. build() therefore compiles the real code with the old timing by default (the header's #ifndef
# guards), and HourWindow at the end compiles it with the firmware's own constants (prefix="") and checks ADR-260.
LEGACY_TIMING = ('#define SAT_CT_LEGACY_REASON PSTR("phases_agree")\n'   # TASK-3237: clockless step reason; these scenarios test the window logic
                 "#define SAT_CT_WINDOW_DAYS 3\n#define SAT_CT_MIN_CLEAN_HOURS 6\n#define SAT_CT_HOURS_PER_DAY 24\n"
                 "#define SAT_CT_STEP 0.1f\n#define SAT_CT_FILE_VERSION 2\n")


def legacy_text(text):
    """A window file of the clockless path without the ADR-320 additions (k, p, h), for the pre-ADR-320 text assertions."""
    return re.sub(r',"k":\d+', "", re.sub(r',"p\d+":255,"h\d+":0\.0', "", text))


def build(workdir: Path, body: str = None, name: str = "t", prefix: str = None):
    prefix = LEGACY_TIMING if prefix is None else prefix
    body = body if body is not None else extract(SAT_INO.read_text(encoding="utf-8"))
    cpp = workdir / f"{name}.cpp"
    cpp.write_text(STUBS + prefix + body + MAIN, encoding="utf-8")
    return compile_cpp(cpp, workdir / f"{name}.exe")


# --- scenario helpers -----------------------------------------------------------------------------------------------
HOUR = 3600000


def tk(**kw):
    return "T:" + ",".join(f"{k}={v}" for k, v in kw.items()) if kw else "T:"


def clean_hour(sig, n=4):
    return [tk(sig=sig)] * n + [f"A:{HOUR}"]


def excluded_hour(sig_clean, excl, n_clean=3):
    """3 clean ticks and 1 tick with the exclusion (and a big signal that must not leak into any mean)."""
    return [tk(sig=sig_clean)] * n_clean + [tk(sig=9.0, **EXCL[excl]), f"A:{HOUR}"]


EXCL = {
    "not_sat":   dict(act=0),                  # a tick while SAT is not the active controller
    "dhw":       dict(dhw=1),
    "no_sun":    dict(sunv=0),
    "sun":       dict(sun=12.0),               # boundary: 12 degrees and above is excluded
    "pwm":       dict(pwm=1),
    "flame_off": dict(ch=1, flame=0),
    "min_mod":   dict(rm=4.0, mm=0, err=0.0),  # MsgID 15 never seen: 5 % default, 4 % is below it; TASK-3106: the room is NOT under the target
}
ALL_EXCL = list(EXCL)
# ADR-231: a PWM tick excludes the hour only on a heat pump or a hybrid; the generic exclusion tests run the pwm case on a
# hybrid (src:3). The gas-boiler PWM rule has its own tests (PwmGasRule).
EXCL_PRE = {"pwm": ["src:3"]}
# TASK-1932 (entries 340, 343, 369): one excluded tick no longer drops an hour, only a clean share under 90 % of the EXPECTED
# ticks does. The default test interval (3600 s) expects 1 tick an hour, so a mixed hour always counts there. A 900 s
# interval expects 4: excluded_hour() (3 clean + 1 excluded = 75 %) is below the 90 % share and is not counted, as the older
# tests below need; clean_hour() (4 clean) still counts. Put SHARE first: run_tokens() reads leading int: tokens as settings.
SHARE = ["int:900"]


def day(sig, clean=24, excl=None, excl_sig_clean=None):
    """A day of 24 hours: `clean` clean hours at signal `sig`, the rest excluded by `excl`."""
    toks = []
    for h in range(24):
        if h < clean:
            toks += clean_hour(sig)
        else:
            toks += excluded_hour(sig if excl_sig_clean is None else excl_sig_clean, excl)
    return toks


class Out:
    def __init__(self, text):
        lines = text.splitlines()
        r = lines[0]
        self.coeff = float(re.search(r"coeff=(\S+)", r).group(1))
        self.writes = int(re.search(r"writes=(\d+)", r).group(1))
        self.pidI = float(re.search(r"pidI=(\S+)", r).group(1))
        self.pidD = float(re.search(r"pidD=(\S+)", r).group(1))
        self.fw = int(re.search(r"fw=(\d+)", r).group(1))
        self.fr = int(re.search(r"fr=(\d+)", r).group(1))
        self.log = lines[1:]
        kv = lambda ln: dict(re.findall(r"(\w+)=(\S+)", ln))
        self.hours = [kv(l) for l in self.log if l.startswith("SATTUNEH ")]
        self.days = [kv(l) for l in self.log if l.startswith("SATTUNED ")]
        self.changes = [l for l in self.log if l.startswith("SATTUNE ")]
        self.narr = [l for l in self.log if l.startswith("NARR ")]
        # TASK-1881: progress records ("P" token and one at the end); excl = per-reason counters of the last record
        self.progress = [kv(l) for l in self.log if l.startswith("PROGRESS ")]
        excl_lines = [l for l in self.log if l.startswith("EXCL ")]
        n = len(set(l.split("=")[0] for l in excl_lines)) or 1   # one EXCL line per reason the build under test knows (TASK-3575: an old build has fewer)
        self.excl_all = [{k: v for l in excl_lines[i:i + n] for k, v in kv(l).items()} for i in range(0, len(excl_lines), n)]
        self.excl = {k: int(v) for k, v in self.excl_all[-1].items()} if self.excl_all else {}


class SatCurveSelfTune(unittest.TestCase):
    runs = 0
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_tokens(self, tokens, exe=None, file=None):
        # a fresh flash for every run unless the test passes the file of an earlier run (a reboot)
        SatCurveSelfTune.runs += 1
        file = file or Path(self.tmp.name) / f"run{SatCurveSelfTune.runs}.json"
        env = dict(os.environ, SATTUNE_FILE=str(file))
        pre = []
        while tokens and re.match(r"(C|sim|int):", tokens[0]):   # settings that must be in place before the tuner starts
            pre.append(tokens[0])
            tokens = tokens[1:]
        r = subprocess.run([str(exe or self.exe)], input="\n".join(pre + ["S"] + tokens), capture_output=True,
                           text=True, check=True, env=env)
        return Out(r.stdout)

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    # --- AC1: too low a curve raises by exactly 0.1 after 3 counted days -------------------------------------------
    def test_too_low_curve_raises_by_exactly_one_tenth_after_three_counted_days(self):
        o = self.run_tokens(day(1.5) * 2)
        self.assertEqual((o.coeff, o.writes, o.changes), (2.0, 0, []), "no change before the third counted day")
        self.assertEqual([d["decision"] for d in o.days], ["hold", "hold"])
        self.assertEqual([d["reason"] for d in o.days], ["few_days", "few_days"])
        o = self.run_tokens(day(1.5) * 3)
        self.assertEqual((o.coeff, o.writes), (2.1, 1))
        self.assertEqual([d["decision"] for d in o.days], ["hold", "hold", "raise"])
        self.assertEqual(o.days[2]["mean3"], "1.50")
        self.assertEqual(o.days[2]["days_in_window"], "3")
        self.assertEqual(o.days[2]["reason"], "phases_agree")

    def test_too_high_curve_lowers_by_exactly_one_tenth(self):
        o = self.run_tokens(day(-1.5) * 3)
        self.assertEqual((o.coeff, o.writes), (1.9, 1))
        self.assertEqual(o.days[2]["decision"], "lower")

    def test_uncounted_day_does_not_fill_the_window(self):
        # counted, uncounted (5 clean hours, big signal), counted: still no change; the fourth day (counted) completes it
        u = day(3.0, clean=5, excl="dhw", excl_sig_clean=3.0)
        o = self.run_tokens(SHARE + day(1.5) + u + day(1.5))   # TASK-1932 (entry 369): SHARE makes the mixed hours fall under 90 %
        self.assertEqual((o.coeff, o.writes), (2.0, 0))
        self.assertEqual(o.days[1]["counted"], "0")
        self.assertEqual(o.days[1]["reason"], "day_not_counted")
        o = self.run_tokens(SHARE + day(1.5) + u + day(1.5) + day(1.5))
        self.assertEqual((o.coeff, o.writes), (2.1, 1))

    def test_hour_weighted_mean_over_the_window(self):
        # day mean would be (3 + 3 - 0.5) / 3 = 1.83 (raise); hour-weighted is (18 + 18 - 12) / 36 = 0.67 (hold)
        a = day(3.0, clean=6, excl="dhw", excl_sig_clean=3.0)
        o = self.run_tokens(SHARE + a + a + day(-0.5))   # TASK-1932 (entry 369): SHARE, see above
        self.assertEqual((o.coeff, o.writes), (2.0, 0))
        self.assertEqual(o.days[2]["mean3"], "0.67")

    # --- AC2: every exclusion keeps an hour out -------------------------------------------------------------------
    def test_each_exclusion_makes_the_hour_not_count(self):
        for ex in ALL_EXCL:
            with self.subTest(exclusion=ex):
                # TASK-1932 (entry 369): SHARE puts the 3 clean + 1 excluded hour at 75 %, under the 90 % share, so it is not counted
                o = self.run_tokens(SHARE + EXCL_PRE.get(ex, []) + excluded_hour(0.5, ex) + clean_hour(0.5))
                self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"]), ("0", ex))
                self.assertEqual((o.hours[1]["counted"], o.hours[1]["reason"]), ("1", "none"))

    def test_service_marks_an_hour_not_sat_while_sat_is_not_active_or_tripped(self):
        o = self.run_tokens([tk(sig=0.5), "act:0", "S", "act:1", f"A:{HOUR}", tk(sig=0.5), f"A:{HOUR}"])
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours], [("0", "not_sat"), ("1", "none")])

    def test_minimum_modulation_equal_to_the_minimum_is_excluded(self):
        # TASK-3106: the excluded ticks carry err=0.0 (the room is not under the target); under the target the exclusion does not apply
        o = self.run_tokens([tk(rm=20.0, mm=20, err=0.0), f"A:{HOUR}", tk(rm=20.1, mm=20), f"A:{HOUR}",
                             tk(rm=5.0, mm=0, err=0.0), f"A:{HOUR}", tk(rm=5.1, mm=0), f"A:{HOUR}"])
        self.assertEqual([h["counted"] for h in o.hours], ["0", "1", "0", "1"])
        self.assertEqual([h["reason"] for h in o.hours], ["min_mod", "none", "min_mod", "none"])

    # TASK-3106 (Sergeant D entry 513 = B; Robert 2026-11-28 "ADD the auto tune counting at very low power now"): the min_mod exclusion does not apply
    # while the room is MORE than 0.1 C under the target (error = target - room > 0.1). Red on 57c9bf88c, where every very-low-power tick was excluded.
    def test_very_low_power_counts_while_the_room_is_more_than_0_1_c_under_the_target(self):
        o = self.run_tokens([tk(rm=4.0, mm=0, err=0.2), f"A:{HOUR}", tk(rm=5.0, mm=0, err=0.5), f"A:{HOUR}"])
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours], [("1", "none"), ("1", "none")])

    def test_very_low_power_is_still_excluded_at_0_1_c_and_0_05_c_under_the_target(self):
        # "more than 0.1": 0.1 itself is inside the deadband of the phase split (SAT_CT_PHASE_BAND_C) and stays excluded, as 0.05 does
        o = self.run_tokens([tk(rm=4.0, mm=0, err=0.1), f"A:{HOUR}", tk(rm=4.0, mm=0, err=0.05), f"A:{HOUR}"])
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours], [("0", "min_mod"), ("0", "min_mod")])

    def test_very_low_power_is_still_excluded_when_the_room_is_at_or_above_the_target(self):
        o = self.run_tokens([tk(rm=4.0, mm=0, err=0.0), f"A:{HOUR}", tk(rm=4.0, mm=0, err=-0.3), f"A:{HOUR}"])
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours], [("0", "min_mod"), ("0", "min_mod")])

    def test_very_low_power_is_still_excluded_without_a_room_temperature(self):
        # NaN error (no room temperature): not "more than 0.1 under the target", the exclusion stays
        o = self.run_tokens([tk(rm=4.0, mm=0, err="nan"), f"A:{HOUR}"])
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours], [("0", "min_mod")])

    def test_the_other_exclusions_still_apply_to_a_very_low_power_tick_under_the_target(self):
        # the flame-off, hot-water and no-sun exclusions come before the min_mod rule and are not touched
        for kw in (dict(dhw=1), dict(sunv=0), dict(sun=12.0), dict(ch=1, flame=0)):
            with self.subTest(kw=kw):
                o = self.run_tokens([tk(rm=4.0, mm=0, err=0.5, **kw), f"A:{HOUR}"])
                self.assertEqual(o.hours[0]["counted"], "0")
                self.assertNotEqual(o.hours[0]["reason"], "none")

    def test_sun_boundary(self):
        o = self.run_tokens([tk(sun=11.9), f"A:{HOUR}", tk(sun=12.0), f"A:{HOUR}"])
        self.assertEqual([h["counted"] for h in o.hours], ["1", "0"])

    def test_flame_off_counts_only_while_ch_is_enabled(self):
        o = self.run_tokens([tk(ch=0, flame=0), f"A:{HOUR}", tk(ch=1, flame=0), f"A:{HOUR}"])
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours], [("1", "none"), ("0", "flame_off")])

    def test_hour_without_ticks_does_not_count(self):
        o = self.run_tokens([f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"], o.hours[0]["ticks"], o.hours[0]["mean"]),
                         ("0", "no_ticks", "0", "na"))

    def test_first_reason_of_the_hour_is_reported(self):
        o = self.run_tokens([tk(sunv=0), tk(dhw=1), f"A:{HOUR}"])
        self.assertEqual(o.hours[0]["reason"], "no_sun")

    def test_excluded_hours_never_reach_the_decision(self):
        # 6 clean hours at +0.5 and 18 excluded hours at +9 each day, three days: inside the band, no change.
        # With any one exclusion removed the +9 hours count and the coefficient moves (see the mutation test).
        for ex in ALL_EXCL:
            with self.subTest(exclusion=ex):
                o = self.run_tokens(SHARE + EXCL_PRE.get(ex, []) + day(0.5, clean=6, excl=ex) * 3)   # TASK-1932 (entry 369): SHARE
                self.assertEqual((o.coeff, o.writes), (2.0, 0))
                self.assertEqual(o.days[2]["clean"], "6")
                self.assertEqual((o.days[2]["mean3"], o.days[2]["decision"], o.days[2]["reason"]),
                                 ("0.50", "hold", "inside_band"))

    def test_a_day_needs_six_clean_hours(self):
        o = self.run_tokens(SHARE + day(1.5, clean=5, excl="dhw") + day(1.5, clean=6, excl="dhw"))   # TASK-1932 (entry 369): SHARE
        self.assertEqual([(d["clean"], d["counted"]) for d in o.days], [("5", "0"), ("6", "1")])

    def test_coefficient_change_in_the_hour_excludes_it(self):
        o = self.run_tokens([tk(sig=0.5), "M:2.5", tk(sig=0.5), f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"]), ("0", "coeff_changed"))

    # --- AC3: band, step, once a day, clamp, manual change, PID ---------------------------------------------------
    def test_inside_the_band_nothing_changes(self):
        for sig in (1.0, 0.99, -1.0, -0.99, 0.0):
            with self.subTest(signal=sig):
                o = self.run_tokens(day(sig) * 6)
                self.assertEqual((o.coeff, o.writes, o.changes), (2.0, 0, []))
                self.assertTrue(all(d["decision"] == "hold" for d in o.days))

    def test_just_outside_the_band_changes(self):
        self.assertEqual(self.run_tokens(day(1.01) * 3).coeff, 2.1)
        self.assertEqual(self.run_tokens(day(-1.01) * 3).coeff, 1.9)

    def test_at_most_one_step_a_day_and_the_window_empties_after_a_change(self):
        o = self.run_tokens(day(3.0) * 8)
        changes = [i for i, d in enumerate(o.days) if d["decision"] == "raise"]
        self.assertEqual(changes, [2, 5], "a change on day 3 and day 6 only: three new counted days after each change")
        self.assertEqual((o.coeff, o.writes), (2.2, 2))
        self.assertEqual([d["days_in_window"] for d in o.days][:6], ["1", "2", "3", "1", "2", "3"])

    def test_clamp_at_both_ends(self):
        o = self.run_tokens(["C:5.0"] + day(3.0) * 3)
        self.assertEqual((o.coeff, o.writes), (5.0, 0))
        self.assertEqual((o.days[2]["decision"], o.days[2]["reason"]), ("hold", "at_limit"))
        o = self.run_tokens(["C:0.1"] + day(-3.0) * 3)
        self.assertEqual((o.coeff, o.writes), (0.1, 0))
        self.assertEqual(o.days[2]["reason"], "at_limit")

    def test_step_that_would_pass_the_limit_lands_on_it(self):
        o = self.run_tokens(["C:4.95"] + day(3.0) * 3)
        self.assertEqual((o.coeff, o.writes), (5.0, 1))
        o = self.run_tokens(["C:0.15"] + day(-3.0) * 3)
        self.assertEqual((o.coeff, o.writes), (0.1, 1))

    def test_manual_change_empties_the_window(self):
        # two counted days at +3, then a manual change in the first hour of day 3: without the reset day 3 would raise
        o = self.run_tokens(day(3.0) * 2 + ["M:2.5"] + day(3.0) * 2)
        self.assertEqual([d["decision"] for d in o.days], ["hold", "hold", "hold", "hold"])
        self.assertEqual((o.coeff, o.writes), (2.5, 1))
        o = self.run_tokens(day(3.0) * 2 + ["M:2.5"] + day(3.0) * 3)
        self.assertEqual([d["decision"] for d in o.days][-1], "raise")
        self.assertEqual((o.coeff, o.writes), (2.6, 2))
        self.assertEqual(o.days[2]["days_in_window"], "1", "the day of the manual change is the first of the new window")

    def test_manual_change_to_the_same_value_does_nothing(self):
        o = self.run_tokens(day(3.0) * 2 + ["M:2.0"] + day(3.0))
        self.assertEqual(o.days[2]["decision"], "raise")
        self.assertEqual(o.writes, 1)   # only the tuner's own write

    def test_tuner_step_leaves_the_pid_terms_alone(self):
        o = self.run_tokens(day(3.0) * 3)
        self.assertEqual(o.coeff, 2.1)
        self.assertEqual((o.pidI, o.pidD), (7.5, -1.25))

    # --- AC4: settings.ini written only on a change -----------------------------------------------------------------
    def test_coefficient_written_only_when_it_changes(self):
        o = self.run_tokens(day(0.5) * 5 + day(-0.5) * 5)
        self.assertEqual((o.coeff, o.writes), (2.0, 0))
        o = self.run_tokens(day(3.0) * 9)
        self.assertEqual((o.coeff, o.writes), (2.3, 3))
        self.assertEqual(len(o.changes), 3)

    def test_tuner_change_does_not_empty_its_own_window_twice_or_flag_a_manual_change(self):
        # the tuner's change at day 3 must not count as a manual change: day 4 is the first day of the new window
        o = self.run_tokens(day(3.0) * 4)
        self.assertEqual(o.days[3]["days_in_window"], "1")
        self.assertEqual(o.days[3]["counted"], "1")
        self.assertEqual([h["reason"] for h in o.hours[72:96]], ["none"] * 24, "no hour after the change is flagged")

    # --- AC5 (core): on/off ---------------------------------------------------------------------------------------
    def test_switched_off_keeps_the_coefficient_and_logs_nothing(self):
        o = self.run_tokens(["tune:0"] + day(3.0) * 5)
        self.assertEqual((o.coeff, o.writes, o.hours, o.days, o.changes), (2.0, 0, [], [], []))

    def test_switched_on_again_starts_with_an_empty_window(self):
        o = self.run_tokens(day(3.0) * 2 + ["tune:0"] + day(3.0) + ["tune:1", "S"] + day(3.0) * 2)
        self.assertEqual(o.coeff, 2.0, "2 + 2 counted days, but never 3 in a row after the restart")
        o = self.run_tokens(day(3.0) * 2 + ["tune:0"] + day(3.0) + ["tune:1", "S"] + day(3.0) * 3)
        self.assertEqual((o.coeff, o.writes), (2.1, 1))

    def test_sat_off_stops_the_tuner(self):
        o = self.run_tokens(["sat:0"] + day(3.0) * 4)
        self.assertEqual((o.coeff, o.hours), (2.0, []))

    # --- AC6: records -----------------------------------------------------------------------------------------------
    def test_record_formats(self):
        o = self.run_tokens(day(1.5) * 3)
        self.assertRegex(o.log[0], r"^SATTUNEH hour=0 mean=1\.50 ticks=4 counted=1 reason=none "
                                   r"wmean=1\.50 wticks=2 fmean=1\.50 fticks=2$")
        daily = [l for l in o.log if l.startswith("SATTUNED ")]
        self.assertRegex(daily[0], r"^SATTUNED day=0 clean=24 counted=1 days_in_window=1 mean3=na decision=hold reason=few_days "
                                   r"wmean3=na wticks3=0 wsay=hold fmean3=na fticks3=0 fsay=hold fvote=0$")
        self.assertRegex(daily[2], r"^SATTUNED day=2 clean=24 counted=1 days_in_window=3 mean3=1\.50 decision=raise reason=phases_agree "
                                   r"wmean3=1\.50 wticks3=144 wsay=higher fmean3=1\.50 fticks3=144 fsay=higher fvote=1$")
        self.assertEqual(o.changes, ["SATTUNE old=2.0 new=2.1 mean3=1.50 wmean3=1.50 fmean3=1.50"])
        self.assertEqual(o.narr, ["NARR Heating curve self-tune: coefficient 2.0 -> 2.1 (window warm-up +1.50 C and floating +1.50 C, both above the curve)"])
        o = self.run_tokens(day(-1.5) * 3)
        self.assertEqual(o.narr, ["NARR Heating curve self-tune: coefficient 2.0 -> 1.9 (window warm-up -1.50 C and floating -1.50 C, both below the curve)"])

    def test_hour_record_of_an_excluded_hour_keeps_its_mean(self):
        # TASK-1932 (entry 369): 2 clean + 2 pwm ticks of 4 expected (900 s) = 50 % clean, under 90 %: not counted, so the
        # record keeps the mean over all four signal ticks (TASK-1551), not the clean mean 2.00
        o = self.run_tokens(SHARE + ["src:3", tk(sig=2.0), tk(sig=4.0, pwm=1), tk(sig=4.0, pwm=1), tk(sig=2.0), f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["mean"], o.hours[0]["ticks"], o.hours[0]["reason"]), ("3.00", "4", "pwm"))

    # --- review round: not controlling, few ticks, simulation switch, window file, manual day counters, no_room -----------
    def test_early_return_paths_make_the_hour_not_count(self):
        o = self.run_tokens([tk(sig=0.5), "NC", tk(sig=0.5), f"A:{HOUR}", tk(sig=0.5), f"A:{HOUR}"])
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours], [("0", "not_controlling"), ("1", "none")])

    def test_first_reason_is_first_in_time(self):
        o = self.run_tokens(["src:3", tk(pwm=1), "NC", f"A:{HOUR}", "NC", tk(pwm=1), f"A:{HOUR}"])
        self.assertEqual([h["reason"] for h in o.hours], ["pwm", "not_controlling"])

    def test_hour_needs_75_percent_of_the_expected_ticks(self):
        # control interval 900 s: 4 ticks expected in 3600 s. Under 3 (ceil(4 * 0.75)) the hour is few_ticks as before;
        # since TASK-1932 (entry 343) a counted hour needs 90 % of the expected ticks clean, so 3 of 4 is short too
        o = self.run_tokens(["int:900"] + [tk(sig=0.5)] * 4 + [f"A:{HOUR}"] + [tk(sig=0.5)] * 3 + [f"A:{HOUR}"]
                            + [tk(sig=0.5)] * 2 + [f"A:{HOUR}"])
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours],
                         [("1", "none"), ("0", "few_ticks"), ("0", "few_ticks")])
        o = self.run_tokens(["int:30"] + [tk(sig=0.5)] * 89 + [f"A:{HOUR}"] + [tk(sig=0.5)] * 90 + [f"A:{HOUR}"]
                            + [tk(sig=0.5)] * 108 + [f"A:{HOUR}"])
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours],
                         [("0", "few_ticks"), ("0", "few_ticks"), ("1", "none")],
                         "120 expected at 30 s: under 90 few_ticks, 108 clean needed to count (entry 343)")

    def test_few_ticks_does_not_hide_an_earlier_reason(self):
        o = self.run_tokens(["int:900", "src:3", tk(pwm=1), f"A:{HOUR}"])
        self.assertEqual(o.hours[0]["reason"], "pwm")

    def test_simulation_switch_restarts_the_tuner_with_an_empty_window(self):
        o = self.run_tokens(day(3.0) * 2 + ["sim:1", "S"] + day(3.0))
        self.assertEqual((o.coeff, o.writes, o.changes), (2.0, 0, []), "2 real days + 1 simulated day never make 3")
        self.assertEqual(o.days[2]["days_in_window"], "1")
        o = self.run_tokens(day(3.0) * 2 + ["sim:1", "S", "sim:0", "S"] + day(3.0))
        self.assertEqual((o.coeff, o.writes), (2.0, 0))
        self.assertEqual(o.days[2]["days_in_window"], "1")

    def test_window_file_is_written_at_the_daily_decision_only(self):
        o = self.run_tokens(day(1.5) * 2)
        self.assertEqual((o.fw, o.fr), (2, 0), "one write per day, none on an ordinary hour")
        f = Path(self.tmp.name) / "daily.json"
        o = self.run_tokens(day(1.5) + [tk(sig=1.5), f"A:{HOUR}"] * 10, file=f)
        self.assertEqual(o.fw, 1, "ten ordinary hours after the day write nothing")
        self.assertRegex(legacy_text(f.read_text()), r'^\{"v":2,"coeff":2\.00,"n":1,"c0":24,"s0":36\.00,"w0":48,"x0":72\.0,"f0":48,"y0":72\.0\}$')

    def test_window_is_restored_after_a_reboot(self):
        f = Path(self.tmp.name) / "x.json"
        self.run_tokens(day(1.5) * 2, file=f)
        self.assertRegex(f.read_text(), r'"n":2')
        o = self.run_tokens(day(1.5), file=f)          # second run = reboot: one more counted day completes the window
        self.assertEqual((o.coeff, o.writes), (2.1, 1))
        self.assertEqual(o.days[0]["days_in_window"], "3")
        self.assertEqual(o.days[0]["mean3"], "1.50")
        self.assertTrue(any(l.startswith("SATTUNER restored=2") for l in o.log))

    def test_window_is_dropped_when_the_coefficient_differs(self):
        f = Path(self.tmp.name) / "y.json"
        self.run_tokens(day(1.5) * 2, file=f)
        o = self.run_tokens(["C:2.5"] + day(1.5), file=f)
        self.assertEqual((o.coeff, o.writes), (2.5, 0))
        self.assertEqual(o.days[0]["days_in_window"], "1")
        self.assertTrue(any(l.startswith("SATTUNER restored=0") for l in o.log))

    def test_window_file_is_not_restored_in_simulation_or_when_switched_on_later(self):
        f = Path(self.tmp.name) / "z.json"
        self.run_tokens(day(1.5) * 2, file=f)
        o = self.run_tokens(["sim:1", "S"] + day(1.5), file=f)
        self.assertEqual(o.days[0]["days_in_window"], "1")
        self.assertEqual(o.fw, 0, "simulation never writes the file")

    def test_manual_change_and_switch_off_remove_the_file(self):
        f = Path(self.tmp.name) / "w.json"
        self.run_tokens(day(1.5), file=f)
        self.assertTrue(f.exists())
        o = self.run_tokens(["M:2.5", f"A:{HOUR}"], file=f)
        self.assertEqual(o.fr, 1)
        self.assertFalse(f.exists())

    def test_empty_window_has_no_file(self):
        f = Path(self.tmp.name) / "v.json"
        o = self.run_tokens(day(3.0) * 3, file=f)       # the change empties the window
        self.assertEqual((o.coeff, o.fw, o.fr), (2.1, 2, 1))
        self.assertFalse(f.exists())

    def test_manual_change_resets_the_day_counters(self):
        # 20 clean hours at +3, a manual change, then 4 clean hours: without the day-counter reset the day would have 24
        # clean hours (one the changed hour is excluded -> 23); with it only the 4 clean hours after the change remain and
        # the day does not count (< 6)
        toks = []
        for _ in range(20):
            toks += clean_hour(3.0)
        toks += ["M:2.5"] + clean_hour(3.0)          # the hour of the change: coeff_changed
        for _ in range(3):
            toks += clean_hour(3.0)
        o = self.run_tokens(toks)
        self.assertEqual(o.days[0]["clean"], "3")
        self.assertEqual(o.days[0]["counted"], "0")

    # --- TASK-1551 (entry 205): heat pumps log the PWM ticks of an hour, the tuner ignores them -----------------------
    def test_heat_pump_hour_logs_pwm_ticks_and_mean(self):
        # TASK-1932 (entry 369): 2 clean + 2 pwm ticks of 4 expected (900 s) = 50 % clean: not counted, mean over all ticks
        o = self.run_tokens(SHARE + ["src:2", tk(sig=2.0), tk(sig=4.0, pwm=1), tk(sig=3.0, pwm=1), tk(sig=3.0), f"A:{HOUR}"])
        h = o.hours[0]
        self.assertEqual((h["mean"], h["counted"], h["reason"], h.get("pwm")), ("3.00", "0", "pwm", "2"))

    def test_heat_pump_pwm_mark_survives_an_earlier_exclusion(self):
        o = self.run_tokens(["src:2", tk(dhw=1), tk(sig=2.0, pwm=1), f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["reason"], o.hours[0].get("pwm")), ("dhw", "1"))

    def test_hybrid_record_unchanged(self):
        # a gas boiler counts this hour since ADR-231 (PwmGasRule); a hybrid keeps the record of TASK-1551
        # TASK-1932 (entry 369): 4 ticks of 4 expected (900 s), 2 of them pwm = 50 % clean: not counted; the phases alternate
        # warm-up (2.0) / floating (4.0 pwm), two ticks each
        o = self.run_tokens(SHARE + ["src:3", tk(sig=2.0), tk(sig=4.0, pwm=1), tk(sig=2.0), tk(sig=4.0, pwm=1), f"A:{HOUR}"])
        self.assertRegex(o.log[0], r"^SATTUNEH hour=0 mean=3\.00 ticks=4 counted=0 reason=pwm "
                                   r"wmean=2\.00 wticks=2 fmean=4\.00 fticks=2$")   # no pwm= field (ADR-228 adds the phases)

    def test_heat_pump_logging_does_not_change_the_decision(self):
        toks = day(1.5) * 3 + [tk(sig=2.0, pwm=1), f"A:{HOUR}"] + day(1.5) * 3
        gas, hp = self.run_tokens(["src:3"] + toks), self.run_tokens(["src:2"] + toks)   # hybrid: the heat-pump tuner rule (entry 319)
        self.assertEqual(gas.days, hp.days)
        self.assertEqual([l for l in gas.log if l.startswith("RESULT")], [l for l in hp.log if l.startswith("RESULT")])

    def test_room_lost_hours_are_not_counted(self):
        # TASK-1559, Sergeant D entry 225 (Q-1525a A): an hour with a lost room temperature is not counted, reason no_room
        o = self.run_tokens([tk(sig=0.0, room=1), f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"]), ("0", "no_room"))

    def test_diag_event_hours_are_not_counted(self):
        # TASK-1882, Sergeant D entry 358 (Q-1882a A): ticks with a no-ignition or heating-failure event are excluded as
        # diag_event; since TASK-1932 (entry 369) the hour drops only under 90 % clean of the 4 expected ticks (900 s):
        # 2 clean + 2 diag = 50 %, not counted; a clean hour after it counts
        o = self.run_tokens(SHARE + [tk(sig=0.5), tk(sig=0.5), tk(sig=0.5, diag=1), tk(sig=0.5, diag=1), f"A:{HOUR}"]
                            + clean_hour(0.5))
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours], [("0", "diag_event"), ("1", "none")])

    def test_dhw_comes_before_the_diag_event(self):
        o = self.run_tokens([tk(sig=0.0, dhw=1, diag=1), f"A:{HOUR}"])
        self.assertEqual(o.hours[0]["reason"], "dhw")

    def test_room_lost_hour_excluded_then_a_clean_hour_counts(self):
        # TASK-1932 (entry 369): the room-lost hour is 3 of 4 expected ticks (900 s) excluded = 25 % clean: not counted
        o = self.run_tokens(SHARE + [tk(sig=0.5), tk(sig=0.0, room=1), tk(sig=0.0, room=1), tk(sig=0.0, room=1), f"A:{HOUR}"]
                            + clean_hour(0.5))
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours], [("0", "no_room"), ("1", "none")])

    # --- simulation-only hour length -----------------------------------------------------------------------------
    def test_hour_is_3600_s_outside_simulation(self):
        o = self.run_tokens(["hourS:60", "S", tk(), "A:60000", "A:60000"])
        self.assertEqual(o.hours, [], "hourS is ignored while simulation is off")
        o = self.run_tokens(["hourS:60", "S", tk(), "A:3600000"])
        self.assertEqual(len(o.hours), 1)

    def test_hour_can_be_shortened_in_simulation_down_to_60_s(self):
        o = self.run_tokens(["sim:1", "hourS:60", "S", tk(), "A:60000", tk(), "A:60000"])
        self.assertEqual(len(o.hours), 2)
        o = self.run_tokens(["sim:1", "hourS:10", "S", tk(), "A:30000", "A:30000"])   # clamped up to 60 s
        self.assertEqual(len(o.hours), 1)
        o = self.run_tokens(["sim:1", "hourS:0", "S", tk(), "A:60000"])               # 0 restores 3600 s
        self.assertEqual(o.hours, [])

    def test_four_simulated_days_in_a_few_minutes_show_a_change(self):
        # 60 s hours: 4 days = 96 min. Four days of +3: the change comes after day 3, days 4 starts a new window.
        toks = ["sim:1", "hourS:60", "S"]
        for _ in range(4 * 24):
            toks += [tk(sig=3.0)] * 2 + ["A:60000"]
        o = self.run_tokens(toks)
        self.assertEqual(len(o.hours), 96)
        self.assertEqual(len(o.days), 4)
        self.assertEqual(len(o.changes), 1)
        self.assertEqual(o.coeff, 2.1)


def phase_day(warm_sig, float_sig, warm_n=2, float_n=2, clean=24):
    """A day of `clean` clean hours, each with warm_n warm-up ticks (err 0.5) and float_n floating ticks (err 0.0)."""
    toks = []
    for h in range(24):
        if h < clean:
            toks += [tk(sig=warm_sig, err=0.5)] * warm_n + [tk(sig=float_sig, err=0.0)] * float_n + [f"A:{HOUR}"]
        else:
            toks += [tk(sig=warm_sig, err=0.5, dhw=1), f"A:{HOUR}"]
    return toks


class PhaseSplit(unittest.TestCase):
    """TASK-1796 / ADR-228: per-tick phase, per-phase window mean, change only when both phases agree (entries 303, 304)."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    setUp = SatCurveSelfTune.setUp
    run_tokens = SatCurveSelfTune.run_tokens

    def test_warmup_high_floating_inside_holds(self):
        # The defining case: 3 warm-up ticks at +2.4 and 1 floating tick at 0.0 per hour. The ADR-205 tuner sees +1.8 and
        # raises; under ADR-228 the warm-up phase says higher, the floating phase inside the band: hold.
        o = self.run_tokens(phase_day(2.4, 0.0, warm_n=3, float_n=1) * 3)
        self.assertEqual((o.coeff, o.writes, o.changes), (2.0, 0, []))
        d = o.days[2]
        self.assertEqual((d["decision"], d["reason"], d["wsay"], d["fsay"]), ("hold", "phases_disagree", "higher", "hold"))
        self.assertEqual((d["mean3"], d["wmean3"], d["fmean3"]), ("1.80", "2.40", "0.00"))

    def test_both_phases_higher_raise(self):
        o = self.run_tokens(phase_day(2.5, 1.2) * 3)
        self.assertEqual((o.coeff, o.writes), (2.1, 1))
        self.assertEqual((o.days[2]["wsay"], o.days[2]["fsay"], o.days[2]["reason"]), ("higher", "higher", "phases_agree"))

    def test_both_phases_lower_lower(self):
        o = self.run_tokens(phase_day(-1.2, -2.5) * 3)
        self.assertEqual((o.coeff, o.writes), (1.9, 1))
        self.assertEqual(o.days[2]["decision"], "lower")

    def test_opposite_phases_hold(self):
        o = self.run_tokens(phase_day(2.0, -2.0) * 3)
        self.assertEqual((o.coeff, o.writes), (2.0, 0))
        self.assertEqual((o.days[2]["reason"], o.days[2]["wsay"], o.days[2]["fsay"]), ("phases_disagree", "higher", "lower"))

    def test_both_inside_hold(self):
        o = self.run_tokens(phase_day(0.9, -0.9) * 3)
        self.assertEqual((o.coeff, o.days[2]["reason"]), (2.0, "inside_band"))

    def test_a_phase_without_ticks_lets_the_other_decide(self):
        # Q-1787e B (Sergeant D): a too-low curve never reaches the deadband; the warm-up phase decides alone
        o = self.run_tokens(phase_day(3.0, 0.0, warm_n=4, float_n=0) * 3)
        self.assertEqual((o.coeff, o.days[2]["decision"], o.days[2]["reason"], o.days[2]["fticks3"], o.days[2]["fmean3"]),
                         (2.1, "raise", "phases_agree", "0", "na"))
        o = self.run_tokens(phase_day(0.0, -3.0, warm_n=0, float_n=4) * 3)
        self.assertEqual((o.coeff, o.days[2]["decision"], o.days[2]["wticks3"]), (1.9, "lower", "0"))
        o = self.run_tokens(phase_day(0.5, 0.0, warm_n=4, float_n=0) * 3)
        self.assertEqual((o.coeff, o.days[2]["reason"]), (2.0, "inside_band"), "the lone phase inside the band holds")

    @staticmethod
    def short_float_window(float_total, warm_sig=3.0, float_sig=-2.0):
        """3 days at a 60 s control interval: every hour 60 warm-up ticks, and float_total floating ticks over the whole
        window (one per hour from the start), i.e. float_total minutes of floating data."""
        toks, left = ["int:60"], float_total
        for _ in range(3):
            for _h in range(24):
                f = 1 if left > 0 else 0
                left -= f
                toks += [tk(sig=warm_sig, err=0.5)] * 60 + [tk(sig=float_sig, err=0.0)] * f + [f"A:{HOUR}"]
        return toks

    def test_short_floating_sample_does_not_veto(self):
        # TASK-1816, entries 313/315 (Q-1796a B, Q-1796a2 B): 12 floating minutes against 72 warm-up hours (the 10 Nov
        # gruijter case) no longer block a raise; the warm-up phase decides alone, as for a phase without data (entry 305).
        o = self.run_tokens(self.short_float_window(12))
        d = o.days[2]
        self.assertEqual((d["fticks3"], d["fsay"]), ("12", "lower"))
        self.assertEqual((o.coeff, d["decision"], d["reason"]), (2.1, "raise", "phases_agree"))
        self.assertEqual(d.get("fvote"), "0")

    def test_one_hour_of_floating_data_votes(self):
        # exactly SAT_CT_FLOAT_MIN_MS (60 ticks of 60 s): the floating phase votes, so the two phases disagree and hold
        o = self.run_tokens(self.short_float_window(60))
        d = o.days[2]
        self.assertEqual((o.coeff, d["fticks3"], d["decision"], d["reason"]), (2.0, "60", "hold", "phases_disagree"))
        self.assertEqual(d.get("fvote"), "1")
        o = self.run_tokens(self.short_float_window(59))
        self.assertEqual((o.coeff, o.days[2]["reason"]), (2.1, "phases_agree"))
        self.assertEqual(o.days[2].get("fvote"), "0")

    def test_no_phase_data_at_all_holds(self):
        toks = []
        for _ in range(3):
            for h in range(24): toks += [tk(sig=3.0, err="nan")] * 2 + [f"A:{HOUR}"]
        o = self.run_tokens(toks)
        self.assertEqual((o.coeff, o.days[2]["reason"]), (2.0, "no_phases"))

    def test_window_mean_is_tick_weighted(self):
        # warm-up: day 1 has 1 tick/hour at +4.0, days 2-3 have 3 ticks/hour at 0.0: tick-weighted (24*4)/(24*7) = 0.57 (hold);
        # an hour-weighted mean of the hour means would be (24*4)/(72) = 1.33 (higher).
        o = self.run_tokens(phase_day(4.0, 2.0, warm_n=1) + phase_day(0.0, 2.0, warm_n=3) * 2)
        self.assertEqual((o.days[2]["wmean3"], o.days[2]["wsay"], o.coeff), ("0.57", "hold", 2.0))

    def test_deadband_boundary(self):
        # |error| <= 0.1 is floating (pid.py:205), above it warm-up (pid.py:187); both signs; NaN has no phase
        for err, phase in (("0.1", "f"), ("-0.1", "f"), ("0.1001", "w"), ("-0.1001", "w"), ("2.0", "w"), ("-3.0", "w")):
            with self.subTest(err=err):
                o = self.run_tokens([tk(sig=1.0, err=err), f"A:{HOUR}"])
                self.assertEqual((o.hours[0]["wticks"], o.hours[0]["fticks"]), ("1", "0") if phase == "w" else ("0", "1"))
        o = self.run_tokens([tk(sig=1.0, err="nan"), f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["ticks"], o.hours[0]["wticks"], o.hours[0]["fticks"], o.hours[0]["mean"]), ("1", "0", "0", "1.00"))

    def test_excluded_hours_never_reach_a_phase(self):
        bad = []
        for h in range(24):
            # TASK-1932 (entry 369): 2 clean + 2 pwm ticks of 4 expected (900 s) = 50 % clean, so the hour is not counted
            bad += [tk(sig=0.0, err=0.5), tk(sig=0.0, err=0.0), tk(sig=9.0, err=0.0, pwm=1), tk(sig=9.0, err=0.0, pwm=1), f"A:{HOUR}"]
        o = self.run_tokens(SHARE + ["src:3"] + phase_day(2.0, 2.0, clean=6) + bad + phase_day(2.0, 2.0, clean=6) + phase_day(2.0, 2.0, clean=6))
        self.assertEqual((o.days[3]["wmean3"], o.days[3]["fmean3"]), ("2.00", "2.00"))

    def test_hot_water_tick_has_no_phase(self):
        o = self.run_tokens([tk(sig=5.0, err=0.0, dhw=1), tk(sig=1.0, err=0.0), f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["fticks"], o.hours[0]["fmean"]), ("1", "1.00"))

    def test_manual_change_clears_the_phase_day_counters(self):
        # 12 clean hours with a high warm-up, then a manual change, then 12 hours with both phases at +2: the day's phase
        # sums hold only the 12 hours after the change (wmean 2.00, not the 6.00 mix)
        first = phase_day(10.0, 2.0)[: 12 * 5]
        rest = phase_day(2.0, 2.0)[: 12 * 5]
        o = self.run_tokens(first + ["M:2.5", "S"] + rest + phase_day(2.0, 2.0) * 2)
        self.assertEqual(o.days[0]["clean"], "11", "the hour of the change does not count")
        self.assertEqual((o.days[2]["wmean3"], o.days[2]["decision"]), ("2.00", "raise"))

    def test_version_1_window_file_is_dropped(self):
        f = Path(self.tmp.name) / "v1.json"
        f.write_text('{"coeff":2.00,"n":2,"c0":24,"s0":36.000,"c1":24,"s1":36.000}')
        o = self.run_tokens(phase_day(2.0, 2.0), file=f)
        self.assertTrue(any(l.startswith("SATTUNER restored=0") for l in o.log))
        self.assertEqual((o.days[0]["days_in_window"], o.coeff), ("1", 2.0))

    def test_window_file_round_trip_at_the_limits(self):
        # 2 counted days of 3600 ticks an hour (a 1 s control interval) with large signals: the file must stay complete
        f = Path(self.tmp.name) / "big.json"
        toks = []
        for d in range(2):
            for h in range(24):
                toks += [tk(sig=-49.5, err=3.0)] * 1800 + [tk(sig=49.5, err=0.0)] * 1800 + [f"A:{HOUR}"]
        self.run_tokens(toks, file=f)
        text = legacy_text(f.read_text())
        self.assertTrue(text.endswith("}"), text)
        self.assertRegex(text, r'"n":2,.*"w1":43200,"x1":-2138400\.0,"f1":43200,"y1":2138400\.0\}$')
        o = self.run_tokens(phase_day(-49.5, 49.5), file=f)   # a reboot, then one more counted day
        self.assertTrue(any(l.startswith("SATTUNER restored=2") for l in o.log))
        self.assertEqual(o.days[0]["days_in_window"], "3")
        self.assertEqual((o.days[0]["wsay"], o.days[0]["fsay"], o.days[0]["reason"]), ("lower", "higher", "phases_disagree"))


def pwm_gas_hour(sig, err="0.0"):
    """One SAT PWM hour as a gas boiler gives it at low load (gruijter 10-11 Nov): a pulse tick, a pause tick (CH on, flame
    off) and a tick at or below the minimum modulation (MsgID 15 unknown, 5 % default), all near the target (floating error)."""
    return [tk(sig=sig, err=err, pwm=1), tk(sig=sig, err=err, pwm=1, ch=1, flame=0), tk(sig=sig, err=err, pwm=1, rm=3.0, mm=0),
            f"A:{HOUR}"]


class PwmGasRule(unittest.TestCase):
    """TASK-1817 / ADR-231 (Sergeant D entries 316, 318, 319, 322, 323): on a gas boiler (or AUTO) a PWM tick is a warm-up tick
    and the pwm, flame_off and min_mod exclusions do not drop its hour; a heat pump or a hybrid keeps reason=pwm."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    setUp = SatCurveSelfTune.setUp
    run_tokens = SatCurveSelfTune.run_tokens

    def test_gas_pwm_hour_counts_and_goes_to_warm_up(self):
        for src in ("src:1", "src:0"):   # gas boiler, and AUTO (entry 323)
            with self.subTest(src=src):
                o = self.run_tokens([src] + pwm_gas_hour(2.0))
                h = o.hours[0]
                self.assertEqual((h["counted"], h["reason"], h["wticks"], h["fticks"], h["wmean"], h["fmean"]),
                                 ("1", "none", "3", "0", "2.00", "na"))

    def test_heat_pump_and_hybrid_pwm_hour_stays_excluded(self):
        for src, pwm in (("src:2", "3"), ("src:3", None)):
            with self.subTest(src=src):
                o = self.run_tokens([src] + pwm_gas_hour(2.0))
                h = o.hours[0]
                self.assertEqual((h["counted"], h["reason"], h.get("pwm")), ("0", "pwm", pwm))

    def test_other_exclusions_still_drop_a_gas_pwm_hour(self):
        for extra, reason in ((dict(dhw=1), "dhw"), (dict(sunv=0), "no_sun"), (dict(sun=12.0), "sun"),
                              (dict(room=1), "no_room"), (dict(act=0), "not_sat")):
            with self.subTest(reason=reason):
                o = self.run_tokens(["src:1", tk(sig=2.0, pwm=1, **extra), f"A:{HOUR}"])
                self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"]), ("0", reason))
        o = self.run_tokens(["src:1", "M:2.5"] + pwm_gas_hour(2.0))
        self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"]), ("0", "coeff_changed"))
        o = self.run_tokens(["int:900", "src:1", tk(sig=2.0, pwm=1), f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"]), ("0", "few_ticks"))

    def test_non_pwm_tick_keeps_the_deadband_rule(self):
        # TASK-1932 (entry 369): 2 clean + 2 flame_off ticks of 4 expected (900 s) = 50 % clean: not counted, the record
        # keeps all four ticks in their phases
        o = self.run_tokens(SHARE + ["src:1", tk(sig=1.0, err=0.0), tk(sig=1.0, err=0.5), tk(sig=1.0, err=0.0, ch=1, flame=0),
                                     tk(sig=1.0, err=0.5, ch=1, flame=0), f"A:{HOUR}"])
        h = o.hours[0]
        self.assertEqual((h["wticks"], h["fticks"], h["counted"], h["reason"]), ("2", "2", "0", "flame_off"))

    def test_three_gas_pwm_days_raise_the_curve(self):
        # 3 days of PWM-only hours at +1.5: warm-up decides alone (floating has no data, entry 305), the curve goes up
        o = self.run_tokens(["src:1"] + pwm_gas_hour(1.5) * 72)
        self.assertEqual((o.coeff, o.days[2]["decision"], o.days[2]["wticks3"], o.days[2]["fticks3"], o.days[2]["fvote"]),
                         (2.1, "raise", "216", "0", "0"))
        o = self.run_tokens(["src:3"] + pwm_gas_hour(1.5) * 72)
        self.assertEqual((o.coeff, o.days[0]["counted"], o.days[2]["reason"]), (2.0, "0", "day_not_counted"))


class ExclusionMutation(unittest.TestCase):
    """Removing any one exclusion from the real source must make the per-exclusion decision test fail (red)."""

    LINES = {
        "not_sat":   r"  if \(!in\.satActive\)\s+return SATT_NOT_SAT;",
        "dhw":       r"  if \(in\.dhw\)\s+return SATT_DHW;",
        "no_sun":    r"  if \(!in\.sunValid\)\s+return SATT_NO_SUN;",
        "sun":       r"  if \(in\.sunElevation >= SAT_CT_SUN_MAX_DEG\)\s+return SATT_SUN;",
        "pwm":       r"  if \(in\.pwm && !in\.pwmGas\)\s+return SATT_PWM;",
        "flame_off": r"  if \(!pwmGas && in\.chOn && !in\.flameOn\)\s+return SATT_FLAME_OFF;",
        "min_mod":   r"  if \(!pwmGas && !\(in\.relMod > minMod\)[^\n]*\)\s+return SATT_MIN_MOD;[^\n]*",
    }

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.body = extract(SAT_INO.read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_removing_one_exclusion_is_caught(self):
        for ex, rx in self.LINES.items():
            with self.subTest(removed=ex):
                self.assertEqual(len(re.findall(rx, self.body)), 1, f"line of {ex} not found once")
                exe = build(Path(self.tmp.name), re.sub(rx, "", self.body), name=f"mut_{ex}")
                if not exe:
                    self.skipTest("no host C++ compiler")
                tokens = EXCL_PRE.get(ex, []) + ["S"] + day(0.5, clean=6, excl=ex) * 3
                # TASK-1878: the tune file goes to the temp dir, not to the runner's cwd (the repo root)
                env = dict(os.environ, SATTUNE_FILE=str(Path(self.tmp.name) / f"mut_{ex}.json"))
                out = Out(subprocess.run([str(exe)], input="\n".join(tokens), capture_output=True, text=True,
                                         check=True, env=env).stdout)
                # a tick of dhw / not_sat carries no signal, so its removal shows in the clean-hour count, the others in the mean
                caught = out.coeff != 2.0 or out.days[2]["clean"] != "6"
                self.assertTrue(caught, f"removing the {ex} exclusion went unnoticed")


class CleanShare(unittest.TestCase):
    """TASK-1932 (Sergeant D entries 340 and 343, ADR-234): a 60 min hour counts when its clean ticks are at least 90 % of
    the expected ticks (108 of 120, whatever the hour logged, entry 369); the excluded ticks stay out of the hour mean and the phase counts; the whole-hour markers
    (service not_sat, not_controlling, coeff_changed, few_ticks) still drop the hour.
    Red on the tuner from before TASK-1932 (OTGW_SAT_INO/OTGW_SAT_HDR from e6bcfc2da): one excluded tick drops the hour."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    setUp = SatCurveSelfTune.setUp
    run_tokens = SatCurveSelfTune.run_tokens
    MINMOD = dict(rm=4.0, mm=0, err=0.0)   # a min_mod tick (5 % default minimum; TASK-3106: the room is not under the target), carries a signal that must not leak into the mean

    def hour(self, n_clean, n_excl, sig=1.0, excl_sig=50.0, **clean_kw):
        return [tk(sig=sig, **clean_kw)] * n_clean + [tk(sig=excl_sig, **self.MINMOD)] * n_excl + [f"A:{HOUR}"]

    def test_one_excluded_tick_of_120_counts_and_stays_out_of_the_mean(self):
        o = self.run_tokens(["int:30"] + self.hour(119, 1))
        h = o.hours[0]
        self.assertEqual((h["counted"], h["reason"], h["ticks"], h["mean"]), ("1", "none", "120", "1.00"),
                         "an hour with 1 excluded tick of 120 counts, its mean is the clean-tick mean")

    def test_ninety_percent_boundary_against_120_ticks(self):
        o = self.run_tokens(["int:30"] + self.hour(108, 12) + self.hour(107, 13))
        self.assertEqual([(h["counted"], h["reason"]) for h in o.hours], [("1", "none"), ("0", "min_mod")])
        self.assertEqual(o.hours[0]["mean"], "1.00")
        # a not-counted hour keeps the record of all its signal ticks, as before (TASK-1551): (107 + 13 * 50) / 120
        self.assertEqual(o.hours[1]["mean"], f"{(107 + 13 * 50) / 120:.2f}")

    def test_share_is_against_the_expected_ticks_a_gap_counts_against_the_hour(self):
        # entry 343 (Q-340a B, supersedes 341): 90 % of the expected 120, so 108 clean ticks. 100 logged ticks with 10
        # excluded do not count (90 clean); 108 clean with 12 missed count; 107 clean with 13 missed do not (few_ticks:
        # nothing was excluded, the gap is what is short)
        o = self.run_tokens(["int:30"] + self.hour(90, 10) + self.hour(108, 0) + self.hour(107, 0))
        self.assertEqual([(h["counted"], h["ticks"], h["reason"]) for h in o.hours],
                         [("0", "100", "min_mod"), ("1", "108", "none"), ("0", "107", "few_ticks")])

    def test_an_hour_with_more_ticks_than_expected_needs_108_clean_whatever_it_logged(self):
        # entry 369 (Q-343a B, replaces our earlier reading of entry 340): 108 clean ticks (90 % of the expected 120) count,
        # also when the hour logged 121; 107 clean of 121 do not
        o = self.run_tokens(["int:30"] + self.hour(108, 13) + self.hour(107, 14))
        self.assertEqual([(h["counted"], h["ticks"]) for h in o.hours], [("1", "121"), ("0", "121")])

    def test_whole_hour_markers_still_drop_the_hour(self):
        o = self.run_tokens(["int:30"] + [tk(sig=1.0)] * 60 + ["M:2.5"] + [tk(sig=1.0)] * 60 + [f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"]), ("0", "coeff_changed"))
        o = self.run_tokens(["int:30"] + [tk(sig=1.0)] * 119 + ["NC", tk(sig=1.0), f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"]), ("0", "not_controlling"))
        o = self.run_tokens(["int:30"] + [tk(sig=1.0)] * 60 + ["act:0", "S", "act:1"] + [tk(sig=1.0)] * 60 + [f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"]), ("0", "not_sat"))
        o = self.run_tokens(["int:30"] + [tk(sig=1.0)] * 89 + [f"A:{HOUR}"])
        self.assertEqual((o.hours[0]["counted"], o.hours[0]["reason"]), ("0", "few_ticks"))

    def test_excluded_ticks_stay_out_of_the_phase_counts(self):
        # 119 clean warm-up ticks, 1 excluded floating tick with a big signal: the counted hour has no floating data
        o = self.run_tokens(["int:30"] + [tk(sig=1.0, err=0.5)] * 119 + [tk(sig=50.0, **self.MINMOD), f"A:{HOUR}"])
        h = o.hours[0]
        self.assertEqual((h["counted"], h["wticks"], h["wmean"], h["fticks"], h["fmean"]), ("1", "119", "1.00", "0", "na"))

    def test_three_days_with_one_excluded_tick_an_hour_decide_on_the_clean_ticks(self):
        # 10 ticks an hour (360 s interval): 9 clean at +1.5, 1 min_mod tick at -50. Clean mean +1.5 raises; a leaked tick
        # would give (13.5 - 50) / 10 = -3.65 and lower; the old tuner counts no hour and holds.
        o = self.run_tokens(["int:360"] + self.hour(9, 1, sig=1.5, excl_sig=-50.0) * 24 * 3)
        self.assertEqual([d["clean"] for d in o.days], ["24", "24", "24"])
        self.assertEqual((o.coeff, o.writes), (2.1, 1))
        self.assertEqual(o.days[2]["mean3"], "1.50")


REASONS = ["not_sat", "dhw", "no_sun", "sun", "pwm", "flame_off", "min_mod", "coeff_changed", "no_ticks", "not_controlling",
           "few_ticks", "no_room", "diag_event", "target_change", "no_demand"]


class ExclusionCounters(unittest.TestCase):
    """TASK-1881: excluded hours per reason, the last daily record, and what satCurveTuneGetProgress() hands to REST/MQTT.
    Telemetry only. Red on the tuner from before TASK-1881 (OTGW_SAT_INO/OTGW_SAT_HDR from d34723882): no PROGRESS record."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    setUp = SatCurveSelfTune.setUp
    run_tokens = SatCurveSelfTune.run_tokens

    def zero_but(self, o, **want):
        self.assertEqual(sorted(o.excl), sorted(REASONS), "one counter per reason, SATT_NONE excluded")
        self.assertEqual(o.excl, {r: want.get(r, 0) for r in REASONS})

    def test_each_tick_exclusion_counts_its_hours(self):
        for ex in ALL_EXCL:
            with self.subTest(excl=ex):
                o = self.run_tokens(SHARE + EXCL_PRE.get(ex, []) + day(0.5, clean=18, excl=ex))   # TASK-1932 (entry 369): SHARE
                self.zero_but(o, **{ex: 6})
                p = o.progress[-1]
                self.assertEqual((p["running"], p["days"]), ("1", "1"))
                self.assertEqual((p["have_last"], p["last_day"], p["last_decision"], p["last_reason"]),
                                 ("1", "0", "0", "few_days"))

    def test_hour_close_reasons_count(self):
        # int:900 -> 4 ticks expected per hour, 3 needed: an hour with 2 ticks is few_ticks, an empty hour no_ticks
        toks = ["int:900"] + clean_hour(0.5) + [tk(sig=0.5)] * 2 + [f"A:{HOUR}", f"A:{HOUR}"]
        toks += [tk(sig=0.5)] * 4 + ["NC", f"A:{HOUR}"] + [tk(sig=0.5)] * 3 + [tk(sig=0.5, room=1), f"A:{HOUR}"]
        o = self.run_tokens(toks)
        self.zero_but(o, few_ticks=1, no_ticks=1, not_controlling=1, no_room=1)
        p = o.progress[-1]
        self.assertEqual((p["have_last"], p["last_decision"], p["last_reason"]), ("0", "0", "none"))

    def test_first_reason_only_one_count_per_hour(self):
        o = self.run_tokens([tk(sig=0.5, dhw=1), tk(sig=0.5, sun=20), tk(sig=0.5, rm=1, mm=0, err=0.0), f"A:{HOUR}"])
        self.zero_but(o, dhw=1)

    def test_manual_change_empties_the_counters(self):
        toks = SHARE + excluded_hour(0.5, "dhw") * 3 + ["P", tk(sig=0.5), "M:2.5", "S", f"A:{HOUR}"]   # TASK-1932 (entry 369): SHARE
        o = self.run_tokens(toks)
        self.assertEqual(int(o.excl_all[0]["dhw"]), 3)
        self.zero_but(o, coeff_changed=1)

    def test_tuner_change_empties_the_counters(self):
        d = day(1.5, clean=20, excl="dhw")
        o = self.run_tokens(SHARE + d * 2 + ["P"] + d)   # TASK-1932 (entry 369): SHARE
        self.assertEqual(o.coeff, 2.1)
        self.assertEqual(int(o.excl_all[0]["dhw"]), 8)
        self.assertEqual(o.progress[0]["days"], "2")
        self.zero_but(o)
        p = o.progress[-1]
        self.assertEqual((p["days"], p["last_day"], p["last_decision"], p["last_reason"]), ("0", "2", "1", "phases_agree"))

    def test_counters_survive_a_hold_and_an_uncounted_day(self):
        o = self.run_tokens(SHARE + day(0.5, clean=20, excl="sun") + day(0.5, clean=4, excl="flame_off"))   # TASK-1932 (entry 369): SHARE
        self.zero_but(o, sun=4, flame_off=20)
        self.assertEqual((o.progress[-1]["days"], o.progress[-1]["last_reason"]), ("1", "day_not_counted"))

    def test_off_shows_nothing(self):
        o = self.run_tokens(excluded_hour(0.5, "dhw") * 2 + ["tune:0", "S"])
        self.zero_but(o)
        p = o.progress[-1]
        self.assertEqual((p["running"], p["days"], p["have_last"], p["last_reason"]), ("0", "0", "0", "none"))

    def test_counters_do_not_reach_the_decision(self):
        # the daily decision reads none of the new fields
        block = extract(SAT_INO.read_text(encoding="utf-8"))
        m = re.search(r"static void satTuneCloseDay\(.*?\n\}", block, re.S)
        self.assertIsNotNone(m)
        for word in ("exclHours", "lastDecision", "lastReason", "haveLast"):
            self.assertNotIn(word, m.group(0))


class SettleAfterTargetChange(unittest.TestCase):
    """TASK-3575 (ADR-412, entry 707): after a change of the target of 0.5 C or more the ticks do not count until 2 hours have passed and
    the room is within 0.3 C of the target, for at most 4 hours. Ten ticks an hour (360 s). Red on the tuner before it: every hour counts.
    MUTANTS: the rule with one part left out must fail the scenario that covers that part."""
    MUTANTS = {
        "upward only": ("fabsf(target - t.settleRef) >= SAT_CT_SETTLE_STEP_C", "target - t.settleRef >= SAT_CT_SETTLE_STEP_C"),
        "no upper limit": (" || age >= SAT_CT_SETTLE_MAX_HOURS * hourMs", ""),
        "room not looked at": ("(roomNear && age", "(age"),
        "no float margin": (">= SAT_CT_SETTLE_STEP_C", ">= 0.5f"),
        "hot water has a target": ("if (t.satActive && !t.dhw) t.settling", "if (t.satActive) t.settling"),
        "reference never moves": ("} else if (t.ticks == 0) {\n    t.settleRef = target;", "} else if (t.ticks == 0) {\n    ;"),
        "second change ignored": ("if (fabsf(target - t.settleRef) >= SAT_CT_SETTLE_STEP_C) {\n    t.settleRef = target; t.settleSinceMs = nowMs; t.settling = true;",
                                  "if (fabsf(target - t.settleRef) >= SAT_CT_SETTLE_STEP_C) {\n    t.settleRef = target; if (!t.settling) t.settleSinceMs = nowMs; t.settling = true;"),
    }

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(Path(cls.tmp.name))
        cls.mutant_exe = {}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    setUp = SatCurveSelfTune.setUp
    run_tokens = SatCurveSelfTune.run_tokens

    @staticmethod
    def ticks(*spec):
        """(number of ticks, tick fields) pairs; after every tick the clock goes 6 minutes on."""
        out = []
        for n, kw in spec:
            out += [tk(**{"err": 0.0, **kw}), "A:360000"] * n
        return out

    def counted(self, *spec, exe=None, pre=()):
        o = self.run_tokens(["int:360", *pre] + self.ticks(*spec), exe=exe)
        return "".join(h["counted"] for h in o.hours), o

    def up(self, exe=None):
        return self.counted((10, dict(tgt=20)), (40, dict(tgt=21)), exe=exe)

    def down(self, exe=None):
        return self.counted((10, dict(tgt=20)), (40, dict(tgt=17)), exe=exe)

    def far(self, exe=None):
        return self.counted((10, dict(tgt=20)), (60, dict(tgt=21, err=0.5)), exe=exe)

    def half_degree(self, exe=None):
        return self.counted((10, dict(tgt=15.8)), (30, dict(tgt=16.3)), exe=exe)   # 16.3f - 15.8f is just under 0.5

    def draw(self, exe=None):
        return self.counted((14, dict(tgt=20)), (1, dict(dhw=1, tgt=0)), (25, dict(tgt=20)), exe=exe)

    def drift(self, exe=None):
        return self.counted(*[(240, dict(tgt=round(18 + 0.3 * d, 1))) for d in range(7)], exe=exe)

    def twice(self, exe=None):
        return self.counted((10, dict(tgt=20)), (15, dict(tgt=21)), (55, dict(tgt=20)), exe=exe)

    def test_two_hours_after_a_raise(self):
        got, o = self.up()
        self.assertEqual(got, "10011")
        self.assertEqual([h["reason"] for h in o.hours], ["none", "target_change", "target_change", "none", "none"])
        self.assertEqual(o.excl["target_change"], 2)

    def test_two_hours_after_a_setback(self):
        self.assertEqual(self.down()[0], "10011")

    def test_far_from_the_target_it_ends_after_four_hours(self):
        self.assertEqual(self.far()[0], "1000011")

    def test_the_room_limit_is_three_tenths(self):
        for err, want in ((0.3, "100111"), (-0.3, "100111"), (0.31, "100001"), (-0.31, "100001")):
            with self.subTest(err=err):
                self.assertEqual(self.counted((10, dict(tgt=20)), (50, dict(tgt=21, err=err)))[0], want)

    def test_it_ends_when_the_room_arrives(self):
        # 2 h 30 min after the change the room is there: that hour has 5 clean ticks of 10, the next one counts
        self.assertEqual(self.counted((10, dict(tgt=20)), (25, dict(tgt=21, err=0.8)), (25, dict(tgt=21, err=0.2)))[0], "100011")

    def test_no_room_temperature_ends_after_four_hours_too(self):
        self.assertEqual(self.counted((10, dict(tgt=20)), (60, dict(tgt=21, err="nan")))[0], "1000011")

    def test_small_changes_do_not_count_as_a_change(self):
        self.assertEqual(self.counted((10, dict(tgt=20)), (30, dict(tgt=20.4)))[0], "1111")
        got, o = self.drift()
        self.assertEqual((got, o.excl["target_change"]), ("1" * 168, 0))

    def test_exactly_half_a_degree_is_a_change(self):
        self.assertEqual(self.half_degree()[0], "1001")
        self.assertEqual(self.counted((10, dict(tgt=20.1)), (30, dict(tgt=20.6)))[0], "1001")

    def test_small_steps_within_the_hour_add_up(self):
        # 20.6 comes with the last tick of the second hour: the 9 ticks before it are clean, so that hour still counts
        got, o = self.counted((10, dict(tgt=20)), (2, dict(tgt=20)), (2, dict(tgt=20.2)), (5, dict(tgt=20.4)), (31, dict(tgt=20.6)))
        self.assertEqual(got, "11001")
        self.assertEqual(o.hours[1]["fticks"], "9")

    def test_a_second_change_starts_the_time_again(self):
        # changes at 1 h 00 and 2 h 30: without the restart the hour from 3 h to 4 h would count, with it the time ends at 4 h 30
        self.assertEqual(self.twice()[0], "10000111")

    def test_a_hot_water_draw_is_no_change(self):
        got, o = self.draw()
        self.assertEqual((got, o.excl["target_change"]), ("1111", 0))

    def test_a_change_during_a_draw_is_seen_after_it(self):
        got, o = self.counted((10, dict(tgt=20)), (10, dict(dhw=1, tgt=0)), (40, dict(tgt=21)))
        self.assertEqual(got, "100011")
        self.assertEqual([h["reason"] for h in o.hours][1:4], ["dhw", "target_change", "target_change"])

    def test_another_exclusion_keeps_its_own_reason(self):
        _, o = self.counted((10, dict(tgt=20)), (10, dict(tgt=21, sun=20.0)), (10, dict(tgt=21)))
        self.assertEqual([h["reason"] for h in o.hours], ["none", "sun", "target_change"])
        self.assertEqual((o.excl["sun"], o.excl["target_change"]), (1, 1))

    def test_a_start_is_no_change(self):
        self.assertEqual(self.counted((20, dict(tgt=17)))[0], "11")
        o = self.run_tokens(["int:360"] + self.ticks((10, dict(tgt=17))) + ["tune:0", "S", "tune:1", "S"] + self.ticks((10, dict(tgt=21))))
        self.assertEqual([h["counted"] for h in o.hours], ["1", "1"])

    def test_the_clock_wraps_in_the_settle_time(self):
        # millis() starts again at 0 about 16 minutes after these two jumps; the change is at 6 minutes, so 2 hours end at 2 h 06
        jump = ["A:2147000000", "A:2147000000"]
        got, _ = self.counted((1, dict(tgt=20)), (39, dict(tgt=21)), pre=jump)
        self.assertEqual(got[-4:], "0011")

    def test_the_short_hour_of_the_simulation(self):
        toks = ["sim:1", "int:6", "hourS:60", "S"]   # S: the new hour length starts the tuner again
        for n, t in ((10, 20), (30, 21)):
            toks += [tk(tgt=t, err=0.0), "A:6000"] * n
        self.assertEqual("".join(h["counted"] for h in self.run_tokens(toks).hours), "1001")

    def test_every_part_of_the_rule_is_needed(self):
        body = extract(SAT_INO.read_text(encoding="utf-8"))
        cases = {"upward only": self.down, "no upper limit": self.far, "room not looked at": self.far, "no float margin": self.half_degree,
                 "hot water has a target": self.draw, "reference never moves": self.drift, "second change ignored": self.twice}
        self.assertEqual(sorted(cases), sorted(self.MUTANTS))
        for i, (name, scenario) in enumerate(cases.items()):
            a, b = self.MUTANTS[name]
            with self.subTest(mutant=name):
                self.assertEqual(body.count(a), 1)
                exe = build(Path(self.tmp.name), body=body.replace(a, b), name=f"m{i}")
                self.assertNotEqual(scenario(exe=exe)[0], scenario()[0], "the scenario does not see this part")

    def test_the_control_loop_passes_the_real_target(self):
        src = SAT_INO.read_text(encoding="utf-8")
        self.assertRegex(src, r"ti\.target = effectiveTarget;[^\n]*\n\s*ti\.nowMs = millis\(\);\n\s*satCurveTuneNoteTick\(ti\);")


class NoDemandAboveTarget(unittest.TestCase):
    """TASK-3948 (ADR-434; register entries 714, Q-SELFTUNESETBACK1, and 718, Q-SELFTUNESETBACK4): a tick does not count when the room is more than
    0.3 C above the target while SAT asks for no heat (CH off). Ten ticks an hour (360 s), a gas boiler in PWM, a constant target unless named.
    Red on the tuner before it: those hours count, with a signal far below the band. The closed loop is in test_sat_tuner_no_demand_3948.py."""
    PAUSE = dict(tgt=20, pwm=1, ch=0, flame=0, rm=0, sig=-17)
    RULE = "if (!in.chOn && isfinite(in.error) && in.error < -SAT_CT_NO_DEMAND_C)"
    MUTANTS = {
        "limit of 1.0 C": (RULE, RULE.replace("SAT_CT_NO_DEMAND_C", "1.0f")),
        "flame instead of CH": (RULE, RULE.replace("in.chOn", "in.flameOn")),
        "CH not looked at": (RULE, RULE.replace("!in.chOn && ", "")),
    }

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    setUp = SatCurveSelfTune.setUp
    run_tokens = SatCurveSelfTune.run_tokens
    ticks = staticmethod(SettleAfterTargetChange.ticks)
    counted = SettleAfterTargetChange.counted

    def hour(self, exe=None, **kw):
        got, o = self.counted((10, {**self.PAUSE, **kw}), exe=exe)
        return got, o.hours[0]["reason"]

    def test_a_pause_with_a_warm_room_does_not_count(self):
        for err in (-0.31, -0.5, -1.5):
            with self.subTest(err=err):
                self.assertEqual(self.hour(err=err), ("0", "no_demand"))

    def test_a_pause_near_the_target_counts(self):
        for err in (-0.3, -0.2, 0.0, 0.5):
            with self.subTest(err=err):
                self.assertEqual(self.hour(err=err), ("1", "none"))

    def test_heat_demand_counts_in_a_warm_room(self):
        self.assertEqual(self.hour(err=-1.5, ch=1), ("1", "none"), "a PWM pulse that waits for its flame")
        self.assertEqual(self.hour(err=-1.5, ch=1, flame=1, rm=40), ("1", "none"), "a burning PWM pulse")

    def test_a_night_setback_longer_than_the_settle_time(self):
        got, o = self.counted((10, dict(tgt=20)), (120, {**self.PAUSE, "tgt": 17, "err": -2.5}))
        self.assertEqual(got, "1" + "0" * 12)
        self.assertEqual([h["reason"] for h in o.hours], ["none"] + ["target_change"] * 4 + ["no_demand"] * 8)
        self.assertEqual((o.excl["target_change"], o.excl["no_demand"]), (4, 8))

    def test_another_exclusion_keeps_its_own_reason(self):
        self.assertEqual(self.hour(err=-1.5, sun=20.0), ("0", "sun"))
        self.assertEqual(self.hour(err=-1.5, pwm=0), ("0", "min_mod"), "outside PWM these ticks did not count before either")
        self.assertEqual(self.hour(err="nan", room=1), ("0", "no_room"))

    def test_an_hour_needs_nine_clean_ticks_of_ten(self):
        # ADR-234: with a pause of more than a tenth of the hour in a warm room the whole hour is left out, the pulses with it
        pulse, pause = dict(tgt=20, pwm=1, err=-0.5, sig=-2), {**self.PAUSE, "err": -0.5}
        self.assertEqual(self.counted((9, pulse), (1, pause))[0], "1")
        self.assertEqual(self.counted((8, pulse), (2, pause))[0], "0")

    def test_every_part_of_the_rule_is_needed(self):
        body = extract(SAT_INO.read_text(encoding="utf-8"))
        cases = {"limit of 1.0 C": dict(err=-0.5), "flame instead of CH": dict(err=-1.5, ch=1), "CH not looked at": dict(err=-1.5, ch=1, flame=1, rm=40)}
        self.assertEqual(sorted(cases), sorted(self.MUTANTS))
        for i, (name, kw) in enumerate(cases.items()):
            a, b = self.MUTANTS[name]
            with self.subTest(mutant=name):
                self.assertEqual(body.count(a), 1)
                exe = build(Path(self.tmp.name), body=body.replace(a, b), name=f"n{i}")
                self.assertNotEqual(self.hour(exe=exe, **kw), self.hour(**kw), "the scenario does not see this part")

    def test_the_control_loop_passes_its_own_heat_request(self):
        self.assertIn("ti.chOn = satOwnChOn();", SAT_INO.read_text(encoding="utf-8"))   # not the frost guard's CH=1 (ADR-381)


class DecisionUnchanged(unittest.TestCase):
    """TASK-1881 AC1: the same multi-day scenario gives byte-identical tuner records (SATTUNEH/SATTUNED/SATTUNE/NARR) and the
    same coefficient, writes and file traffic on the tuner of OTGW_TUNE_BASE_REV (e.g. d34723882, before TASK-1881) and on
    this one. Opt-in: without the variable it is skipped, because an intended later change of the tuner differs on purpose."""
    def test_same_records_as_the_base_tuner(self):
        rev = os.environ.get("OTGW_TUNE_BASE_REV")
        if not rev:
            self.skipTest("set OTGW_TUNE_BASE_REV=<rev before TASK-1881> for the old-vs-new record comparison")

        def show(f):
            return subprocess.run(["git", "show", f"{rev}:src/OTGW-firmware/{f}"], cwd=REPO, capture_output=True,
                                  check=True).stdout.decode("utf-8")
        hdr = show("SATcurveTune.h").replace("#pragma once", "")
        ino = show("SATcontrol.ino")
        base_body = hdr + "\n" + "\n".join(re.search(rx, ino, re.S).group(1) for rx, _ in BLOCKS)
        toks = (["int:900", "S"] + day(1.5, clean=20, excl="dhw") + day(2.0, clean=5, excl="sun") + day(1.5)
                + day(1.5, clean=10, excl="flame_off") + ["M:2.3"] + day(-1.5) * 3
                + phase_day(2.4, 0.0, warm_n=3, float_n=1) * 3
                + excluded_hour(0.5, "no_sun") * 5 + [tk(sig=0.5)] * 2 + [f"A:{HOUR}"])
        with tempfile.TemporaryDirectory() as d:
            outs = []
            for name, body in (("base", base_body), ("new", None)):
                exe = build(Path(d), body, name=name)
                if not exe:
                    self.skipTest("no host C++ compiler")
                # TASK-3982: the step history too, else the second run reads the steps of the first one (TASK-3508)
                env = dict(os.environ, SATTUNE_FILE=str(Path(d) / f"{name}.json"),
                           SATTUNE_HIST_FILE=str(Path(d) / f"{name}_steps.json"))
                r = subprocess.run([str(exe)], input="\n".join(toks), capture_output=True, text=True, check=True, env=env)
                lines = r.stdout.splitlines()
                outs.append((lines[0], [l for l in lines[1:] if not l.startswith(("PROGRESS ", "EXCL "))]))
        (rb, lb), (rn, ln) = outs
        self.assertEqual(rb, rn)
        self.assertEqual(len([l for l in lb if l.startswith("SATTUNED ")]), 10, "the scenario closes 10 days")
        self.assertGreaterEqual(len([l for l in lb if l.startswith("SATTUNE ")]), 1, "and changes the coefficient")
        self.assertEqual(lb, ln)


class ProgressWiring(unittest.TestCase):
    """TASK-1881 AC2, what the host build cannot reach: the copy into state.sat and the REST/MQTT emit of every reason."""
    @classmethod
    def setUpClass(cls):
        cls.src = SAT_INO.read_text(encoding="utf-8")
        cls.types = (SRC / "SATtypes.h").read_text(encoding="utf-8")

    def test_loop_copies_the_progress_into_state(self):
        self.assertRegex(self.types, r"SatTuneProgress tuneProgress\s*=\s*\{\};")
        self.assertRegex(self.src, r"if \(!_sat_tuneGatesPassed \|\| satFrostLifts\(\)\) satCurveTuneNoteNotControlling\(\);[^\n]*\n"
                                   r"  satCurveTuneGetProgress\(state\.sat\.tuneProgress\);")

    def test_rest_reads_the_snapshot_and_every_reason(self):
        m = re.search(r'je\.beginObject\(F\("curve_tune"\)\);(.*?)\n      je\.endObject\(\);\n    \}', self.src, re.S)
        self.assertIsNotNone(m, "curve_tune object in satSendStatusJSON()")
        body = m.group(1)
        self.assertIn("snap->st.sat.tuneProgress", self.src[m.start() - 400:m.start()])
        self.assertNotIn("state.", body)
        self.assertNotIn("_sat_tune", body)
        for k in ("running", "window_hours", "window_hours_needed",   # TASK-1889 (ADR-260)
                  "last_decision", "last_reason", "excluded_hours"):
            self.assertIn(f'F("{k}")', body)
        self.assertIn("for (uint8_t r = SATT_NONE + 1; r < SATT_COUNT; r++) je.field(satTuneReasonName(r), tp.exclHours[r]);",
                      body)

    def test_mqtt_flat_topics(self):
        for t in ("running", "window_hours", "last_decision", "last_reason"):   # TASK-1889 (ADR-260)
            self.assertIn(f'F("sat/curve_tune/{t}")', self.src)
        self.assertIn('PSTR("sat/curve_tune/excluded_hours/%s"), satTuneReasonName(r)', self.src)
        self.assertIn("static SATShadowI s_ct_excl[SATT_COUNT - 1];", self.src)

    def test_reason_names_cover_every_reason(self):
        names = re.findall(r'case SATT_\w+:\s+return PSTR\("(\w+)"\);', self.src)
        names += re.findall(r'default:\s+return PSTR\("(\w+)"\);\s*\}\s*\}\s*// First exclusion', self.src)
        self.assertEqual(sorted(names), sorted(["none"] + REASONS), "SATT_NO_TICKS is the default branch")
        hdr = SAT_HDR.read_text(encoding="utf-8")
        self.assertRegex(hdr, r"SATT_FEW_TICKS, SATT_NO_ROOM,\s*\n\s*SATT_DIAG_EVENT,[^\n]*\n\s*SATT_TARGET_CHANGE,[^\n]*\n\s*SATT_NO_DEMAND,[^\n]*\n\s*SATT_COUNT")


class SourceChecks(unittest.TestCase):
    """What the host build cannot reach: the call sites in the control loop and the settings path."""

    @classmethod
    def setUpClass(cls):
        hdr = SAT_INO.with_name("SATcurveTune.h")
        cls.src = SAT_INO.read_text(encoding="utf-8") + (hdr.read_text(encoding="utf-8") if hdr.exists() else "")
        cls.settings = (SRC / "settingStuff.ino").read_text(encoding="utf-8")

    def test_signal_is_the_clamped_praw_minus_the_curve(self):
        self.assertRegex(self.src, r"float sigPid = pidRaw;")
        self.assertRegex(self.src, r"if \(sigPid < SAT_MIN_SETPOINT\) sigPid = SAT_MIN_SETPOINT;")
        # entry 317 (TASK-1815): the effective ceiling; tests/test_sat_tune_signal_ceiling.py checks what fills it
        self.assertRegex(self.src, r"if \(sigPid > maxSetpoint\) sigPid = maxSetpoint;")
        self.assertRegex(self.src, r"ti\.signal = sigPid - curveValue;")

    def test_tick_passes_every_exclusion_input(self):
        for frag in ("ti.sunValid = state.sat.bSunElevationValid", "ti.sunElevation = state.sat.fSunElevation",
                     "ti.pwm = pwmMode", "ti.chOn = satOwnChOn();", "ti.flameOn = satIsFlameOn()",
                     "ti.relMod = (float)satGetActualModulation()",
                     "OTcurrentSystemState.MaxCapacityMinModLevel & 0xFF"):
            self.assertIn(frag, self.src)

    def test_hot_water_tick_tells_the_tuner(self):
        m = re.search(r"// DHW has priority - don't adjust CH setpoint(.*?)\n    return;\n  \}", self.src, re.S)
        self.assertIsNotNone(m)
        self.assertIn("ti.dhw = true;", m.group(1))
        self.assertIn("satCurveTuneNoteTick(ti);", m.group(1))

    def test_pwm_rule_follows_the_effective_heat_source(self):
        # ADR-231 d1: the tuner takes the configured source through satGetEffectiveHeatingSource(), AUTO = gas (entry 323);
        # the host stub mirrors that function, this pins the real one and the call
        self.assertRegex(self.src, r"if \(settings\.sat\.iHeatingSource == SAT_SRC_AUTO\)\s*\n\s*return SAT_SRC_GAS_BOILER;")
        self.assertRegex(self.src, r"t\.pwmGas = \(satGetEffectiveHeatingSource\(\) == SAT_SRC_GAS_BOILER\);")

    def test_phase_error_is_the_held_pid_error(self):
        # ADR-228: the phase uses the error the PID deadband acts on (state.sat.fError = target - room, set by satPidStep),
        # NaN without a room temperature; the hot-water tick carries no phase
        self.assertRegex(self.src, r"ti\.error = roomValid \? state\.sat\.fError : NAN;")
        self.assertRegex(self.src, r"ti\.satActive = true; ti\.dhw = true; ti\.error = NAN;")
        self.assertRegex(self.src, r"#define SAT_CT_PHASE_BAND_C\s+0\.1f")

    def test_service_runs_before_every_early_return(self):
        m = re.search(r"static void satControlLoopRun\(\)\s*\{\s*\n\s*satApplyControlStateReset\(\);[^\n]*\n\s*satCurveTuneService\(millis\(\)\);", self.src)
        self.assertIsNotNone(m)

    def test_every_early_return_path_marks_the_hour(self):
        # the gates (disabled / flashing, MQTT fallback, safety, OT link, restart) are covered by one pass flag
        self.assertIn("if (satRestartStep()) return;\n  _sat_tuneGatesPassed = true;", self.src)
        self.assertIn("if (!_sat_tuneGatesPassed || satFrostLifts()) satCurveTuneNoteNotControlling();", self.src)   # TASK-3780: nor an hour in which the frost guard heats
        self.assertRegex(self.src, r"_sat_tuneGatesPassed = false;\r?\n  satControlLoopRun\(\);")
        # boiler fault, summer simmer, valves closed: each marks before it returns
        self.assertGreaterEqual(self.src.count("satCurveTuneNoteNotControlling();   // TASK-1525"), 4)
        self.assertIn("ti.roomLost = !roomValid;", self.src)
        # TASK-1882 (entry 358): the active diagnostic events feed the tuner tick
        self.assertIn("ti.diagEvent = state.sat.bNoIgnition || state.sat.bHeatingFailure;", self.src)

    def test_window_file_and_simulation_guards(self):
        self.assertIn('"/sat_tune.json"', self.src)
        self.assertIn("if (settings.sat.bSimulation) return;", self.src)
        self.assertIn("settings.sat.bSimulation != _sat_tuneSim", self.src)
        self.assertRegex(self.src, r"static volatile bool _sat_tuneApplying")
        self.assertRegex(self.src, r"#define SAT_CT_MIN_TICK_FRACTION\s+0\.75f")

    def test_tuner_never_touches_the_pid(self):
        block = extract(self.src)
        for word in ("satPid", "satResetControlState", "fPidI", "fPidD", "fPidP", "satFlush"):
            self.assertNotIn(word, block)
        m = re.search(r'strcasecmp_P\(field, PSTR\("SATcoefficient"\)\) == 0\) \{(.*?)\n  \}', self.settings, re.S)
        self.assertIsNotNone(m, "SATcoefficient branch of updateSetting()")
        branch = m.group(1)
        self.assertIn("satCurveTuneNoteManualChange()", branch)
        self.assertNotIn("satResetControlState", branch)
        self.assertNotIn("satPid", branch)

    def test_setting_is_wired_everywhere(self):
        types = (SRC / "SATtypes.h").read_text(encoding="utf-8")
        self.assertRegex(types, r"bool\s+bCurveSelfTune\s*=\s*true;")
        self.assertIn('writeJsonBoolKV(file, F("SATcurveselftune")', self.settings)
        self.assertIn('PSTR("SATcurveselftune")', self.settings)
        rest = (SRC / "restAPI.ino").read_text(encoding="utf-8")
        for frag in ('PSTR("curve_self_tune")', 'addBool(F("satcurveselftune")', '"satcurveselftune"'):
            self.assertIn(frag, rest)
        self.assertIn('{ "curve_self_tune",        "SATcurveselftune"', (SRC / "MQTTstuff.ino").read_text(encoding="utf-8"))
        self.assertIn("-sat-curve-self-tune-enable", (SRC / "MQTTHaDiscovery.cpp").read_text(encoding="utf-8"))
        self.assertIn("SAT_HA_SWITCH_COUNT = 15", (SRC / "MQTTstuff.h").read_text(encoding="utf-8"))
        self.assertIn("sat/curve_self_tune_enable", self.src)
        self.assertIn("satcurveselftune:", (SRC / "data" / "v2.js").read_text(encoding="utf-8"))


class HourWindow(unittest.TestCase):
    """TASK-1889 (ADR-260, entries 329 and 367, Q-1889a A by directive): the real tuner with the FIRMWARE's own constants
    (prefix="") decides every counted hour on a window of the last 12 counted hours and steps 0.05. Red on the old header
    (OTGW_SAT_HDR = SATcurveTune.h from before TASK-1889: 3-day window, 24 h days, 0.1 step)."""
    runs = 0

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(Path(cls.tmp.name), name="hw", prefix="")
        cls.legacy = build(Path(cls.tmp.name), name="hwold")   # the same code with the pre-ADR-260 timing

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    run_tokens = SatCurveSelfTune.run_tokens

    def test_adr320_constant_block_values(self):
        # ADR-320 parameter table: one block in the header; a later change of a value shows in this diff
        hdr = SAT_HDR.read_text(encoding="utf-8")
        # Robert chose option B on 2026-12-04 (DM 1578289785905352789): the four switches below are the B values
        want = {"SAT_CT_KEEP_HOURS": "12", "SAT_CT_MIN_HOURS": "12", "SAT_CT_MIN_PARTS": "2", "SAT_CT_PART_AT_START": "0",
                "SAT_CT_DAMP": "0.8f", "SAT_CT_STEP_MIN": "0.05f", "SAT_CT_STEP_CAP": "0.20f", "SAT_CT_AFTER_SHIFT": "0",
                "SAT_CT_PENDING_HOURS": "0", "SAT_CT_BAND_C": "1.0f"}
        for name, val in want.items():
            self.assertRegex(hdr, rf"#define {name}\s+{re.escape(val)}\b", name)

    def test_header_timing_is_one_hour_blocks_twelve_wide_step_005(self):
        hdr = SAT_HDR.read_text(encoding="utf-8")
        want = {"SAT_CT_WINDOW_DAYS": "12", "SAT_CT_MIN_CLEAN_HOURS": "1", "SAT_CT_HOURS_PER_DAY": "1",
                "SAT_CT_STEP": "0.05f", "SAT_CT_FILE_VERSION": "4"}
        for name, val in want.items():
            self.assertRegex(hdr, rf"#define {name}\s+{re.escape(val)}\b", name)

    def test_twelve_counted_hours_step_005_and_not_before(self):
        o = self.run_tokens(clean_hour(1.5) * 11)
        self.assertEqual((o.coeff, o.writes, o.changes), (2.0, 0, []), "no step after 11 counted hours")
        self.assertEqual(o.days[-1]["reason"], "few_days")
        o = self.run_tokens(clean_hour(1.5) * 12)
        self.assertEqual((o.coeff, o.writes), (2.05, 1), "one step of 0.05 at the 12th counted hour")
        self.assertEqual(o.days[-1]["reason"], "no_clock_legacy", "ADR-320 P12: a step without a clock is the legacy rule")
        o = self.run_tokens(clean_hour(-1.5) * 12)
        self.assertEqual((o.coeff, o.writes), (1.95, 1), "and down")

    def test_a_second_step_needs_twelve_new_counted_hours(self):
        self.assertEqual(self.run_tokens(clean_hour(1.5) * 23).coeff, 2.05)
        o = self.run_tokens(clean_hour(1.5) * 24)
        self.assertEqual((o.coeff, o.writes), (2.1, 2), "0.1 takes 24 counted hours")

    def test_hours_that_do_not_count_leave_the_window_as_it_is(self):
        # int:900 expects 4 ticks: excluded_hour() (3 clean + 1 dhw = 75 %) does not count, clean_hour() does
        toks = SHARE + clean_hour(1.5) * 11 + excluded_hour(1.5, "dhw") * 5
        o = self.run_tokens(toks)
        self.assertEqual(o.coeff, 2.0, "5 not-counted hours fill nothing")
        self.assertEqual(o.days[-1]["reason"], "day_not_counted")
        self.assertEqual(self.run_tokens(toks + clean_hour(1.5)).coeff, 2.05, "the 12th counted hour decides")

    def test_window_file_is_written_only_when_a_counted_hour_entered_it(self):
        o = self.run_tokens(SHARE + excluded_hour(1.5, "dhw") * 3)
        self.assertEqual(o.fw, 0, "a not-counted hour writes nothing")
        o = self.run_tokens(SHARE + clean_hour(1.5) * 3)
        self.assertEqual(o.fw, 3, "one write per counted hour")

    def test_window_survives_a_reboot_as_version_4(self):
        f = Path(self.tmp.name) / "hw_reboot.json"
        self.run_tokens(clean_hour(1.5) * 5, file=f)
        self.assertRegex(f.read_text(), r'^\{"v":4,"coeff":2\.00,"n":5,"k":\d+,"c0":1,')
        o = self.run_tokens(clean_hour(1.5) * 7, file=f)
        self.assertTrue(any(l.startswith("SATTUNER restored=5") for l in o.log))
        self.assertEqual(o.coeff, 2.05, "5 restored + 7 new counted hours = 12")

    def test_version_2_window_file_is_dropped(self):
        f = Path(self.tmp.name) / "hw_v2.json"
        f.write_text('{"v":2,"coeff":2.00,"n":1,"c0":24,"s0":36.000,"w0":48,"x0":72.000,"f0":48,"y0":72.000}')
        o = self.run_tokens(clean_hour(1.5), file=f)
        self.assertTrue(any(l.startswith("SATTUNER restored=0") for l in o.log))
        self.assertGreaterEqual(o.fr, 1, "the stale file is removed")

    def test_old_timing_takes_no_step_within_24_counted_hours(self):
        # the before/after of TASK-1889 on the same code: 24 clean hours of a clear signal
        if not self.legacy:
            self.skipTest("no host C++ compiler")
        self.assertEqual(self.run_tokens(clean_hour(1.5) * 24, exe=self.legacy).coeff, 2.0, "old: 3 counted days needed")
        self.assertEqual(self.run_tokens(clean_hour(1.5) * 24).coeff, 2.1, "new: two steps of 0.05")

    def test_rest_and_mqtt_drop_the_day_fields(self):
        src = SAT_INO.read_text(encoding="utf-8")
        for k in ("days", "days_needed", "clean_hours_today", "clean_hours_needed", "hours_today"):
            self.assertNotIn(f'F("{k}")', src, k)
        for t in ("days", "clean_hours_today"):
            self.assertNotIn(f'F("sat/curve_tune/{t}")', src, t)


def part_hour(h, sig, shape=17.4, n=4, minute=0):
    """One counted hour whose start is local hour h (ADR-320: the day-part of an hour is the part of its start)."""
    return [f"H:{h}", f"HM:{minute}"] + [tk(sig=sig, shape=shape)] * n + [f"A:{HOUR}"]


OPTION_A = ("#define SAT_CT_MIN_HOURS 6\n#define SAT_CT_PART_AT_START 1\n#define SAT_CT_AFTER_SHIFT 1\n#define SAT_CT_PENDING_HOURS 2\n")

NIGHT, MORNING, AFTERNOON, EVENING = (23, 0, 1, 2, 3), (6, 7, 8, 9), (12, 13, 14, 15), (18, 19, 20, 21)


class DayPartTune(unittest.TestCase):
    """TASK-3237 (ADR-320, ADR-319 Decisions 1-4, design note 5.1 cases a-f): the real satTuneCloseDay() with the firmware's own
    constants (prefix=""), a stub clock (token H:<local hour>) and ticks that carry a curve shape. Red on the code before the task
    (12-hour window, plain phase decision, fixed 0.05, window emptied after a step, file v3), green after."""
    runs = 0

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        # Robert chose option B (DM 1578289785905352789): the firmware's own constants (prefix "") are B. Option A, the artifact as
        # drafted (6 hours, day-part at the hour's start, hours shifted and kept after a step, 2 hours pending), is the same code with
        # four constants of the one block in SATcurveTune.h; the cases a-f below that describe it run on this explicit A build.
        cls.exe_b = build(Path(cls.tmp.name), name="dpb", prefix="")
        cls.exe = build(Path(cls.tmp.name), name="dp", prefix=OPTION_A)
        cls.exe_mid = build(Path(cls.tmp.name), name="dpmid", prefix=OPTION_A.replace("PART_AT_START 1", "PART_AT_START 0"))
        cls.exe_empty = cls.exe_b

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    run_tokens = SatCurveSelfTune.run_tokens

    # (a) a window dominated by one part of the day: the plain mean says raise, the balanced offset holds
    def test_a_one_part_does_not_decide_for_the_day(self):
        toks = []
        for h in (23, 0, 1, 2, 3):                      # 5 night hours at +2.0
            toks += part_hour(h, 2.0)
        toks += part_hour(18, -1.5)                     # 1 evening hour at -1.5: plain mean +1.42, E = mean(2.0, -1.5) = +0.25
        o = self.run_tokens(toks)
        self.assertEqual((o.coeff, o.writes), (2.0, 0), "today's rule steps +0.05 on the plain mean; the balanced offset holds")
        self.assertEqual(o.days[-1]["reason"], "inside_band")

    def test_a_all_parts_far_off_step_by_the_cap(self):
        toks = []
        for h in (23, 0, 1, 6, 7, 8):                   # E = +3.0, shape 17.4: 0.8 x 3.0 / 4.35 = 0.55 -> cap 0.20
            toks += part_hour(h, 3.0)
        o = self.run_tokens(toks)
        self.assertEqual((o.coeff, o.writes), (2.2, 1), "one step of 0.20 at the 6th counted hour")
        self.assertEqual(o.days[-1]["reason"], "phases_agree")

    def test_shape_feed_sizes_the_step(self):
        # TASK-3483 AC14 (ADR-352 removed the 7-day advice, the shape chain stays): the glue line that feeds the shape to the tuner is
        # still in SATcontrol.ino, and the tuner step is the SIZED step (0.8 x E / (shape / 4), here 0.16) only because of that feed.
        # Without the feed (shape 0 on every tick) the step is the fixed minimum SAT_CT_STEP_MIN (0.05). Red when the feed is deleted.
        src = SAT_INO.read_text(encoding="utf-8")
        self.assertRegex(src, r"ti\.shape = satCurveShape\(effectiveTarget, outsideTemp\);")
        self.assertRegex(src, r"satCurveTuneNoteTick\(ti\);")
        fed, unfed = [], []
        for h in (23, 0, 1, 6, 7, 8):
            fed += part_hour(h, 1.2, shape=24.0)
            unfed += part_hour(h, 1.2, shape=0.0)
        self.assertEqual(self.run_tokens(fed).coeff, 2.16, "sized step with the shape feed")
        self.assertEqual(self.run_tokens(unfed).coeff, 2.05, "fixed minimum step without it")

    def test_a_parts_that_disagree_hold(self):
        toks = []
        for h in (23, 0, 1):                            # night +2.0 x3, evening -1.5 x3: medians +2.0 / -1.5, E +0.25 inside the band
            toks += part_hour(h, 2.0)
        for h in (18, 19, 20):
            toks += part_hour(h, -1.5)
        o = self.run_tokens(toks)
        self.assertEqual(o.coeff, 2.0)
        toks = []
        for h in (23, 0, 1):                            # night +3.0 x3, morning -0.5 x3: E = +1.25 outside the band, the morning part is below it
            toks += part_hour(h, 3.0)
        for h in (6, 7, 8):
            toks += part_hour(h, -0.5)
        o = self.run_tokens(toks)
        self.assertEqual(o.coeff, 2.0)
        self.assertEqual(o.days[-1]["reason"], "parts_disagree")

    def test_a_hours_in_one_part_hold_few_parts(self):
        o = self.run_tokens(sum((part_hour(h, 3.0) for h in (23, 0, 1, 2, 3, 4)), []))
        self.assertEqual(o.coeff, 2.0)
        self.assertEqual(o.days[-1]["reason"], "few_parts")

    # (b) the step is sized to the offset
    def test_b_sizing(self):
        def step(sig, shape):
            toks = []
            for h in (23, 0, 1, 6, 7, 8):
                toks += part_hour(h, sig, shape=shape)
            return round(self.run_tokens(toks).coeff - 2.0, 2)
        self.assertEqual(step(1.5, 17.4), 0.20, "0.8 x 1.5 / 4.35 = 0.276, capped at 0.20")
        self.assertEqual(step(1.2, 24.0), 0.16, "0.8 x 1.2 / 6 = 0.16")
        self.assertEqual(step(1.1, 60.0), 0.06, "0.8 x 1.1 / 15 = 0.0587, rounded to 0.01")
        self.assertEqual(step(1.05, 200.0), 0.05, "0.8 x 1.05 / 50 = 0.017, floored at 0.05")
        self.assertEqual(step(-1.5, 17.4), -0.20)

    # (c) the ADR-228 phase verdict stays a veto
    def test_c_phase_veto_holds_when_the_parts_agree(self):
        toks = []
        for h in (23, 0, 1, 6, 7, 8):   # every hour +1.75 (parts agree, E outside the band) but warm-up ticks +4.0 and floating ticks -0.5
            toks += [f"H:{h}"] + [tk(sig=4.0, shape=17.4, err=0.5)] * 2 + [tk(sig=-0.5, shape=17.4, err=0.0)] * 2 + [f"A:{HOUR}"]
        o = self.run_tokens(toks)
        self.assertEqual(o.coeff, 2.0)
        self.assertEqual(o.days[-1]["reason"], "phases_disagree", "warm-up says higher, floating (inside the band) says hold")

    # (d) no valid clock: ADR-320 P12, today's ADR-260 rule: 12 counted hours, plain phase decision, step 0.05, window emptied
    def no_clock_hours(self, n):
        toks = []
        for _ in range(n):
            toks += ["H:-1"] + [tk(sig=3.0, shape=17.4)] * 4 + [f"A:{HOUR}"]
        return toks

    def test_d_no_clock_takes_the_legacy_path(self):
        o = self.run_tokens(self.no_clock_hours(12))
        self.assertEqual((o.coeff, o.writes), (2.05, 1), "today's step 0.05, not the sized 0.20")
        self.assertEqual(o.days[-1]["reason"], "no_clock_legacy")
        self.assertEqual(o.days[-1]["days_in_window"], "12")
        o = self.run_tokens(self.no_clock_hours(12) + ["P"])
        self.assertEqual(o.progress[-1]["days"], "0", "the legacy step empties the window")

    def test_d_no_clock_needs_all_twelve_hours(self):
        o = self.run_tokens(self.no_clock_hours(6))
        self.assertEqual((o.coeff, o.writes), (2.0, 0), "the clock path would have decided at 6; no clock waits for 12")
        self.assertEqual(o.days[-1]["reason"], "few_days")

    def test_d_one_clockless_hour_sends_the_window_the_legacy_way(self):
        toks = []
        for h in (23, 0, 1, 6, 7):
            toks += part_hour(h, 3.0)
        toks += self.no_clock_hours(1)
        o = self.run_tokens(toks)
        self.assertEqual((o.coeff, o.writes), (2.0, 0))
        self.assertEqual(o.days[-1]["reason"], "few_days")

    # (e) file v4
    def test_e_file_v4_round_trip_and_v3_dropped(self):
        f = Path(self.tmp.name) / "dp_v4.json"
        toks = []
        for h in (23, 0, 1, 6, 7):                      # 5 hours, E = +0.5 inside the band: nothing happens, the window is written
            toks += part_hour(h, 0.5)
        self.run_tokens(toks, file=f)
        text = f.read_text()
        self.assertRegex(text, r'^\{"v":4,"coeff":2\.00,"n":5,"k":\d+,"c0":1,.*"p0":0,"h0":17\.4,')
        self.assertRegex(text, r'"p3":1')
        o = self.run_tokens(part_hour(8, 3.0), file=f)
        self.assertTrue(any(l.startswith("SATTUNER restored=5") for l in o.log), o.log[:3])
        f3 = Path(self.tmp.name) / "dp_v3.json"
        f3.write_text('{"v":3,"coeff":2.00,"n":1,"c0":1,"s0":1.500,"w0":2,"x0":3.000,"f0":2,"y0":3.000}')
        o = self.run_tokens(part_hour(8, 0.5), file=f3)
        self.assertTrue(any(l.startswith("SATTUNER restored=0") for l in o.log))
        self.assertGreaterEqual(o.fr, 1, "a v3 file is dropped and removed")

    def test_e_v3_dropped_then_v4_written_then_restored_to_the_same_state(self):
        """TASK-3239 AC1 on the host, one file all the way: v3 on flash, boot, the next counted hour writes v4, reboot, and the restored window goes on
        exactly like one that never rebooted (same file text, same decision). Only the three flash calls are stubbed."""
        v3 = '{"v":3,"coeff":2.00,"n":1,"c0":1,"s0":1.500,"w0":2,"x0":3.000,"f0":2,"y0":3.000}'
        first = [t for h in (23, 0, 1, 6, 7) for t in part_hour(h, 0.5)]
        second = [t for h in (8, 12) for t in part_hour(h, 0.5)]
        f = Path(self.tmp.name) / "dp_chain.json"
        f.write_text(v3)
        o = self.run_tokens(part_hour(23, 0.5), file=f)
        self.assertTrue(any(l.startswith("SATTUNER restored=0") for l in o.log), o.log[:3])
        self.assertTrue(f.exists(), "no window file after the next counted hour")
        self.assertRegex(f.read_text(), r'^\{"v":4,"coeff":2\.00,"n":1,')     # the next decision (one counted hour) wrote v4, without the v3 hour
        f.write_text(v3)
        self.run_tokens(first, file=f)
        o = self.run_tokens(second, file=f)                                   # the reboot is the second run: a new process, only the file survives
        self.assertTrue(any(l.startswith("SATTUNER restored=5") for l in o.log), o.log[:3])
        g = Path(self.tmp.name) / "dp_noreboot.json"
        n = self.run_tokens(first + second, file=g)
        self.assertRegex(g.read_text(), r'"n":7,')
        self.assertEqual(f.read_text(), g.read_text(), "the window after a reboot differs from the window without one")
        self.assertEqual((o.coeff, o.days[-1]["reason"]), (n.coeff, n.days[-1]["reason"]))

    def test_e_full_window_file_stays_under_1024_bytes(self):
        f = Path(self.tmp.name) / "dp_big.json"
        toks = []
        for h in (23, 0, 1, 6, 7, 8, 12, 13, 14, 18, 19, 20):   # a full 12-slot ring at the shortest control interval the setting allows (10 s, settingStuff.ino:1275), widest signal values
            toks += [f"H:{h}"] + [tk(sig=-49.5, err=3.0, shape=99.99)] * 180 + [tk(sig=49.5, err=0.0, shape=99.99)] * 180 + [f"A:{HOUR}"]
        self.run_tokens(["int:10"] + toks, file=f)
        text = f.read_text()
        print("full-window v4 file bytes:", len(text))
        self.assertTrue(text.endswith("}"), text)
        self.assertLess(len(text), 1024)
        self.assertRegex(text, r'"n":12,')

    def test_e_worst_case_v4_file_is_complete_and_restores_all_twelve_hours(self):
        # Architect review of 20d42d778: 12 blocks, 1 s tick interval (3600 ticks an hour, 1800 per phase), widest signal +-49.5, shape 99.99, every
        # counter at its largest. With a 1024 byte buffer the writer cuts the closing brace and satTuneParse drops the whole file.
        f = Path(self.tmp.name) / "dp_worst.json"
        toks = []
        for h in (23, 0, 1, 6, 7, 8, 12, 13, 14, 18, 19, 20):
            toks += [f"H:{h}"] + [tk(sig=-49.5, err=3.0, shape=99.99)] * 1800 + [tk(sig=49.5, err=0.0, shape=99.99)] * 1800 + [f"A:{HOUR}"]
        self.run_tokens(["int:1"] + toks, file=f)
        text = f.read_text()
        print("worst-case v4 file bytes:", len(text))
        self.assertTrue(text.endswith("}"), "the writer cut the closing brace: " + text[-40:])
        self.assertLess(len(text), 1280)
        self.assertEqual(self.sat_ct_file_buf(), 1280)
        o = self.run_tokens(part_hour(8, 0.5), file=f)
        self.assertTrue(any(l.startswith("SATTUNER restored=12") for l in o.log), o.log[:3])

    def sat_ct_file_buf(self):
        text = SAT_INO.read_text(encoding="utf-8")
        return int(re.search(r"#define SAT_CT_FILE_BUF (\d+)", text).group(1))

    # AC6: after a step the stored hours are SHIFTED by step x shape/4 and kept, the next decision needs 2 new counted hours
    def six_hours_at_1_2(self):
        toks = []
        for h in (23, 0, 1, 6, 7, 8):   # E +1.2, shape 24: step 0.8 x 1.2 / 6 = 0.16, coefficient 2.16
            toks += part_hour(h, 1.2, shape=24.0)
        return toks

    def test_f_shift_keeps_the_hours_and_spaces_the_next_decision(self):
        first = self.six_hours_at_1_2()
        o = self.run_tokens(first)
        self.assertEqual((o.coeff, o.writes), (2.16, 1))
        self.assertEqual(o.days[-1]["days_in_window"], "6", "the window is kept, not emptied")
        # one new counted hour is not a decision
        o = self.run_tokens(first + part_hour(9, 0.24, shape=24.0))
        self.assertEqual(o.coeff, 2.16)
        self.assertEqual(o.days[-1]["reason"], "pending")
        # the stored hours moved by 0.16 x 24 / 4 = 0.96 (1.2 -> 0.24): with two new hours at the shifted level the window sits inside the band.
        # Emptying the window instead (ADR-319) would still wait for 6 new hours; not shifting would see E above the band and step again.
        o = self.run_tokens(first + part_hour(9, 0.24, shape=24.0) + part_hour(12, 0.24, shape=24.0))
        self.assertEqual((o.coeff, o.writes), (2.16, 1))
        self.assertEqual(o.days[-1]["reason"], "inside_band")
        # two new hours far above the curve (+5.0) on top of the 6 shifted ones: the 8-hour window is outside the band again
        o = self.run_tokens(first + part_hour(9, 5.0, shape=24.0) + part_hour(12, 5.0, shape=24.0))
        self.assertEqual(o.writes, 2)
        self.assertGreater(o.coeff, 2.16)

    def test_f_the_window_is_not_emptied_by_a_step(self):
        o = self.run_tokens(self.six_hours_at_1_2() + ["P"])
        self.assertEqual(o.progress[-1]["days"], "6")

    def test_day_part_by_start_or_by_midpoint(self):
        # 3 hours that start at 11:45 (morning at the start, afternoon at the midpoint 12:15) and 3 that start at 12:00 (afternoon both)
        toks = []
        for _ in range(3):
            toks += part_hour(11, 3.0, minute=45)
        for _ in range(3):
            toks += part_hour(12, 3.0)
        o = self.run_tokens(toks)
        self.assertEqual((o.coeff, o.days[-1]["reason"]), (2.2, "phases_agree"), "by START: morning + afternoon = 2 parts")
        o = self.run_tokens(toks, exe=self.exe_mid)
        self.assertEqual((o.coeff, o.days[-1]["reason"]), (2.0, "few_parts"), "by MIDPOINT: afternoon only = 1 part")

    def test_after_step_empty_mode_is_the_adr319_variant(self):
        # option B constants: window emptied after a step, no pending gate, 12 hours to decide
        toks = []
        for h in (23, 0, 1, 6, 7, 8, 12, 13, 14, 18, 19, 20):
            toks += part_hour(h, 3.0)
        o = self.run_tokens(toks + ["P"], exe=self.exe_empty)
        self.assertEqual((o.coeff, o.writes), (2.2, 1))
        self.assertEqual(o.progress[-1]["days"], "0", "emptied after the step")
        o = self.run_tokens(toks[:-12 * 7] + ["P"], exe=self.exe_empty)   # 11 hours: not enough
        self.assertEqual(o.coeff, 2.0)

    def test_sattunep_line_shows_e_part_medians_step_and_reason(self):
        # AC4: a clock-path decision logs one SATTUNEP line (option B, the firmware's own constants)
        toks = []
        for h in (23, 0, 1, 6, 7, 8, 12, 13, 14, 18, 19, 20):
            toks += part_hour(h, 3.0)
        o = self.run_tokens(toks, exe=self.exe_b)
        lines = [l for l in o.log if l.startswith("SATTUNEP ")]
        self.assertTrue(lines, o.log[-3:])
        print("SATTUNEP last:", lines[-1])
        self.assertRegex(lines[-1], r"^SATTUNEP day=\d+ reason=phases_agree e=\+3\.00 pn=\S+ pm=\S+ pa=\S+ pe=\S+ hours=12 parts=4 step=\+0\.20 since=\d+")

    def test_simulation_has_no_day_part(self):
        # ADR-320 P15: the glue gives no day-part in simulation, so the window decides on the legacy path (12 hours, step 0.05)
        src = SAT_INO.read_text(encoding="utf-8")
        self.assertRegex(src, r"_sat_tune\.curPart = \(!settings\.sat\.bSimulation && satTuneLocalHourOfStart\(partAgoMs, localHour\)\)")
        self.assertIn("static bool satTuneLocalHourOfStart(uint32_t agoMs, uint8_t& hour)", src)
        self.assertRegex(src, r"if \(!isNTPtimeSet\(\)\) return false;\s+const int64_t ts = \(int64_t\)time\(nullptr\);")

    # the day-part boundaries and the start-of-hour rule
    def test_parts_by_start_of_hour(self):
        f = Path(self.tmp.name) / "dp_parts.json"
        toks = []
        for h in (22, 5, 6, 11, 12, 17, 18, 21):
            toks += part_hour(h, 0.1)
        self.run_tokens(toks[: len(toks)], file=f)
        text = f.read_text()
        self.assertEqual(re.findall(r'"p\d+":(\d+)', text), ["0", "0", "1", "1", "2", "2", "3", "3"], "22 and 5 are night, 6 and 11 morning")


if __name__ == "__main__":
    unittest.main()
