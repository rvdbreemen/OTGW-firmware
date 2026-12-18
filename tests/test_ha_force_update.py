#!/usr/bin/env python3
"""TASK-3222 (1.x, GH #708): opt-in "force_update":true on the Home Assistant discovery configs of the outside
temperature (OT ID 27) and room temperature (OT ID 24), so HA counts every heartbeat as an update.

Behaviour part: compiles the real mqtt_configuratie.cpp (composeSensorPayload, the sensor table, the JSON writer)
on the host against stub Arduino/PubSubClient/WiFiClient headers and composes the payloads:
  - setting on:  Toutside and Tr base rows carry "force_update":true;
  - setting off: no force_update;
  - Tboiler (not flagged) and the per-source Toutside row: no force_update.
The test sets ctx.forceUpdate through SFINAE, so on v1.7.11 (no field) it still compiles and fails on the output.
Wiring part: the setting is written and parsed in settingStuff.ino, sent and accepted by the REST API, copied into
the discovery context and labelled in the web UI. Needs g++ or clang++ (skipped otherwise).
OTGW_SRC_DIR points at another copy of src/OTGW-firmware (old-vs-fix). Run: python tests/test_ha_force_update.py
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))

STUBS = {
    "Arduino.h": r"""#pragma once
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <cctype>
#include <strings.h>
#define PROGMEM
#define PGM_P const char*
#define PSTR(s) (s)
#define F(s) (s)
typedef const char __FlashStringHelper;
#define strlen_P strlen
#define strcmp_P strcmp
#define strncmp_P strncmp
#define strcasecmp_P strcasecmp
#define strncpy_P strncpy
#define strcpy_P strcpy
#define memcpy_P memcpy
#define strstr_P strstr
#define strchr_P strchr
#define snprintf_P snprintf
#define sprintf_P sprintf
#define pgm_read_byte(p) (*(const uint8_t*)(p))
#define pgm_read_word(p) (*(const uint16_t*)(p))
#define pgm_read_dword(p) (*(const uint32_t*)(p))
#define pgm_read_ptr(p) (*(void* const*)(p))
struct EspStub { uint32_t getFreeHeap(){return 40000;} uint32_t getMaxFreeBlockSize(){return 20000;} };
static EspStub ESP;
inline unsigned long millis(){return 0;}
inline void yield(){}
inline void delay(unsigned long){}
""",
    "PubSubClient.h": r"""#pragma once
#include "Arduino.h"
struct PubSubClient {
  bool connected(){return true;}
  bool beginPublish(const char*, unsigned int, bool){return true;}
  int endPublish(){return 1;}
  size_t write(const uint8_t*, size_t n){return n;}
  size_t write(uint8_t){return 1;}
  bool publish(const char*, const char*, bool){return true;}
  bool publish(const char*, const char*){return true;}
  bool publish_P(const char*, const char*, bool){return true;}
  int getBufferSize(){return 1024;}
  int state(){return 0;}
  void disconnect(){}
};
""",
    "WiFiClient.h": r"""#pragma once
