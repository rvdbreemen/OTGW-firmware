#!/usr/bin/env python3
"""TASK-3571 part b: in OT-Direct master mode a TT=/TC= override is ANSWER STATE ONLY while a thermostat is served, and is
written to the boiler (MsgID 16 + 100, TASK-500) only while none is. Served = state.otd.bThermostatConnected (frame within 3 s,
checkThermostatTimeout; its loss clears the override, A3). Architect's draft ADR (Proposed), 2026-12-18, choices (i) to (iii):
  - set while served: no write; set while not served: WRITE 16 and 100 as today;
  - not served -> served with an override: drop the write overrides of 16 and 100, put the room value back, ONE WRITE 100=0,
    keep the answer state and restart the accept counters;
  - served -> not served: checkThermostatTimeout() clears the override (A3), so nothing is written after a loss;
  - clear while served: no boiler write; clear while written: as today (room value back, WRITE 100=0).

REAL code, cut from src/OTGW-firmware/OTDirect.ino: otdOverrideFlagsData (marker block), setRemoteOverride(),
clearRemoteOverride() and, when present, otdRemoteWriteStep(). STUBBED: the frame queue and write cache (record the writes),
override tables, millis(), the bus-served flag. Not covered: real frame timing, the loop task calling the step.
Old-vs-fix: OTGW_OTD_INO=<older OTDirect.ino> python tests/test_otd_master_override_write_3571.py
Run: python tests/test_otd_master_override_write_3571.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
from test_sat_pwm_override import compile_cpp  # noqa: E402

REPO = TESTS.parent
OTD_INO = Path(os.environ.get("OTGW_OTD_INO", REPO / "src" / "OTGW-firmware" / "OTDirect.ino"))

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#define F(x) x
#define OTDDebugTln(x) do {} while (0)
#define OTDDebugTf(...) do {} while (0)
#define PSTR(s) (s)
typedef const char* PGM_P;
static size_t strlcpy_P(char* d, const char* s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
static void otDirectBridgeWriteLine(const char*, size_t) {}
static void processOT(const char*, int) {}
static void sendWebSocketJSON(const char*) {}
static std::string g_forget;
static void otdForgetThermostatWrites() { g_forget += "F"; }
static void controlBump() {}   // TASK-3852, real in tests/test_control_revision.py
static uint32_t otLastThermostatMs = 0;
enum OTRemoteOverrideMode { OT_OVERRIDE_NONE = 0, OT_OVERRIDE_TEMPORARY = 1, OT_OVERRIDE_CONSTANT = 2 };
struct OTRemoteOverrideState { OTRemoteOverrideMode mode; uint16_t f88Value; uint32_t setAtMs; uint32_t lastThermostatMs;
  uint16_t lastThermostatVal; bool bHaveLastThermostat; uint8_t mismatchCount; bool bAccepted; bool bMsgId9Answered; };
static OTRemoteOverrideState otRemoteOverride = { OT_OVERRIDE_NONE, 0, 0, 0, 0, false, 0, false, false };
static bool otRemoteOverrideClearPending = false;
static uint8_t otOverrideHB = 0;
enum OTDirectMode { OTD_MODE_GATEWAY, OTD_MODE_MASTER };
static OTDirectMode otCurrentMode = OTD_MODE_MASTER;
static struct { struct { OTRemoteOverrideMode eOverrideMode; uint16_t iOverrideF88; bool bThermostatConnected; } otd; struct { bool bThermostatState; bool bOnline; } otBus; } state;
static bool otThermostatSeen = true;   // (default true; "frame" and "seen:0" move it)   // at least one frame since boot / the last reset (resetTransientState clears it)
static uint32_t g_now = 0;
static uint32_t millis() { return g_now; }
static uint16_t floatToF88(float c) { return (uint16_t)(int)(c * 256.0f); }
static bool otdRoom16CacheSet = false; static uint16_t otdRoom16CacheF88 = 0;
static bool otdRoom16OvrSet = false;   static uint16_t otdRoom16OvrF88 = 0;
static std::string g_log;                              // every write the boiler would get, in order
static bool g_queueFull = false;
static bool g_ovr16 = false, g_ovr100 = false;       // write-override slots
static void logw(const char* what, unsigned id, unsigned v) { char b[40]; snprintf(b, sizeof(b), "%s%u=%04X ", what, id, v); g_log += b; }
static bool enqueueWriteCommand(uint8_t id, uint16_t v, const char*) {
  if (g_queueFull) return false;
  logw("W", id, v); if (id == 16) g_ovr16 = true; if (id == 100) g_ovr100 = true; return true;
}
static void setOverride(uint8_t id, uint16_t) { if (id == 16) g_ovr16 = true; }
static void clearWriteOverride(uint8_t id) { if (id == 16) g_ovr16 = false; if (id == 100) g_ovr100 = false; }
static void updateWriteCache(uint8_t id, uint16_t v) { logw("C", id, v); }
static bool otdWriteRefused = false;
static bool otCmdTakesBoth(uint8_t, uint8_t) { return !g_queueFull; }   // the real one: tests/test_otd_override_queue_3860.py
static bool otCmdEnqueue(uint32_t frame) { logw("Q", (frame >> 16) & 0xFF, frame & 0xFFFF); return !g_queueFull; }
namespace OpenTherm { static unsigned long buildRequest(int t, int id, uint16_t d) { return ((unsigned long)t << 28) | ((unsigned long)id << 16) | d; } }
enum class OpenThermMessageType { WRITE_DATA = 1 };
enum class OpenThermMessageID {};
"""
# the real code uses OpenTherm::buildRequest(OpenThermMessageType::WRITE_DATA, static_cast<OpenThermMessageID>(100), 0)
STUBS = STUBS.replace(
    "namespace OpenTherm { static unsigned long buildRequest(int t, int id, uint16_t d) { return ((unsigned long)t << 28) | ((unsigned long)id << 16) | d; } }\n"
    "enum class OpenThermMessageType { WRITE_DATA = 1 };\nenum class OpenThermMessageID {};\n",
    "enum class OpenThermMessageType { WRITE_DATA = 1 };\nenum class OpenThermMessageID {};\n"
    "namespace OpenTherm { static unsigned long buildRequest(OpenThermMessageType t, OpenThermMessageID id, uint16_t d) {"
    " return ((unsigned long)t << 28) | ((unsigned long)id << 16) | d; } }\n")

