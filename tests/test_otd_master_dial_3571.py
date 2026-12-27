#!/usr/bin/env python3
"""TASK-3571 AC3, AC4, AC5: the thermostat as setpoint dial in OT-Direct master mode, SAT and OT-Direct in ONE program.

AC3  SAT pushes TC=21.0, the thermostat writes MsgID 16 = 16.0. Old code: both values share one write-cache slot and the boiler
     gets both. Fix: only the thermostat's own 16.0, and the PIC release rule accepts or releases the override.
AC4  Follow: a dialled MsgID 16 becomes SAT's target, an echo of SAT's own push does not. No firmware change was needed, so
     these cases are green on the old code as well.
AC5  The thermostat's MsgID 1 and 16 writes change neither the control setpoint (MsgID 1) nor the CH enable bit while SAT owns
     the setpoint, with Push and Follow on or off. Existing behaviour (TASK-1150), so green on the old code as well.

REAL code, cut from the sources:
  OTDirect.ino     the command ring, the write-override table, the whole schedule table, updateWriteCache, clearWriteOverride,
                   enqueueWriteCommand, scheduleMasterRequest (what the boiler gets and when), buildStatusRequest with
                   otdEffectiveMasterFlags (CH bit), bridgeFrameToParser, set/clearRemoteOverride, onThermostatMsgID16,
                   otdRemoteWriteStep, checkThermostatTimeout (served), otdRemoteOverrideReply, handleMasterModeSlaveFrame
  OTGW-Core.ino    the if-block in the frame decoder that hands a thermostat WRITE 16 to satOnThermostatSetpoint()
  SATcontrol.ino   the Follow functions, satEnqueueIfChangedTC and satTCNoteAdopted (Push), satOwnsControlSetpoint
STUBBED: the bus (a send always succeeds and ends at once), millis(), the loop order around these functions (1 s per
  thermostat frame, 100 ms per scheduler pass), the frame queue between bridgeFrameToParser() and the decoder, the text parser
  of TC= / CS= / CH= (the harness calls what the parser calls), settings, MQTT, logs.
NOT covered: real bus timing, a real thermostat or boiler, the rest of processOT(), loopOTDirect() itself. "SAT pushes again"
  is forced by clearing bTCAccountedValid, as satResetCmdCache() does; what repeated the push in the field capture is not
  known (ADR-360), so this proves the shared slot, not the field trigger. AC5 covers the OT-Direct side only: CS and CH are
  given by the harness and SAT's own calculation is not run (an adopted target is meant to change that calculation).

Log tokens: Q queued, C write cache, O override table set, X cleared, S sent to the boiler (writes), H the CH bit of a status
  frame sent to the boiler, R reply to the thermostat (type:data), P SAT push, | mark. Values are f8.8 hex (1500 = 21.0 C).

Old code:  OTGW_OTD_INO=<older OTDirect.ino> python tests/test_otd_master_dial_3571.py
One mutant in the main build (expected red):  OTGW_3571_MUTANT=<name in MUTANTS> python tests/test_otd_master_dial_3571.py
Run:       python tests/test_otd_master_dial_3571.py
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
import test_sat_follow_thermostat as follow  # noqa: E402  (module import: its TestCase is not collected here)
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = TESTS.parent / "src" / "OTGW-firmware"
OTD_INO = Path(os.environ.get("OTGW_OTD_INO", SRC / "OTDirect.ino"))
ENV_MUTANT = os.environ.get("OTGW_3571_MUTANT", "")

# name: (anchor in OTDirect.ino, replacement). The anchor must occur exactly once.
MUTANTS = {
    "ac3_served_still_writes": ("    if (otdThermostatServed()) {\n", "    if (false) {\n"),
    "ac3_no_release_rule": ("      onThermostatMsgID16(msgType, dataVal);", "      "),
    "ac4_no_t_frame": ("  bridgeFrameToParser('T', frame);\n  bridgeFrameToParser('A', response);\n",
                       "  bridgeFrameToParser('A', response);\n"),
    "ac5_no_sat_guard": ("    if (msgId == 1 && !satOwnsControlSetpoint()) {\n", "    if (msgId == 1) {\n"),
}

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#define HAS_SAT 1
#ifdef _MSC_VER   // the firmware uses the GCC __atomic builtins; MSVC gets plain single-thread stand-ins
#define __ATOMIC_RELAXED 0
#define __ATOMIC_ACQ_REL 4
#define __atomic_load_n(p, o) (*(p))
template <typename T> static T __atomic_exchange_n(T* p, T v, int) { T o = *p; *p = v; return o; }
#endif
static uint32_t g_now = 100000;
static std::string g_log;
static void logv(const char* what, unsigned id, unsigned v) { char b[32]; snprintf(b, sizeof(b), "%s%u=%04X ", what, id, v); g_log += b; }
"""

