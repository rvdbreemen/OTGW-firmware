#!/usr/bin/env python3
"""TASK-3577 (1.x, GH #711 follow-up): one-time cleanup of retained HA discovery configs for OT IDs never
seen on the bus.

Removal part: compiles the real mqtt_configuratie.cpp on the host with a PubSubClient stub that records every
publish. For every real OT ID other than 0 and 27, the topics removeDiscoveryForOtId() clears (zero-byte,
retained) must equal the topics the real stream functions publish for that ID with separate sources on
(streamSensorDiscovery for base rows, expandAndStreamSensorSources for source rows,
streamBinarySensorDiscovery for binary sensors), so nothing an earlier full publish left behind is missed.

Engine part: the real isOrphanCleanupCandidate(), startOrphanDiscoveryCleanup(), checkOrphanCleanupAutoStart()
and orphanCleanupStep() cut from MQTTstuff.ino, on the real table, with the bus bitmaps, settings, uptime and
LittleFS stubbed. Checks: no start before the uptime threshold (1 h with a loaded bus map, 24 h without);
one OT ID per step; exactly the never-seen, unannounced, unqueued IDs with rows are cleared, never 0 or 27;
an ID that shows up on the bus during the run is skipped; a failed publish retries the same ID; the marker
file stops a second automatic run.
S0 part (GH #711): with the S0 counter off, its four entities (pseudo ID 245) are cleared after the cleanup and
when the counter is switched off; switching it on queues them once; a failed removal is retried.
PS=1 part: in PS=1 mode the bus bitmaps stay empty. An announced entity is protected; when the announced list was
wiped (daily heal, long MQTT outage) and the cleanup runs before the next summary, the entity is removed, and the
next summary queues it again (real clearMQTTConfigDone() and ensurePSSummaryDiscovery()).
Wiring part: the drip loop runs the step only after its pending scan, a verify that finds configs missing
re-announces only bus-seen IDs, and POST /api/v2/discovery/cleanup exists.

On v1.7.11 none of these functions exist, so every test fails. Needs g++ or clang++ (skipped otherwise).
OTGW_SRC_DIR points at another copy of src/OTGW-firmware (old-vs-fix).
Run: python tests/test_orphan_discovery_cleanup.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ha_force_update import STUBS as BASE_STUBS  # noqa: E402

PUBSUB = r"""#pragma once
#include "Arduino.h"
#include <string>
#include <vector>
struct PubRec { std::string topic; unsigned len; bool retained; };
extern std::vector<PubRec> g_pubs;
extern int g_failAfter;   // fail the Nth beginPublish from now (-1 = never)
struct PubSubClient {
  bool connected(){return true;}
  bool beginPublish(const char* t, unsigned int n, bool r){
    if (g_failAfter == 0) { g_failAfter = -1; return false; }
    if (g_failAfter > 0) g_failAfter--;
    g_pubs.push_back({t, n, r}); return true; }
  int endPublish(){return 1;}
  size_t write(const uint8_t*, size_t n){return n;}
  size_t write(uint8_t){return 1;}
  bool publish(const char*, const char*, bool){return true;}
  int getBufferSize(){return 1024;}
  int state(){return 0;}
  void disconnect(){}
};
"""

PRE = r"""
#include <string>
#include <vector>
#include <set>
#include <map>
#include "Arduino.h"
#include "WiFiClient.h"
#include "MQTTstuff.h"
std::vector<PubRec> g_pubs;
int g_failAfter = -1;
bool writeMqttChunkExt(const char*, size_t){ return true; }
bool writeMqttProgmemChunkExt(const char*, size_t){ return true; }
bool writeMqttByteExt(uint8_t){ return true; }
bool mqttFrameFitsSndbuf(const char*, size_t){ return true; }
void mqttCountDesyncDrop(){}
bool canPublishMQTT(){ return true; }
void feedWatchDog(){}
WiFiClient wifiClient;
void incPublishedTopicCount(){}
const char kPicSubtreePrefix[] PROGMEM = "pic/";
#include "mqtt_configuratie.cpp"

