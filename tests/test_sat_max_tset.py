#!/usr/bin/env python3
"""TASK-1373: host test for the SAT user Max flow setpoint (MaxTSet), Sergeant D entries 48, 100, 148.

The code under test is NOT re-implemented here. The test cuts the real block
(`--- User Max flow setpoint` .. satMaxTSetSendStep(), plus satEffectiveMaxSetpoint()) out of
src/OTGW-firmware/SATcontrol.ino, the real parseMaxTSetUser() out of settingStuff.ino and the real
satMaxTSetInputOk() out of SATtypes.h, wraps them in stubs (settings, OT state, command queue) and
compiles them with a host C++ compiler (g++, clang++ or MSVC cl via vswhere). Without a compiler the
tests are skipped, they do not pass silently.

Covered: not chosen -> no SH= ever, CS capped at 62 radiators / 50 underfloor; chosen 70 -> SH=70 once and
CS capped at 70 (no global 65 cap over a chosen value, entry 152); not chosen + global 60 -> CS 60; chosen 60 ->
SH=60 once, CS cap 60; a boot with a chosen value -> exactly one SH=; MsgID 49 bounds clamp; underfloor
<= 50; heat pump not chosen -> CS cap 40 and no SH=, heat pump chosen 55 -> SH=55 and CS cap 55 (underfloor 50, entry 155); going back to 0 sends nothing; the setter rejects a
typo 1..19.

Each process run is one boot: _sat_lastSentSH starts at -1 exactly as after a restart.

Old-vs-fix: OTGW_SAT_INO / OTGW_SETTINGS_INO / OTGW_SATTYPES_H point at other copies, e.g. the output
of `git show HEAD:src/OTGW-firmware/SATcontrol.ino`; on HEAD the block does not exist, the harness
cannot be built and every case errors (red).

Run: python tests/test_sat_max_tset.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_pwm_override as base  # noqa: E402  (shared compiler helpers)

REPO = base.REPO
FW = REPO / "src" / "OTGW-firmware"
SAT_INO = Path(os.environ.get("OTGW_SAT_INO", FW / "SATcontrol.ino"))
SETTINGS_INO = Path(os.environ.get("OTGW_SETTINGS_INO", FW / "settingStuff.ino"))
SATTYPES_H = Path(os.environ.get("OTGW_SATTYPES_H", FW / "SATtypes.h"))
FEED_H = Path(os.environ.get("OTGW_SATFEED_H", FW / "SATboilerFeed.h"))   # TASK-1412.13: the real SH= verdict classifier
CORE_INO = Path(os.environ.get("OTGW_CORE_INO", FW / "OTGW-Core.ino"))

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
using std::isnan; using std::isfinite; using std::isinf;
#include <vector>
#include <string>
#define F(x) x
#define PSTR(x) x
#define SATDebugTf(...) ((void)0)
#define DebugTf(...) ((void)0)
#define DebugTln(...) ((void)0)
#define snprintf_P snprintf
template <typename T> static T constrain(T v, T lo, T hi) { return v < lo ? lo : (v > hi ? hi : v); }
enum { SAT_HSYS_AUTO = 0, SAT_HSYS_RADIATORS = 1, SAT_HSYS_UNDERFLOOR = 2 };
enum { SAT_SRC_AUTO = 0, SAT_SRC_GAS_BOILER = 1, SAT_SRC_HEAT_PUMP = 2, SAT_SRC_HYBRID = 3 };
#define SAT_MAXTSET_MIN 20
#define SAT_MAXTSET_MAX 80
struct SatSettings { float fMaxTSetUser = 0.0f; float fMaxSetpoint = 65.0f; bool bEnabled = true; int iHeatingSystem = SAT_HSYS_RADIATORS; int iHeatingSource = SAT_SRC_GAS_BOILER; };
struct Settings { SatSettings sat; };
struct OTSys { float MaxTSet = 0.0f; uint16_t MaxTSetUBMaxTSetLB = 0; };
static Settings settings; static OTSys OTcurrentSystemState;
struct SatState { uint8_t iShVerdict = 0; uint8_t iLastSentCH = 0; }; struct State { SatState sat; }; static State state;   // TASK-1412.13
static bool satIsEnabled() { return settings.sat.bEnabled; }
static bool satOwnChOn() { return state.sat.iLastSentCH != 0; }   // TASK-3780: no frost guard here
static bool satStartGateActive() { return false; }   // TASK-1942 (entries 385/387): the at-max block asks it; the gate is tested in test_sat_pwm_first_start.py
static bool satShCurrent() { return true; }   // TASK-1541: the hand-back restore is tested in test_sat_disable_handback.py
static void satShNoteBeforeSend(float) {}
static bool g_hasOT = true;
static bool hasOTCommandInterface() { return g_hasOT; }
static uint8_t satGetEffectiveHeatingSystem() { return (uint8_t)settings.sat.iHeatingSystem; }
static uint8_t satGetEffectiveHeatingSource() { return (uint8_t)settings.sat.iHeatingSource; }
static bool satColdCutSourceWaits() { return false; }                       // TASK-3502 (ADR-350): the cut segment calls the cold cutoff hold;
static bool satColdCutHoldStep(bool, bool, float) { return false; }         // not under test here (tests/test_sat_cold_cut_min_burn.py), never held
static std::vector<std::string> g_queue;
enum class CmdQueueResult : uint8_t { Queued, Replaced, Sent, Dropped };   // TASK-1574
static CmdQueueResult addCommandToQueue(const char* cmd, size_t len, bool, int, bool = false) { g_queue.push_back(std::string(cmd, len)); return CmdQueueResult::Queued; }
@CONSTS@
@TYPES@
"""