OTD_STUBS = r"""
#define OTDDebugTln(x) do {} while (0)
#define OTDDebugTf(...) do {} while (0)
#define DebugTf(...) do {} while (0)
#define IS_MASTER_MODE()   (otCurrentMode == OTD_MODE_MASTER)
#define IS_LOOPBACK_MODE() (otCurrentMode == OTD_MODE_LOOPBACK)
typedef const char* PGM_P;
static size_t strlcpy_P(char* d, const char* s, size_t n) { snprintf(d, n, "%s", s); return strlen(s); }
enum class OpenThermMessageType { READ_DATA = 0, WRITE_DATA = 1 };
enum class OpenThermMessageID { Status = 0 };
static void setOTParityBit(unsigned long& f) {
  f &= 0x7FFFFFFFUL; int ones = 0; for (int i = 0; i < 31; i++) ones += (int)((f >> i) & 1UL); if (ones & 1) f |= 0x80000000UL;
}
namespace OpenTherm { static unsigned long buildRequest(OpenThermMessageType t, OpenThermMessageID id, unsigned int d) {
  unsigned long f = ((unsigned long)t << 28) | ((unsigned long)id << 16) | d; setOTParityBit(f); return f; } }
bool satOwnsControlSetpoint();
static OTDirectMode otCurrentMode = OTD_MODE_MASTER;
static uint8_t otMasterStatusFlags = 0x01, otOverrideHB = 0;
static bool otChModeOff = false, otPushSpoof = false, otHideReports = false;
static bool otMasterRequestActive = false, otThermostatSeen = false, otdWriteRefused = false;
static uint32_t otLastThermostatMs = 0, otCSLastCommandMs = 0, otMinIntervalMs = 1000, otLastAnySendMs = 0, otdLastConvEndMs = 0;
static constexpr uint32_t OTD_MWT_MS = 100;
static bool satNoReturnFloodActive() { return false; }
static uint8_t otDHWOverride = 0xFF;   // the commands otdStatusCmdNow() reads, with their boot values
static bool otCoolingEnable = true, otCH2Enable = true, otSummerMode = false, otDHWBlocking = false;
static bool otdWriteOverrideActive(uint8_t) { return false; }
static uint16_t otdReadRequestData(uint8_t) { return 0; }   // tested in tests/test_otd_own_vent_read.py
static bool otdReadChanged(uint8_t) { return false; }   // idem
static constexpr uint32_t OT_VENT_FAST_INTERVAL_MS = 10000;
static bool otIsVentSlave() { return false; }
static uint16_t otBoilerCache[128]; static bool otBoilerCacheValid[128];
static uint8_t getUnknownCount(uint8_t id) { return id == 9 ? 3 : 0; }   // the boiler of the capture: Unknown-DataID on MsgID 9
static bool otdRoom16CacheSet = false, otdRoom16OvrSet = false; static uint16_t otdRoom16CacheF88 = 0, otdRoom16OvrF88 = 0;
static void otDirectBridgeWriteLine(const char*, size_t) {}
static void processOT(const char*, int) {}
static void sendWebSocketJSON(const char*) {}
static void otdForgetThermostatWrites() {}
static void controlBump() {}   // TASK-3852, real in tests/test_control_revision.py
static void otdPsNoteFrame(char, unsigned long) {}
enum { OTFRAME_SRC_OTDIRECT, OTFRAME_SRC_OTDIRECT_LOCAL };
static std::vector<std::string> g_frames;                        // stands for the frame queue to processOT()
static void enqueueOTFrame(const char* b, int n, bool, int) { g_frames.push_back(std::string(b, (size_t)n)); }
static bool otdSendReply(unsigned long r) {
  char b[32]; snprintf(b, sizeof(b), "R%u=%u:%04X ", (unsigned)((r >> 16) & 0xFF), (unsigned)((r >> 28) & 7), (unsigned)(r & 0xFFFF)); g_log += b;
  return true;
}
static bool sendMasterRequestAsync(unsigned long f, OTDirectRequestOrigin) {   // the boiler port
  const unsigned id = (f >> 16) & 0xFF, type = (f >> 28) & 7;
  if (type == 1) logv("S", id, f & 0xFFFF);
  if (id == 0) g_log += ((f >> 8) & 1) ? "H1 " : "H0 ";
  otLastAnySendMs = otdLastConvEndMs = g_now;
  return true;
}
"""