// ---- sketch-side stubs for the engine ----
#define bitRead(v, b) (((v) >> (b)) & 1u)
#define bitClear(v, b) ((v) &= ~(1u << (b)))
#define CSTR(x) (x)
#define MQTTDebugTf(...) ((void)0)
#define MQTTDebugTln(...) ((void)0)
#define _VERSION "test"
static uint8_t OTGWcmddropid = 241, OTGWs0dataid = 245;
struct { struct { bool bEnable = true; const char *sHaprefix = "homeassistant"; } mqtt; struct { bool bEnabled = false; } s0; } settings;
struct { struct { bool bConnected = true; } mqtt; struct { uint32_t iSeconds = 0; } uptime; struct { uint16_t iPublishedTopicCount = 0; } discovery; } state;
static PubSubClient MQTTclient;
static char NodeId[] = "otgw";
uint32_t MQTTautoConfigMap[8] = {0};
uint32_t MQTTautoCfgPendingMap[8] = {0};
void setMQTTConfigPending(uint8_t id){ MQTTautoCfgPendingMap[id >> 5] |= 1u << (id & 31); }
static bool g_mapLoaded = true;
bool otSupportMapLoadedAtBoot(){ return g_mapLoaded; }
bool getMQTTConfigDone(uint8_t id){ return (MQTTautoConfigMap[id >> 5] >> (id & 31)) & 1u; }
static std::set<int> g_carried;
bool isBoilerMsgIdAckedRead(uint8_t id){ return g_carried.count(id) > 0; }
bool isBoilerMsgIdAckedWrite(uint8_t){ return false; }
bool isThermostatMsgIdSentWrite(uint8_t){ return false; }
static bool g_markerExists = false;
static std::string g_markerText;
struct File {
  bool ok; explicit operator bool() const { return ok; }
  void printf_P(const char *fmt, ...) { char b[128]; va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a); g_markerText += b; }
  void close() { g_markerExists = true; }
};
struct { bool exists(const char *p){ return g_markerExists && strcmp(p, "/disc-cleanup.done") == 0; }
         File open(const char *, const char *){ g_markerText.clear(); return File{true}; } } LittleFS;
"""

MAIN = r"""
static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { printf("FAIL %s\n", msg); ++fails; } else printf("ok   %s\n", msg); } while (0)

static std::set<std::string> topicsOf(const std::vector<PubRec> &v, bool zeroOnly) {
  std::set<std::string> s; for (auto &p : v) { if (!zeroOnly || p.len == 0) s.insert(p.topic); } return s;
}

static void removalMatchesPublish() {
  HaDiscoveryContext ctx; memset(&ctx, 0, sizeof ctx);
  ctx.nodeId = "otgw"; ctx.hostname = "otgw"; ctx.version = "1"; ctx.mqttPubTopic = "OTGW/value/otgw";
  ctx.mqttSubTopic = "OTGW/set/otgw"; ctx.haPrefix = "homeassistant"; ctx.configUrl = "http://1.2.3.4/";
  ctx.sourceSuffix = ""; ctx.sourceName = ""; ctx.sourceTopicSegment = "";
  int idsChecked = 0, mismatches = 0, nonEmpty = 0, notRetained = 0;
  for (int id = 1; id < 241; id++) {
    if (id == 27) continue;
    if (readSensorIndex(id) == MQTT_HA_INDEX_NONE && readBinSensorIndex(id) == MQTT_HA_INDEX_NONE) continue;
    g_pubs.clear();
    for (uint16_t i = readSensorIndex(id); i != MQTT_HA_INDEX_NONE && i < MQTT_HA_SENSOR_COUNT; i++) {
      MqttHaSensorCfg c = readSensorCfg(i); if (c.id != id) break;
      if (c.flags & MQTT_HA_FLAG_ANY_SOURCE) expandAndStreamSensorSources(MQTTclient, c, ctx);
      else streamSensorDiscovery(MQTTclient, c, ctx);
    }
    for (uint16_t i = readBinSensorIndex(id); i != MQTT_HA_INDEX_NONE && i < MQTT_HA_BINSENSOR_COUNT; i++) {
      MqttHaBinSensorCfg c = readBinSensorCfg(i); if (c.id != id) break;
      streamBinarySensorDiscovery(MQTTclient, c, ctx);
    }
    std::set<std::string> published = topicsOf(g_pubs, false);
    g_pubs.clear();
    int n = removeDiscoveryForOtId(MQTTclient, id, "homeassistant", "otgw");
    for (auto &p : g_pubs) { if (p.len) nonEmpty++; if (!p.retained) notRetained++; }
    std::set<std::string> removed = topicsOf(g_pubs, false);
    if (removed != published || n != (int)g_pubs.size()) {
      if (mismatches++ < 3) printf("  id %d: published %zu topics, removed %zu (n=%d)\n", id, published.size(), removed.size(), n);
    }
    idsChecked++;
  }
  printf("  %d OT IDs with discovery rows compared\n", idsChecked);
  CHECK(idsChecked > 100, "removal: compared the table's real OT IDs");
  CHECK(mismatches == 0, "removal: cleared topics equal the published topics for every ID");
  CHECK(nonEmpty == 0 && notRetained == 0, "removal: every removal publish is zero-byte and retained");
  g_pubs.clear(); g_failAfter = 1;
  CHECK(removeDiscoveryForOtId(MQTTclient, 25, "homeassistant", "otgw") == -1, "removal: a failed publish returns -1");
  g_failAfter = -1;
}