AT_MAX_STUBS = r"""
enum { SAT_MODE_CONTINUOUS = 0, SAT_MODE_PWM = 1 };
#define SATDebugTln(x) ((void)0)
#define satNarrate_P(x) ((void)0)
#define satNarratef_P(...) ((void)0)
static const float SAT_MIN_SETPOINT = 10.0f; static const float SAT_COLD_HYSTERESIS_C = 1.0f; static float satGetColdHysteresis() { return SAT_COLD_HYSTERESIS_C; }
static bool _sat_narrAtMax = false, _sat_coldCut = false; static float _sat_requestedSetpoint = 0.0f;
static bool satColdCutoffLatched(float, float, bool l, float) { return l; }
// TASK-1887: the tolerance-band latch sits in this cut too (stubbed: demand stays on, no stop)
static float _sat_tolErr = 0.0f; static bool _sat_tolDemand = true, _sat_tolBandOff = false; static uint32_t _sat_tolOffSinceMs = 0; static bool _sat_tolMinNarrated = false; static const uint32_t SAT_TOL_MIN_OFF_MS = 600000UL; static uint32_t _sat_tickMs = 0; static void satPwmCountOnWhenChAllowed(bool) {}   // TASK-1887 entry 398 (PWM part, not in this cut)
static bool satToleranceDemand(bool was, float) { return was; }
static bool satBandWaitsForMinBurn() { return false; }
static const float SAT_TOL_COLD_C = 0.1f, SAT_TOL_HOT_C = 0.1f;
static float satGetColdSetpoint() { return 0.0f; }
static uint8_t g_mode = SAT_MODE_PWM;
static void satSetControlMode(uint8_t m) { g_mode = m; }
"""

