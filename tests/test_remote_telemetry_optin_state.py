#!/usr/bin/env python3
"""TASK-3092 (ADR-299): the stored opt-in state and what changes it.

Compiles the REAL blocks of src/OTGW-firmware/RemoteTelemetryDevice.h between "optin state begin/end" and "optin apply
begin/end" (the request, the apply, the ask, the release id) and the real askNow() block of RemoteTelemetryPolicy.h, against
a Preferences stub that keeps its keys in a file, so a reboot and a new release can be played for real: the program is
built twice, once as release 2.0.0-beta.433 and once as 2.0.0-beta.434 (the _VERSION_PRERELEASE macro), and both read the
same NVS file.

  S1  never set: ask is true on a board with PSRAM, false without
  S2  a No in the dialog (source prompt): optin off, offsrc 1, no release stored, never asked again, also in a new release
  S3  a switch-off in Settings (source settings): offsrc 2 and offrel = the running release; asked again in a new release
      and after a reboot into it, not in the same release, and again not once the user answered Yes
  S4  a Yes clears offsrc and offrel and starts the upload; a second Yes does nothing
  S5  a write that does not change the state does nothing: a final No of the dialog stays final when Settings later posts
      remotetelemetry=false again
  S6  an ON write on a board without PSRAM is ignored (the state stays as it was, the upload is not started)
Red on the code before TASK-3092: the blocks do not exist. Mutants, each must turn a scenario red: the no-change guard
removed, the PSRAM guard removed, the release not stored, a prompt answer stored as a Settings switch-off, a Yes that
keeps the old offsrc.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = HERE.parent / "src" / "OTGW-firmware"
DEVICE_H = Path(os.environ.get("OTGW_DEVICE_H") or SRC / "RemoteTelemetryDevice.h")
POLICY_H = SRC / "RemoteTelemetryPolicy.h"

PRELUDE = r"""
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <map>
#include <string>
#include <iostream>
#include <fstream>
#include <sstream>
#define _SEMVER_CORE "2.0.0"
#define _VERSION_PRERELEASE @PRE@
static size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
static bool g_psram = true, g_started = false, g_stopped = false;
static bool platformHasPsram() { return g_psram; }
static void remoteTelemetryStart() { g_started = true; }
static void remoteTelemetryStop() { g_stopped = true; }
static std::map<std::string, std::string> g_nvs;
static std::string g_path;
static void nvsSave() { std::ofstream f(g_path); for (auto &kv : g_nvs) f << kv.first << "\t" << kv.second << "\n"; }
static void nvsLoad() { g_nvs.clear(); std::ifstream f(g_path); std::string l; while (std::getline(f, l)) { auto t = l.find('\t'); if (t != std::string::npos) g_nvs[l.substr(0, t)] = l.substr(t + 1); } }
struct Preferences {
  bool begin(const char *, bool) { return true; }
  void end() {}
  bool isKey(const char *k) { return g_nvs.count(k) > 0; }
  uint8_t getUChar(const char *k, uint8_t d) { auto it = g_nvs.find(k); return it == g_nvs.end() ? d : (uint8_t)atoi(it->second.c_str()); }
  size_t putUChar(const char *k, uint8_t v) { g_nvs[k] = std::to_string((int)v); nvsSave(); return 1; }
  size_t getString(const char *k, char *buf, size_t max) { auto it = g_nvs.find(k); if (it == g_nvs.end() || it->second.size() + 1 > max) return 0; memcpy(buf, it->second.c_str(), it->second.size() + 1); return it->second.size() + 1; }
  size_t putString(const char *k, const char *v) { g_nvs[k] = v; nvsSave(); return strlen(v); }
};
namespace rtel {
@POLICY@
}
"""

MAIN = r"""
int main(int argc, char **argv) {
  g_path = argv[1]; nvsLoad();
  std::string cmd;
  while (std::getline(std::cin, cmd)) {
    std::istringstream is(cmd); std::string w, a, b; is >> w >> a >> b;
    if (w == "boot") { remoteTelemetryOptInCache = -1; remoteTelemetryOffSrc = 0; remoteTelemetryOffRel[0] = 0; remoteTelemetryOptInPending = -1; nvsLoad(); g_started = g_stopped = false; }
    else if (w == "psram") g_psram = (a == "1");
    else if (w == "post") remoteTelemetryRequestOptIn(a == "on", b == "prompt" ? 1 : 2);
    else if (w == "loop") remoteTelemetryApplyPendingOptIn();
    else if (w == "ask") printf("ask %d\n", (int)remoteTelemetryAsk());
    else if (w == "state") { unsigned oi = remoteTelemetryOptIn(); printf("state optin %u offsrc %u offrel '%s' started %d stopped %d\n", oi, (unsigned)remoteTelemetryOffSrc, remoteTelemetryOffRel, (int)g_started, (int)g_stopped); }
  }
  return 0;
}
"""


def cut(path, begin, end):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    a, b = text.find(begin), text.find(end)
    return None if a < 0 or b < 0 else text[a:b]


def blocks():
    state = cut(DEVICE_H, "// ---- optin state begin", "// ---- optin state end")
    apply_ = cut(DEVICE_H, "// ---- optin apply begin", "// ---- optin apply end")
    pol = cut(POLICY_H, "// ---- askNow begin", "// ---- askNow end ----")
    return (state, apply_, pol) if state and apply_ and pol else None


def build(code_state, code_apply, pol, pre, tag):
    src = (PRELUDE.replace("@PRE@", pre).replace("@POLICY@", pol) + code_state + "\n" + code_apply + MAIN)
    tmp = tempfile.mkdtemp(prefix="optin_")
    cpp = Path(tmp) / f"{tag}.cpp"
    cpp.write_text(src, encoding="utf-8")
    return compile_cpp(cpp, Path(tmp) / (f"{tag}.exe" if os.name == "nt" else tag))


def play(exe_by_release, script):
    """script: list of (release, [commands]); every group runs in the binary of that release on the shared NVS file."""
    nvs = Path(tempfile.mkdtemp(prefix="nvs_")) / "nvs.txt"
    out = []
    for rel, cmds in script:
        r = subprocess.run([str(exe_by_release[rel]), str(nvs)], input="\n".join(cmds) + "\n", capture_output=True, text=True, check=True)
        out += r.stdout.splitlines()
    return out


A, B = "beta.433", "beta.434"


class OptInState(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bl = blocks()
        cls.exe = None
        if cls.bl:
            ea, eb = build(*cls.bl, A, "relA"), build(*cls.bl, B, "relB")
            if ea and eb:
                cls.exe = {A: ea, B: eb}

    def need(self):
        self.assertIsNotNone(self.bl, "RemoteTelemetryDevice.h has no optin state/apply blocks")
        if not self.exe:
            self.skipTest("no host C++ compiler")

    def test_s1_never_set(self):
        self.need()
        o = play(self.exe, [(A, ["boot", "ask", "psram 0", "ask"])])
        self.assertEqual(o, ["ask 1", "ask 0"])

    def test_s2_no_in_the_dialog_is_final(self):
        self.need()
        o = play(self.exe, [(A, ["boot", "post off prompt", "loop", "state", "ask"]), (B, ["boot", "state", "ask"])])
        self.assertEqual(o, ["state optin 0 offsrc 1 offrel '' started 0 stopped 1", "ask 0",
                             "state optin 0 offsrc 1 offrel '' started 0 stopped 0", "ask 0"])

    def test_s3_switch_off_in_settings_asks_again_in_a_new_release_only(self):
        self.need()
        o = play(self.exe, [(A, ["boot", "post on settings", "loop", "post off settings", "loop", "state", "ask", "boot", "ask"]),
                            (B, ["boot", "ask", "post on prompt", "loop", "ask", "state"])])
        self.assertEqual(o[0], "state optin 0 offsrc 2 offrel '2.0.0-beta.433' started 1 stopped 1")
        self.assertEqual(o[1:3], ["ask 0", "ask 0"])        # same release, also after a reboot
        self.assertEqual(o[3], "ask 1")                      # new release: asked again
        self.assertEqual(o[4], "ask 0")                      # a Yes in the dialog ends it
        self.assertEqual(o[5], "state optin 1 offsrc 0 offrel '' started 1 stopped 0")

    def test_s4_yes_clears_and_second_yes_is_a_noop(self):
        self.need()
        o = play(self.exe, [(A, ["boot", "post off settings", "loop", "post on settings", "loop", "state", "boot", "post on settings", "loop", "state"])])
        self.assertEqual(o, ["state optin 1 offsrc 0 offrel '' started 1 stopped 1", "state optin 1 offsrc 0 offrel '' started 0 stopped 0"])

    def test_s5_a_no_that_changes_nothing_does_nothing(self):
        self.need()
        o = play(self.exe, [(A, ["boot", "post off prompt", "loop", "post off settings", "loop", "state"]), (B, ["boot", "ask"])])
        self.assertEqual(o, ["state optin 0 offsrc 1 offrel '' started 0 stopped 1", "ask 0"])   # still final

    def test_s6_on_without_psram_is_ignored(self):
        self.need()
        o = play(self.exe, [(A, ["boot", "psram 0", "post on settings", "loop", "state"])])
        self.assertEqual(o, ["state optin 2 offsrc 0 offrel '' started 0 stopped 0"])

    def mutant(self, name, old, new, which):
        self.need()
        st, ap, pol = self.bl
        target = {"state": st, "apply": ap}[which]
        self.assertIn(old, target, f"mutant {name}: pattern not found")
        mutated = target.replace(old, new, 1)
        args = (mutated, ap, pol) if which == "state" else (st, mutated, pol)
        ea, eb = build(*args, A, f"m{name}A"), build(*args, B, f"m{name}B")
        exe = {A: ea, B: eb}
        ok = True
        for test in (self.test_s2_no_in_the_dialog_is_final, self.test_s3_switch_off_in_settings_asks_again_in_a_new_release_only,
                     self.test_s4_yes_clears_and_second_yes_is_a_noop, self.test_s5_a_no_that_changes_nothing_does_nothing,
                     self.test_s6_on_without_psram_is_ignored):
            saved = self.exe
            type(self).exe = exe
            try:
                test()
            except AssertionError:
                ok = False
            finally:
                type(self).exe = saved
        self.assertFalse(ok, f"mutant {name} still passes every scenario")

    def test_mutant_no_change_guard_removed(self):
        self.mutant("guard", "if (remoteTelemetryOptIn() == (on ? 1 : 0)) return;", "", "apply")

    def test_mutant_psram_guard_removed(self):
        self.mutant("psram", "if (on && !platformHasPsram()) return;", "", "state")

    def test_mutant_release_not_stored(self):
        self.mutant("rel", "if (offsrc == rtel::OFFSRC_SETTINGS) remoteTelemetryReleaseId(offrel);", "", "apply")

    def test_mutant_prompt_stored_as_settings(self):
        self.mutant("prompt", "offsrc = (source == rtel::OFFSRC_PROMPT) ? rtel::OFFSRC_PROMPT : rtel::OFFSRC_SETTINGS;",
                    "offsrc = rtel::OFFSRC_SETTINGS;", "apply")

    def test_mutant_yes_keeps_old_offsrc(self):
        self.mutant("yes", "uint8_t offsrc = rtel::OFFSRC_NONE;\n  char offrel[rtel::RELEASE_ID_MAX] = \"\";\n  if (!on) {",
                    "uint8_t offsrc = remoteTelemetryOffSrc;\n  char offrel[rtel::RELEASE_ID_MAX] = \"\";\n  strlcpy(offrel, remoteTelemetryOffRel, sizeof(offrel));\n  if (!on) {", "apply")

    def test_mutant_optin_read_inside_the_call(self):
        # the original form: optin read in the argument list; the first call after a boot may see offsrc/offrel before the NVS load
        self.mutant("order", "const uint8_t optin = remoteTelemetryOptIn();\n  return rtel::askNow(platformHasPsram(), optin,",
                    "return rtel::askNow(platformHasPsram(), remoteTelemetryOptIn(),", "state")


if __name__ == "__main__":
    unittest.main(verbosity=2)