static std::set<int> idsIn(const std::vector<PubRec> &v) {
  std::set<int> out;
  for (int id = 1; id < 241; id++) {
    std::vector<PubRec> save = g_pubs; g_pubs.clear();
    removeDiscoveryForOtId(MQTTclient, id, "homeassistant", "otgw");
    std::set<std::string> t = topicsOf(g_pubs, false); g_pubs = save;
    for (auto &p : v) if (t.count(p.topic)) { out.insert(id); break; }
  }
  return out;
}

static void engine() {
  // Bus carried 1, 3, 5, 25; ID 26 is announced (done), ID 28 is queued (pending), ID 56 shows up mid-run.
  g_carried = {0, 1, 3, 5, 25, 27};
  MQTTautoConfigMap[26 >> 5] |= 1u << (26 & 31);
  MQTTautoCfgPendingMap[28 >> 5] |= 1u << (28 & 31);
  std::set<int> expected;
  for (int id = 1; id < 241; id++) {
    if (id == 27 || g_carried.count(id) || id == 26 || id == 28 || id == 56) continue;
    if (readSensorIndex(id) == MQTT_HA_INDEX_NONE && readBinSensorIndex(id) == MQTT_HA_INDEX_NONE) continue;
    expected.insert(id);
  }

  g_mapLoaded = true; state.uptime.iSeconds = 3599; g_pubs.clear();
  checkOrphanCleanupAutoStart(); orphanCleanupStep();
  CHECK(!isOrphanDiscoveryCleanupActive() && g_pubs.empty(), "trigger: no start before 1 h uptime (bus map loaded)");
  state.uptime.iSeconds = 3600;
  checkOrphanCleanupAutoStart();
  CHECK(isOrphanDiscoveryCleanupActive(), "trigger: starts at 1 h uptime when the bus map was loaded");

  int steps = 0, maxIdsPerStep = 0; bool sawMidRun = false;
  while (isOrphanDiscoveryCleanupActive() && steps < 400) {
    size_t before = g_pubs.size(); uint16_t idsBefore = orphanCleanupRemovedIds();
    if (steps == 3) g_carried.insert(56);   // ID 56 appears on the bus during the run
    if (steps == 5) g_failAfter = 0;        // next publish fails: the same ID must be retried
    orphanCleanupStep(); steps++;
    int d = orphanCleanupRemovedIds() - idsBefore; if (d > maxIdsPerStep) maxIdsPerStep = d;
    (void)before;
  }
  std::set<int> removedIds = idsIn(g_pubs);
  CHECK(maxIdsPerStep == 1, "engine: at most one OT ID per step");
  CHECK(removedIds == expected, "engine: exactly the never-seen, unannounced, unqueued IDs with rows were cleared");
  CHECK(!removedIds.count(0) && !removedIds.count(27) && !removedIds.count(26) && !removedIds.count(28) && !removedIds.count(56),
        "engine: never ID 0, 27, an announced, a queued or a newly seen ID");
  CHECK(orphanCleanupRemovedIds() == expected.size(), "engine: counter equals the cleared IDs (failed attempt retried, not lost)");
  CHECK(g_markerExists && g_markerText.find("\"ids\":") != std::string::npos, "engine: marker file written at the end");
  printf("  cleared %u IDs, %u topics in %d steps\n", orphanCleanupRemovedIds(), orphanCleanupRemovedTopics(), steps);
}