MAIN = r"""
static void dump() {
  bool chosen = false;
  const bool ug = satGetEffectiveHeatingSystem() == SAT_HSYS_UNDERFLOOR;
  const float boilerVal = satMaxTSetBoilerValue(settings.sat.fMaxTSetUser, ug, OTcurrentSystemState.MaxTSetUBMaxTSetLB, satGlobalMaxSetpoint(), &chosen);
  printf("verdict=%d chosen=%d boiler=%.1f sysMax=%.1f effCS=%.1f queue=", (int)state.sat.iShVerdict, (int)chosen, boilerVal, satGetMaxSetpoint(), satEffectiveMaxSetpoint());
  for (size_t i = 0; i < g_queue.size(); i++) printf("%s%s", i ? "," : "", g_queue[i].c_str());
  printf("\n");
}
// TASK-1591: the real clamp + at-max block of the SAT tick (cut from SATcontrol.ino), mode PWM in, mode out
static void atMaxStep(float pidOutput) {
@ATMAX@
  printf("mode=%d clamped=%.1f effCS=%.1f\n", (int)g_mode, pidOutput, maxSetpoint);
}
int main(int argc, char** argv) {
  if (argc < 2) return 2;
  if (!strcmp(argv[1], "atmax") && argc >= 8) {   // atmax user system source rawBounds boilerMaxTSet pid
    settings = Settings(); OTcurrentSystemState = OTSys();
    settings.sat.fMaxTSetUser = (float)atof(argv[2]);
    settings.sat.iHeatingSystem = atoi(argv[3]);
    settings.sat.iHeatingSource = atoi(argv[4]);
    OTcurrentSystemState.MaxTSetUBMaxTSetLB = (uint16_t)atoi(argv[5]);
    OTcurrentSystemState.MaxTSet = (float)atof(argv[6]);
    g_mode = SAT_MODE_PWM;
    atMaxStep((float)atof(argv[7]));
    return 0;
  }
  if (!strcmp(argv[1], "setter") && argc >= 4) {   // setter value current
    printf("stored=%.1f ok=%d\n", parseMaxTSetUser(argv[2], (float)atof(argv[3])), (int)satMaxTSetInputOk((float)strtof(argv[2], nullptr)));
    return 0;
  }
  // boot user system source rawBounds boilerMaxTSet [step ...]: step = tick | set=<v> | raw=<n> | src=<n> | glob=<v> | sat=<0|1>
  if (!strcmp(argv[1], "boot") && argc >= 7) {
    settings = Settings(); OTcurrentSystemState = OTSys();
    settings.sat.fMaxTSetUser = (float)atof(argv[2]);
    settings.sat.iHeatingSystem = atoi(argv[3]);
    settings.sat.iHeatingSource = atoi(argv[4]);
    OTcurrentSystemState.MaxTSetUBMaxTSetLB = (uint16_t)atoi(argv[5]);
    OTcurrentSystemState.MaxTSet = (float)atof(argv[6]);
    for (int i = 7; i < argc; i++) {
      if (!strcmp(argv[i], "tick")) satMaxTSetSendStep();
      else if (!strcmp(argv[i], "again")) satMaxTSetSendAgain();   // TASK-3775: OT-Direct cleared its values
      else if (!strncmp(argv[i], "set=", 4)) settings.sat.fMaxTSetUser = (float)atof(argv[i] + 4);
      else if (!strncmp(argv[i], "raw=", 4)) OTcurrentSystemState.MaxTSetUBMaxTSetLB = (uint16_t)atoi(argv[i] + 4);
      else if (!strncmp(argv[i], "src=", 4)) settings.sat.iHeatingSource = atoi(argv[i] + 4);
      else if (!strncmp(argv[i], "glob=", 5)) settings.sat.fMaxSetpoint = (float)atof(argv[i] + 5);
      else if (!strncmp(argv[i], "sat=", 4)) settings.sat.bEnabled = atoi(argv[i] + 4) != 0;
      else if (!strncmp(argv[i], "ans=", 4)) {   // the boiler's answer to a MsgID 57 write, through the real classifier: w | i | u | r (read-ack) | l (local answer)
        const char c = argv[i][4];
        const SatShVerdict v = satShVerdictForFrame(true, c == 'l', c == 'w', c == 'i', c == 'u');
        if (v != SatShVerdict::Unknown) state.sat.iShVerdict = (uint8_t)v;   // the exact assignment of processOT()
      }
    }
    dump();
    return 0;
  }
  return 2;
}
"""


def cut(src: str, start: str, end: str) -> str:
    a = src.index(start)
    return src[a:src.index(end, a)]