# After the real primitives: every later caller goes through a recorder that calls the real one.
RECORDERS = r"""
static bool rec_enqueue(uint32_t f) { const bool ok = otCmdEnqueue(f); if (ok) logv("Q", (f >> 16) & 0xFF, f & 0xFFFF); return ok; }
static void rec_cache(uint8_t id, uint16_t v) { logv("C", id, v); updateWriteCache(id, v); }
static void rec_override(uint8_t id, uint16_t v) { logv("O", id, v); setOverride(id, v); }
static void rec_clear(uint8_t id) { logv("X", id, 0); clearWriteOverride(id); }
#define otCmdEnqueue rec_enqueue
#define updateWriteCache rec_cache
#define setOverride rec_override
#define clearWriteOverride rec_clear
"""

SAT_GLUE = r"""
enum class CmdQueueResult : uint8_t { Queued, Replaced, Sent, Dropped };
static CmdQueueResult addCommandToQueue(const char* buf, size_t, bool, int, bool) {   // SAT's TC= text to what the TC= command calls
  otdWriteRefused = false;
  if (strncmp(buf, "TC=", 3) != 0) { g_log += "UNEXPECTED "; return CmdQueueResult::Dropped; }
  const uint16_t f88 = (uint16_t)(atof(buf + 3) * 256.0);
  logv("P", 0, f88);
  if (f88 == 0) @CLEAR@(); else setRemoteOverride(OT_OVERRIDE_CONSTANT, (int16_t)f88 / 256.0f);
  return otdWriteRefused ? CmdQueueResult::Dropped : CmdQueueResult::Sent;
}
"""

CORE_GLUE = r"""
enum { OTGW_BOILER, OTGW_THERMOSTAT, OTGW_ANSWER_THERMOSTAT };
enum { OT_WRITE_DATA = 1 };
enum { OT_TrSet = 16 };
struct CoreFrame { int rsptype, type, id; uint16_t value; bool skipthis, bReplayed; float f88() const { return (int16_t)value / 256.0f; } };
static void coreDecode(const std::string& line) {
  const unsigned long v = strtoul(line.c_str() + 1, nullptr, 16);
  CoreFrame OTdata = { line[0] == 'T' ? OTGW_THERMOSTAT : line[0] == 'A' ? OTGW_ANSWER_THERMOSTAT : OTGW_BOILER,
                       (int)((v >> 28) & 7), (int)((v >> 16) & 0xFF), (uint16_t)(v & 0xFFFF), false, false };
@CORE_BLOCK@
}
"""

