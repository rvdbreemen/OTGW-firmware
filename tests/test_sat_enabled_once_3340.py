#!/usr/bin/env python3
"""TASK-3340 AC4: "follow thermostat" switches on once by itself at the next SAT enable with a thermostat present.

Register entries 648 (Sergeant D, option A2), 652 (Robert, release 2.0.0), 653 (Robert, no rule that switches follow off) and
663 (Robert, option B: the one-shot is kept until a thermostat line was heard since boot).
A new stored flag SATenabledonce / settings.sat.bEnabledOnce is read and then set at every SAT enable (SAT off -> on by the
user). With the flag false and a thermostat present (state.otBus.bThermostatState, a thermostat frame in the last 30 s)
follow-thermostat goes on, also where it was stored off. A unit that keeps SAT on is untouched, a boot is no enable, and a unit
that first enables SAT without a thermostat is never switched (the flag is set at that enable too). Nothing here switches follow
off (entry 653).

The code under test is REAL, cut from the firmware sources: the SATenabled, SATfollowthermostat and SATenabledonce setter blocks
of updateSetting() and the three writer lines of writeSettings() (settingStuff.ino), satEnabledOnceDecide(),
satFollowAdoptPendingNext(), satFollowAdoptNow(), satFollowThermostatDecide() and the hook satOnThermostatSetpoint() with the
adoption (SATcontrol.ino). The host program plays the settings file: boot = fresh struct, then every stored key through the
setter with setup incomplete; flush = the writer lines. A host build cannot boot LittleFS or run the web UI: the bench covers
the real file, the web UI save and the thermostat predicate on the units.

The automatic switch-on also adopts the next thermostat setpoint at once, replacing the user's SAT target and an active preset
(register entry 660, Robert, which settles point 5 of entry 648). The adoption cases pin it; there is no toggle.

A real enable before the first thermostat line since boot (state.otBus.tThermostatLastSeen == 0: the boot window, or a Classic PIC
that reports no raw T lines) decides nothing and does not spend the flag: the next enable decides (option B, chosen by Robert,
register entry 663). Option B also keeps the flag free for a unit that never hears a thermostat (an OTGW32 without one, a Classic
that stays in PS=1) and so narrows the last sentence of entry 648 A2. A thermostat that was heard and has been silent for 30 s
counts as "no thermostat" and spends the flag (entry 648, A2). Tokens: thermo1 = present, thermo0 = heard earlier and silent
now, thermoNever = no thermostat line since boot.

Mutants are built from the same real text with one change each and must be caught by at least one case: no flag check, flag
not set when there is no thermostat, no thermostat check, flag not persisted, override at the boot parse, override during a
settings.ini reload after setup, the boot window spends the flag, a repeated off counts as an enable, follow switched off at an
enable without a thermostat, the narration not cleared by a disable.

Old-vs-fix: OTGW_SETTINGSTUFF_INO / OTGW_SAT_INO / OTGW_SATTYPES_H point at another copy (git show origin/dev:...). On the code
before this change the switch cases fail (no override, no flag). The cases that expect "never switched" (no thermostat, SAT
kept on, boot parse, reload, flag already set) pass trivially there: nothing ever switches on that code.

Run: python tests/test_sat_enabled_once_3340.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FW = REPO / "src" / "OTGW-firmware"
SS = Path(os.environ.get("OTGW_SETTINGSTUFF_INO", FW / "settingStuff.ino"))
SAT = Path(os.environ.get("OTGW_SAT_INO", FW / "SATcontrol.ino"))
TYPES = Path(os.environ.get("OTGW_SATTYPES_H", FW / "SATtypes.h"))


def read(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def lines_with(src, pattern):
    return "\n".join(line for line in src.split("\n") if re.search(pattern, line))


STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <utility>
#ifdef _MSC_VER
#define strcasecmp_P _stricmp
#define strcasecmp _stricmp
#else
#include <strings.h>
#define strcasecmp_P strcasecmp
#endif
#define F(x) x
#define PSTR(x) x
#define SATDebugTln(x) ((void)0)
#define SATDebugTf(...) ((void)0)
#define DebugTln(x) ((void)0)
#define DebugTf(...) ((void)0)
#define CBOOLEAN(x) ((x)?"true":"false")
#define EVALBOOLEAN(x) (strcasecmp(x,"true")==0||strcasecmp(x,"on")==0||strcasecmp(x,"1")==0)
#define snprintf_P snprintf
static void satNarrate_P(const char*) {}
static void satNarratef_P(const char*, ...) {}
static bool _sat_followNarrPending = false;
static bool _sat_narrAtMax = false;
static bool _sat_narrCold = false;
static bool _sat_bootBoilerLogged = false;
static bool _sat_bootOutsideLogged = false;
enum SATPreset : uint8_t { SAT_PRESET_NONE = 0, SAT_PRESET_AWAY, SAT_PRESET_ECO, SAT_PRESET_COMFORT, SAT_PRESET_SLEEP,
                           SAT_PRESET_ACTIVITY, SAT_PRESET_HOME };   // the order of SATtypes.h
static const float SAT_TARGET_CHANGE_MIN_C = 0.0495f;               // SATtypes.h
struct SatSettings { bool bEnabled=false, bFollowThermostat=false, bPushSetpoint=false, bEnabledOnce=false; float fTargetTemp=21.0f; uint8_t iStopReason=0;
                     float fPresetComfort=22.5f, fPresetEco=18.5f, fPresetAway=15.5f, fPresetSleep=17.5f, fPresetActivity=14.5f, fPresetHome=24.5f; };
struct Settings { SatSettings sat; };
struct MqttState { bool bConnected=false; };
struct SatState { float fLastSentTC=0.0f, fThermostatTrSet=0.0f, fThermostatTrSetCand=0.0f, fPreCustomTemp=0.0f; uint32_t iTCPushMs=0;
                  bool bPushRefused=false, bTCAccountedValid=false; bool bFollowAdoptPending=false, bFollowAutoNarrPending=false, bFallbackSuppressed=false;
                  bool bThermostatTrSetValid=false, bThermostatTrSetCandValid=false;
                  SATPreset eActivePreset=SAT_PRESET_NONE;
                  float fPreWindowTarget=0.0f, fPreActivityTemp=0.0f; uint32_t iWindowOpenSinceMs=0; uint8_t iPreWindowPreset=0; };
struct OtBus { bool bThermostatState=false; long tThermostatLastSeen=0; };   // 0 = no thermostat line since boot (OTGW-Core.ino)
struct State { SatState sat; MqttState mqtt; OtBus otBus; bool bSetupComplete=true; };
static Settings settings; static State state;
static uint32_t millis() { return 0; }
static bool otOverrideOnThermostatSetpoint(float) { return false; }
static bool satIsEnabled() { return settings.sat.bEnabled; }
static int g_syncCalls = 0, g_adopt = 0, g_ctrlReset = 0, g_rt = -1;
static void dtostrf(float v, int, int prec, char* out) { snprintf(out, 12, "%.*f", prec, v); }
static void sendMQTTData(const char*, const char*, bool) { }
static void satResetControlStateIfTargetChanged(float) { g_ctrlReset++; }
void satPresetClearForUserTarget();
static void satSyncPresetTopic(SATPreset) { g_syncCalls++; }
static void satTCNoteAdopted(float) { }
static uint8_t _sat_tcAgain = 0; static int16_t _sat_tcOwn = 0; static bool _sat_tcPushed = false;   // TASK-3777: used in satOnThermostatSetpoint()
// settingStuff.ino statics and the helpers the SATenabled setter calls
static bool g_sawSatFollowKey = false;
static bool g_loadingSettingsFile = false;
static void satClimateBridgeForce() {}
static void satPushHoldAtSwitchOn() { state.sat.bFollowAdoptPending = true; }   // TASK-3900: this part of the real one; the setter decides it anew at its end
static void satConfirmStartPeriod() {}   // ADR-439: the confirmation timeout is off here
static void satDisable() {}
static void satClearSafetyTrip() {}
static void satResetControlState() {}
typedef std::vector<std::pair<std::string, std::string>> File;
static void writeJsonBoolKV(File& f, const char* k, bool v) { f.push_back({k, v ? "true" : "false"}); }
static void updateSetting(const char* field, const char* newValue);   // the real adoption calls it before the harness defines it
"""

