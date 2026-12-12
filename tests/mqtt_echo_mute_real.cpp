// Host harness for TASK-3423 AC2: the REAL text of the two MQTT echo sites of MQTTstuff.ino and of the REAL recorder gate, run on the host.
// Compiled by tests/test_mqtt_echo_mute_real.py, which cuts these pieces out of the firmware files into real_pieces.inc next to the build
// (so a copy of an older tree gives the red run):
//   RemoteTelemetryDevice.h : remoteTelemetryMute(), remoteTelemetryMuted(), remoteTelemetryTeeBytes(), RemoteTelemetryTee::write() x2
//   MQTTstuff.ino           : the `if (state.debug.bMQTT) {...}` block of handleMQTTcallback() ("Message arrived on topic [..] = [..]"),
//                             wrapped in arrivalSite(topic, payload, length), and the body of the SAT sub-command branch up to the dispatch
//                             ("MQTT SAT cmd: %s [%s]"), wrapped in satCmdSite(satSubCmd, msgPayload)
//   SATcontrol.ino         : satHandleSunElevation() (TASK-3430: its trace line "SAT: sun elevation set to %.1f deg", telnet only)
// Everything around them is a stub (FreeRTOS handle, lock, telnet sink, the recorder's chunk sink); the real rtel::TeeLine is the line buffer.
// Every synthetic value here is made up. NOT run: the DEBUG macros (GNU statement expressions) and remoteTelemetryPrintf(), which MQTTDebugTf
// reaches in the firmware; here the macro prints to telnet first and then through the tee bytes path, whose gate is the same
// remoteTelemetryMuted() call (the three recorder entries check it, RemoteTelemetryDevice.h). The step that closes that gap is the bench.
// Output: one line per case, "<NAME> ok" or "<NAME> FAIL <what>".
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#include "RemoteTelemetryTee.h"

#define HAS_REMOTE_TELEMETRY 1
#define PSTR(x) x
#define F(x) x
typedef void *TaskHandle_t;
typedef uint8_t byte;

// ---- stubs -------------------------------------------------------------------------------------------------------------------
static int g_dummyA;
static TaskHandle_t g_cur = &g_dummyA;
static bool g_onLoop = true;
static TaskHandle_t xTaskGetCurrentTaskHandle() { return g_cur; }
static bool platformOnLoopTask() { return g_onLoop; }

static std::string telnet, recorded;         // what the telnet client got, what reached the recorder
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
static rtel::TeeLine<256> recTee;
static void remoteTelemetryTeeChunkLocked(char *chunk, size_t n) { recorded.append(chunk, n); }

struct RemoteTelemetryTee {
  size_t write(uint8_t c);
  size_t write(const uint8_t *buf, size_t size);
} remoteTelemetryTee;

// the debug sinks the two sites use: the real tee writes to telnet first and then to the recorder, and honours the mute
static void emit(const char *s) { remoteTelemetryTee.write((const uint8_t *)s, strlen(s)); }
static void DebugT(const char *s) { emit(s); }
static void Debug(const char *s) { emit(s); }
static void Debug(char c) { char t[2] = {c, 0}; emit(t); }
static void Debug(unsigned int v) { char t[16]; snprintf(t, sizeof t, "%u", v); emit(t); }
static void Debugln() { emit("\r\n"); }
static void DebugFlush() {}
static void mqttDebugTf(const char *fmt, ...) {
  char t[300]; va_list ap; va_start(ap, fmt); vsnprintf(t, sizeof t, fmt, ap); va_end(ap); emit(t);
}
#define MQTTDebugTf(...) mqttDebugTf(__VA_ARGS__)
static uint32_t millis() { return 123456; }
static void satTraceTf(const char *fmt, ...) {   // SATTraceTf() is DEBUG_GATED(..., DebugTfX, ...): telnet and recorder, both behind the tee mute
  char t[300]; va_list ap; va_start(ap, fmt); vsnprintf(t, sizeof t, fmt, ap); va_end(ap); emit(t);
}
#define SATTraceTf(...) satTraceTf(__VA_ARGS__)
struct {
  struct { bool bMQTT; } debug;
  struct { float fSunElevation; bool bSunElevationValid; bool bSunElevationLocal; uint32_t iSunElevLastMs, iSunElevExtMs; } sat;
} state = {{true}, {}};

