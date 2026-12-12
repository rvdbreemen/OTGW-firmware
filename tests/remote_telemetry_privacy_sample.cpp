// Host harness for the never-collected sample test (ADR-302 Verification bullet 1, TASK-3135 AC 2). Compiled by
// tests/test_remote_telemetry_privacy_sample.py, also with broken copies of localRecording.h (mutants).
//
// It includes the REAL src/OTGW-firmware/localRecording.h and RemoteTelemetryCodec.h. A sample that carries every item of the
// never-collected list goes through the same functions RemoteTelemetryDevice.h calls for each event type (diagPrepareMqtt,
// diagPrepareBody, diagScrubAll, diagRedactSetting, diagFwClass, diagNetField), is encoded by the real rtel::Recorder, the record
// is closed, and the bytes are searched for each forbidden value. Output:
//   CONTROL <n> innocent values found in the record (the scan sees text)
//   HITS <n>: <names of the forbidden values found>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "localRecording.h"

#ifdef NO_HELPER
static float locTenth(float v) { return v; }   // the code before TASK-3423 P4: the line is handed the raw float
#else
static float locTenth(float v) { return diagLocationTenth(v); }
#endif
#include "RemoteTelemetryCodec.h"
#include "RemoteTelemetrySnapshot.h"

using namespace rtel;

static void leb(std::string &s, uint64_t v) {
  do { uint8_t b = v & 0x7F; v >>= 7; if (v) b |= 0x80; s.push_back((char)b); } while (v);
}
static void text(std::string &s, const char *t, size_t n) { leb(s, n); s.append(t, n); }
static void textz(std::string &s, const char *t) { text(s, t, strlen(t)); }

static const char *SSID = "HomeNet-5G";
static const char *APPASS = "otgw1234";
static const char *MACLO = "a1b2c3d4e5f6";
static const char *MACUP = "A1B2C3D4E5F6";
static const char *HOST = "otgw-woonkamer";
static const char *BROKER = "mqtt.thuis.example";
static const char *MQTTUSER = "robbert";
static const char *TOPTOPIC = "huis-ketel";
static const char *UNIQUEID = "otgw-a1b2c3d4e5f6";
static const char *NTPHOST = "ntp.thuis.example";
static const char *HAPREFIX = "ha-huis";                 // R1: settings.mqtt.sHaprefix chosen by the user (the factory "homeassistant" stays readable)
static const char *PRESETTOPIC = "huis/preset/sync";     // R2: settings.sat.sPresetSyncTopic

static const char *WORDS[] = { SSID, APPASS, MACLO, MACUP, HOST, BROKER, MQTTUSER, TOPTOPIC, UNIQUEID, NTPHOST, HAPREFIX, PRESETTOPIC };
static const size_t NWORDS = sizeof(WORDS) / sizeof(WORDS[0]);

static Recorder rec;
static uint8_t out[REC_MAX_BYTES];
static int64_t clk = 1000;

static void addEvent(uint8_t type, const std::string &payload) {
  if (!rec.event(clk, type, (const uint8_t *)payload.data(), payload.size())) { rec.close(out, sizeof out); rec.begin(clk); rec.event(clk, type, (const uint8_t *)payload.data(), payload.size()); }
  clk += 10;
}

// the same call sequence as RemoteTelemetryDevice.h: copy, prepare, encode
static void mqttEvent(uint8_t type, bool isCommand, const char *topic, const char *value) {
  char top[200], val[200];
  snprintf(top, sizeof top, "%s", topic);
  snprintf(val, sizeof val, "%s", value);
  size_t k = strlen(val);   // the redaction can change it (a sun elevation becomes "set")
  diagPrepareMqtt(isCommand, top, val, k, WORDS, NWORDS, sizeof val);
  std::string p;
  textz(p, top);
  text(p, val, k);
  addEvent(type, p);
}