MAIN = r"""
static void second() {   // one second of loopOTDirect(): the edge step and the scheduler every 100 ms, the presence check once
  for (int i = 0; i < 10; i++) {
    g_now += 100;
#ifdef HAVE_STEP
    otdRemoteWriteStep();
#endif
    scheduleMasterRequest();
  }
  checkThermostatTimeout();
}
static void thermostat(int type, int id, uint16_t data) {   // a frame arrives, then one second passes
  unsigned long f = ((unsigned long)type << 28) | ((unsigned long)id << 16) | data; setOTParityBit(f);
  otLastThermostatMs = g_now; otThermostatSeen = true;
  handleMasterModeSlaveFrame(f);
  std::vector<std::string> q; q.swap(g_frames);
  for (const std::string& l : q) coreDecode(l);
  second();
}
static void satPushTick() { if (settings.sat.bPushSetpoint) satEnqueueIfChangedTC(settings.sat.fTargetTemp); }
// argv: satEnabled push follow, then tokens in order
int main(int argc, char** argv) {
  settings.sat.bEnabled = atoi(argv[1]) != 0; settings.sat.bPushSetpoint = atoi(argv[2]) != 0; settings.sat.bFollowThermostat = atoi(argv[3]) != 0;
  for (int i = 4; i < argc; i++) {
    const std::string a = argv[i]; const size_t c = a.find(':');
    const std::string k = a.substr(0, c); const float v = c == std::string::npos ? 0.0f : (float)atof(a.c_str() + c + 1);
    if (k == "t16") thermostat(1, 16, floatToF88(v));
    else if (k == "t1") thermostat(1, 1, floatToF88(v));
    else if (k == "r9") thermostat(0, 9, 0);
    else if (k == "idle") for (int n = 0; n < (int)v; n++) thermostat(0, 0, 0);   // a present thermostat keeps talking
    else if (k == "alone") for (int n = 0; n < (int)v; n++) second();              // no thermostat frames
    else if (k == "target") { settings.sat.fTargetTemp = v; satPushTick(); }
    else if (k == "tick") satPushTick();
    else if (k == "again") { state.sat.bTCAccountedValid = false; satPushTick(); }
    else if (k == "cs") { if (enqueueWriteCommand(1, floatToF88(v), "CS")) otCSLastCommandMs = g_now; }
    else if (k == "ch") otChModeOff = (v == 0.0f);
    else if (k == "mark") g_log += "| ";
    else { fprintf(stderr, "bad token %s\n", a.c_str()); return 2; }
  }
  printf("%s\nmode=%d accepted=%d mismatch=%d served=%d target=%.1f adopted=%d\n", g_log.c_str(), (int)otRemoteOverride.mode,
         (int)otRemoteOverride.bAccepted, (int)otRemoteOverride.mismatchCount, (int)state.otd.bThermostatConnected,
         settings.sat.fTargetTemp, g_adopt);
  return 0;
}
"""


def once(text, anchor, what="source"):
    n = text.count(anchor)
    if n != 1:
        raise RuntimeError("%s: anchor occurs %d times, expected 1: %r" % (what, n, anchor))
    return text.index(anchor)


def swap(text, old, new, what):
    once(text, old, what)
    return text.replace(old, new)


def span(src, start, end):
    """From `start` (unique) up to and including the first `end` after it."""
    a = once(src, start)
    return src[a:src.index(end, a) + len(end)] + "\n"


def fn(src, head):
    return span(src, head, "\n}\n")


def marked(src, name):
    a = once(src, "// --- %s begin\n" % name)
    return src[a:src.index("// --- %s end" % name, a)]