// ---- the REAL pieces ---------------------------------------------------------------------------------------------------------
#include "real_pieces.inc"

// ---- cases -------------------------------------------------------------------------------------------------------------------
static bool has(const std::string &s, const char *x) { return s.find(x) != std::string::npos; }
static void reset() { telnet.clear(); recorded.clear(); recTee = rtel::TeeLine<256>(); g_cur = &g_dummyA; g_onLoop = true; }
static void report(const char *name, bool ok, const char *what) { printf("%s %s%s%s\n", name, ok ? "ok" : "FAIL", ok ? "" : " ", ok ? "" : what); }

int main() {
  const char *SYN = "10.1234";
  char topic[] = "otgw-a1b2/set/otgw-a1b2/sat/weather_lat";
  byte payload[8]; memcpy(payload, SYN, 7);

  // control: an unmuted line reaches telnet AND the recorder (the harness sees text)
  reset(); Debug("control line xyz\r\n");
  report("CONTROL_RECORDED", has(recorded, "control line xyz") && has(telnet, "control line xyz"), "an unmuted line must reach both");

  // site 1: "Message arrived on topic [..] = [..]" (debug flag on)
  reset(); arrivalSite(topic, payload, 7);
  report("ARRIVAL_TELNET_KEEPS_TOPIC_AND_VALUE", has(telnet, "Message arrived on topic [") && has(telnet, SYN) && has(telnet, "weather_lat"), "telnet must still show the whole line");
  report("ARRIVAL_VALUE_NOT_RECORDED", !has(recorded, SYN), "the payload of the location command reached the recorder");
  report("ARRIVAL_LINE_NOT_RECORDED", !has(recorded, "Message arrived"), "the arrival line reached the recorder");
  Debug("after arrival\r\n");
  report("ARRIVAL_MUTE_RELEASED", has(recorded, "after arrival"), "the mute stayed on after the arrival line");

  // site 2: "MQTT SAT cmd: %s [%s]"
  reset(); satCmdSite("weather_lat", SYN);
  report("SATCMD_TELNET_KEEPS_COMMAND_AND_VALUE", has(telnet, "MQTT SAT cmd: weather_lat [10.1234]"), "telnet must still show the command line");
  report("SATCMD_VALUE_NOT_RECORDED", !has(recorded, SYN), "the payload of the location command reached the recorder");
  report("SATCMD_LINE_NOT_RECORDED", !has(recorded, "MQTT SAT cmd"), "the command line reached the recorder");
  Debug("after cmd\r\n");
  report("SATCMD_MUTE_RELEASED", has(recorded, "after cmd"), "the mute stayed on after the command line");

  // the mute belongs to the loop task: the callback runs there (espMqttClient UseInternalTask::NO), another task is still recorded
  reset(); arrivalSite(topic, payload, 7); static int other; g_cur = &other; g_onLoop = false;
  Debug("other task line\r\n");
  report("OTHER_TASK_STILL_RECORDED", has(recorded, "other task line"), "a muted loop task muted another task as well");

  // site 3 (TASK-3430): the trace line of the sun elevation command, "SAT: sun elevation set to %.1f deg"
  reset();
  const bool took = satHandleSunElevation("17.4");
  report("SUN_HANDLER_RAN", took && state.sat.bSunElevationValid && state.sat.fSunElevation > 17.39f && state.sat.fSunElevation < 17.41f, "the real handler did not accept the value");
  report("SUN_TELNET_KEEPS_LINE", has(telnet, "SAT: sun elevation set to 17.4 deg"), "telnet must still show the trace line");
  report("SUN_VALUE_NOT_RECORDED", !has(recorded, "17.4") && !has(recorded, "sun elevation"), "the trace line of the sun elevation reached the recorder");
  Debug("after sun\r\n");
  report("SUN_MUTE_RELEASED", has(recorded, "after sun"), "the mute stayed on after the sun elevation trace line");
  reset();
  const bool bad1 = satHandleSunElevation("abc"), bad2 = satHandleSunElevation("95.0"), bad3 = satHandleSunElevation("");
  report("SUN_BAD_VALUE_REJECTED_QUIETLY", !bad1 && !bad2 && !bad3 && telnet.empty() && recorded.empty(), "a rejected value must log nothing");
  return 0;
}