FUNCS = (
    ("satGetPresetName", r"^static const char\* satGetPresetName\(.*?^\}\s*$"),
    ("satUserTargetTemp", r"^float satUserTargetTemp\(\).*?^\}\s*$"),
    ("satPresetStateFormat", r"^static size_t satPresetStateFormat\(.*?^\}\s*$"),
    ("satPresetTempOrZero", r"^static float satPresetTempOrZero\([^\n]*$"),
    ("satPresetStateApply", r"^static bool satPresetStateApply\(.*?^\}\s*$"),
    ("satPresetClearForUserTarget", r"^void satPresetClearForUserTarget\(\).*?^\}\s*$"),
    ("satPresetForValue", r"^static SATPreset satPresetForValue\(.*?^\}\s*$"),
    ("satHandlePreset", r"^void satHandlePreset\(.*?^\}\s*$"),
    ("satHandleTargetTemp", r"^bool satHandleTargetTemp\(.*?^\}\s*$"),
    ("satPushRefusedDecide", r"^static bool satPushRefusedDecide\(.*?^\}\s*$"),
    ("satFollowThermostatDecide", r"^static bool satFollowThermostatDecide\(.*?^\}\s*$"),
    ("satFollowAdoptPendingNext", r"^bool satFollowAdoptPendingNext\(.*?^\}\s*$"),
    ("satFollowAdoptNow", r"^static bool satFollowAdoptNow\(.*?^\}\s*$"),
    ("satEnabledOnceDecide", r"^bool satEnabledOnceDecide\(.*?^\}\s*$"),
    ("satAdoptThermostatSetpoint", r"^static void satAdoptThermostatSetpoint\(.*?^\}\s*$"),
    ("satOnThermostatSetpoint", r"^void satOnThermostatSetpoint\(.*?^\}\s*$"),
)
OLD_STUBS = {
    "satEnabledOnceDecide": "bool satEnabledOnceDecide(bool, bool, bool, bool, bool, bool, bool&) { return false; }   // before AC4: no automatic switch-on",
    "satFollowAdoptPendingNext": "bool satFollowAdoptPendingNext(bool, bool, bool, bool, bool, bool) { return false; }",
}