def read(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def build_source(mutant=""):
    otd = read(OTD_INO)
    if mutant:
        otd = swap(otd, *MUTANTS[mutant], "mutant " + mutant)
    types, sat, core = read(SRC / "OTDirecttypes.h"), read(follow.SAT_INO), read(SRC / "OTGW-Core.ino")
    fixed = "static void otdRemoteWriteStep() {" in otd     # False on the code before TASK-3571
    out = ["#define HAVE_STEP 1\n" if fixed else "", PRE]
    for t in ("enum OTDirectRequestOrigin : uint8_t {", "enum OTDirectMode : uint8_t {",
              "enum OTRemoteOverrideMode : uint8_t {", "struct OTRemoteOverrideState {"):
        out.append(span(types, t, "\n};"))
    out.append("struct OtdState { OTRemoteOverrideMode eOverrideMode; uint16_t iOverrideF88; bool bThermostatConnected; };\n"
               "struct OtBusState { bool bOnline = true, bThermostatState = false; };\n")
    s = follow.STUBS
    s = swap(s, "struct State { SatState sat; MqttState mqtt; };",
             "struct State { SatState sat; MqttState mqtt; OtdState otd; OtBusState otBus; };", "SAT stubs")
    s = swap(s, "struct Settings { SatSettings sat; };", "struct OtdSettings { uint16_t iMsgInterval = 1000; };\nstruct Settings { SatSettings sat; OtdSettings otd; };", "SAT stubs")
    s = swap(s, "struct SatState { ", "struct SatState { bool bFallbackActive=false; ", "SAT stubs")
    s = swap(s, "static uint32_t millis() { return 0; }", "static uint32_t millis() { return g_now; }", "SAT stubs")
    s = swap(s, "static bool satIsEnabled() { return settings.sat.bEnabled; }", "bool satIsEnabled();", "SAT stubs")
    s = swap(s, "static void satTCNoteAdopted(float) { }", "static void satTCNoteAdopted(float);", "SAT stubs")
    out += [s, OTD_STUBS]
    out += [re.search(r"^static constexpr uint32_t %s .*$" % n, otd, re.M).group(0) + "\n"
            for n in re.findall(r"^static constexpr uint32_t (OT_(?!VENT)\w+_(?:GAP|INTERVAL|FIRST|RETRY)_MS) ", otd, re.M)]
    out += [
        span(otd, "struct OTScheduleEntry {", "sizeof(otSchedule[0]);"),
        span(otd, "static constexpr uint8_t OT_CMD_QUEUE_SIZE", "static unsigned long otSlaveFrame = 0;"),
        span(otd, "struct OTFrameOverride {", "sizeof(otOverrides[0]);"),
        span(otd, "static bool otRemoteOverrideClearPending", "\n};"),
        marked(otd, "otdThermostatServed") + "static bool otRemoteOvrWritten = false;\n" if fixed else "",
        span(otd, "static constexpr uint16_t OT_OVERRIDE_HONOR_DELTA_F88", "OT_OVERRIDE_RELEASE_MISMATCHES = 4;"),
        fn(otd, "static inline uint16_t floatToF88(float celsius) {"),
        fn(otd, "static void setOverride(uint8_t msgId, uint16_t value) {"),
        fn(otd, "static void clearOverride(uint8_t msgId) {"),
        fn(otd, "static void updateWriteCache(uint8_t msgId, uint16_t value) {"),
        fn(otd, "static void clearWriteOverride(uint8_t msgId) {"),
        fn(otd, "static void otdNoteCmdSent(uint32_t frame, uint32_t now) {"),
        RECORDERS,
        fn(otd, "static bool enqueueWriteCommand(uint8_t msgId, uint16_t dataValue, const char* label) {"),
        fn(otd, "static bool otdCsOverrideActive() {"),
        marked(otd, "otdEffectiveMasterFlags"), marked(otd, "otdOwnStatusAllowed"), marked(otd, "otdMasterRelaysWrite"),
        marked(types, "OtdStatusCmd"), fn(otd, "static uint8_t otdRelayedStatusHB(uint8_t hb, const OtdStatusCmd& c) {"),
        fn(otd, "static OtdStatusCmd otdStatusCmdNow() {"),
        fn(otd, "static unsigned long buildStatusRequest() {"),
        fn(otd, "static void scheduleMasterRequest() {"),
        fn(otd, "static void bridgeFrameToParser(char prefix, unsigned long frame) {"),
        marked(otd, "otdRemoteOverrideReply"),
    ]
    if fixed:
        out += [fn(otd, h) for h in ("static void otdQueueOverrideClear() {",) if h in otd]     # since beta.919
        out += [fn(otd, "static bool otdWriteRemoteOverride(OTRemoteOverrideMode mode, uint16_t f88) {"),
                fn(otd, "static void otdReleaseRemoteWrites() {"), fn(otd, "static void otdRemoteWriteStep() {")]
    out += [fn(otd, h) for h in (
        "static void setRemoteOverride(OTRemoteOverrideMode mode, float celsius) {",
        "static void clearRemoteOverride() {",
        "static void onThermostatMsgID16(uint8_t msgType, uint16_t f88) {",
        "static void checkThermostatTimeout() {",
        "static unsigned long buildOTResponse(uint8_t type, uint8_t msgId, uint16_t data) {",
        "static void handleMasterModeSlaveFrame(unsigned long frame) {")]
    clear = "static void otdClearOverrideCommand() {"
    out += [fn(otd, clear) if clear in otd else "",
            SAT_GLUE.replace("@CLEAR@", "otdClearOverrideCommand" if clear in otd else "clearRemoteOverride"), fn(sat, "bool satIsEnabled()\n{"), fn(sat, "bool satOwnsControlSetpoint()\n{"),
            follow.extract(sat), "\n", fn(sat, "static void satTCNoteAdopted(float target) {"),
            fn(sat, "static bool satEnqueueIfChangedTC(float tc) {")]
    block = span(core, "  if (OTdata.id == OT_TrSet && OTdata.rsptype == OTGW_THERMOSTAT && OTdata.type == OT_WRITE_DATA", "\n  }\n")
    if "satOnThermostatSetpoint(" not in block:
        raise RuntimeError("the OTGW-Core.ino block no longer calls satOnThermostatSetpoint()")
    out += [CORE_GLUE.replace("@CORE_BLOCK@", block), MAIN]
    return "".join(out), fixed


class MasterDial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe, cls.fixed = cls.build(ENV_MUTANT)

    @classmethod
    def build(cls, mutant=""):
        code, fixed = build_source(mutant)
        cpp = Path(cls.tmp.name) / ((mutant or "base") + ".cpp")
        cpp.write_text(code, encoding="utf-8-sig")      # BOM: MSVC reads the source comments as UTF-8
        exe = compile_cpp(cpp, cpp.with_suffix(".exe"))
        if exe is None:
            raise unittest.SkipTest("no C++ compiler")
        return exe, fixed

    def run_case(self, tokens, push=1, foll=0, sat=1, exe=None):
        p = subprocess.run([str(exe or self.exe), str(sat), str(push), str(foll), *tokens.split()], capture_output=True, text=True)
        if p.returncode:       # not an AssertionError: a crash must never count as a red mutant
            raise RuntimeError("harness exit %d: %s" % (p.returncode, p.stderr))
        log, end = p.stdout.splitlines()
        r = dict(kv.split("=") for kv in end.split())
        r["log"] = log.split()
        r["after"] = r["log"][r["log"].index("|") + 1:] if "|" in r["log"] else r["log"]
        return r

    @staticmethod
    def values(events, *keys):
        """The data of all events with one of these prefixes ("S16"), in order."""
        return [e.split("=")[1] for e in events if e.split("=")[0] in keys]

    # --- AC3: one writer for MsgID 16 -----------------------------------------------------------------------------
    ALTERNATION = "idle:2 t16:16 target:21 r9 t16:16 t16:16 idle:16 again r9 t16:16 t16:16 idle:16"

    def check_alternation(self, exe=None):
        r = self.run_case(self.ALTERNATION, exe=exe)
        self.assertEqual(self.values(r["log"], "P0"), ["1500", "1500"], "precondition: SAT pushed TC=21.0 twice")
        self.assertEqual(r["served"], "1", "precondition: the thermostat is served")
        sent = self.values(r["log"], "S16")
        self.assertGreaterEqual(len(sent), 2, "precondition: the schedule repeats MsgID 16")
        self.assertEqual(set(sent), {"1000"}, "MsgID 16 sent to the boiler, in order: %s" % sent)
        headed = self.values(r["log"], "Q16", "C16", "O16")
        self.assertEqual(set(headed), {"1000"}, "MsgID 16 headed for the boiler (queue, cache, table): %s" % headed)

    def test_ac3_boiler_gets_only_the_thermostats_own_setpoint(self):          # RED on old code
        self.check_alternation()

    def check_release(self, exe=None):
        before = "idle:2 target:21 r9 t16:16 t16:16 t16:16"
        r = self.run_case(before, exe=exe)
        self.assertEqual((r["mode"], r["mismatch"]), ("2", "3"), "three mismatches keep the override")
        r = self.run_case(before + " t16:16 mark r9 r9", exe=exe)
        self.assertEqual(r["mode"], "0", "the fourth mismatch releases it")
        self.assertEqual(self.values(r["after"], "R9"), ["4:0000", "4:0000"], "MsgID 9 answers no override again")

    def test_ac3_fourth_mismatch_releases_the_override(self):                  # RED on old code
        self.check_release()

    def test_ac3_match_accepts_then_first_mismatch_releases(self):             # RED on old code
        r = self.run_case("idle:2 target:21 r9 t16:21")
        self.assertEqual((r["mode"], r["accepted"]), ("2", "1"))
        self.assertIn("R9=4:1500", r["log"])
        r = self.run_case("idle:2 target:21 r9 t16:21 t16:16")
        self.assertEqual(r["mode"], "0")

    def test_ac3_nothing_counts_before_msgid9_was_answered(self):              # control
        r = self.run_case("idle:2 target:21" + " t16:16" * 6)
        self.assertEqual((r["mode"], r["mismatch"], r["accepted"]), ("2", "0", "0"))

    def test_ac3_second_push_restarts_the_count(self):                         # RED on old code
        r = self.run_case("idle:2 target:21 r9 t16:16 t16:16 t16:16 again t16:16 r9 t16:16 t16:16 t16:16")
        self.assertEqual((r["mode"], r["mismatch"]), ("2", "3"))
        r = self.run_case("idle:2 target:21 r9 t16:16 t16:16 t16:16 again t16:16 r9 t16:16 t16:16 t16:16 t16:16")
        self.assertEqual(r["mode"], "0")

    def test_ac3_thermostat_appears_after_the_push(self):                      # RED on old code
        r = self.run_case("alone:3 target:21 alone:3 idle:2 mark idle:16 t16:16 idle:16")
        first = r["log"][:r["log"].index("|")]
        self.assertIn("1500", self.values(first, "S16"), "control: with no thermostat the push is written to the boiler")
        self.assertEqual(self.values(r["after"], "S16")[:1], ["1000"], r["after"])
        self.assertEqual(set(self.values(r["after"], "S16")), {"1000"}, "after the edge only the thermostat's value")

    # --- AC4: Follow (green on old code too, no firmware change) ------------------------------------------------------
    def check_follow_dial(self, exe=None):
        for push in (0, 1):
            r = self.run_case("idle:2 target:21 t16:20 r9 t16:19 t16:19 mark tick idle:2", push=push, foll=1, exe=exe)
            self.assertEqual((r["target"], r["adopted"]), ("19.0", "1"), "dialled 19.0 must become the target, push=%d" % push)
            self.assertEqual(self.values(r["after"], "P0"), [], "an adopted setpoint is not pushed back")

    def test_ac4_dialled_change_becomes_the_target(self):
        self.check_follow_dial()

    def test_ac4_echo_of_the_push_is_not_adopted(self):
        frames = "idle:2 t16:19 target:20.3 r9 t16:20.5 t16:20.5 t16:20.5"      # a thermostat that rounds to 0.5 C
        r = self.run_case(frames, push=1, foll=1)
        self.assertEqual((r["target"], r["adopted"]), ("20.3", "0"))
        r = self.run_case(frames, push=0, foll=1)                               # control: the same frames without a push
        self.assertEqual((r["target"], r["adopted"]), ("20.5", "1"))

    def test_ac4_dial_after_an_echo_is_adopted(self):
        r = self.run_case("idle:2 t16:19 target:21 r9 t16:21 t16:21 t16:20 t16:20", push=1, foll=1)
        self.assertEqual((r["target"], r["adopted"]), ("20.0", "1"))

    def test_ac4_follow_off_adopts_nothing(self):                              # control
        r = self.run_case("idle:2 t16:20 t16:19 t16:19", push=0, foll=0)
        self.assertEqual((r["target"], r["adopted"]), ("21.0", "0"))

    # --- AC5: the gateway keeps control (green on old code too) ------------------------------------------------------
    def check_control(self, exe=None):
        for ch in (1, 0):       # CH=0 matters: a lost CS override would hand bit 0 back to the board default 1
            seen = {}
            for push, foll in ((0, 0), (1, 0), (0, 1), (1, 1)):
                where = "ch=%d push=%d follow=%d" % (ch, push, foll)
                r = self.run_case("idle:2 cs:45 ch:%d target:21 idle:2 mark t1:60 t1:0 t16:20 r9 t16:19 t16:19 t1:60 t1:0 idle:16" % ch,
                                  push=push, foll=foll, exe=exe)
                self.assertEqual(r["target"], "19.0" if foll else "21.0", "precondition: Follow works, " + where)
                calls = [e for e in r["after"] if e.split("=")[0] in ("Q1", "C1", "O1", "X1")]
                self.assertEqual(calls, [], "thermostat frames touched the control setpoint, " + where)
                got = (sorted(set(self.values(r["after"], "S1"))), sorted({e for e in r["after"] if e in ("H0", "H1")}))
                self.assertEqual(got, (["2D00"], ["H%d" % ch]), "MsgID 1 and CH bit at the boiler, " + where)
                seen[push, foll] = got
            self.assertEqual(len({str(v) for v in seen.values()}), 1, "Push and Follow on equal off: %s" % seen)

    def test_ac5_thermostat_does_not_change_control_setpoint_or_ch(self):
        self.check_control()

    def test_ac5_control_without_sat_the_thermostat_does_set_msgid1(self):     # control: the harness can see such a write
        r = self.run_case("idle:2 mark t1:60 idle:2", push=0, sat=0)
        self.assertEqual(self.values(r["after"], "S1"), ["3C00"])
        self.assertIn("H1", r["after"])

    # --- mutants: compiled first, so only a wrong result counts as red --------------------------------------------------
    def mutant(self, name, check, message, needs_fix=False):
        if ENV_MUTANT:
            self.skipTest("the main build already is mutant " + ENV_MUTANT)
        if needs_fix and not self.fixed:
            self.skipTest("mutant of the TASK-3571 code, which this older source does not have")
        exe, _ = self.build(name)
        with self.assertRaisesRegex(AssertionError, message) as cm:
            check(exe)
        print("\nmutant %s is red: %s" % (name, " / ".join(str(cm.exception).split("\n"))), file=sys.stderr)

    def test_mutant_ac3_served_still_writes(self):
        # Red on the queue and cache, not on the wire: otdRemoteWriteStep() drops the queued 21.0 on the next pass, before it is sent.
        self.mutant("ac3_served_still_writes", self.check_alternation, "headed for the boiler", needs_fix=True)

    def test_mutant_ac3_no_release_rule(self):
        self.mutant("ac3_no_release_rule", self.check_release, "three mismatches keep", needs_fix=True)

    def test_mutant_ac4_no_t_frame(self):
        self.mutant("ac4_no_t_frame", self.check_follow_dial, "dialled 19.0 must become the target")

    def test_mutant_ac5_no_sat_guard(self):
        self.mutant("ac5_no_sat_guard", self.check_control, "touched the control setpoint")


if __name__ == "__main__":
    unittest.main(verbosity=2)
