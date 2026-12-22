// Host harness for TASK-3210 (ADR-302 decision 8): the REAL text of the two call sites and of the REAL recorder gate, run on the host.
// Compiled by tests/test_remote_telemetry_bridge_mute_real.py, which cuts these pieces out of the firmware files and writes them to
// real_pieces.inc next to this build (so a copy of an older tree can be tested for the red run):
//   RemoteTelemetryDevice.h : remoteTelemetryMute(), remoteTelemetryMuted(), remoteTelemetryTeeBytes(), RemoteTelemetryTee::write() x2
//   OTDirect.ino            : otDirectBridgeEvent()                      (the "> PR=A" echo line, site B)
//   OTGW-Core.ino           : the `if (!otdCmdTextPush(...)) { ... }` block of sendPICSerial(), wrapped in ringFullSite(buf, len)  (site D)
//   OTDirect.ino            : handleOTDirectCommand() up to the setpoint commands, with the refusal while SAT is on              (site E)
//   SATcontrol.ino          : satNoteExternalRefused()                   (the "CmdQueue: CS=45.5 refused" line)
//   OTGW-firmware.h         : satBlocksExternalCommand()
// Everything around those pieces is a stub (FreeRTOS handle, lock, telnet sink, the log buffer); the real rtel::TeeLine (RemoteTelemetryTee.h)
// is the line buffer. What is NOT run: the DEBUG macros (GNU statement expressions) and remoteTelemetryPrintf(), which the OTDebugTf() site
// reaches in the firmware; here OTDebugTf prints through the tee bytes path, whose gate is the same remoteTelemetryMuted() call.
// Output: one line per case, "<NAME> ok" or "<NAME> FAIL <what>".
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

#include "RemoteTelemetryTee.h"

#define HAS_REMOTE_TELEMETRY 1
#define PSTR(x) x
typedef void *TaskHandle_t;

// ---- stubs -------------------------------------------------------------------------------------------------------------------
static int g_dummyA, g_dummyB;
static TaskHandle_t g_cur = &g_dummyA;       // the "current task"
static bool g_onLoop = true;                 // platformOnLoopTask()
static TaskHandle_t xTaskGetCurrentTaskHandle() { return g_cur; }
static bool platformOnLoopTask() { return g_onLoop; }

static std::string telnet, recorded;         // what debugTelnet got, what reached the recorder
struct TelnetSink {
  void write(uint8_t c) { telnet.push_back((char)c); }
  void write(const uint8_t *b, size_t n) { telnet.append((const char *)b, n); }
} debugTelnet;

static bool remoteTelemetryActive = true;
static int remoteTelemetryLock;
static const int REMOTE_TELEMETRY_LOCK_WAIT_MS = 10;
static bool platformMutexLock(int &, int) { return true; }
static void platformMutexUnlock(int &) {}
enum { LOSE_LOCK = 1 };
static void remoteTelemetryLoseItem(int) {}
static bool recLostPending = false;
static rtel::TeeLine<256> recTee;                                    // the REAL line buffer
static void remoteTelemetryTeeChunkLocked(char *chunk, size_t n) { recorded.append(chunk, n); }

struct RemoteTelemetryTee {
  size_t write(uint8_t c);
  size_t write(const uint8_t *buf, size_t size);
  size_t print(const char *s) { return write((const uint8_t *)s, strlen(s)); }
} remoteTelemetryTee;
#define Debug(...) remoteTelemetryTee.print(__VA_ARGS__)

// the log buffer helpers used by otDirectBridgeEvent()
static char ot_log_buffer[300];
static void ClrLog() { ot_log_buffer[0] = 0; }
static void AddLog(const char *s) { strncat(ot_log_buffer, s, sizeof(ot_log_buffer) - strlen(ot_log_buffer) - 1); }
static void AddLogf_P(const char *fmt, ...) {
  char t[200]; va_list ap; va_start(ap, fmt); vsnprintf(t, sizeof t, fmt, ap); va_end(ap); AddLog(t);
}
static void AddLogln() { AddLog("\r\n"); }
static const char *getOTLogTimestamp() { return "12:00:00.000"; }
static void sendLogToWebSocket(const char *) {}

// the ring-full site
static bool otdBridgeLine = false;
static bool otdCmdTextPush(const char *, int, bool) { return false; }   // the ring is full
static void hostOTDebugTf(const char *fmt, ...) {
  char t[300]; va_list ap; va_start(ap, fmt); vsnprintf(t, sizeof t, fmt, ap); va_end(ap); remoteTelemetryTee.print(t);
}
#define OTDebugTf(...) hostOTDebugTf(__VA_ARGS__)
#define OTDDebugTf(...) hostOTDebugTf(__VA_ARGS__)
#define DebugTf(...) hostOTDebugTf(__VA_ARGS__)