def sat_functions(src, mutate):
    out = []
    for name, rx in FUNCS:
        m = re.search(rx, src, re.S | re.M)
        if m:
            text = m.group(0)
            for old, new in mutate.get(name, ()):
                assert old in text, "mutation anchor not found in %s: %r" % (name, old)
                text = text.replace(old, new)
            out.append(text)
        elif name in OLD_STUBS:
            out.append(OLD_STUBS[name])
        elif name == "satOnThermostatSetpoint":
            out.append("void satOnThermostatSetpoint(float) { }")
    return "\n\n".join(out)


def setter_block(ss, name):
    """The `else if (... "<name>") == 0) { ... }` block of updateSetting(): from its first line to the closing brace at two
    spaces of indent, which the next `else if` line follows."""
    m = re.search(r'^  else if \(strcasecmp_P\(field, PSTR\("%s"\)\) == 0\) \{\n.*?^  \}[^\n]*\n(?=  else if \()' % name, ss, re.S | re.M)
    return m.group(0) if m else ""


MAIN = r"""
static File g_file;
static void applyPairs(const std::vector<std::pair<std::string, std::string>>& kv, bool setupComplete) {
  state.bSetupComplete = setupComplete; g_loadingSettingsFile = true;
  for (auto& p : kv) updateSetting(p.first.c_str(), p.second.c_str());
  g_loadingSettingsFile = false; state.bSetupComplete = true;
}
static std::vector<std::pair<std::string, std::string>> parsePairs(const char* spec) {
  std::vector<std::pair<std::string, std::string>> out; std::string s = spec; size_t pos = 0;
  while (pos < s.size()) {
    size_t e = s.find(';', pos); if (e == std::string::npos) e = s.size();
    std::string kv = s.substr(pos, e - pos); size_t q = kv.find('=');
    if (q != std::string::npos) out.push_back({kv.substr(0, q), kv.substr(q + 1)});
    pos = e + 1;
  }
  return out;
}
static void freshBoot() { const OtBus bus = state.otBus; settings = Settings(); state = State(); state.otBus = bus; }
// usage: t.exe enabled follow once preset target  tokens...
//   thermo1|thermo0|thermoNever  set:Field=value  boot:K=V;K=V  reload:K=V;K=V  write  reboot  <number> = a thermostat MsgID 16 setpoint frame
int main(int argc, char** argv) {
  if (argc < 6) return 2;
  settings.sat.bEnabled = atoi(argv[1]) != 0;
  settings.sat.bFollowThermostat = atoi(argv[2]) != 0;
  settings.sat.bEnabledOnce = atoi(argv[3]) != 0;
  state.sat.eActivePreset = (SATPreset)atoi(argv[4]);
  settings.sat.fTargetTemp = (float)atof(argv[5]);
  for (int i = 6; i < argc; i++) {
    std::string t = argv[i];
    if (t == "thermo1") { state.otBus.bThermostatState = true; state.otBus.tThermostatLastSeen = 1; continue; }       // present
    if (t == "thermo0") { state.otBus.bThermostatState = false; state.otBus.tThermostatLastSeen = 1; continue; }      // heard earlier, silent now
    if (t == "thermoNever") { state.otBus.bThermostatState = false; state.otBus.tThermostatLastSeen = 0; continue; }  // no line since boot
    if (t.rfind("set:", 0) == 0) { size_t q = t.find('='); updateSetting(t.substr(4, q - 4).c_str(), t.substr(q + 1).c_str()); continue; }
    if (t.rfind("boot:", 0) == 0) { freshBoot(); applyPairs(parsePairs(t.c_str() + 5), false); continue; }
    if (t.rfind("reload:", 0) == 0) { applyPairs(parsePairs(t.c_str() + 7), true); continue; }
    if (t.rfind("early:", 0) == 0) {   // a setter call before setup is complete that is no settings.ini parse
      state.bSetupComplete = false; for (auto& p : parsePairs(t.c_str() + 6)) updateSetting(p.first.c_str(), p.second.c_str()); state.bSetupComplete = true; continue;
    }
    if (t == "write") { g_file.clear(); writeSettings(g_file); continue; }
    if (t == "reboot") { freshBoot(); applyPairs(g_file, false); continue; }
    satOnThermostatSetpoint((float)atof(t.c_str()));
  }
  printf("enabled=%d follow=%d once=%d pending=%d target=%.1f preset=%d adopted=%d narr=%d\n",
         (int)settings.sat.bEnabled, (int)settings.sat.bFollowThermostat, (int)settings.sat.bEnabledOnce,
         (int)state.sat.bFollowAdoptPending, settings.sat.fTargetTemp, (int)state.sat.eActivePreset, g_adopt,
         (int)state.sat.bFollowAutoNarrPending);
  return 0;
}
"""