MAIN = r"""
// argv tokens: mode:master|gateway served:0|1 TC:<f88hex> TT:<f88hex> clear step full  (executed in order) ; prints the write log
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    std::string a = argv[i];
    if (a == "mode:master") otCurrentMode = OTD_MODE_MASTER;
    else if (a == "mode:gateway") otCurrentMode = OTD_MODE_GATEWAY;
    else if (a == "served:0") state.otd.bThermostatConnected = false;
    else if (a == "served:1") state.otd.bThermostatConnected = true;
    else if (a == "full") g_queueFull = true;
    else if (a == "frame") { otThermostatSeen = true; otLastThermostatMs = g_now; }   // a thermostat frame arrived now
    else if (a.rfind("adv:", 0) == 0) g_now += (uint32_t)atoi(a.c_str() + 4);
    else if (a == "tick") checkThermostatTimeout();
    else if (a == "seen:0") otThermostatSeen = false;
    else if (a == "seen:1") otThermostatSeen = true;
    else if (a == "room16") { otdRoom16CacheSet = true; otdRoom16CacheF88 = 0x1400; otdRoom16OvrSet = true; otdRoom16OvrF88 = 0x1400; }
    else if (a.rfind("TC:", 0) == 0) { setRemoteOverride(OT_OVERRIDE_CONSTANT, (float)atoi(a.c_str() + 3)); }
    else if (a.rfind("TT:", 0) == 0) { setRemoteOverride(OT_OVERRIDE_TEMPORARY, (float)atoi(a.c_str() + 3)); }
    else if (a == "clear") clearRemoteOverride();
    else if (a == "step") {
#ifdef HAVE_STEP
      otdRemoteWriteStep();
#else
      g_log += "NOSTEP ";
#endif
    }
    else if (a == "unfull") g_queueFull = false;
    else if (a == "answered9") otRemoteOverride.bMsgId9Answered = true;
    else if (a == "accepted") otRemoteOverride.bAccepted = true;
    else if (a == "mark") g_log += "| ";
  }
  printf("log=[%s] mode=%d answered9=%d accepted=%d mism=%d ovr16=%d ovr100=%d\n", g_log.c_str(), (int)otRemoteOverride.mode,
         otRemoteOverride.bMsgId9Answered ? 1 : 0, otRemoteOverride.bAccepted ? 1 : 0, (int)otRemoteOverride.mismatchCount,
         g_ovr16 ? 1 : 0, g_ovr100 ? 1 : 0);
  return 0;
}
"""


def cut_marked(src, name):
    m = re.search(r"// --- %s begin\r?\n(.*?)// --- %s end" % (name, name), src, re.S)
    if not m:
        raise AssertionError("no '%s' block" % name)
    return m.group(1)


def cut_fn(src, head):
    a = src.index(head)
    b = src.index("\n}\n", a) + 3
    return src[a:b]


