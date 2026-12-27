#!/usr/bin/env python3
"""TASK-1728: a thermostat that appears after the OT-Direct boot detection must be followed.

Field report (public beta 750, OTGW32): the gateway was powered first, the thermostat about 20 s later, the boiler after
that. The boot detection had found no thermostat and put the gateway in master mode for that boot. From then on the
gateway answered the thermostat itself and went on sending the boiler its own frames.

Robert, 2026-12-23 17:05: "Als je een thermostaat aangesloten ziet dan MOET je stoppen zelf berichten te genereren als in
standalone mode. Dan moet je gelijk omschakelen naar het volgen van de thermostaat."

The judge is the bus, not the name of a mode: every check looks at the frames that reach the boiler port and at the answers
on the thermostat port. So the test does not prescribe a remedy.

REAL code, cut from src/OTGW-firmware/OTDirect.ino and compiled with a host compiler: everything
tests/test_otd_gateway_alt_slots.py cuts (schedule, queue, overrides, scheduleMasterRequest(), loopOTDirect(), the answer
path), plus the tail of initOTDirect() from "9. Auto-detect" to its end (the 5 s detection, the restored commands, the boot
handshake), otdBootHandshake(), otdRestorePersistedCommands(), applyOTDirectMode(), resetTransientState(),
handleMasterModeSlaveFrame(), checkThermostatTimeout() and the write/override helpers.
STUBBED: the two ports, the boiler, the thermostat, millis(), the timers, SAT (off, or on with commands given once; its control loop is not here), web socket, logs. A boiler that is not
there gives a timeout after 1 s, as the library does. Opening the thermostat port after end() costs 1 s (library begin()).
NOT covered: real bus timing, a real thermostat or boiler, the control loop of SAT, the PIC path, the release rule of a TT=/TC= override
(onThermostatMsgID16() is a stub here).

A master mode the USER chose switches too (Robert, 2026-12-23 18:41: "ja zelf ingestelde master mode, moet omschakelen naar
gateway mode zodra er een thermostaat gezien wordt"). The stored mode is not changed. Choosing master mode while a thermostat
is connected stores the choice and keeps gateway mode with every command in force.

All frames are synthetic. Only the order of events comes from the report.

Old code:  OTGW_OTD_INO=<older OTDirect.ino> python tests/test_otd_late_thermostat_1728.py
Run:       python tests/test_otd_late_thermostat_1728.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_otd_gateway_alt_slots as alt  # noqa: E402  (module import: its TestCase is not collected here)

# A remedy that only switches the mode at the first frame. It follows the thermostat but wipes the user's commands:
# used to show that the "nothing is lost" check can go red.
NAIVE = ("  applyOTDirectMode(OTD_MODE_GATEWAY, true);\n", "  applyOTDirectMode(OTD_MODE_GATEWAY);\n")


# A frame that waits when master mode starts with the thermostat port off is used after all: it switches straight back.
PENDING = ("  if (!IS_MASTER_MODE() || settings.otd.bEnableSlave) return;\n  otSlaveFramePending = false;\n", "  return;\n")
# Master mode chosen with a thermostat connected is applied at once: the commands are gone and the next frame switches back.
APPLIED = ("settings.otd.bEnableSlave && otdThermostatServed()) ? OTD_MODE_GATEWAY", "false) ? OTD_MODE_GATEWAY")

# GW=R restarts both lines and hears nothing for about 2.1 s; without this line that counts as silence of the thermostat.
RESTART = ("      if (state.otd.bThermostatConnected) otLastThermostatMs = millis();\n", "")


def swap(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("anchor occurs %d times, expected 1: %r" % (text.count(old), old))
    return text.replace(old, new)


def pre():
    p = alt.PRE
    for stub in ("static void applyOTDirectMode(OTDirectMode) {}\n",
                 "static void otdApplyChosenMode(OTDirectMode) {}   // TASK-3775, real in tests/test_otd_stored_commands_3775.py\n",
                 "static void handleMasterModeSlaveFrame(unsigned long) {}\n",
                 "static void checkThermostatTimeout() {}\n",
                 "static void otdFollowLateThermostat() {}   // TASK-1728, real in tests/test_otd_late_thermostat_1728.py\n",
                 "static OTDirectMode otdModeToRun(OTDirectMode m) { return m; }   // TASK-1728, real in tests/test_otd_late_thermostat_1728.py\n",
                 "static void clearWriteOverride(uint8_t) {}\n",
                 "  void end() {}   // TASK-1728: loopOTDirect() closes the thermostat port, real in tests/test_otd_late_thermostat_1728.py\n",
                 "static void otdRemoteWriteStep() {}"):
        p = swap(p, stub, "")
    p = swap(p, "static bool satOwnsControlSetpoint() { return false; }",
             "static bool g_sat = false;\nstatic bool satOwnsControlSetpoint() { return g_sat; }")
    # ports: a closed port hears nothing; opening a closed one blocks 1 s; an open one returns at once
    p = swap(p, "  void process() {}\n",
             "  void process() {}\n  bool open = true;\n"
             "  template <class A, class B> bool begin(A, B) { if (open) return false; open = true; g_now += 1000; return true; }\n"
             "  template <class A> bool begin(A a) { return begin(a, a); }   // the boiler port\n"
             "  int ends = 0;\n  void end() { open = false; ends++; }\n"
             "  bool isValidResponse(unsigned long r) { return OpenTherm::isValidResponse(r); }\n")
    # the 1 s block of loopOTDirect() runs here; it is where the thermostat's presence is judged today
    p = swap(p, '  if (strcmp(name, "timerOTSchedule") != 0) return false;\n',
             '  static uint32_t secLast = 0;\n'
             '  if (strcmp(name, "timerOTDStatus") == 0) { if (g_now - secLast < 1000) return false; secLast = g_now; return true; }\n'
             '  if (strcmp(name, "timerOTSchedule") != 0) return false;\n')
    p = swap(p, "struct { bool bThermostatConnected; } otd;",
             "struct { bool bThermostatConnected; OTRemoteOverrideMode eOverrideMode; uint16_t iOverrideF88; } otd;")
    p = swap(p, "struct { bool bEnableSlave; int iMode; uint16_t iMsgInterval = 1000;\n",
             "struct { bool bEnableSlave = true; int iMode = 1; uint16_t iMsgInterval = 1000; bool bAutoDetect = true, bSummerMode = false; int iVentSetpoint = 0;\n"
             "    uint8_t iDhwOverride = 0xFF; float fDhwSetpoint = 0, fMaxChSetpoint = 0; bool bIgnoreTransitions = true, bOverrideHB = true;\n"
             "    char sUnknownIds[64] = \"\";\n")   # the ventilation settings of the shared text follow
    p = swap(p, "  bool isReady() { return !waiting || answered; }\n", "  bool isReady() { return open && (!waiting || answered); }   // as the library: a closed port is not ready\n")
    return p + r"""