struct WiFiClient{ void stop(){} int availableForWrite(){return 2000;} bool connected(){return true;} void flush(){} };
""",
    "pgmspace.h": r"""#pragma once
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <cctype>
#include <strings.h>
#define PROGMEM
#define PGM_P const char*
#define PSTR(s) (s)
#define F(s) (s)
typedef const char __FlashStringHelper;
#define strlen_P strlen
#define strcmp_P strcmp
#define strncmp_P strncmp
#define strcasecmp_P strcasecmp
#define strncpy_P strncpy
#define strcpy_P strcpy
#define memcpy_P memcpy
#define strstr_P strstr
#define strchr_P strchr
#define snprintf_P snprintf
#define sprintf_P sprintf
#define pgm_read_byte(p) (*(const uint8_t*)(p))
#define pgm_read_word(p) (*(const uint16_t*)(p))
#define pgm_read_dword(p) (*(const uint32_t*)(p))
#define pgm_read_ptr(p) (*(void* const*)(p))
struct EspStub { uint32_t getFreeHeap(){return 40000;} uint32_t getMaxFreeBlockSize(){return 20000;} };
static EspStub ESP;
inline unsigned long millis(){return 0;}
inline void yield(){}
inline void delay(unsigned long){}
""",
}

TEST_CPP = r"""#include <string>
#include "Arduino.h"
#include "WiFiClient.h"
#include "MQTTstuff.h"
static std::string g_out;
bool writeMqttChunkExt(const char *d, size_t n){ g_out.append(d,n); return true; }
bool writeMqttProgmemChunkExt(const char *d, size_t n){ g_out.append(d,n); return true; }
bool writeMqttByteExt(uint8_t b){ g_out.push_back((char)b); return true; }
bool mqttFrameFitsSndbuf(const char*, size_t){ return true; }
void mqttCountDesyncDrop(){}
bool canPublishMQTT(){ return true; }
void feedWatchDog(){}
WiFiClient wifiClient;
void incPublishedTopicCount(){}
const char kPicSubtreePrefix[] PROGMEM = "pic/";
#include "mqtt_configuratie.cpp"
// Sets ctx.forceUpdate when the field exists (fixed code); a no-op on v1.7.11, where the test then fails by output.
template <class T> auto setForce(T &c, bool v, int) -> decltype(c.forceUpdate = v, void()) { c.forceUpdate = v; }
template <class T> void setForce(T &, bool, long) {}
static const MqttHaSensorCfg *row(uint8_t id, uint8_t flags) {
  for (auto &r : mqttHaSensors) if (r.id == id && r.flags == flags) return &r;
  return nullptr;
}
static std::string compose(const MqttHaSensorCfg &cfg, bool force) {
  HaDiscoveryContext ctx; memset(&ctx, 0, sizeof ctx);
  ctx.nodeId="otgw"; ctx.hostname="otgw"; ctx.version="1.8.0"; ctx.mqttPubTopic="OTGW/value/otgw";
  ctx.mqttSubTopic="OTGW/set/otgw"; ctx.haPrefix="homeassistant"; ctx.configUrl="http://1.2.3.4/";
  ctx.sourceSuffix=""; ctx.sourceName=""; ctx.sourceTopicSegment="";
  setForce(ctx, force, 0);
  g_out.clear(); MqttJsonWriter w(MqttJsonWriter::WRITE);
  if (!composeSensorPayload(w, cfg, ctx)) return "COMPOSE_FAILED";
  return g_out;
}
int main() {
  int fails = 0;
  auto has = [](const std::string &s){ return s.find("\"force_update\":true") != std::string::npos; };
  const MqttHaSensorCfg *tout = row(27, 0x10), *tr = row(24, 0x10);
  if (!tout) tout = row(27, 0x00);
  if (!tr) tr = row(24, 0x00);
  const MqttHaSensorCfg *tboiler = row(25, 0x00), *toutSrc = row(27, 0x07);
  struct { const char *name; const MqttHaSensorCfg *cfg; bool force; bool want; } cases[] = {
    {"Toutside setting on", tout, true, true},
    {"Tr setting on", tr, true, true},
    {"Toutside setting off", tout, false, false},
    {"Tboiler setting on (not flagged)", tboiler, true, false},
    {"Toutside per-source row, setting on", toutSrc, true, false},
  };
  for (auto &c : cases) {
    if (!c.cfg) { printf("FAIL %s: row missing\n", c.name); ++fails; continue; }
    std::string out = compose(*c.cfg, c.force);
    bool got = has(out);
    bool jsonOk = out.size() > 2 && out.front()=='{' && out.back()=='}' && out.find(",,")==std::string::npos;
    printf("%s %s: force_update=%d json=%d\n", (got==c.want && jsonOk) ? "PASS" : "FAIL", c.name, got, jsonOk);
    if (got != c.want || !jsonOk) { ++fails; printf("  %s\n", out.c_str()); }
  }
  printf("RESULT %s\n", fails ? "FAIL" : "PASS");
  return fails ? 1 : 0;
}
"""


class ForceUpdateDiscovery(unittest.TestCase):
    def test_compose_payloads(self):
        cc = shutil.which("g++") or shutil.which("clang++")
        if not cc:
            self.skipTest("no g++/clang++ on PATH")
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "stubs").mkdir()
            for name, text in STUBS.items():
                (d / "stubs" / name).write_text(text, encoding="utf-8")
            (d / "t.cpp").write_text(TEST_CPP, encoding="utf-8")
            exe = d / "t"
            r = subprocess.run([cc, "-std=gnu++17", "-w", "-I", str(d / "stubs"), "-I", str(SRC),
                                str(d / "t.cpp"), "-o", str(exe)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, "host compile failed:\n" + r.stderr[-4000:])
            r = subprocess.run([str(exe)], capture_output=True, text=True)
            print(r.stdout)
            self.assertIn("RESULT PASS", r.stdout)


class ForceUpdateWiring(unittest.TestCase):
    def read(self, name):
        return (SRC / name).read_text(encoding="utf-8")

    def test_setting_persisted(self):
        s = self.read("settingStuff.ino")
        self.assertIn('F("MQTThaforceupdate"), settings.mqtt.bHaForceUpdate', s)
        self.assertIn('PSTR("MQTThaforceupdate"))==0)   settings.mqtt.bHaForceUpdate = EVALBOOLEAN', s)
        self.assertIn("bool    bHaForceUpdate   = false;", self.read("OTGW-firmware.h"))

    def test_rest_and_ui(self):
        r = self.read("restAPI.ino")
        self.assertIn('sendJsonSettingObj(F("mqtthaforceupdate"), settings.mqtt.bHaForceUpdate, "b")', r)
        self.assertIn('"mqtthaforceupdate", "mqtthaprefix"', r)
        self.assertEqual(self.read("data/index.js").count('["mqtthaforceupdate", '), 2)

    def test_context_wired(self):
        self.assertIn("ctx.forceUpdate = settings.mqtt.bHaForceUpdate;", self.read("MQTTstuff.ino"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