def build(workdir: Path):
    src = SAT_INO.read_text(encoding="utf-8")
    consts = "\n".join(re.search(r"^static const float\s+" + n + r"\b.*$", src, re.M).group(0)
                       for n in ("SAT_HARD_MAX_FLOOR", "SAT_HARD_MAX_RAD", "SAT_GLOBAL_MAX_SETPOINT", "SAT_MAX_SETPOINT_DEFAULT")
                       if re.search(r"^static const float\s+" + n + r"\b", src, re.M))
    block = cut(src, "// --- User Max flow setpoint", "// Returns heating curve base offset")   # block + satEffectiveMaxSetpoint()
    types = SATTYPES_H.read_text(encoding="utf-8")
    ok = re.search(r"^static inline bool satMaxTSetInputOk\(float v\).*$", types, re.M).group(0)
    setter = SETTINGS_INO.read_text(encoding="utf-8")
    parse = ""
    for fn in ("static float clampSettingFloat(", "static float parseMaxTSetUser("):   # the real helper and the real setter
        a = setter.index(fn)
        parse += setter[a:setter.index("\n}", a) + 2] + "\n"
    atmax = cut(src[src.index("// --- Clamp to valid range ---"):], "  float maxSetpoint = satEffectiveMaxSetpoint();", "  // --- Sustained overshoot: continuous -> PWM").replace("state.sat.eControlMode", "g_mode")
    cpp = workdir / "maxtset.cpp"
    feed = FEED_H.read_text(encoding="utf-8").replace("#pragma once", "")
    cpp.write_text(STUBS.replace("@CONSTS@", consts).replace("@TYPES@", ok) + feed + block + parse + AT_MAX_STUBS + MAIN.replace("@ATMAX@", atmax), encoding="utf-8")
    return base.compile_cpp(cpp, workdir / "maxtset.exe")


RAD, FLOOR = 1, 2
GAS, HP = 1, 2


def raw(lb, ub):
    return (ub << 8) | lb