#define HAS_BYPASS_RELAY 0
typedef const char* PGM_P;
static size_t strlcpy_P(char* d, const char* s, size_t n) { snprintf(d, n, "%s", s); return strlen(s); }
static void slaveISR() {}
static bool otdWriteRefused = false;
template <class T> static void otdEnableRmtTx(T&) {}
static void otDirectBridgeWriteLine(const char*, size_t) {}
static std::string g_events;
static void processOT(const char* s, int) { g_events += s; g_events += ";"; }
static void feedWatchDog() {}
static void world();                    // one simulated millisecond step of thermostat and boiler
static void delay(uint32_t ms) { while (ms--) { g_now++; world(); } }
static unsigned long otdBootSend(unsigned long r);
static void clearWriteOverride(uint8_t msgId);
static void otdRemoteWriteStep();
static void checkThermostatTimeout();
static void otdFollowLateThermostat();   // only declared on code from before the fix
static void otdApplyChosenMode(OTDirectMode newMode);   // the same, TASK-3775
static void otdRestoreStored();
static int g_satShAgain = 0; static void satMaxTSetSendAgain() { g_satShAgain++; }   // TASK-3775, real in tests/test_sat_max_tset.py; asked at every restore
static OTDirectMode otdModeToRun(OTDirectMode chosen);   // the same
static void updateSetting(const char* field, const char* value);
#ifndef snprintf_P
#define snprintf_P snprintf
#endif
static void handleMasterModeSlaveFrame(unsigned long frame);
@APPLY@
static void clearRemoteOverride();
"""


def boot_tail(src):
    a = src.index("  // 9. Auto-detect thermostat presence")
    return "static void bootTail() {\n" + src[a:src.index("\n}\n", a) + 3]


def gw_reset(src, have):
    """The real text of the GW=R branch, up to the banner."""
    a = src.index('      OTDDebugTln(F("OTD: full gateway reset"));')
    need = (("otdPsValues", "static uint16_t otdPsValues[4];\n"), ("otHideReports", "static bool otHideReports = false;\n"),
            ("otSummaryPending", "static bool otSummaryPending = false;\n"), ("masterISR", "static void masterISR() {}\n"),
            ("otdTimingHook", "static void otdTimingHook() {}\n"))
    return ("".join(line for name, line in need if name not in have) + "static void gwReset() {\n"
            + src[a:src.index("      // TASK-1804 B4", a)] + "}\n")


def extra(src, have):
    """The functions the alt-slots slices do not hold. `have` is what is already there."""
    heads = (r"^static bool enqueueWriteCommand\(", r"^static void clearWriteOverride\(", r"^static bool otdWriteRemoteOverride\(",
             r"^static void otdQueueOverrideClear\(",
             r"^static void otdReleaseRemoteWrites\(", r"^static void otdRemoteWriteStep\(", r"^static void clearRemoteOverride\(", r"^static void otdClearOverrideCommand\(", r"^static void setRemoteOverride\(",
             r"^static void otdFlushCmdQueue\(", r"^static void clearAllResponseModifiers\(", r"^static void resetTransientState\(", r"^static bool otdModeKeepsState\(", r"^static void applyOTDirectMode\(", r"^static void otdApplyChosenMode\(",
             r"^static void checkThermostatTimeout\(", r"^static void otdFollowLateThermostat\(", r"^static OTDirectMode otdModeToRun\(", r"^static void setOTDirectMode\(", r"^static void handleMasterModeSlaveFrame\(",
             r"^static void otdRestorePersistedCommands\(", r"^static void otdRestoreStored\(", r"^static void otdBootHandshake\(")
    out = []
    for h in heads:
        if any(n in h and n not in src for n in ("otdFollowLateThermostat", "otdModeToRun", "otdModeKeepsState", "otdApplyChosenMode", "otdRestoreStored",
                                               "otdQueueOverrideClear", "otdClearOverrideCommand")):
            continue                     # code from before the fix (TASK-1728, TASK-3860)
        body = alt.construct(src, h + r"[^;\n]*\)\s*\{")     # the definition, not a declaration higher up in the file
        if "\n" + body.split("\n", 1)[0] not in have:
            out.append(body)
    return "\n".join(out)


MAIN = r"""
// updateSetting() of settingStuff.ino for OTDmode: store the value and leave the mode to the next pass (otdModeSettingChanged())
static void updateSetting(const char*, const char* value) { settings.otd.iMode = atoi(value); otdModeSettingPending = true; }
// ---- the world: a boiler and a thermostat that can be absent -------------------
static bool g_boiler = false, g_thermostat = false, g_badParity = false;
static std::vector<unsigned long> g_stream;
static size_t g_pos = 0;
static uint32_t g_nextT = 0;
struct TFrame { unsigned long frame; uint32_t at; size_t sentBefore, repliesBefore; bool claimed = false; };
static std::vector<TFrame> g_t;
static uint8_t idOf(unsigned long f) { return (uint8_t)((f >> 16) & 0xFF); }
static uint8_t typeOf(unsigned long f) { return (uint8_t)((f >> 28) & 7); }
static unsigned long frameOf(unsigned type, unsigned id, uint16_t data) {
  unsigned long f = ((unsigned long)type << 28) | ((unsigned long)id << 16) | data; setOTParityBit(f); return f;
}
static void world() {
  if (g_thermostat && g_now >= g_nextT) {
    g_nextT = g_now + 1000;
    const unsigned long f = g_stream[g_pos++ % g_stream.size()];
    g_t.push_back({ f, g_now, otMaster.sent.size(), otSlave.sent.size() });
    if (otSlave.open) handleSlaveRequest(f, g_badParity ? OpenThermResponseStatus::INVALID : OpenThermResponseStatus::SUCCESS);
  }
  if (!otMaster.waiting || otMaster.answered) return;
  const uint32_t age = g_now - otMaster.sentAt.back();
  if (g_boiler && age >= 40) {
    const unsigned long q = otMaster.sent.back(); const uint8_t id = idOf(q), type = typeOf(q);
    if (id == 127) otMaster.response = frameOf(7, id, 0);
    else if (type == 1) otMaster.response = frameOf(5, id, q & 0xFFFF);
    else if (id == 0) otMaster.response = frameOf(4, 0, (q & 0xFF00) | 0x0A);
    else otMaster.response = frameOf(4, id, (uint16_t)(0x1000 + id));      // a value only the boiler gives
    otMaster.status = OpenThermResponseStatus::SUCCESS; otMaster.answered = true;
  } else if (!g_boiler && age >= 1000) {
    otMaster.response = 0; otMaster.status = OpenThermResponseStatus::TIMEOUT; otMaster.answered = true;
  }
}
static unsigned long otdBootSend(unsigned long r) {
  otMaster.sendRequestAsync(r);
  while (!otMaster.isReady()) delay(1);
  return otMaster.status == OpenThermResponseStatus::SUCCESS ? otMaster.response : 0;
}
#ifndef FROST_STEP
#define FROST_STEP()
#endif
static void run(uint32_t ms) { for (uint32_t end = g_now + ms; g_now < end; ) { delay(1); FROST_STEP(); loopOTDirect(); } }