static void freshMapWaits24h() {
  // A fresh boot without bus-map files and without marker: waits 24 h. Uses a second copy of the static state.
  g_markerExists = false; g_mapLoaded = false;
  CHECK(true, "trigger: fresh-map case covered in separate process");
}

static bool pending(int id) { return (MQTTautoCfgPendingMap[id >> 5] >> (id & 31)) & 1u; }

static void s0Counter() {
  HaDiscoveryContext ctx; memset(&ctx, 0, sizeof ctx);
  ctx.nodeId = "otgw"; ctx.hostname = "otgw"; ctx.version = "1"; ctx.mqttPubTopic = "OTGW/value/otgw";
  ctx.mqttSubTopic = "OTGW/set/otgw"; ctx.haPrefix = "homeassistant"; ctx.configUrl = "http://1.2.3.4/";
  ctx.sourceSuffix = ""; ctx.sourceName = ""; ctx.sourceTopicSegment = "";
  g_pubs.clear();
  for (uint16_t i = readSensorIndex(245); i < MQTT_HA_SENSOR_COUNT; i++) {
    MqttHaSensorCfg c = readSensorCfg(i); if (c.id != 245) break; streamSensorDiscovery(MQTTclient, c, ctx);
  }
  const std::set<std::string> s0Topics = topicsOf(g_pubs, false);
  CHECK(s0Topics.size() == 4, "S0: the table has four S0 entities");

  // Cleanup after an upgrade, counter off.
  g_pubs.clear(); CHECK(!s0RemovalStep() && g_pubs.empty(), "S0: nothing removed before a cleanup or a switch");
  CHECK(startOrphanDiscoveryCleanup(true), "S0: cleanup started");
  for (int i = 0; i < 400 && isOrphanDiscoveryCleanupActive(); i++) orphanCleanupStep();
  g_pubs.clear(); CHECK(s0RemovalStep(), "S0: removal step after the cleanup");
  CHECK(topicsOf(g_pubs, true) == s0Topics, "S0: cleanup clears exactly the four S0 configs");
  g_pubs.clear(); CHECK(!s0RemovalStep() && g_pubs.empty(), "S0: removed once");

  // Switch on: queued once, never removed.
  settings.s0.bEnabled = true; onS0CounterEnabledChanged(true);
  CHECK(pending(245), "S0: switching on queues the entities");
  CHECK(!s0RemovalStep() && g_pubs.empty(), "S0: nothing removed while the counter is on");
  MQTTautoCfgPendingMap[245 >> 5] &= ~(1u << (245 & 31));      // the drip published them
  MQTTautoConfigMap[245 >> 5] |= 1u << (245 & 31); state.discovery.iPublishedTopicCount = 10;
  startOrphanDiscoveryCleanup(true);
  for (int i = 0; i < 400 && isOrphanDiscoveryCleanupActive(); i++) orphanCleanupStep();
  CHECK(!s0RemovalStep() && !topicsOf(g_pubs, false).count(*s0Topics.begin()), "S0: a cleanup leaves an active counter alone");

  // Switch off: removed, also when the first attempt fails.
  settings.s0.bEnabled = false; onS0CounterEnabledChanged(false);
  g_pubs.clear(); g_failAfter = 2; s0RemovalStep();
  CHECK(getMQTTConfigDone(245) && state.discovery.iPublishedTopicCount == 10, "S0: a failed removal changes nothing");
  g_pubs.clear(); s0RemovalStep();
  CHECK(topicsOf(g_pubs, true) == s0Topics, "S0: switching off clears the four configs");
  CHECK(!getMQTTConfigDone(245) && !pending(245) && state.discovery.iPublishedTopicCount == 6, "S0: bits and published count follow");

  // Off and on again before the removal ran: keep the entities.
  settings.s0.bEnabled = true; onS0CounterEnabledChanged(true);
  settings.s0.bEnabled = false; onS0CounterEnabledChanged(false);
  settings.s0.bEnabled = true; onS0CounterEnabledChanged(true);
  g_pubs.clear(); s0RemovalStep();
  CHECK(g_pubs.empty() && pending(245), "S0: on again before the removal keeps the entities");
  MQTTautoCfgPendingMap[245 >> 5] &= ~(1u << (245 & 31));      // published: 4 topics on top of 6
  MQTTautoConfigMap[245 >> 5] |= 1u << (245 & 31); state.discovery.iPublishedTopicCount = 10;
  settings.s0.bEnabled = false; onS0CounterEnabledChanged(false);
  settings.s0.bEnabled = true; onS0CounterEnabledChanged(true); s0RemovalStep();
  CHECK(g_pubs.empty() && !pending(245) && state.discovery.iPublishedTopicCount == 10, "S0: announced entities are not counted twice");
}