def build_source():
    src = OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
    flags = cut_marked(src, "otdRemoteOverrideReply")
    flags = flags[flags.index("static uint16_t otdOverrideFlagsData"):flags.index("static unsigned long otdRemoteOverrideReply")]
    # Old code (origin/dev before TASK-3571 b) has none of the new helpers: stub the flag so the OLD behaviour runs and fails
    # for the right reason (it writes while a thermostat is served) instead of failing to compile.
    if "// --- otdThermostatServed begin" in src:
        served = cut_marked(src, "otdThermostatServed") + "static bool otRemoteOvrWritten = false;\n"
        clear = "static void otdQueueOverrideClear() {"         # since beta.919
        helpers = (cut_fn(src, clear) if clear in src else "") + cut_fn(src, "static void otdReleaseRemoteWrites() {") \
            + cut_fn(src, "static bool otdWriteRemoteOverride(OTRemoteOverrideMode mode, uint16_t f88) {")
    else:
        served, helpers = "", ""
    body = served + flags + helpers \
        + cut_fn(src, "static void setRemoteOverride(OTRemoteOverrideMode mode, float celsius) {") \
        + cut_fn(src, "static void clearRemoteOverride() {") \
        + cut_fn(src, "static void checkThermostatTimeout() {")
    have = "static void otdRemoteWriteStep() {" in src
    if have:
        body += cut_fn(src, "static void otdRemoteWriteStep() {")
    return ("#define HAVE_STEP 1\n" if have else "") + STUBS + "" + body + MAIN, have