class SatMaxTSet(unittest.TestCase):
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

    def boot(self, user, system=RAD, source=GAS, bounds=0, boiler=0, steps=()):
        out = subprocess.run([str(self.exe), "boot", *map(str, (user, system, source, bounds, boiler, *steps))],
                             capture_output=True, text=True, check=True).stdout
        d = dict(kv.split("=", 1) for kv in out.split())
        d["queue"] = [c for c in d.get("queue", "").split(",") if c]
        return d

    def atmax(self, user, pid, bounds=0, boiler=0, system=RAD, source=GAS):
        out = subprocess.run([str(self.exe), "atmax", *map(str, (user, system, source, bounds, boiler, pid))],
                             capture_output=True, text=True, check=True).stdout
        return dict(kv.split("=", 1) for kv in out.split())

    def test_1591_boiler_max_55_user_not_chosen_pid_above_goes_continuous(self):
        # installer MaxTSet 55 (MsgID 57 read), user ceiling not chosen (default 62 radiators): the request is clamped to 55
        # and PWM must end (entry 256). Old code compared with the user ceiling 62 and stayed in PWM at 55.
        r = self.atmax(0, 60.0, boiler=55)
        self.assertEqual(float(r["effCS"]), 55.0)
        self.assertEqual(float(r["clamped"]), 55.0)
        self.assertEqual(int(r["mode"]), 0, r)

    def test_1591_boiler_70_user_70_still_goes_continuous(self):
        r = self.atmax(70, 75.0, boiler=70)
        self.assertEqual(float(r["effCS"]), 70.0)
        self.assertEqual(int(r["mode"]), 0, r)

    def test_1591_below_the_maximum_stays_pwm(self):
        r = self.atmax(0, 50.0, boiler=55)
        self.assertEqual(float(r["clamped"]), 50.0)
        self.assertEqual(int(r["mode"]), 1, r)

    def setter(self, value, current):
        out = subprocess.run([str(self.exe), "setter", value, current], capture_output=True, text=True, check=True).stdout
        return dict(kv.split("=") for kv in out.split())

    # --- TASK-3775: OT-Direct cleared its values (mode change by the user, GW=R) ---
    def test_3775_the_chosen_maximum_goes_out_once_more(self):
        r = self.boot(70, steps=["tick", "tick", "again", "tick", "tick"])
        self.assertEqual(r["queue"], ["SH=70", "SH=70"])

    def test_3775_nothing_chosen_or_sat_off_sends_nothing(self):
        self.assertEqual(self.boot(0, steps=["tick", "again", "tick"])["queue"], [])
        self.assertEqual(self.boot(70, steps=["sat=0", "again", "tick"])["queue"], [])

    # --- not chosen: default ceiling, nothing sent ---
    def test_not_chosen_radiators_default_62_and_no_sh(self):
        r = self.boot(0, steps=["tick", "tick", "tick"])
        self.assertEqual(r["queue"], [])
        self.assertEqual(r["chosen"], "0")
        self.assertEqual(float(r["effCS"]), 62.0)
        self.assertEqual(float(r["sysMax"]), 62.0)

    def test_not_chosen_underfloor_default_50_and_no_sh(self):
        r = self.boot(0, system=FLOOR, steps=["tick", "tick"])
        self.assertEqual(r["queue"], [])
        self.assertEqual(float(r["effCS"]), 50.0)

    def test_not_chosen_boiler_maxtset_below_default_still_caps_cs(self):
        r = self.boot(0, boiler=55)
        self.assertEqual(float(r["effCS"]), 55.0)        # the boiler's own MaxTSet is lower than 62
        self.assertEqual(r["queue"], [])

    # --- chosen ---
    def test_chosen_70_no_global_cap_sh_and_cs_at_70(self):
        # entry 152 (Q-b A): a chosen value is the only cap, the global 65 does not cut it
        r = self.boot(70, boiler=70, steps=["tick", "tick", "tick"])
        self.assertEqual(r["queue"], ["SH=70"])
        self.assertEqual(float(r["effCS"]), 70.0)
        self.assertEqual(float(r["sysMax"]), 70.0)

    def test_chosen_70_underfloor_still_50(self):
        r = self.boot(70, system=FLOOR, boiler=70, steps=["tick"])
        self.assertEqual(r["queue"], ["SH=50"])
        self.assertEqual(float(r["effCS"]), 50.0)

    def test_chosen_90_radiators_hard_80_and_bounds(self):
        r = self.boot(75, bounds=raw(20, 90), boiler=90, steps=["tick"])
        self.assertEqual(r["queue"], ["SH=75"])
        self.assertEqual(float(r["effCS"]), 75.0)

    def test_chosen_60_sends_sh_once_and_caps_cs_at_60(self):
        r = self.boot(60, boiler=60, steps=["tick", "tick", "tick"])
        self.assertEqual(r["queue"], ["SH=60"])
        self.assertEqual(float(r["effCS"]), 60.0)

    def test_change_sends_again_once(self):
        r = self.boot(60, steps=["tick", "tick", "set=55", "tick", "tick"])
        self.assertEqual(r["queue"], ["SH=60", "SH=55"])

    def test_boot_with_chosen_value_exactly_one_sh(self):
        for _ in range(2):   # two separate boots, each sends once, never per tick
            r = self.boot(58, steps=["tick"] * 10)
            self.assertEqual(r["queue"], ["SH=58"])

    def test_back_to_zero_sends_nothing(self):
        r = self.boot(60, steps=["tick", "set=0", "tick", "tick"])
        self.assertEqual(r["queue"], ["SH=60"])
        self.assertEqual(r["chosen"], "0")
        self.assertEqual(float(r["effCS"]), 62.0)          # SAT is back on its default ceiling

    def test_sat_disabled_sends_nothing(self):
        r = self.boot(60, steps=["sat=0", "tick"])
        self.assertEqual(r["queue"], [])

    # --- MsgID 49 bounds ---
    def test_bounds_clamp_upper(self):
        r = self.boot(75, bounds=raw(30, 55), steps=["tick"])
        self.assertEqual(r["queue"], ["SH=55"])
        self.assertEqual(float(r["effCS"]), 55.0)

    def test_bounds_clamp_lower(self):
        r = self.boot(25, bounds=raw(35, 70), steps=["tick"])
        self.assertEqual(r["queue"], ["SH=35"])

    def test_bounds_arriving_later_resend_the_clamped_value(self):
        r = self.boot(75, steps=["tick", "raw=%d" % raw(30, 55), "tick"])
        self.assertEqual(r["queue"], ["SH=75", "SH=55"])

    def test_invalid_bounds_fall_back_to_20_80(self):
        # upper below lower and upper above 100 are not valid: 20..80 applies
        for bad in (raw(70, 30), raw(30, 110)):
            r = self.boot(25, bounds=bad, steps=["tick"])
            self.assertEqual(r["queue"], ["SH=25"], bad)
        r = self.boot(0, bounds=raw(30, 55))               # the default 62 is cut into the boiler range
        self.assertEqual(float(r["effCS"]), 55.0)

    # --- underfloor never above 50 ---
    def test_underfloor_never_above_50(self):
        r = self.boot(70, system=FLOOR, steps=["tick"])
        self.assertEqual(r["queue"], ["SH=50"])
        self.assertEqual(float(r["effCS"]), 50.0)

    def test_underfloor_below_50_kept(self):
        r = self.boot(42, system=FLOOR, steps=["tick"])
        self.assertEqual(r["queue"], ["SH=42"])
        self.assertEqual(float(r["effCS"]), 42.0)

    # --- global SAT ceiling (settings.sat.fMaxSetpoint) shared by CS and SH= ---
    def test_global_ceiling_caps_default_not_chosen(self):
        r = self.boot(0, boiler=62, steps=["glob=60", "tick"])
        self.assertEqual(r["queue"], [])
        self.assertEqual(float(r["effCS"]), 60.0)

    def test_global_ceiling_does_not_cap_chosen(self):
        r = self.boot(70, boiler=70, steps=["glob=60", "tick"])
        self.assertEqual(r["queue"], ["SH=70"])
        self.assertEqual(float(r["effCS"]), 70.0)

    def test_not_chosen_global_out_of_range_falls_back_to_65(self):
        r = self.boot(0, system=RAD, boiler=80, steps=["glob=10"])
        self.assertEqual(float(r["effCS"]), 62.0)   # default 62 < 65; out-of-range global must not lower it

    # --- heat pump: default cap 40 while not chosen; a chosen value replaces it (entry 155) ---
    def test_heat_pump_chosen_55_is_the_cap_and_sh(self):
        r = self.boot(55, source=HP, steps=["tick"])
        self.assertEqual(r["queue"], ["SH=55"])
        self.assertEqual(float(r["effCS"]), 55.0)
        self.assertEqual(float(r["sysMax"]), 55.0)

    def test_heat_pump_chosen_55_underfloor_is_cut_to_50(self):
        r = self.boot(55, system=FLOOR, source=HP, steps=["tick"])
        self.assertEqual(r["queue"], ["SH=50"])
        self.assertEqual(float(r["effCS"]), 50.0)

    def test_heat_pump_chosen_below_40_is_the_cap(self):
        r = self.boot(35, source=HP, steps=["tick"])
        self.assertEqual(r["queue"], ["SH=35"])
        self.assertEqual(float(r["effCS"]), 35.0)

    def test_heat_pump_not_chosen_sends_nothing_cs_40(self):
        r = self.boot(0, source=HP, steps=["tick"])
        self.assertEqual(r["queue"], [])
        self.assertEqual(float(r["effCS"]), 40.0)
        self.assertEqual(float(r["sysMax"]), 40.0)

    def test_heat_pump_chosen_then_back_to_zero_caps_at_40_again(self):
        r = self.boot(55, source=HP, steps=["tick", "set=0", "tick"])
        self.assertEqual(r["queue"], ["SH=55"])
        self.assertEqual(float(r["effCS"]), 40.0)

    # --- LL-014 / TASK-1412.13: MsgID 57 is always sent without an ID6 gate, and the boiler's answer is observed (entries 100, 252) ---
    def test_sh_is_sent_without_any_msgid_6_check_and_with_no_bounds_reported(self):
        # no MsgID 49 (raw 0) and no MsgID 6 data at all: the value goes out, clamped to the 20..80 fallback
        r = self.boot(75, bounds=0, boiler=0, steps=["tick"])
        self.assertEqual(r["queue"], ["SH=75"])
        r = self.boot(90, bounds=0, boiler=0, steps=["tick"])
        self.assertEqual(r["queue"], ["SH=80"])          # radiator hard ceiling and the 20..80 fallback
        src = SAT_INO.read_text(encoding="utf-8")
        fn = src[src.index("static void satMaxTSetSendStep()"):]
        fn = fn[:fn.index("\n}\n")]
        self.assertNotRegex(fn, r"(?i)msgid ?6\b|MsgID6|SlaveConfig|RemoteParam|bSupports", "satMaxTSetSendStep gates SH= on MsgID 6 data")

    def test_boiler_answers_are_classified_write_ack_accepted_rejects_rejected(self):
        for ans, want in (("w", "1"), ("i", "2"), ("u", "3")):   # TASK-3003: Unknown-DataID is "unsupported" (3), Data-Invalid stays "rejected" (2)
            r = self.boot(60, steps=["tick", "ans=" + ans])
            self.assertEqual(r["verdict"], want, ans)
            self.assertEqual(r["queue"], ["SH=60"], "an answer never changes what SAT sends")

    def test_a_read_ack_or_a_gateway_answer_says_nothing(self):
        for ans in ("r", "l"):
            r = self.boot(60, steps=["tick", "ans=" + ans])
            self.assertEqual(r["verdict"], "0", ans)

    def test_rejected_sh_keeps_being_sent_by_the_normal_rules_and_reset_on_a_new_send(self):
        r = self.boot(60, steps=["tick", "ans=u", "tick", "tick"])
        self.assertEqual((r["verdict"], r["queue"]), ("3", ["SH=60"]))     # no stop, no per-tick resend either
        r = self.boot(60, steps=["tick", "ans=i", "tick", "tick"])
        self.assertEqual((r["verdict"], r["queue"]), ("2", ["SH=60"]))
        r = self.boot(60, steps=["tick", "ans=i", "set=55", "tick"])
        self.assertEqual((r["verdict"], r["queue"]), ("0", ["SH=60", "SH=55"]))   # a new SH= waits for its own answer
        r = self.boot(60, steps=["tick", "ans=i", "set=55", "tick", "ans=w"])
        self.assertEqual(r["verdict"], "1")

    def test_no_sh_sent_means_no_verdict_is_claimed_by_the_step(self):
        r = self.boot(0, steps=["tick"])
        self.assertEqual((r["verdict"], r["queue"]), ("0", []))

    def test_sh_rejected_topic_and_rest_value_show_unsupported_apart_from_rejected(self):
        # TASK-3003 (Robert 2026-11-26): a boiler that always answers Unknown-DataID to MsgID 57 is not a permanent SAT problem.
        # sat/sh_rejected is true only for Data-Invalid (2); REST sh_write names the third state "unsupported" (3).
        src = SAT_INO.read_text(encoding="utf-8")
        topic = re.search(r'publishIfChangedB\(F\("sat/sh_rejected"\),[^\n]*', src).group(0)
        self.assertRegex(topic, r"iShVerdict == 2")
        self.assertNotRegex(topic, r"iShVerdict (>=|!=|>) ")
        rest = re.search(r'je\.field\(F\("sh_write"\)[^\n]*', src).group(0)
        self.assertIn('"unsupported"', rest)
        self.assertRegex(rest, r"iShVerdict == 3")

    def test_core_hook_records_only_boiler_write_replies_of_msgid_57(self):
        core = CORE_INO.read_text(encoding="utf-8")
        i = core.index("satShVerdictForFrame(")
        hook = core[i - 400:i + 500]
        self.assertIn("OTdata.id == OT_MaxTSet", hook)
        self.assertIn("OTdata.masterslave == 1", hook)
        self.assertIn("OTdata.rsptype == OTGW_BOILER", hook)
        self.assertIn("OTdata.bLocalAnswer || OTdata.bReplayed", hook)
        self.assertIn("OTdata.type == OT_WRITE_ACK", hook)
        self.assertIn("OTdata.type == OT_DATA_INVALID", hook)
        self.assertIn("OTdata.type == OT_UNKNOWN_DATA_ID", hook)
        self.assertIn("state.sat.iShVerdict = (uint8_t)shVerdict", hook)

    # --- setter: 0 = not chosen, 1..19 is a typo ---
    def test_setter_rejects_typo_1_to_19_keeps_old(self):
        for v in ("1", "5", "19", "19.9", "0.5"):
            r = self.setter(v, "60")
            self.assertEqual(float(r["stored"]), 60.0, v)
            self.assertEqual(r["ok"], "0", v)

    def test_setter_accepts_zero_and_range(self):
        self.assertEqual(float(self.setter("0", "60")["stored"]), 0.0)
        self.assertEqual(float(self.setter("20", "0")["stored"]), 20.0)
        self.assertEqual(float(self.setter("55.5", "0")["stored"]), 55.5)

    def test_setter_cuts_above_80_and_ignores_garbage(self):
        self.assertEqual(float(self.setter("120", "0")["stored"]), 80.0)
        self.assertEqual(float(self.setter("nan", "60")["stored"]), 60.0)
        self.assertEqual(float(self.setter("-5", "60")["stored"]), 60.0)


if __name__ == "__main__":
    unittest.main()