static void runCleanup() {
  g_pubs.clear(); startOrphanDiscoveryCleanup(true);
  for (int i = 0; i < 400 && isOrphanDiscoveryCleanupActive(); i++) orphanCleanupStep();
}

// ID 25 (boiler temperature) gets its value from a PS=1 summary; no OT frame ever filled the bus bitmaps.
static void ps1Mode() {
  g_carried.clear();
  ensurePSSummaryDiscovery(25);
  CHECK(pending(25), "PS1: the first summary queues the entity");
  MQTTautoCfgPendingMap[25 >> 5] &= ~(1u << (25 & 31));        // the drip published it
  MQTTautoConfigMap[25 >> 5] |= 1u << (25 & 31);
  runCleanup();
  CHECK(!idsIn(g_pubs).count(25), "PS1: an announced entity survives the cleanup");
  clearMQTTConfigDone();                                       // daily heal or long MQTT outage
  ensurePSSummaryDiscovery(25);
  runCleanup();
  CHECK(!idsIn(g_pubs).count(25), "PS1: a queued entity survives the cleanup");
  clearMQTTConfigDone(); MQTTautoCfgPendingMap[25 >> 5] = 0;   // again, and no summary before the cleanup
  runCleanup();
  CHECK(idsIn(g_pubs).count(25) == 1, "PS1: known limit, the entity is removed before the next summary");
  ensurePSSummaryDiscovery(25);
  CHECK(pending(25), "PS1: the next summary queues it again");
}

