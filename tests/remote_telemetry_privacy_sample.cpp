// Host harness for the never-collected sample test (ADR-302 Verification bullet 1, TASK-3135 AC 2). Compiled by
// tests/test_remote_telemetry_privacy_sample.py, also with broken copies of localRecording.h (mutants).
//
// It includes the REAL src/OTGW-firmware/localRecording.h and RemoteTelemetryCodec.h. A sample that carries every item of the
// never-collected list goes through the same functions RemoteTelemetryDevice.h calls for each event type (diagPrepareMqtt,
// diagPrepareBody, diagScrubAll, diagRedactSetting, diagFwClass, diagNetField), is encoded by the real rtel::Recorder, the record
// is closed, and the bytes are searched for each forbidden value. Output:
//   CONTROL <n> innocent values found in the record (the scan sees text)
//   HITS <n>: <names of the forbidden values found>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "localRecording.h"
#include "RemoteTelemetryCodec.h"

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
  const size_t k = strlen(val);
  diagPrepareMqtt(isCommand, top, val, k, WORDS, NWORDS);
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
  static const char *innocent[] = { "TT=21.5", "flame on", "21.5", "52.4000", "4.9000", ".hex" };
  int c = 0;
  for (const char *s : innocent) if (bytes.find(s) != std::string::npos) c++;
  printf("CONTROL %d innocent values found in the record\n", c);
  printf("HITS %d: %s\n", n, hits.c_str());
  return 0;
}