// The thermostat's status carries bit 3 (outside temperature compensation): no override of the gateway changes that bit and
// the gateway's own status never sets it, so it tells the two apart also with HW=0 or CS= in force.
// the thermostat asks no MsgID the boiler lacks, so no slot of the gateway's own is due (TASK-1707)
static void stream() {
  const unsigned ids[][3] = { {0,0,0x0B00}, {1,1,0x2D00}, {0,25,0}, {1,16,0x1500}, {0,0,0x0B00}, {1,24,0x1400}, {0,17,0}, {1,14,0x6400}, {0,9,0} };
  g_stream.clear(); for (auto& e : ids) g_stream.push_back(frameOf(e[0], e[1], (uint16_t)e[2]));
}

// Everything the user can have set, as one text: equal before and after the thermostat appears.
static bool ovr(uint8_t id, uint16_t v) { for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) if (otOverrides[i].msgId == id) return otOverrides[i].active && otOverrides[i].overrideValue == v; return false; }
static std::string userState() {
  char b[256]; int sr = 0, ui = 0;
  for (uint8_t i = 0; i < OT_RESPONSE_OVERRIDE_MAX; i++) if (otResponseOverrides[i].active && otResponseOverrides[i].msgId == 27 && otResponseOverrides[i].value == 0x0700) sr = 1;
  for (uint8_t i = 0; i < otUnknownIdCount; i++) if (otUnknownIds[i] == 33) ui = 1;
  snprintf(b, sizeof b, "CS:%d,MM:%d,SW:%d,SH:%d,VENT:%d,HW:%d,SR:%d,UI:%d,IT:%d,OH:%d", ovr(1, 0x2800), ovr(14, 0x3200), ovr(56, 0x3700),
           ovr(57, 0x4100), ovr(71, 35), (int)otDHWOverride, sr, ui, (int)otIgnoreTransitions, (int)otOverrideHB);
  return b;
}

struct Win { int own0 = 0, own = 0, thermo = 0; };
// frames on the boiler port from index `from`; each thermostat frame accounts for at most one of them
static Win window(size_t from, size_t to) {
  Win w;
  for (TFrame& t : g_t) t.claimed = false;
  for (size_t i = from; i < to; i++) {
    bool own = true;
    for (TFrame& t : g_t) if (!t.claimed && t.at <= otMaster.sentAt[i] && otMaster.sentAt[i] - t.at < 1000 && idOf(t.frame) == idOf(otMaster.sent[i]) && typeOf(t.frame) == typeOf(otMaster.sent[i])
                                    && (idOf(t.frame) != 0 || ((t.frame ^ otMaster.sent[i]) & 0x0800) == 0)) { own = false; t.claimed = true; break; }
    if (own) { w.own++; if (idOf(otMaster.sent[i]) == 0) w.own0++; } else w.thermo++;
  }
  return w;
}

int main(int argc, char** argv) {
  const std::string mode = argc > 1 ? argv[1] : "late";
  if (argc > 2) settings.otd.iMsgInterval = (uint16_t)atoi(argv[2]);
  stream();
  g_now = 1000;
  settings.otd.iDhwOverride = 0; settings.otd.fDhwSetpoint = 55; settings.otd.fMaxChSetpoint = 65; settings.otd.iVentSetpoint = 35;
  settings.otd.bIgnoreTransitions = false; settings.otd.bOverrideHB = false; strcpy(settings.otd.sUnknownIds, "33");
  if (mode == "slaveoff") settings.otd.bEnableSlave = false;
  if (mode == "first1") g_pos = 1;                      // the first frame ever is the WRITE of MsgID 1
  if (mode == "user" || mode == "userearly") { settings.otd.iMode = OTD_MODE_MASTER; otCurrentMode = OTD_MODE_MASTER; }
  const bool chooses = mode.rfind("choose", 0) == 0;    // the user chooses master mode while a thermostat is connected
  if (mode == "chooseoff") settings.otd.bEnableSlave = false;
  if (mode == "early" || mode == "userearly" || mode.rfind("stale", 0) == 0 || chooses) { g_thermostat = true; g_nextT = g_now + 700; }
  bootTail();                                           // the real detection, nobody on the bus
  if (mode == "firstpass") { g_thermostat = true; g_nextT = g_now; }   // pending at the first pass, SW= and SH= of the boot still queued
  else run(20000);                                      // alone: neither thermostat nor boiler
  printf("alone_own=%d\n", window(0, otMaster.sent.size()).own);
  if (mode == "state" || chooses) {                                // commands given while the gateway was alone
    enqueueWriteCommand(1, 0x2800, "CS"); otCSLastCommandMs = g_now; enqueueWriteCommand(14, 0x3200, "MM");
    otResponseOverrides[0].msgId = 27; otResponseOverrides[0].value = 0x0700; otResponseOverrides[0].active = true;
    run(300);
  }
  if (mode == "tc") { setRemoteOverride(OT_OVERRIDE_CONSTANT, 19.0f); run(20000); }   // written to the boiler: nobody is served
  if (mode == "bs") {                                   // a BS= room value under a TC= that was written to the boiler
    otdRoom16OvrSet = true; otdRoom16OvrF88 = 0x1480; setOverride(16, 0x1480);
    setRemoteOverride(OT_OVERRIDE_CONSTANT, 19.0f); run(20000);
  }
  if (mode == "gw2") { applyOTDirectMode(OTD_MODE_MONITOR); settings.otd.iMode = OTD_MODE_MONITOR; }   // GW=2 while auto-detect had chosen master
  const bool satCh0 = mode == "satch0";                 // the same with CH=0 given and a thermostat that does ask for heat
  if (mode == "sat" || satCh0) {                        // SAT on: its CS= and MM= came once, before the thermostat; SAT itself is not here to repeat them
    g_sat = true; enqueueWriteCommand(1, 0x2800, "CS"); otCSLastCommandMs = g_now; enqueueWriteCommand(14, 0x3200, "MM"); otChModeOff = satCh0; run(3000);
    g_stream.clear();                                   // a thermostat that asks for no heat: only SAT can set CH enable
    const unsigned ids[][3] = { {0,0,0x0A00}, {1,1,0x0A00}, {1,14,0x6400}, {1,56,0x2800}, {0,25,0} };
    for (auto& e : ids) g_stream.push_back(frameOf(e[0], e[1], (uint16_t)(e[2] | ((satCh0 && e[1] == 0) ? 0x0100 : 0))));
  }
#ifdef FROST
  if (mode == "frost") {                                // the frost guard sends CS=30 and CH=1 by itself, a minute after the boot
    run(60000); const int on = (int)state.sat.bFrostGuardActive, held = (int)ovr(1, 0x1E00);
    g_thermostat = true; g_nextT = g_now + 1; const uint32_t t0 = g_nextT; int endedMs = -1;
    while (g_now < t0 + 11000) { run(1); if (endedMs < 0 && !ovr(1, 0x1E00)) endedMs = (int)(g_now - t0); }
    g_boiler = true; const size_t n0 = otMaster.sent.size(); run(24000);
    int w1 = 0, w30 = 0, own = 0, thermo1 = 0;
    for (size_t i = n0; i < otMaster.sent.size(); i++) { const unsigned long f = otMaster.sent[i];
      if (typeOf(f) == 1 && idOf(f) == 1) { w1++; if ((f & 0xFFFF) == 0x1E00) w30++; if ((f & 0xFFFF) == 0x2D00) thermo1++; } }
    own = window(n0, otMaster.sent.size()).own;
    int cs = 0; for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) if (otOverrides[i].msgId == 1 && otOverrides[i].active) cs = 1;
    printf("on=%d held=%d ended_ms=%d guard=%d csovr=%d w1=%d w30=%d thermo1=%d own=%d mode=%d\n",
           on, held, endedMs, (int)state.sat.bFrostGuardActive, cs, w1, w30, thermo1, own, (int)otCurrentMode);
    return 0;
  }