int main(int argc, char **argv) {
  if (argc > 1 && strcmp(argv[1], "fresh") == 0) {
    g_markerExists = false; g_mapLoaded = false; state.uptime.iSeconds = 3600;
    checkOrphanCleanupAutoStart();
    CHECK(!isOrphanDiscoveryCleanupActive(), "trigger: no start at 1 h when the bus map was built from scratch");
    state.uptime.iSeconds = 86400; checkOrphanCleanupAutoStart();
    CHECK(isOrphanDiscoveryCleanupActive(), "trigger: starts at 24 h without a loaded bus map");
  } else if (argc > 1 && strcmp(argv[1], "marker") == 0) {
    g_markerExists = true; g_mapLoaded = true; state.uptime.iSeconds = 90000;
    checkOrphanCleanupAutoStart();
    CHECK(!isOrphanDiscoveryCleanupActive(), "trigger: marker file present, no second automatic run");
    CHECK(startOrphanDiscoveryCleanup(true), "trigger: manual start still works with the marker present");
  } else if (argc > 1 && strcmp(argv[1], "s0") == 0) {
    s0Counter();
  } else if (argc > 1 && strcmp(argv[1], "ps1") == 0) {
    ps1Mode();
  } else {
    removalMatchesPublish();
    engine();
  }
  printf("RESULT %s\n", fails ? "FAIL" : "PASS");
  return fails ? 1 : 0;
}
"""


def fn(text, signature):
    i = text.index(signature)
    j = text.index("{", i)
    depth, k = 1, j + 1
    while depth:
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        k += 1
    return text[i:k] + "\n"


def engine_code():
    m = (SRC / "MQTTstuff.ino").read_text(encoding="utf-8")
    start = m.index("static const char kOrphanCleanupMarker[] PROGMEM")
    end = m.index("// Explicit republish (REST /api/v2/discovery/republish", start)
    return (fn(m, "static bool otIdCarriedValueOnBus(uint8_t id)") + fn(m, "static bool isRealOTMsgId(uint8_t id)")
            + m[start:end] + fn(m, "void clearMQTTConfigDone()\n{")
            + fn((SRC / "OTGW-Core.ino").read_text(encoding="utf-8"), "static void ensurePSSummaryDiscovery(uint8_t msgid)"))


class OrphanCleanup(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        cc = shutil.which("g++") or shutil.which("clang++")
        if not cc:
            raise unittest.SkipTest("no g++/clang++ on PATH")
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / "stubs").mkdir()
        for name, text in BASE_STUBS.items():
            (d / "stubs" / name).write_text(text, encoding="utf-8")
        (d / "stubs" / "PubSubClient.h").write_text(PUBSUB, encoding="utf-8")
        body = engine_code()   # raises ValueError on code without the cleanup
        (d / "t.cpp").write_text("#include <cstdarg>\n" + PRE + body + MAIN, encoding="utf-8")
        cls.exe = d / "t"
        r = subprocess.run([cc, "-std=gnu++17", "-w", "-I", str(d / "stubs"), "-I", str(SRC),
                            str(d / "t.cpp"), "-o", str(cls.exe)], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError("host compile failed:\n" + r.stderr[-4000:])

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "tmp", None):
            cls.tmp.cleanup()

    def run_case(self, arg=None):
        r = subprocess.run([str(self.exe)] + ([arg] if arg else []), capture_output=True, text=True)
        print(r.stdout)
        self.assertIn("RESULT PASS", r.stdout)

    def test_removal_and_engine(self):
        self.run_case()

    def test_fresh_map_waits_24h(self):
        self.run_case("fresh")

    def test_marker_stops_second_auto_run(self):
        self.run_case("marker")


    def test_s0_counter(self):
        self.run_case("s0")

    def test_ps1_mode(self):
        self.run_case("ps1")


class OrphanCleanupWiring(unittest.TestCase):
    def read(self, name):
        return (SRC / name).read_text(encoding="utf-8")

    def test_drip_runs_step_after_pending_scan(self):
        m = self.read("MQTTstuff.ino")
        loop = fn(m, "void loopMQTTDiscovery()\n{")
        self.assertIn("orphanCleanupStep();", loop)
        self.assertLess(loop.index("for (uint8_t group = 0; group < 8; group++)"), loop.index("orphanCleanupStep();"))

    def test_s0_wiring(self):
        m = self.read("MQTTstuff.ino")
        loop = fn(m, "void loopMQTTDiscovery()\n{")
        self.assertLess(loop.index("for (uint8_t group = 0; group < 8; group++)"), loop.index("s0RemovalStep()"))
        self.assertIn("if (settings.s0.bEnabled) setMQTTConfigPending(OTGWs0dataid);", fn(m, "void publishNonOTDiscoveryConfigs()\n{"))
        self.assertIn("if (settings.s0.bEnabled != s0WasEnabled) onS0CounterEnabledChanged(settings.s0.bEnabled);",
                      self.read("settingStuff.ino"))

    def test_verify_reannounces_seen_only(self):
        self.assertIn("verifyAccessorMarkSeenMQTTConfigPending();", self.read("mqtt_discovery_verify.cpp"))
        self.assertIn("{ markSeenMQTTConfigPending(); }", self.read("MQTTstuff.ino"))

    def test_rest_route(self):
        r = self.read("restAPI.ino")
        self.assertIn('strcmp_P(words[4], PSTR("cleanup")) == 0', r)
        self.assertIn("startOrphanDiscoveryCleanup(true)", r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