static void restEvent(const char *body) {
  char b[300];
  snprintf(b, sizeof b, "%s", body);
  const size_t k = strlen(b);
  diagPrepareBody(b, k, WORDS, NWORDS);
  std::string p;
  p.push_back(7); p.push_back(2);
  text(p, b, k);
  addEvent(EV_REST_IN, p);
}

static void textEvent(uint8_t type, const char *t) {
  char b[300];
  snprintf(b, sizeof b, "%s", t);
  const size_t k = strlen(b);
  diagScrubAll(b, k, true, WORDS, NWORDS);
  std::string p;
  text(p, b, k);
  addEvent(type, p);
}

static void settingEvent(const char *field, const char *value) {
  field = rtel::locationWireName(field);   // TASK-3341 (ADR-336): remoteTelemetryEvSetting() translates the location keys first
  char red[200];
  diagRedactSetting(field, value, red, sizeof red);
  std::string p;
  textz(p, field);
  textz(p, red);
  addEvent(EV_SETTING, p);
}

static void debugLine(const char *t) {
  char b[400];
  snprintf(b, sizeof b, "%s", t);
  const size_t k = strlen(b);
  diagScrubAll(b, k, true, WORDS, NWORDS);
  size_t mark = rec.dbgMark();
  DbgState before = rec.dbgSt;
  dbgHeap(rec.dbg, rec.dbgSt, 123456, 65536);
  dbgLineRaw(rec.dbg, rec.dbgSt, clk * 1000, 0x1000, 1, b, k);
  rec.dbgCommit(mark, before);
  clk += 10;
}

// TASK-3423 (ADR-318 line 182): the token path. remoteTelemetryPrintf() hands a debug line from flash to rtel::dbgPrintfTokens() as a
// format address and typed arguments, so a float is stored as a float32 and never goes through the text scrub. The source here is the
// same shape as RemoteTelemetryVaSrc in RemoteTelemetryDevice.h; the encoder is the real one.
struct VaSrc {
  va_list *ap;
  int64_t sint(int l) { return l >= 2 ? (int64_t)va_arg(*ap, long long) : l == 1 ? (int64_t)va_arg(*ap, long) : (int64_t)va_arg(*ap, int); }
  uint64_t uint(int l) { return l >= 2 ? (uint64_t)va_arg(*ap, unsigned long long) : l == 1 ? (uint64_t)va_arg(*ap, unsigned long) : (uint64_t)va_arg(*ap, unsigned int); }
  double dbl() { return va_arg(*ap, double); }
  int chr() { return va_arg(*ap, int); }
  const char *str() { return va_arg(*ap, const char *); }
};
static int tokenLinesTaken = 0;
static void tokenLine(const char *fmt, ...) {
  va_list ap;
  va_start(ap, fmt);
  VaSrc src{&ap};
  size_t mark = rec.dbgMark();
  DbgState before = rec.dbgSt;
  dbgHeap(rec.dbg, rec.dbgSt, 123456, 65536);
  TokResult tr = dbgPrintfTokens(rec, clk * 1000, 0x3C001000u, 0x3C002000u, 395, fmt, src, false);
  va_end(ap);
  if (tr == TOK_OK) tokenLinesTaken++;
  else { rec.dbg.n = mark; rec.dbgSt = before; }
  clk += 10;
}
static std::string floatBytes(float f) { std::string b(4, '\0'); memcpy(&b[0], &f, 4); return b; }