def build_source(mutate=None):
    """The host program: stubs + the real SAT functions + the real setter blocks and writer lines. `mutate` maps a piece
    ("decide", "setters", "writers") to a list of (old, new) replacements, each anchored in the real text."""
    mutate = mutate or {}
    ss, sat = read(SS), read(SAT)
    kconst = lines_with(ss, r"kSatEnabledOnceAdopts\s*=")   # only in the code from before entry 660 was applied (old-vs-fix runs); none in the fix
    funcs = sat_functions(sat, {"satEnabledOnceDecide": mutate.get("decide", ())})
    setters = "".join(setter_block(ss, n) for n in ("SATenabled", "SATfollowthermostat")) + \
        lines_with(ss, r'PSTR\("SATenabledonce"\)\)\s*==\s*0\)') + "\n"
    writers = lines_with(ss, r'writeJsonBoolKV\(file, F\("SAT(enabled|followthermostat|enabledonce)"\)')
    for piece, text in (("setters", setters), ("writers", writers)):
        for old, new in mutate.get(piece, ()):
            assert old in text, "mutation anchor not found in %s: %r" % (piece, old)
            if piece == "setters":
                setters = setters.replace(old, new)
            else:
                writers = writers.replace(old, new)
    assert "SATenabled" in setters and "SATfollowthermostat" in setters, "setter blocks not found"
    assert 'F("SATenabled")' in writers and 'F("SATfollowthermostat")' in writers, "writer lines not found"
    upd = "static void updateSetting(const char* field, const char* newValue) {\n  if (false) {}\n" + setters + \
        '  else if (!strcmp(field, "SATtargettemp")) {\n' \
        "    const float before = settings.sat.fTargetTemp; float v = (float)atof(newValue); settings.sat.fTargetTemp = v < 5 ? 5 : (v > 30 ? 30 : v); g_adopt++;\n" \
        "    if (fabsf(settings.sat.fTargetTemp - before) >= SAT_TARGET_CHANGE_MIN_C) satPresetClearForUserTarget();\n  }\n}\n"
    wr = "static void writeSettings(File& file) {\n" + writers + "\n}\n"
    return STUBS + kconst + "\n" + funcs + "\n" + upd + wr + MAIN