#endif
  if (mode == "badparity") g_badParity = true;          // the library reports such a frame as INVALID
  if (mode == "samepass") {                             // one pass, with the gateway's own schedule overdue
    // finish the open request without loopOTDirect(): alone, that sends the next one in the pass that ends the last
    while (otMasterRequestActive) { if (otMaster.isReady()) handleMasterResponse(); else delay(1); }
    g_now += 2000; const size_t n0 = otMaster.sent.size(); const unsigned long f = frameOf(0, 0, 0x0B00);
    handleSlaveRequest(f, OpenThermResponseStatus::SUCCESS);
    loopOTDirect();
    int own = 0; for (size_t i = n0; i < otMaster.sent.size(); i++) if (!(idOf(otMaster.sent[i]) == 0 && (otMaster.sent[i] & 0x0800))) own++;
    printf("pass_sent=%d pass_own=%d pass_connected=%d pass_mode=%d\n", (int)(otMaster.sent.size() - n0), own, (int)state.otd.bThermostatConnected, (int)otCurrentMode);
  }
  if (mode == "losshour") {                              // TASK-3773: after an hour with a thermostat, how long do MsgID 0 and 25 wait?
    g_boiler = true; g_thermostat = true; g_nextT = g_now + 1; run(3600000);
    g_thermostat = false; while (state.otd.bThermostatConnected) run(1);
    const uint32_t t0 = g_now; const size_t n0 = otMaster.sent.size(); run(60000);
    uint32_t last[2] = { t0, t0 }, gap[2] = { 0, 0 }, frameGap = 0;
    for (size_t i = n0 + 1; i < otMaster.sent.size(); i++) if (otMaster.sentAt[i] - otMaster.sentAt[i - 1] > frameGap) frameGap = otMaster.sentAt[i] - otMaster.sentAt[i - 1];
    for (size_t i = n0; i < otMaster.sent.size(); i++) { const uint8_t id = idOf(otMaster.sent[i]); if (id != 0 && id != 25) continue;
      const int k = id ? 1 : 0; if (otMaster.sentAt[i] - last[k] > gap[k]) gap[k] = otMaster.sentAt[i] - last[k]; last[k] = otMaster.sentAt[i]; }
    for (int k = 0; k < 2; k++) if (g_now - last[k] > gap[k]) gap[k] = g_now - last[k];
    printf("loss_frames=%d loss_gap0=%u loss_gap25=%u loss_framegap=%u\n", (int)(otMaster.sent.size() - n0), (unsigned)gap[0], (unsigned)gap[1], (unsigned)frameGap);
    return 0;
  }
  if (mode == "choosemon") { applyOTDirectMode(OTD_MODE_MONITOR); settings.otd.iMode = OTD_MODE_MONITOR; run(500); }
  if (mode == "offlater" || mode == "offon") settings.otd.bEnableSlave = false;   // the port was opened when master mode started
  if (mode == "offon") { run(2000); settings.otd.bEnableSlave = true; }   // it stays closed until master mode starts again
  if (mode == "stale" || mode == "staleport") {          // the thermostat leaves around a reset; its own frames must come back
    g_thermostat = false;
    if (mode == "stale") resetTransientState();           // GW=R in gateway mode
    else { settings.otd.bEnableSlave = false; setOTDirectMode(OTD_MODE_MASTER); run(5000); setOTDirectMode(OTD_MODE_GATEWAY); }
    run(6000); const size_t n0 = otMaster.sent.size(); run(10000);
    printf("stale_own=%d stale_connected=%d stale_mode=%d\n", (int)(otMaster.sent.size() - n0), (int)state.otd.bThermostatConnected, (int)otCurrentMode);
    return 0;
  }
  if (mode == "stalethere" || mode == "stalegone") {     // GW=R while a thermostat is served; its last frame is 0.95 s old
    const size_t seen = g_t.size(); while (g_t.size() == seen) run(1);
    run(950); g_events.clear(); const uint32_t t0 = g_now;
    gwReset(); const uint32_t blocked = g_now - t0, back = g_now;
    if (mode == "stalethere") g_nextT = g_now + 500;     // frames during the restart are not heard; the next one comes half a second later
    else g_thermostat = false;
    int lostMs = -1; const size_t n0 = otMaster.sent.size();
    while (g_now < back + 6000) { run(1); if (lostMs < 0 && !state.otd.bThermostatConnected) lostMs = (int)(g_now - back); }
    printf("reset_blocked=%u reset_lost_ms=%d reset_line=%d reset_own=%d\n", (unsigned)blocked, lostMs,
           (int)(g_events.find("Thermostat disconnected") != std::string::npos), window(n0, otMaster.sent.size()).own);
    return 0;
  }
  const std::string before = userState();
  if (chooses) {                                        // on the settings page, or with GW=2
    if (mode == "chooseoff") handleSlaveRequest(frameOf(0, 0, 0x0B00), OpenThermResponseStatus::SUCCESS);   // still pending at the change
    if (mode == "choosepage") updateSetting("OTDmode", "3"); else setOTDirectMode(OTD_MODE_MASTER);
    run(1); printf("chosen_mode=%d chosen_connected=%d chosen_state=%s\n", (int)otCurrentMode, (int)state.otd.bThermostatConnected, userState().c_str());
  }
  if (mode == "queue") {                                // RR= and the WRITE 99 of HW=P live only in the queue
    otCmdEnqueue(frameOf(1, 4, 0x0100)); otCmdEnqueue(frameOf(1, 99, 0x1000)); g_thermostat = true; g_nextT = g_now;
  }
  if (mode == "savedwait") {                            // the first frame ever, a WRITE of MsgID 1, while a saved mode waits for the open request
    while (!otMasterRequestActive) run(1);
    updateSetting("OTDmode", "3"); handleSlaveRequest(frameOf(1, 1, 0x2D00), OpenThermResponseStatus::SUCCESS); loopOTDirect();
  }
  if (!g_thermostat) { g_thermostat = true; g_nextT = g_now + 137; }
  const uint32_t first = g_nextT;
  run(11000);                                           // the thermostat is there, the boiler not yet
  g_boiler = true;
  run(24000);
  const size_t end = otMaster.sent.size();
  size_t from = 0; while (from < end && otMaster.sentAt[from] < first) from++;
  const Win w = window(from, end);
  int inWin = 0, relayedAfterBoiler = 0, tAfterBoiler = 0, boilerAnswers = 0, asked = 0;
  int id1 = 0, id16 = 0, id24 = 0;
  for (size_t i = 0; i < g_t.size(); i++) if (g_t[i].at >= first) inWin++;
  // the last 20 s: thermostat and boiler are both settled
  for (const TFrame& t : g_t) if (t.at + 20000 > g_now && t.at + 1000 < g_now) {
    tAfterBoiler++;
    for (size_t i = t.sentBefore; i < otMaster.sent.size() && otMaster.sentAt[i] < t.at + 1000; i++)
      if (idOf(otMaster.sent[i]) == idOf(t.frame) && typeOf(otMaster.sent[i]) == typeOf(t.frame)) {
        relayedAfterBoiler++;
        if (typeOf(t.frame) == 1 && otMaster.sent[i] == t.frame) { if (idOf(t.frame) == 1) id1++; if (idOf(t.frame) == 16) id16++; if (idOf(t.frame) == 24) id24++; }
        break; }
    if (typeOf(t.frame) == 0 && idOf(t.frame) != 0) { asked++;
      if (t.repliesBefore < otSlave.sent.size() && (otSlave.sent[t.repliesBefore] & 0xFFFF) == (unsigned long)(0x1000 + idOf(t.frame)) && typeOf(otSlave.sent[t.repliesBefore]) == 4) boilerAnswers++; }
  }
  printf("port_open=%d port_ends=%d\n", (int)otSlave.open, otSlave.ends);
  printf("tframes=%d own=%d own0=%d followed=%d of=%d answers=%d asked=%d id1=%d id16=%d id24=%d\n", inWin, w.own, w.own0,
         relayedAfterBoiler, tAfterBoiler, boilerAnswers, asked, id1, id16, id24);
  { int w16 = 0, w100 = 0, r9 = 0, cs = 0; const size_t late = from;
    for (size_t i = late; i < end; i++) { if (typeOf(otMaster.sent[i]) == 1 && idOf(otMaster.sent[i]) == 100) w100++;
      if (typeOf(otMaster.sent[i]) == 1 && idOf(otMaster.sent[i]) == 16 && (otMaster.sent[i] & 0xFFFF) == 0x1300) w16++; }
    for (unsigned long a : otSlave.sent) if (idOf(a) == 9 && typeOf(a) == 4 && (a & 0xFFFF) == 0x1300) r9++;
    for (uint8_t i = 0; i < OT_OVERRIDE_COUNT; i++) if (otOverrides[i].msgId == 1 && otOverrides[i].active) cs = 1;
    printf("tc16=%d tc100=%d tc9=%d csovr=%d mode=%d stored=%d\n", w16, w100, r9, cs, (int)otCurrentMode, settings.otd.iMode); }
  { bool q4 = false, q99 = false, q56 = false, q57 = false;
    for (uint8_t i = otCmdTail; i != otCmdHead; i = (uint8_t)((i + 1) % OT_CMD_QUEUE_SIZE)) { if (otCmdQueue[i] == OTD_CMD_TOMBSTONE) continue;
      const uint8_t id = idOf(otCmdQueue[i]); q4 |= id == 4; q99 |= id == 99; q56 |= id == 56; q57 |= id == 57; }
    printf("q4=%d q99=%d q56=%d q57=%d bs16=%d\n", q4, q99, q56, q57, ovr(16, 0x1480)); }
  if (mode == "sat" || satCh0) {                        // every frame since the switch has to carry the held values
    int n[4] = {}, bad = 0;
    for (size_t i = from; i < end; i++) { const unsigned long f = otMaster.sent[i]; const uint16_t d = (uint16_t)(f & 0xFFFF);
      if (idOf(f) == 0) { n[0]++; if (((d & 0x0100) != 0) == satCh0) bad++; }
      if (typeOf(f) != 1) continue;
      if (idOf(f) == 1)  { n[1]++; if (d != 0x2800) bad++; }
      if (idOf(f) == 14) { n[2]++; if (d != 0x3200) bad++; }
      if (idOf(f) == 56) { n[3]++; if (d != 0x3700) bad++; } }
    printf("sat0=%d sat1=%d sat14=%d sat56=%d satbad=%d\n", n[0], n[1], n[2], n[3], bad);
  }
  if (mode == "gap") {                                  // one silence just under 3 s: no own frame may slip in
    g_thermostat = false; run(1750); g_thermostat = true; g_nextT = g_now + 1; const size_t g0 = end; run(5000);
    printf("gap_own=%d\n", window(g0, otMaster.sent.size()).own);
  }
  printf("before=%s\nafter=%s\n", before.c_str(), userState().c_str());
  // the thermostat goes away for 15 s and comes back
  g_thermostat = false; const size_t goneFrom = otMaster.sent.size(); const uint32_t goneAt = g_now;
  run(15000);
  size_t g5 = goneFrom; while (g5 < otMaster.sent.size() && otMaster.sentAt[g5] < goneAt + 5000) g5++;
  printf("gone_own_after5s=%d\n", (int)(otMaster.sent.size() - g5));
  g_thermostat = true; g_nextT = g_now + 137; const uint32_t back = g_nextT;
  run(15000);
  size_t b0 = 0; while (b0 < otMaster.sent.size() && otMaster.sentAt[b0] < back) b0++;
  const Win wb = window(b0, otMaster.sent.size());
  printf("back_own=%d back_own0=%d back_followed=%d\n", wb.own, wb.own0, wb.thermo);
  printf("events=%s\n", g_events.c_str());
  return 0;
}
"""


# Without this line a thermostat that returns in gateway mode counts as connected only at the next one-second tick.
TICK = ("    if (otCurrentMode == OTD_MODE_GATEWAY && !state.otd.bThermostatConnected) checkThermostatTimeout();\n", "")


def braced(src, head):
    """The text from `head` to the brace that closes its first '{'."""
    if src.count(head) != 1:
        raise RuntimeError("anchor occurs %d times: %r" % (src.count(head), head))
    a = src.index(head)
    depth, i = 0, src.index("{", a)
    while True:
        depth += {"{": 1, "}": -1}.get(src[i], 0)
        i += 1
        if depth == 0:
            return src[a:i]


SAT_INO = alt.REPO / "src" / "OTGW-firmware" / "SATcontrol.ino"   # also when OTGW_OTD_INO names older code
THERMOSTAT_SEEN = "  in.thermostatAsks = asks;\n"


def frost(otd, blind=False):
    """The real frost guard of SATcontrol.ino and the real CS= branch of OT-Direct, for the build with FROST.
    Not real here: the bus presence (a T line within 30 s, the rule of evaluateOTBusLiveness()), the text of the CS= value
    and the room, which stays at 5 C. What the thermostat asks is not fed here, so it counts as asking (ADR-379 point 1). blind: a guard that does not see the thermostat, to show that the check can go red."""
    import test_sat_frost_guard as fg
    sat = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
    service = braced(sat, "static void satFrostGuardService()\n")
    if blind:
        service = swap(service, THERMOSTAT_SEEN, "  in.thermostatAsks = false;\n")
    return ("""