class MasterOverrideWrite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        code, cls.have_step = build_source()
        (d / "t.cpp").write_text(code, encoding="utf-8")
        cls.exe = compile_cpp(d / "t.cpp", d / ("t.exe" if os.name == "nt" else "t"))
        if cls.exe is None:
            raise unittest.SkipTest("no C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, *tokens):
        out = subprocess.run([str(self.exe), *tokens], capture_output=True, text=True, check=True).stdout.strip()
        m = re.match(r"log=\[(.*)\] mode=(\d+) answered9=(\d) accepted=(\d) mism=(\d+) ovr16=(\d) ovr100=(\d)", out)
        self.assertTrue(m, out)
        return {"log": m.group(1).split(), "mode": int(m.group(2)), "ans9": m.group(3), "acc": m.group(4),
                "mism": int(m.group(5)), "ovr16": m.group(6), "ovr100": m.group(7)}

    # --- set ---------------------------------------------------------------------------------------------------
    def test_b1_set_while_not_served_writes_16_and_100_as_today(self):       # control, must stay green
        r = self.run_case("mode:master", "served:0", "TC:21")
        self.assertIn("W16=1500", r["log"])
        self.assertIn("W100=0001", r["log"])
        self.assertEqual(r["mode"], 2)

    def test_b2_set_while_served_writes_nothing_but_keeps_the_answer_state(self):   # RED on old code
        r = self.run_case("mode:master", "served:1", "TC:21")
        self.assertEqual([w for w in r["log"] if w.startswith(("W", "C", "Q"))], [], r)
        self.assertEqual(r["mode"], 2, "answer state is set")
        self.assertEqual((r["ovr16"], r["ovr100"]), ("0", "0"))

    def test_b3_gateway_mode_never_writes(self):                              # control
        r = self.run_case("mode:gateway", "served:0", "TC:21")
        self.assertEqual([w for w in r["log"] if w.startswith("W")], [], r)

    # --- clear -------------------------------------------------------------------------------------------------
    def test_b4_clear_after_a_write_restores_as_today(self):                  # control
        r = self.run_case("mode:master", "served:0", "room16", "TC:21", "mark", "clear")
        tail = r["log"][r["log"].index("|") + 1:]
        self.assertIn("W16=1400", tail)        # the room value goes back
        self.assertIn("Q100=0000", tail)       # one clearing WRITE 100=0

    def test_b5_clear_while_served_writes_nothing(self):                      # RED on old code
        r = self.run_case("mode:master", "served:1", "TC:21", "mark", "clear")
        tail = r["log"][r["log"].index("|") + 1:]
        self.assertEqual([w for w in tail if w.startswith(("W", "Q"))], [], r)
        self.assertEqual(r["mode"], 0)

    # --- the edge: a thermostat appears while the override is written ----------------------------------------------------------------
    def need_step(self):
        self.assertTrue(self.have_step, "RED: otdRemoteWriteStep() is not in OTDirect.ino")

    def test_b6_thermostat_appears_drops_the_writes_keeps_the_answer(self):    # RED on old code
        self.need_step()
        r = self.run_case("mode:master", "served:0", "room16", "TC:21", "answered9", "accepted",
                          "served:1", "mark", "step")
        tail = r["log"][r["log"].index("|") + 1:]
        self.assertIn("W16=1400", tail)                       # room value back (as clear does)
        self.assertEqual(tail.count("Q100=0000"), 1, "ONE WRITE 100=0")
        self.assertEqual(r["mode"], 2, "answer state kept")
        self.assertEqual((r["ans9"], r["acc"], r["mism"]), ("0", "0", 0), "accept counters restarted")
        self.assertEqual((r["ovr16"], r["ovr100"]), ("1", "0"))   # 16 keeps only the room override slot, 100 is free

    def test_b7_step_is_idempotent_while_nothing_changes(self):                # RED on old code
        self.need_step()
        r = self.run_case("mode:master", "served:0", "TC:21", "served:1", "step", "mark", "step", "step")
        tail = r["log"][r["log"].index("|") + 1:]
        self.assertEqual(tail, [], r)

    def test_b8_loss_of_the_thermostat_clears_the_override_and_writes_nothing(self):   # A3: clear on loss while it was answer state only
        r = self.run_case("mode:master", "served:1", "TC:21", "served:0", "mark", "clear")
        tail = r["log"][r["log"].index("|") + 1:]
        self.assertEqual([w for w in tail if w.startswith(("W", "Q"))], [], r)
        self.assertEqual(r["mode"], 0)

    def test_b9_no_override_no_write_on_an_edge(self):                          # control for the step
        self.need_step()
        r = self.run_case("mode:master", "served:0", "served:1", "step", "served:0", "step")
        self.assertEqual([w for w in r["log"] if w.startswith(("W", "Q"))], [], r)

    def test_b10_queue_full_while_not_served_leaves_the_state_untouched(self):   # control, as TASK-500
        r = self.run_case("mode:master", "served:0", "full", "TC:21")
        self.assertEqual(r["mode"], 0, r)

    def test_b12_bs_and_mqtt_gates_use_the_written_flag(self):                   # source check only, the command parser is not cut
        src = OTD_INO.read_text(encoding="utf-8")
        if "otRemoteOvrWritten" not in src:
            self.fail("RED: no otRemoteOvrWritten gate in OTDirect.ino")
        self.assertRegex(src, r"ttActive = \(otRemoteOverride\.mode != OT_OVERRIDE_NONE\) && otRemoteOvrWritten")
        self.assertRegex(src, r"otRemoteOverride\.mode != OT_OVERRIDE_NONE && otRemoteOvrWritten\) \{\s*\n\s*otdRoom16CacheSet")

    def test_b13_stale_connected_flag_after_a_reset_is_not_served(self):         # F1: RED on the lane before the otThermostatSeen test
        # resetTransientState() (GW=R, runtime switch into master) clears otThermostatSeen but not bThermostatConnected.
        r = self.run_case("mode:master", "served:1", "seen:0", "TC:21")
        self.assertIn("W16=1500", r["log"], "no frame seen since the reset: nobody is served, so the override is written")
        self.assertIn("W100=0001", r["log"])

    def test_b14_seen_and_connected_is_served(self):                              # control
        r = self.run_case("mode:master", "served:1", "seen:1", "TC:21")
        self.assertEqual([w for w in r["log"] if w.startswith(("W", "C", "Q"))], [], r)

    def test_b15_a3_loss_through_checkThermostatTimeout_clears_a_served_override(self):   # real checkThermostatTimeout() cut in
        # connect (frame + tick), set while served (answer state only), then 4 s without a frame: the real 3 s timeout fires,
        # runs clearRemoteOverride() (A3) and the boiler gets nothing.
        r = self.run_case("mode:master", "adv:10000", "frame", "tick", "TC:21", "mark", "adv:4000", "tick")
        tail = r["log"][r["log"].index("|") + 1:]
        self.assertEqual(r["mode"], 0, r)
        self.assertEqual([w for w in r["log"] if w.startswith(("W", "Q", "C"))], [], r)
        self.assertEqual(tail, [], r)

    def test_b16_real_connect_then_step_releases_a_written_override(self):             # the flag the step reads is the real one
        r = self.run_case("mode:master", "room16", "TC:21", "adv:10000", "mark", "frame", "tick", "step")
        tail = r["log"][r["log"].index("|") + 1:]
        self.assertIn("W16=1400", tail)
        self.assertEqual(tail.count("Q100=0000"), 1)
        self.assertEqual(r["mode"], 2)

    def test_b11_gateway_mode_step_does_nothing(self):                          # control for the step
        self.need_step()
        r = self.run_case("mode:gateway", "served:0", "TC:21", "served:1", "step", "served:0", "step")
        self.assertEqual([w for w in r["log"] if w.startswith(("W", "Q"))], [], r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