# case name -> (initial args (enabled, follow, once, preset, target), tokens, expected subset of the output)
CASES = {
    "first_enable_with_thermostat_switches_follow_on": ((0, 0, 0, 0, 21.0), ("thermo1", "set:SATenabled=true"),
                                                        dict(enabled=1, follow=1, once=1, pending=1, narr=1)),
    "first_enable_then_thermostat_frame_adopts_the_setpoint": ((0, 0, 0, 0, 21.0), ("thermo1", "set:SATenabled=true", "22.0"),
                                                               dict(follow=1, once=1, target=22.0, adopted=1)),
    "adoption_replaces_target_and_clears_an_active_preset": ((0, 0, 0, 3, 22.5), ("thermo1", "set:SATenabled=true", "19.0"),
                                                             dict(follow=1, target=19.0, preset=0, adopted=1)),
    "first_enable_without_thermostat_sets_the_flag_only": ((0, 0, 0, 0, 21.0), ("thermo0", "set:SATenabled=true"),
                                                           dict(enabled=1, follow=0, once=1, pending=0, narr=0)),
    "no_thermostat_first_enable_never_switches_a_later_one": ((0, 0, 0, 0, 21.0),
                                                              ("thermo0", "set:SATenabled=true", "set:SATenabled=false", "thermo1", "set:SATenabled=true"),
                                                              dict(enabled=1, follow=0, once=1, pending=0, narr=0)),
    "flag_set_keeps_a_deliberate_off": ((0, 0, 0, 0, 21.0),
                                        ("thermo1", "set:SATenabled=true", "set:SATfollowthermostat=false", "set:SATenabled=false", "set:SATenabled=true"),
                                        dict(enabled=1, follow=0, once=1, pending=0)),
    "stored_flag_true_keeps_follow_off_at_enable": ((0, 0, 1, 0, 21.0), ("thermo1", "set:SATenabled=true"),
                                                    dict(enabled=1, follow=0, once=1, pending=0, narr=0)),
    "sat_kept_on_is_untouched_by_a_repeated_enable": ((1, 0, 0, 0, 21.0), ("thermo1", "set:SATenabled=true"),
                                                      dict(enabled=1, follow=0, once=0, pending=0, narr=0)),
    "a_repeated_enable_after_the_switch_changes_nothing": ((0, 0, 0, 0, 21.0), ("thermo1", "set:SATenabled=true", "set:SATenabled=true"),
                                                           dict(follow=1, once=1, pending=1)),
    "boot_parse_of_enabled_true_does_nothing": ((0, 0, 0, 0, 21.0), ("thermo1", "boot:SATenabled=true"),
                                                dict(enabled=1, follow=0, once=0, pending=0, narr=0)),
    "settings_reload_after_setup_does_nothing": ((0, 0, 0, 0, 21.0), ("thermo1", "reload:SATenabled=true"),
                                                 dict(enabled=1, follow=0, once=0, pending=0, narr=0)),
    "enable_before_setup_complete_does_nothing": ((0, 0, 0, 0, 21.0), ("thermo1", "early:SATenabled=true"),
                                                  dict(enabled=1, follow=0, once=0, pending=0, narr=0)),
    "a_file_without_the_key_reads_false": ((0, 0, 1, 0, 21.0), ("boot:SATenabled=false;SATfollowthermostat=false",),
                                           dict(once=0)),
    "follow_already_on_still_arms_the_adoption_and_sets_the_flag": ((0, 1, 0, 0, 21.0), ("thermo1", "set:SATenabled=true"),
                                                                    dict(follow=1, once=1, pending=1, narr=0)),
    # entry 653: no rule switches follow off, also not at an enable without a thermostat
    "follow_stays_on_at_an_enable_without_a_thermostat": ((0, 1, 0, 0, 21.0), ("thermo0", "set:SATenabled=true"),
                                                          dict(enabled=1, follow=1, once=1, narr=0)),
    "follow_stays_on_at_an_enable_with_the_flag_set_and_no_thermostat": ((0, 1, 1, 0, 21.0), ("thermo0", "set:SATenabled=true"),
                                                                         dict(enabled=1, follow=1, once=1, narr=0)),
    # a repeated "off" (MQTT sat/enabled, Home Assistant climate off, REST) is no enable and spends nothing
    "a_repeated_off_changes_nothing": ((0, 0, 0, 0, 21.0), ("thermo1", "set:SATenabled=false"),
                                       dict(enabled=0, follow=0, once=0, pending=0, narr=0)),
    # a disable ends a narration the loop task has not drained yet; the switch itself stays
    "a_disable_clears_the_narration_that_is_still_pending": ((0, 0, 0, 0, 21.0),
                                                             ("thermo1", "set:SATenabled=true", "set:SATenabled=false"),
                                                             dict(enabled=0, follow=1, once=1, pending=0, narr=0)),
    # the boot window and a Classic PIC without raw T lines: nothing decided, the flag stays free for the next enable
    "boot_window_enable_does_not_spend_the_flag": ((0, 0, 0, 0, 21.0), ("thermoNever", "set:SATenabled=true"),
                                                   dict(enabled=1, follow=0, once=0, pending=0, narr=0)),
    "boot_window_then_the_next_enable_decides": ((0, 0, 0, 0, 21.0),
                                                 ("thermoNever", "set:SATenabled=true", "set:SATenabled=false", "thermo1", "set:SATenabled=true"),
                                                 dict(enabled=1, follow=1, once=1, pending=1, narr=1)),
    "the_flag_survives_a_write_and_a_reboot": ((0, 0, 0, 0, 21.0),
                                               ("thermo1", "set:SATenabled=true", "set:SATfollowthermostat=false", "set:SATenabled=false",
                                                "write", "reboot", "thermo1", "set:SATenabled=true"),
                                               dict(enabled=1, follow=0, once=1, pending=0)),
}
MUTANTS = {
    "no_flag_check": dict(decide=[("!enabledOnce &&", "")]),
    "flag_not_set_without_a_thermostat": dict(decide=[("enabledOnce = true;", "if (thermostatPresent) enabledOnce = true;")]),
    "no_thermostat_check": dict(decide=[("&& thermostatPresent", "")]),
    "flag_not_persisted": dict(writers=[('writeJsonBoolKV(file, F("SATenabledonce"), settings.sat.bEnabledOnce);', "")]),
    "override_at_the_boot_parse": dict(decide=[("satWas || !satNow || !setupComplete || loadingFile", "satWas || !satNow")]),
    "override_before_setup_complete": dict(decide=[("!setupComplete ||", "")]),
    "override_during_a_settings_reload": dict(decide=[("|| loadingFile", "")]),
    "boot_window_spends_the_flag": dict(decide=[("if (!thermostatSeen) return false;", "")]),
    "a_repeated_off_counts_as_an_enable": dict(decide=[("!satNow || ", "")]),
    "follow_switched_off_at_an_enable_without_a_thermostat": dict(setters=[
        ("if (autoFollow) { settings.sat.bFollowThermostat = true; state.sat.bFollowAutoNarrPending = true; }",
         "if (autoFollow) { settings.sat.bFollowThermostat = true; state.sat.bFollowAutoNarrPending = true; }"
         " else if (!wasEnabled && settings.sat.bEnabled && state.bSetupComplete && !state.otBus.bThermostatState) settings.sat.bFollowThermostat = false;")]),
    "narration_survives_a_disable": dict(setters=[("if (!settings.sat.bEnabled) state.sat.bFollowAutoNarrPending = false;", "")]),
}