#define SATDebugTf(...)  ((void)0)
#define SATDebugTln(...) ((void)0)
static const uint32_t SAT_CS_REPEAT_MS = 30000UL;
static bool _sat_releasePending = false, _sat_frostUserCsSeen = false;
static float _sat_frostUserCsValue = 0; static uint32_t _sat_frostUserCsMs = 0;
static bool isFlashing() { return false; }
static uint32_t platformUptimeSeconds() { return g_now / 1000UL; }   // the boot clock; no wrap within these runs
static float satFrostRoomTemp(uint8_t* srcOut) { *srcOut = 3; return 5.0f; }
static uint8_t _sat_frostRoomSrc = 0; static bool _sat_frostUserCsReplaced = false;
static bool satFrostRoomSourceOff() { return false; }
// TASK-3780: SAT is off here, so its own silence, its edge and a boiler fault play no part
static bool satBootSilenceOver() { return true; }
static bool satBoilerFaultNow() { return false; }
static void satFrostSatEdge() {}
""" + fg.cut_block(sat) + """
static SatFrostThermostat _sat_frostTh;
static bool     _sat_frostActive  = false;
static uint32_t _sat_frostRoomMs = 0;
static uint32_t _sat_frostSendMs  = 0;
static uint32_t _sat_frostEvalMs  = 0;
static void otDirectBridgeProcessStatus(const char*) {}
static void synthesizeResponse(const char*, const char*) {}
static const uint8_t OTD_PIC_PERCENT = 2;
static const char* otdPicFloatF88(const char* s, uint8_t, uint16_t& out) { out = (uint16_t)(atof(s) * 256.0); return nullptr; }
static void otdPicPrintF88(uint16_t, char* b, size_t) { b[0] = 0; }
static bool csCommand(const char* buf, const char* value) {
  const char cmd0 = buf[0], cmd1 = buf[1]; char rspBuf[16];
""" + braced(otd, "  if (cmd0 == 'C' && cmd1 == 'S') {\n") + """
  return true;
}
static bool satFrostSend(const char* cmd) {
  if (!strncmp(cmd, "CS=", 3)) return csCommand(cmd, cmd + 3);
  if (!strcmp(cmd, "CH=1")) { otChModeOff = false; return true; }
  fprintf(stderr, "unexpected command %s\\n", cmd); exit(3);
}
""" + braced(sat, "static bool satFrostSendHeat()\n") + "\n" + service + """
static void frostStep() { state.otBus.bThermostatState = g_lastT != 0 && g_now - g_lastT < 30000; satFrostGuardService(); }
#define FROST
#define FROST_STEP() frostStep()
""")


def source(ino, naive=False, with_frost=None):
    src = Path(ino).read_text(encoding="utf-8").replace("\r\n", "\n")
    if naive:
        src = swap(src, *(naive if isinstance(naive, tuple) else NAIVE))
    enums, statics, types = alt.lib_and_types()
    keep = ", bool keepState = false" if "bool keepState" in src else ""
    p = pre().replace("@APPLY@", "static void applyOTDirectMode(OTDirectMode newMode%s);" % keep).replace("@LIB_ENUMS@", enums).replace("@LIB_STATICS@", statics).replace("@TYPES@", types)
    s = alt.slices(src)
    if with_frost is None:
        return p + s + extra(src, s) + boot_tail(src) + gw_reset(src, p + s) + MAIN
    p = swap(p, "struct { bool bOnline; SatBoilerFeed feedTret; } otBus;",
             "struct { bool bOnline; SatBoilerFeed feedTret; bool bGatewayModeKnown = false, bGatewayMode = false, bThermostatState = false; } otBus;")
    p = swap(p, "struct { bool bActive; } sat; } state;",
             "struct { bool bActive; bool bOutsideTempMissing = false, bFlowTempMissing = false, bSafetyTripped = false, bOtLinkLost = false, bFrostGuardActive = false; int eFrostGuardState = 0, iFrostGuardRoomSrc = 0; float fFrostGuardRoom = 0; } sat; } state;")
    p = swap(p, "static void bridgeFrameToParser(char prefix, unsigned long frame) { ",
             "static uint32_t g_lastT = 0;\nstatic void bridgeFrameToParser(char prefix, unsigned long frame) { if (prefix == 'T') g_lastT = g_now; ")
    have = p + s + extra(src, s)
    stamp = "" if "static uint32_t otdCsc2ExpiryStamp(" in have else alt.construct(src, r"^static uint32_t otdCsc2ExpiryStamp\(")
    return have + stamp + frost(src, with_frost == "blind") + boot_tail(src) + gw_reset(src, have) + MAIN


class LateThermostat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = cls.build("t", False)

    @classmethod
    def build(cls, name, naive, with_frost=None):
        cpp = Path(cls.tmp.name) / (name + ".cpp")
        cpp.write_text(f'#include "{alt.REPO}/src/OTGW-firmware/controlRevision.h"\n' + source(alt.OTD_INO, naive, with_frost), encoding="utf-8-sig")
        exe = alt.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if exe is None:
            raise unittest.SkipTest("no C++ compiler")
        return exe

    def go(self, mode, exe=None, mi=1000):
        p = subprocess.run([str(exe or self.exe), mode, str(mi)], capture_output=True, text=True, timeout=60)
        if p.returncode:      # a crash is never a red result
            raise RuntimeError("harness exit %d: %s" % (p.returncode, p.stderr))
        r = {}
        for tok in p.stdout.replace("\n", " ").split(" "):
            if "=" in tok:
                k, v = tok.split("=", 1)
                r[k] = int(v) if v.lstrip("-").isdigit() else v
        return r

    # --- controls: green before and after the fix -------------------------------------------------------------------
    def test_control_alone_the_gateway_sends_its_own_frames(self):
        self.assertGreater(self.go("late")["alone_own"], 10)

    def test_control_a_thermostat_present_at_boot_is_followed(self):
        r = self.go("early")
        self.assertEqual(r["own0"], 0, r)
        self.assertEqual(r["followed"], r["of"], r)
        self.assertEqual(r["answers"], r["asked"], r)

    def test_3773_after_an_hour_with_a_thermostat_the_old_values_do_not_go_first(self):
        r = self.go("losshour")
        # TASK-3774: one frame per second, and MsgID 0 every 2 s, or 3 s while IDs are still unknown (before: more than 60 frames and 2 s)
        self.assertGreaterEqual(r["loss_frames"], 55, r)
        self.assertLessEqual(r["loss_framegap"], 1150, r)   # between any two frames (spec v4.2 :1101)
        self.assertLessEqual(r["loss_gap0"], 3000, r)       # between two status frames (ADR-378)
        self.assertLessEqual(r["loss_gap25"], 16000, r)

    # --- AC 1 -------------------------------------------------------------------------------------------------------
    def test_ac1_no_own_frame_after_the_first_thermostat_frame(self):
        r = self.go("late")
        self.assertGreater(r["tframes"], 30, r)
        self.assertEqual((r["own0"], r["own"]), (0, 0), r)

    # --- AC 2 -------------------------------------------------------------------------------------------------------
    def test_ac2_every_thermostat_frame_reaches_the_boiler(self):
        r = self.go("late")
        self.assertGreater(r["of"], 15, r)
        self.assertEqual(r["followed"], r["of"], r)

    def test_ac2_the_writes_of_msgid_1_16_and_24_reach_the_boiler_unchanged(self):
        r = self.go("late")
        self.assertTrue(r["id1"] and r["id16"] and r["id24"], r)

    def test_ac2_the_answer_of_the_boiler_goes_back(self):
        r = self.go("late")
        self.assertGreater(r["asked"], 3, r)
        self.assertEqual(r["answers"], r["asked"], r)

    def test_limit_with_the_thermostat_port_switched_off_nothing_is_heard(self):
        # OTDenableslave off: master mode closes the thermostat port, so there is no frame to switch on. A known limit, kept
        # here so that a change of it is seen. The default is on.
        r = self.go("slaveoff")
        # "followed" does not count here: the gateway's own reads can look like the thermostat's. An answer to the thermostat
        # and its own writes cannot.
        self.assertGreater(r["asked"], 3, r)
        self.assertEqual((r["mode"], r["answers"], r["id1"], r["id16"], r["id24"]), (3, 0, 0, 0, 0), r)

    # --- AC 3 -------------------------------------------------------------------------------------------------------
    ALL = "CS:1,MM:1,SW:1,SH:1,VENT:1,HW:0,SR:1,UI:1,IT:0,OH:0"

    def test_ac3_nothing_the_user_set_is_lost(self):
        r = self.go("state")
        self.assertEqual((r["before"], r["after"]), (self.ALL, self.ALL), r)

    def test_ac3_can_go_red_a_bare_mode_switch_wipes_the_commands(self):
        if alt.OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n").count(NAIVE[0]) != 1:
            self.skipTest("code from before the fix: there is no late switch to spoil")
        r = self.go("state", self.build("naive", True))
        self.assertEqual(r["before"], self.ALL, r)
        self.assertNotEqual(r["after"], self.ALL, r)

    # --- AC 4 -------------------------------------------------------------------------------------------------------
    def test_ac4_own_frames_again_when_the_thermostat_is_gone_and_followed_again_when_it_is_back(self):
        for mi in (1000, 100):
            with self.subTest(mi=mi):
                r = self.go("late", mi=mi)
                self.assertGreater(r["gone_own_after5s"], 5, r)
                self.assertEqual((r["back_own0"], r["back_own"]), (0, 0), r)
                self.assertGreater(r["back_followed"], 10, r)

    def test_ac4_the_return_check_can_go_red_when_only_the_one_second_tick_sees_it(self):
        if alt.OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n").count(TICK[0]) != 1:
            self.skipTest("code from before the fix")
        # At MI=100: with the default of 1000 ms (TASK-3774) no own frame falls in the second that this spoiled code is late.
        self.assertGreater(self.go("late", self.build("tick", TICK), mi=100)["back_own"], 0)

    def test_ac1_no_own_frame_in_the_pass_of_the_switch(self):
        r = self.go("samepass")
        self.assertEqual((r["pass_sent"], r["pass_own"], r["pass_connected"], r["pass_mode"]), (1, 0, 1, 1), r)

    def test_control_frames_with_wrong_parity_do_not_switch(self):
        r = self.go("badparity")
        self.assertEqual(r["mode"], 3, r)
        self.assertGreater(r["own0"], 10, r)

    def test_ac4_a_silence_just_under_3_s_brings_no_own_frame(self):
        self.assertEqual(self.go("gap")["gap_own"], 0)

    # --- the first frame is a write of the control setpoint, or a TC= was written to the boiler before ---------------
    def test_a_first_write_of_msgid_1_leaves_no_override_behind(self):
        # master mode turns this write into a CS= override; in gateway mode it would hold the thermostat's later values back
        self.assertEqual(self.go("first1")["csovr"], 0)

    def test_the_first_frame_while_a_saved_mode_still_waits(self):
        r = self.go("savedwait")
        self.assertEqual((r["csovr"], r["mode"], r["stored"], r["before"]), (0, 1, 3, r["after"]), r)

    def test_a_tc_written_to_the_boiler_becomes_the_answer_to_msgid_9(self):
        r = self.go("tc")
        self.assertEqual((r["tc16"], r["tc100"]), (0, 0), r)      # ADR-223: no write of 16 or 100 for TT=/TC= in gateway mode
        self.assertGreater(r["tc9"], 0, r)

    def test_a_room_value_under_the_tc_stays(self):
        r = self.go("bs")
        self.assertEqual((r["bs16"], r["tc16"], r["tc100"]), (1, 0, 0), r)

    def test_ac3_one_shot_commands_stay_queued(self):
        r = self.go("queue")
        self.assertEqual((r["q4"], r["q99"], r["own"]), (1, 1, 0), r)

    def test_a_frame_already_pending_at_the_first_pass(self):
        r = self.go("firstpass")
        self.assertEqual((r["own"], r["q56"], r["q57"]), (0, 1, 1), r)
        self.assertEqual((r["followed"], r["before"]), (r["of"], r["after"]), r)

    def test_control_gw2_given_while_the_firmware_had_chosen_master_stays_monitor(self):
        r = self.go("gw2")
        self.assertEqual((r["mode"], r["own"]), (2, 0), r)

    # --- SAT on -----------------------------------------------------------------------------------------------------
    def sat_result(self, exe=None, mode="sat"):
        r = self.go(mode, exe)
        self.assertEqual((r["mode"], r["own"]), (1, 0), r)     # first: the counts below mean nothing while the gateway sends itself
        for k in ("sat0", "sat1", "sat14", "sat56"):
            self.assertGreater(r[k], 2, (k, r))
        return r

    def test_sat_values_and_the_stored_sw_hold_from_the_first_frame_without_a_resend(self):
        r = self.sat_result()
        self.assertEqual((r["mode"], r["own"], r["satbad"]), (1, 0, 0), r)

    def test_sat_ch0_holds_against_a_thermostat_that_asks_for_heat(self):
        r = self.sat_result(mode="satch0")
        self.assertEqual((r["mode"], r["own"], r["satbad"]), (1, 0, 0), r)

    def test_sat_check_can_go_red_when_the_switch_wipes_the_commands(self):
        if alt.OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n").count(NAIVE[0]) != 1:
            self.skipTest("code from before the fix")
        exe = self.build("naivesat", True)
        for mode in ("sat", "satch0"):
            self.assertGreater(self.sat_result(exe, mode)["satbad"], 0, mode)

    # --- master mode chosen by the user -----------------------------------------------------------------------------
    def test_a_stored_master_mode_switches_too_and_stays_stored(self):
        for mode in ("user", "userearly"):               # the thermostat 20 s after boot, and already there at boot
            r = self.go(mode)
            self.assertEqual((r["mode"], r["stored"], r["own0"], r["own"]), (1, 3, 0, 0), (mode, r))
            self.assertEqual((r["followed"], r["before"]), (r["of"], r["after"]), (mode, r))

    def test_master_mode_chosen_with_a_thermostat_is_stored_and_loses_nothing(self):
        for mode in ("choosegw2", "choosepage", "choosemon"):   # GW=2, the settings page, GW=2 from monitor mode
            r = self.go(mode)
            self.assertEqual((r["chosen_mode"], r["mode"], r["stored"], r["own0"]), (1, 1, 3, 0), (mode, r))
            self.assertEqual((r["before"], r["chosen_state"], r["after"]), (self.ALL,) * 3, (mode, r))
            self.assertEqual(r["followed"], r["of"], (mode, r))

    def test_master_mode_chosen_can_go_red_when_it_is_applied_at_once(self):
        if alt.OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n").count(APPLIED[0]) != 1:
            self.skipTest("code from before the fix")
        r = self.go("choosegw2", self.build("applied", APPLIED))
        self.assertEqual(r["before"], self.ALL, r)
        self.assertNotEqual(r["after"], self.ALL, r)

    def test_master_mode_chosen_with_the_thermostat_port_off_runs(self):
        # OTDenableslave off: master mode closes the port, so the thermostat cannot switch it back
        r = self.go("chooseoff")
        self.assertEqual((r["chosen_mode"], r["mode"], r["stored"]), (3, 3, 3), r)
        self.assertEqual((r["chosen_connected"], r["port_open"]), (0, 0), r)      # no longer connected at the change itself
        self.assertGreater(r["own0"], 10, r)

    def test_the_port_off_check_can_go_red_when_a_pending_frame_is_used(self):
        if alt.OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n").count(PENDING[0]) != 1:
            self.skipTest("code from before the fix")
        exe = self.build("pending", PENDING)
        self.assertEqual(self.go("offlater", exe)["mode"], 1)
        # here only the pass after the choice shows it: the choice is saved too, and the saved mode is applied again later
        self.assertEqual(self.go("chooseoff", exe)["chosen_mode"], 1)

    def test_switching_the_port_off_while_master_runs_counts_at_once(self):
        # Robert, 2026-12-23: the gateway ignores the thermostat from then on
        r = self.go("offlater")
        self.assertGreater(r["asked"], 3, r)
        self.assertEqual((r["mode"], r["answers"], r["id1"], r["id16"], r["id24"]), (3, 0, 0, 0, 0), r)
        self.assertGreater(r["own0"], 10, r)
        self.assertEqual((r["port_open"], r["port_ends"], r["before"]), (0, 1, r["after"]), r)

    def test_switching_the_port_on_again_waits_for_the_next_start_of_master_mode(self):
        r = self.go("offon")
        self.assertEqual((r["mode"], r["port_open"], r["port_ends"], r["answers"]), (3, 0, 1, 0), r)

    # --- a reset while the thermostat leaves ------------------------------------------------------------------------
    def test_own_frames_come_back_when_the_thermostat_left_around_a_reset(self):
        for mode in ("stale", "staleport"):     # GW=R; master mode with the port off and then gateway mode
            r = self.go(mode)
            self.assertEqual((r["stale_mode"], r["stale_connected"]), (1, 0), (mode, r))
            self.assertGreater(r["stale_own"], 5, (mode, r))

    def test_gw_r_does_not_report_a_thermostat_that_is_still_there_as_lost(self):
        r = self.go("stalethere")
        self.assertGreaterEqual(r["reset_blocked"], 2050, r)           # with the 0.95 s before it: more than 3 s
        self.assertEqual((r["reset_lost_ms"], r["reset_line"], r["reset_own"]), (-1, 0, 0), r)

    def test_gw_r_still_notices_a_thermostat_that_is_gone(self):
        r = self.go("stalegone")
        self.assertTrue(3000 <= r["reset_lost_ms"] <= 4100, r)
        self.assertEqual(r["reset_line"], 1, r)

    def test_the_gw_r_check_can_go_red_when_the_restart_counts_as_silence(self):
        r = self.go("stalethere", self.build("restart", RESTART))
        self.assertGreaterEqual(r["reset_lost_ms"], 0, r)
        self.assertEqual(r["reset_line"], 1, r)


class FrostGuardAndLateThermostat(unittest.TestCase):
    """The frost guard holds CS=30 with CH=1 while the gateway is alone; the late switch keeps commands in force, so the guard
    has to take its own CS=30 back. A build of its own: it needs a piece of SATcontrol.ino."""
    build = classmethod(LateThermostat.build.__func__)
    go = LateThermostat.go

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = cls.build("frost", False, "real")

    def test_the_guard_ends_and_its_cs30_does_not_stay(self):
        r = self.go("frost")
        self.assertEqual((r["on"], r["held"]), (1, 1), r)              # it was active, with CS=30 in force
        self.assertEqual((r["guard"], r["csovr"], r["w30"]), (0, 0, 0), r)
        print("CS=30 of the frost guard taken back after %s ms" % r["ended_ms"], file=sys.stderr)
        self.assertTrue(0 <= r["ended_ms"] <= 6000, r)                 # the guard looks every 5 s
        self.assertEqual((r["mode"], r["own"]), (1, 0), r)
        self.assertGreater(r["thermo1"], 1, r)                         # the thermostat's own MsgID 1 passes unchanged
        self.assertEqual(r["thermo1"], r["w1"], r)

    def test_can_go_red_when_the_guard_does_not_see_the_thermostat(self):
        r = self.go("frost", self.build("blind", False, "blind"))
        self.assertEqual((r["on"], r["guard"], r["csovr"]), (1, 1, 1), r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