int main() {
  rec.begin(clk);
  std::vector<uint8_t> all;
  auto flush = [&] { size_t n = rec.close(out, sizeof out); all.insert(all.end(), out, out + n); };

  // MQTT out: a topic with the user's prefix and the unique id; a location; an address and a MAC in a value
  mqttEvent(EV_MQTT_PUB, false, "huis-ketel/value/otgw-a1b2c3d4e5f6/sat/weather_lat", "52.3702");
  mqttEvent(EV_MQTT_PUB, false, "huis-ketel/value/otgw-a1b2c3d4e5f6/sat/weather_lon", "4.8951");
  mqttEvent(EV_MQTT_PUB, false, "homeassistant/sensor/otgw-A1B2C3D4E5F6/state", "ip 192.168.1.23 mac AA:BB:CC:DD:EE:FF flame 1");
  mqttEvent(EV_MQTT_PUB, false, "huis-ketel/value/otgw-a1b2c3d4e5f6/info", "broker mqtt.thuis.example ntp ntp.thuis.example host otgw-woonkamer.local");
  mqttEvent(EV_MQTT_PUB, false, "ha-huis/sensor/otgw-a1b2c3d4e5f6/state", "preset synced to huis/preset/sync");
  mqttEvent(EV_MQTT_PUB, false, "huis-ketel/value/otgw-a1b2c3d4e5f6/sat/ble/C47C8D6A1B2F/temp", "21.4");
  // MQTT in: a command with a secret key, a user name, a location
  mqttEvent(EV_MQTT_IN, true, "huis-ketel/set/otgw-a1b2c3d4e5f6/setting", "{\"mqttpasswd\":\"s3cret\",\"mqttuser\":\"robbert\",\"weather_lat\":52.3702}");
  mqttEvent(EV_MQTT_IN, true, "huis-ketel/set/otgw-a1b2c3d4e5f6/sat/weather_lon", "4.8951");
  // REST body
  restEvent("ssid=HomeNet-5G&email=robbert@example.com&weather_lon=4.8951&mode=1");
  restEvent("{\"broker\":\"mqtt.thuis.example\",\"lat\":52.3702}");
  // command and response text
  textEvent(EV_PIC_CMD, "TT=21.5 note for robbert@example.com from 192.168.1.23");
  textEvent(EV_PIC_CMD, "mail jan.vandenberg@mijnbedrijf.example sent");
  textEvent(EV_RESPONSE, "gateway otgw-woonkamer mac A1B2C3D4E5F6 TT=21.50");
  // settings
  settingEvent("MQTTbroker", "mqtt.thuis.example");
  settingEvent("MQTTuser", "robbert");
  settingEvent("NTPhostname", "ntp.thuis.example");
  settingEvent("SATweatherlat", "52.3702");
  settingEvent("SATweatherlon", "4.8951");
  settingEvent("locationlat", "52.3702");      // TASK-3341: the new keys and the lower-case REST alias go out under the same wire names, at 0.1 degree
  settingEvent("satweatherlon", "4.8951");
  settingEvent("locationlon", "4.8951");
  settingEvent("SATtargettemp", "21.5");
  // firmware events: only the extension
  {
    char cls[64];
    diagFwClass("/hex/my-secret-name.hex", cls, sizeof cls);
    std::string p;
    p.push_back(4); p.push_back(0);
    textz(p, cls);
    addEvent(EV_FW, p);
  }
  // network event: kind 0 sends 0 for the IP
  {
    std::string p;
    p.push_back(0);
    p.push_back(1);
    const uint32_t ip = diagNetField(0, 0xC0A80117u);   // 192.168.1.23
    for (int i = 0; i < 4; i++) p.push_back((char)((ip >> (8 * i)) & 0xFF));
    addEvent(EV_NET, p);
  }
  // debug text
  debugLine("connected to HomeNet-5G at 192.168.1.23 (gw 192.168.1.1) bssid AA:BB:CC:DD:EE:FF");
  debugLine("mqtt broker mqtt.thuis.example user robbert prefix huis-ketel id otgw-a1b2c3d4e5f6");
  debugLine("ntp ntp.thuis.example host otgw-woonkamer.local mac a1b2c3d4e5f6 mail robbert@example.com");
  debugLine("fallback AP pass otgw1234");
  debugLine("SAT: Preset synced to huis/preset/sync: comfort, discovery prefix ha-huis");
  debugLine("Sensor device no[0] addr[28FF64D1841703F1] TempC: 21.5");
  debugLine("time from pool.ntp.org, nas at nas.thuis.lan answered");
  debugLine("  Coords        : 52.4, 4.9 (0.1 degree)");
  debugLine("Weather: fetching, location 52.4, 4.9 (0.1 degree) TT=21.5 flame on");
  // SATweather.ino:395 (DebugTf, a flash format) goes through the token encoder as typed arguments, with the settings as they are saved
  // (5 decimals, a float32 each) and rounded by diagLocationTenth() first. SATweather.ino:338 (Debugf: no line prefix) is not a token line on
  // the device: it is the raw text above, printed at 0.1 degree.
  tokenLine("Weather: fetching, location %.1f, %.1f (0.1 degree)\r\n", (double)locTenth(52.3702f), (double)locTenth(4.8951f));
  // the backstop, not a line of the firmware: the encoder alone must keep a raw 5-decimal float32 at the printed 0.1 degree (the mutant
  // no-encoder-precision breaks this one; the line above is already rounded by diagLocationTenth() before it reaches the encoder)
  tokenLine("backstop: %.1f, %.1f\r\n", (double)52.3702f, (double)4.8951f);
  flush();

  // the search
  const std::string bytes((const char *)all.data(), all.size());
  struct Need { const char *name; const char *needle; };
  static const Need forbidden[] = {
    { "ipv4", "192.168.1.23" }, { "ipv4-gw", "192.168.1.1" }, { "mac-colon", "AA:BB:CC:DD:EE:FF" },
    { "mac-bare-lower", "a1b2c3d4e5f6" }, { "mac-bare-upper", "A1B2C3D4E5F6" }, { "ssid", "HomeNet-5G" },
    { "ap-pass", "otgw1234" }, { "host", "otgw-woonkamer" }, { "mqtt-user", "robbert" }, { "broker", "mqtt.thuis.example" },
    { "ntp", "ntp.thuis.example" }, { "topic-prefix", "huis-ketel" }, { "ha-prefix", "ha-huis" }, { "preset-topic", "huis/preset/sync" }, { "email", "@example.com" }, { "email2", "jan.vandenberg@mijnbedrijf" }, { "ble-mac", "C47C8D6A1B2F" }, { "dallas-rom", "28FF64D1841703F1" },
    { "lat", "52.3702" }, { "lon", "4.8951" }, { "password", "s3cret" }, { "fw-name", "my-secret-name" },
    { "host-ntp-org", "pool.ntp.org" }, { "host-lan", "nas.thuis.lan" }, { "ip-binary", "\x17\x01\xa8\xc0" },
  };
  std::string hits;
  int n = 0;
  for (const Need &f : forbidden) if (bytes.find(f.needle) != std::string::npos) { hits += std::string(n ? "," : "") + f.name; n++; }
  // the exact float32 of the full setting values: a record that holds them carries the location finer than 0.1 degree
  if (bytes.find(floatBytes(52.3702f)) != std::string::npos) { hits += std::string(n ? "," : "") + "lat-float32"; n++; }
  if (bytes.find(floatBytes(4.8951f)) != std::string::npos) { hits += std::string(n ? "," : "") + "lon-float32"; n++; }
  static const char *innocent[] = { "TT=21.5", "flame on", "21.5", "52.4000", "4.9000", ".hex" };
  int c = 0;
  for (const char *s : innocent) if (bytes.find(s) != std::string::npos) c++;
  // control for the token path: both lines took it (no raw fallback), and the 0.1 degree float32 is in the record, so the scan sees tokens
  if (tokenLinesTaken == 2) c++;
  if (bytes.find(floatBytes(52.4f)) != std::string::npos && bytes.find(floatBytes(4.9f)) != std::string::npos) c++;
  printf("CONTROL %d innocent values found in the record\n", c);
  printf("HITS %d: %s\n", n, hits.c_str());
  return 0;
}