// the refusal while SAT is on (site E)
#define HAS_SAT 1
static struct { struct { uint32_t iExtCmdRefused; char sExtCmdLastRefused[13]; } sat; } state;
static bool g_satOn = false, otdWriteRefused = false;
static std::string events, answer;                                    // EV_OTD_CMD texts; the last status answered on the bridge
static bool satOwnsControlSetpoint() { return g_satOn; }
static bool otdPicBareValueCmd(char, char) { return false; }
static void otDirectBridgeProcessStatus(const char *s) { answer = s; }
static void remoteTelemetryEvOtdCmd(const char *t, size_t n) { events.append(t, n); }
struct OtdCmdPrefixScope { void set(char, char) {} };

// ---- the REAL pieces ---------------------------------------------------------------------------------------------------------
#include "real_pieces.inc"

// ---- cases -------------------------------------------------------------------------------------------------------------------
static bool has(const std::string &s, const char *x) { return s.find(x) != std::string::npos; }
static void reset() { telnet.clear(); recorded.clear(); recTee = rtel::TeeLine<256>(); g_cur = &g_dummyA; g_onLoop = true; otdBridgeLine = false; }
static void report(const char *name, bool ok, const char *what) { printf("%s %s%s%s\n", name, ok ? "ok" : "FAIL", ok ? "" : " ", ok ? "" : what); }

int main() {
  // control: an unmuted debug line reaches telnet AND the recorder (the harness sees text)
  reset(); Debug("control line xyz\r\n");
  report("CONTROL_RECORDED", has(recorded, "control line xyz") && has(telnet, "control line xyz"), "an unmuted line must reach both");

  // site B: the bridge echo ("> PR=A")
  reset(); otDirectBridgeEvent('>', "PR=A", 4);
  report("ECHO_TELNET", has(telnet, "> PR=A"), "telnet must still show the echo");
  report("ECHO_NOT_RECORDED", !has(recorded, "PR=A"), "the echo reached the recorder");
  Debug("after echo\r\n");
  report("ECHO_MUTE_RELEASED", has(recorded, "after echo"), "the mute stayed on after the echo");

  // site D: ring full, a bridge command
  reset(); otdBridgeLine = true; ringFullSite("PR=A", 4);
  report("RINGFULL_BRIDGE_TELNET", has(telnet, "text ring full") && has(telnet, "PR=A"), "telnet must still show the ring-full line");
  report("RINGFULL_BRIDGE_NOT_RECORDED", !has(recorded, "text ring full"), "the ring-full line reached the recorder");
  Debug("after ring full\r\n");
  report("RINGFULL_MUTE_RELEASED", has(recorded, "after ring full"), "the mute stayed on after the ring-full line");

  // site D: ring full, a REST/SAT/MQTT command (not a bridge line) stays recorded
  reset(); otdBridgeLine = false; ringFullSite("CS=45.5", 7);
  report("RINGFULL_NONBRIDGE_RECORDED", has(recorded, "text ring full") && has(telnet, "text ring full"), "a non-bridge command's ring-full line must stay recorded");

  // site E: SAT is on and refuses a setpoint command typed on port 25238
  reset(); g_satOn = true; otdBridgeLine = true; answer.clear(); events.clear();
  bool accepted = handleOTDirectCommand("CS=45.5", 7, false);
  report("REFUSED_BRIDGE_REFUSED", !accepted && answer == "NG" && state.sat.iExtCmdRefused == 1, "SAT must refuse the command with NG");
  report("REFUSED_BRIDGE_TELNET", has(telnet, "CS=45.5 refused"), "telnet must still show the refusal");
  report("REFUSED_BRIDGE_NOT_RECORDED", !has(recorded, "45.5") && events.empty(), "the refused command reached the recorder");
  Debug("after refusal\r\n");
  report("REFUSED_MUTE_RELEASED", has(recorded, "after refusal"), "the mute stayed on after the refusal");

  // site E: the same command from REST or MQTT stays recorded
  reset(); otdBridgeLine = false; events.clear();
  handleOTDirectCommand("CS=45.5", 7, false);
  report("REFUSED_NONBRIDGE_RECORDED", has(recorded, "CS=45.5 refused") && events == "CS=45.5", "a refused REST or MQTT command must stay recorded");
  g_satOn = false;

  // the mute is per task slot: with the loop task muted, a line from another task is still recorded
  reset(); remoteTelemetryMute(true);                   // loop task A muted
  g_cur = &g_dummyB; g_onLoop = false;                  // now "another task" prints
  Debug("other task line\r\n");
  report("MUTE_IS_PER_TASK", has(recorded, "other task line"), "a muted loop task muted another task as well");
  g_cur = &g_dummyA; g_onLoop = true; Debug("muted loop line\r\n"); remoteTelemetryMute(false);
  report("MUTE_HOLDS_ON_LOOP_TASK", !has(recorded, "muted loop line"), "the muted loop task still recorded");
  return 0;
}