_tmp = None
_exes = {}


def compile_source(tag, **kw):
    cpp = _tmp / ("%s.cpp" % tag)
    cpp.write_text(build_source(**kw), encoding="utf-8")
    exe = compile_cpp(cpp, _tmp / ("%s.exe" % tag if os.name == "nt" else tag))
    return exe


def setUpModule():
    global _tmp
    _tmp = Path(tempfile.mkdtemp(prefix="sat_once_"))
    exe = compile_source("default")
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    _exes["default"] = exe


def tearDownModule():
    if _tmp:
        shutil.rmtree(_tmp, ignore_errors=True)


def run(exe, init, tokens):
    argv = [str(exe)] + [str(x) for x in init] + list(tokens)
    out = subprocess.run(argv, capture_output=True, text=True, check=True).stdout
    return dict(kv.split("=") for kv in out.split())


def mismatches(exe, cases):
    bad = {}
    for name, (init, tokens, want) in cases.items():
        got = run(exe, init, tokens)
        diff = {k: (str(v), got.get(k)) for k, v in want.items()
                if (float(got[k]) != float(v) if k in ("target",) else int(got[k]) != int(v))}
        if diff:
            bad[name] = diff
    return bad


class SatEnabledOnce(unittest.TestCase):
    def check_case(self, name):
        init, tokens, want = CASES[name]
        got = run(_exes["default"], init, tokens)
        for k, v in want.items():
            if k == "target":
                self.assertAlmostEqual(float(got[k]), float(v), places=1, msg="%s: %s" % (name, got))
            else:
                self.assertEqual(int(got[k]), int(v), msg="%s: %s %s" % (name, k, got))

    # --- the cases of entry 648 (A2) -------------------------------------------------
    def test_first_enable_with_thermostat_switches_follow_on(self):
        self.check_case("first_enable_with_thermostat_switches_follow_on")

    def test_first_enable_then_thermostat_frame_adopts_the_setpoint(self):
        self.check_case("first_enable_then_thermostat_frame_adopts_the_setpoint")

    def test_adoption_replaces_target_and_clears_an_active_preset(self):
        self.check_case("adoption_replaces_target_and_clears_an_active_preset")

    def test_first_enable_without_thermostat_sets_the_flag_only(self):
        self.check_case("first_enable_without_thermostat_sets_the_flag_only")

    def test_no_thermostat_first_enable_never_switches_a_later_one(self):
        self.check_case("no_thermostat_first_enable_never_switches_a_later_one")

    def test_flag_set_keeps_a_deliberate_off(self):
        self.check_case("flag_set_keeps_a_deliberate_off")

    def test_stored_flag_true_keeps_follow_off_at_enable(self):
        self.check_case("stored_flag_true_keeps_follow_off_at_enable")

    def test_sat_kept_on_is_untouched_by_a_repeated_enable(self):
        self.check_case("sat_kept_on_is_untouched_by_a_repeated_enable")

    def test_a_repeated_enable_after_the_switch_changes_nothing(self):
        self.check_case("a_repeated_enable_after_the_switch_changes_nothing")

    def test_enable_before_setup_complete_does_nothing(self):
        self.check_case("enable_before_setup_complete_does_nothing")

    def test_boot_parse_of_enabled_true_does_nothing(self):
        self.check_case("boot_parse_of_enabled_true_does_nothing")

    def test_settings_reload_after_setup_does_nothing(self):
        self.check_case("settings_reload_after_setup_does_nothing")

    def test_a_file_without_the_key_reads_false(self):
        self.check_case("a_file_without_the_key_reads_false")

    def test_follow_already_on_still_arms_the_adoption_and_sets_the_flag(self):
        self.check_case("follow_already_on_still_arms_the_adoption_and_sets_the_flag")

    def test_the_flag_survives_a_write_and_a_reboot(self):
        self.check_case("the_flag_survives_a_write_and_a_reboot")

    # --- entry 653, repeated off, disable, boot window (architect review 2026-12-12) -------------------
    def test_follow_stays_on_at_an_enable_without_a_thermostat(self):
        self.check_case("follow_stays_on_at_an_enable_without_a_thermostat")
        self.check_case("follow_stays_on_at_an_enable_with_the_flag_set_and_no_thermostat")

    def test_a_repeated_off_changes_nothing(self):
        self.check_case("a_repeated_off_changes_nothing")

    def test_a_disable_clears_the_narration_that_is_still_pending(self):
        self.check_case("a_disable_clears_the_narration_that_is_still_pending")

    def test_boot_window_enable_does_not_spend_the_flag(self):
        self.check_case("boot_window_enable_does_not_spend_the_flag")

    def test_boot_window_then_the_next_enable_decides(self):
        self.check_case("boot_window_then_the_next_enable_decides")

    def test_a_deferred_enable_is_logged_for_the_bench(self):
        blk = setter_block(read(SS), "SATenabled")
        self.assertRegex(blk, r"tThermostatLastSeen == 0\)\s*DebugTf\(PSTR\(\"SAT enabled-once: no thermostat line since boot")

    # --- decided by entry 660 (adopt at once) ------------------------------------------------------------
    def test_entry660_the_automatic_switch_on_adopts_at_once(self):
        # the next thermostat frame replaces the target (also pinned by the two adoption cases above)
        init, tokens, want = CASES["first_enable_then_thermostat_frame_adopts_the_setpoint"]
        got = run(_exes["default"], init, tokens)
        self.assertEqual((got["pending"], got["adopted"], got["target"]), ("0", "1", "22.0"))   # spent by the frame

    # --- mutants: each one change of the real text, at least one case must catch it ------------------
    def test_mutants_are_caught(self):
        if "satEnabledOnceDecide" not in read(SAT):
            self.fail("satEnabledOnceDecide is not in SATcontrol.ino")
        for name, mut in MUTANTS.items():
            with self.subTest(mutant=name):
                exe = compile_source("mutant_" + name, mutate=mut)
                self.assertTrue(mismatches(exe, CASES), "mutant %s was not caught by any case" % name)

    # --- source-level checks (what a host build cannot reach) ---------------------------------------
    def test_the_flag_is_declared_with_default_false(self):
        self.assertRegex(read(TYPES), r"bool\s+bEnabledOnce\s*=\s*false\s*;")
        self.assertRegex(read(TYPES), r"bool\s+bFollowAutoNarrPending\s*=\s*false\s*;")

    def test_the_override_runs_before_the_adoption_is_armed(self):
        blk = setter_block(read(SS), "SATenabled")
        a, b = blk.find("satEnabledOnceDecide("), blk.find("satFollowAdoptPendingNext(")
        self.assertTrue(0 <= a < b, "the override must come first: it sets follow, then the arming call sees follow on")

    def test_the_flag_is_an_internal_marker_not_a_rest_mqtt_or_ui_key(self):
        for f in ("restAPI.ino", "MQTTstuff.ino", "MQTTHaDiscovery.cpp", "settingsHelp.h", "data/v2.js"):
            self.assertNotRegex(read(FW / f).lower(), r"satenabledonce|enabled_once", f)

    def test_the_user_is_told_on_the_loop_task(self):
        sat = read(SAT)
        self.assertRegex(sat, r"if \(state\.sat\.bFollowAutoNarrPending\) \{[^}]*bFollowAutoNarrPending = false;[^}]*satNarrate")
        # the line says "once", and names the SAT start it happens at; an upgraded unit gets it at its next enable, not at a first start
        self.assertIn("Follow thermostat switched on once: a thermostat is connected at this SAT start", sat)
        self.assertNotIn("at the first SAT start", sat)


if __name__ == "__main__":
    unittest.main()
