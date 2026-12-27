#!/usr/bin/env python3
"""TASK-3582 (2.x port of 1.x TASK-3577, GH #711 follow-up): one-time cleanup of retained HA discovery configs
for real OT IDs this bus never carried.

Engine part: the real isOrphanCleanupCandidate(), startOrphanDiscoveryCleanup(), checkOrphanCleanupAutoStart() and
orphanCleanupStep() (plus otIdCarriedValueOnBus() and isRealOTMsgId()) are cut out of MQTTstuff.ino and compiled on
the host. The discovery table, the bus bitmaps, the settings, the uptime, LittleFS and clearTopologyDiscoveryForOTId()
are stubbed; the stub records every call and can fail. Checks: no start before the uptime threshold (1 h with a loaded
bus map, 24 h without); one OT ID per step; exactly the never-seen, unannounced, unqueued IDs with rows are cleared,
never 0 or 27; an ID that shows up on the bus during the run is skipped; a failed publish retries the same ID; the
topology in use (legacy or modern, separate sources) is passed through; the marker file stops a second automatic run;
a manual start still works with the marker present.

What this does NOT prove: that the topics really are emptied on a broker. clearTopologyDiscoveryForOTId() is the
TASK-648 per-ID clear (MQTTHaDiscovery.cpp) and is stubbed here; the structural checks below only show that its failure
signal is wired. The broker-side effect is the bench AC of TASK-3582.

Wiring part: the drip loop runs the cleanup step after its pending scan and before the thermostat_ duplicate walk; the
duplicate walk and a verify that finds configs missing re-announce only bus-seen IDs (they must not undo the cleanup);
the bus-map flag is set only by a current-format file; clearTopologyDiscoveryForOTId() reports a failed publish;
POST /api/v2/discovery/cleanup and the cleanup object of GET /api/v2/discovery exist and are documented.

On origin/dev none of this exists, so every test fails there. Needs a host C++ compiler (g++, clang++ or MSVC);
OTGW_SRC_DIR points at another copy of src/OTGW-firmware (old-vs-fix). Run: python tests/test_orphan_discovery_cleanup.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ot_log_order import compile_cpp  # noqa: E402


def read(name):
    return (SRC / name).read_text(encoding="utf-8")


def fn(text, signature):
    """The function whose definition starts with `signature` (include the opening brace line to skip a prototype)."""
    i = text.index(signature)
    j = text.index("{", i)
    depth, k = 1, j + 1
    while depth:
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        k += 1
    return text[i:k] + "\n"


PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include <string>
#include <vector>
#include <set>
#define PROGMEM
#define PSTR(x) x
#define F(x) x
#define strlcpy_P(d, s, n) snprintf((d), (n), "%s", (s))
#define snprintf_P snprintf
#define bitRead(v, b) (((v) >> (b)) & 1u)
#define CSTR(x) (x)
#define MQTTDebugTf(...) ((void)0)
#define MQTTDebugTln(...) ((void)0)
#define _VERSION "test"
#define MQTT_HA_INDEX_NONE 0xFFFF
typedef uint8_t byte;
static const uint8_t OTGWpictempid = 239;
struct { struct { bool bEnable = true; bool bLegacyMode = false; bool bSeparateSources = true;
                  const char *sHaprefix = "homeassistant"; const char *sUniqueid = "otgw"; } mqtt; } settings;
struct { struct { bool bConnected = true; } mqtt; struct { uint32_t iSeconds = 0; } uptime; } state;
struct { bool connected() { return state.mqtt.bConnected; } } MQTTclient;
static bool canPublishMQTT() { return true; }
static uint32_t MQTTautoConfigMap[8] = {0};
static uint32_t MQTTautoCfgPendingMap[8] = {0};
static bool g_mapLoaded = true;
static bool otSupportMapLoadedAtBoot() { return g_mapLoaded; }
static bool getMQTTConfigDone(uint8_t id) { return (MQTTautoConfigMap[id >> 5] >> (id & 31)) & 1u; }
static std::set<int> g_carried;
static bool isBoilerMsgIdAckedRead(uint8_t id) { return g_carried.count(id) > 0; }
static bool isBoilerMsgIdAckedWrite(uint8_t) { return false; }
static bool isThermostatMsgIdSentWrite(uint8_t) { return false; }
// A synthetic discovery table: real OT IDs with rows, and the pseudo ID 239.
static std::set<int> g_rows = {0, 1, 3, 5, 6, 25, 26, 27, 28, 56, 80, 100, 239};
static uint16_t readSensorIndex(uint8_t id) { return g_rows.count(id) ? 1 : MQTT_HA_INDEX_NONE; }
static uint16_t readBinSensorIndex(uint8_t) { return MQTT_HA_INDEX_NONE; }
// The TASK-648 per-ID clear, stubbed: records the call, fails on demand.
struct ClearCall { int id; bool legacy; bool separate; };
static std::vector<ClearCall> g_clears;
static int g_failNext = 0;      // fail the next N calls
static uint8_t clearTopologyDiscoveryForOTId(uint8_t id, bool legacy, const char *, const char *, bool sep, bool *ok = nullptr) {
  g_clears.push_back({id, legacy, sep});
  if (g_failNext > 0) { g_failNext--; if (ok) *ok = false; return 1; }
  if (ok) *ok = true;
  return 2;
}
static bool g_markerExists = false;
static std::string g_markerText;
struct File {
  bool ok; explicit operator bool() const { return ok; }
  void print(const char *s) { g_markerText += s; }
  void close() { g_markerExists = true; }
};
struct { bool exists(const char *p) { return g_markerExists && strcmp(p, "/disc-cleanup.done") == 0; }
         File open(const char *, const char *) { g_markerText.clear(); return File{true}; } } LittleFS;
"""

MAIN = r"""
static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { printf("FAIL %s\n", msg); ++fails; } else printf("ok   %s\n", msg); } while (0)

static void engine(bool legacy) {
  settings.mqtt.bLegacyMode = legacy;
  // Bus carried 1, 3, 5, 25; ID 26 is announced (done), ID 28 is queued (pending), ID 56 shows up mid-run.
  g_carried = {0, 1, 3, 5, 25, 27};
  MQTTautoConfigMap[26 >> 5] |= 1u << (26 & 31);
  MQTTautoCfgPendingMap[28 >> 5] |= 1u << (28 & 31);
  const std::set<int> expected = {6, 80, 100};   // rows, real OT ID, not 0/27, not carried/done/pending/56

  g_mapLoaded = true; state.uptime.iSeconds = 3599; g_clears.clear();
  checkOrphanCleanupAutoStart(); orphanCleanupStep();
  CHECK(!isOrphanDiscoveryCleanupActive() && g_clears.empty(), "trigger: no start before 1 h uptime (bus map loaded)");
  state.uptime.iSeconds = 3600;
  checkOrphanCleanupAutoStart();
  CHECK(isOrphanDiscoveryCleanupActive(), "trigger: starts at 1 h uptime when the bus map was loaded");

  int steps = 0, maxPerStep = 0, retried = 0;
  while (isOrphanDiscoveryCleanupActive() && steps < 400) {
    size_t before = g_clears.size();
    if (steps == 0) { g_failNext = 1; }                 // the first candidate fails once: same ID again
    if (steps == 0) g_carried.insert(56);               // ID 56 appears on the bus during the run
    orphanCleanupStep(); steps++;
    size_t d = g_clears.size() - before; if ((int)d > maxPerStep) maxPerStep = (int)d;
  }
  std::set<int> cleared; std::vector<int> seq;
  bool topologyOk = true;
  for (auto &c : g_clears) { cleared.insert(c.id); seq.push_back(c.id); if (c.legacy != legacy || !c.separate) topologyOk = false; }
  for (size_t i = 1; i < seq.size(); i++) if (seq[i] == seq[i - 1]) retried++;
  CHECK(maxPerStep == 1, "engine: at most one OT ID per step");
  CHECK(cleared == expected, "engine: exactly the never-seen, unannounced, unqueued real OT IDs with rows were cleared");
  CHECK(!cleared.count(0) && !cleared.count(27) && !cleared.count(26) && !cleared.count(28) && !cleared.count(56) && !cleared.count(239),
        "engine: never ID 0, 27, an announced, a queued, a newly seen or a pseudo ID");
  CHECK(retried == 1, "engine: a failed publish retries the same ID on the next step");
  CHECK(orphanCleanupRemovedIds() == expected.size(), "engine: counter equals the cleared IDs (the failed attempt is not counted)");
  CHECK(topologyOk, "engine: the topology in use (legacy flag, separate sources) is passed to the clear");
  CHECK(g_markerExists && g_markerText.find("\"ids\":3") != std::string::npos, "engine: marker file written at the end");
  printf("  cleared %u IDs, %u topics in %d steps\n", orphanCleanupRemovedIds(), orphanCleanupRemovedTopics(), steps);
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
    state.mqtt.bConnected = false; orphanCleanupStep();
    CHECK(g_clears.empty(), "trigger: nothing is cleared while MQTT is down");
  } else if (argc > 1 && strcmp(argv[1], "legacy") == 0) {
    engine(true);
  } else {
    engine(false);
  }
  printf("RESULT %s\n", fails ? "FAIL" : "PASS");
  return fails ? 1 : 0;
}
"""


def engine_code():
    m = read("MQTTstuff.ino")
    start = m.index("static const char kOrphanCleanupMarker[] PROGMEM")
    step = fn(m, "static bool orphanCleanupStep()\n{")
    end = m.index(step, start) + len(step)
    return (fn(m, "static bool otIdCarriedValueOnBus(uint8_t id)\n{")
            + fn(m, "static bool isRealOTMsgId(uint8_t id)\n{") + m[start:end])


class Engine(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        body = engine_code()   # raises ValueError on code without the cleanup
        (d / "t.cpp").write_text(PRE + body + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(d / "t.cpp", d / "t.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "tmp", None):
            cls.tmp.cleanup()

    def run_case(self, arg=None):
        r = subprocess.run([str(self.exe)] + ([arg] if arg else []), capture_output=True, text=True)
        print(r.stdout)
        self.assertIn("RESULT PASS", r.stdout)

    def test_engine_modern_topology(self):
        self.run_case()

    def test_engine_legacy_topology(self):
        self.run_case("legacy")

    def test_fresh_map_waits_24h(self):
        self.run_case("fresh")

    def test_marker_stops_second_auto_run_manual_still_works(self):
        self.run_case("marker")


class Wiring(unittest.TestCase):
    def test_drip_runs_step_after_pending_scan_before_dup_walk(self):
        loop = fn(read("MQTTstuff.ino"), "void loopMQTTDiscovery()\n{")
        scan = loop.index("for (uint8_t group = 0; group < 8; group++)")
        auto = loop.index("checkOrphanCleanupAutoStart();")
        step = loop.index("if (orphanCleanupStep()) return;")
        dup = loop.index("runThermostatDupCleanupStep();")
        self.assertTrue(scan < auto < step < dup, "order: pending scan, auto start, cleanup step, duplicate walk")

    def test_dup_walk_and_verify_reannounce_seen_only(self):
        m = read("MQTTstuff.ino")
        dup = fn(m, "static void runThermostatDupCleanupStep() {")
        self.assertIn("markSeenMQTTConfigPending();", dup)
        self.assertNotIn("markAllMQTTConfigPending();", dup)
        self.assertIn("{ markSeenMQTTConfigPending(); }", m)
        v = read("mqtt_discovery_verify.cpp")
        self.assertIn("verifyAccessorMarkSeenMQTTConfigPending();", v)
        self.assertNotIn("verifyAccessorMarkAllMQTTConfigPending", v + read("mqtt_discovery_verify.h") + m)

    def test_bus_map_flag_set_only_by_current_format_files(self):
        c = read("OTGW-Core.ino")
        load = fn(c, "void loadOtSupportFiles() {")
        self.assertEqual(load.count("sOtSupportLoadedFromFile = true;"), 2)
        for m in re.finditer(r"sOtSupportLoadedFromFile = true;", load):
            heads = re.findall(r'PSTR\("\\"v\\":(\d)"\)', load[:m.start()])
            self.assertEqual(heads[-1], "3", "the flag is set outside the current-format (v3) branch")
        self.assertIn("static bool sOtSupportLoadedFromFile = false;", c)
    def test_clear_reports_a_failed_publish(self):
        cpp = read("MQTTHaDiscovery.cpp")
        body = fn(cpp, "uint8_t clearTopologyDiscoveryForOTId(uint8_t otId,")
        self.assertIn("bool *ok)", body)
        self.assertIn("else if (ok) *ok = false;", body)
        self.assertNotIn("if (publishEmptyRetained(topic)) cleared++;", body)
        self.assertEqual(len(re.findall(r"\bemitEmpty\(topic\);", body)), 9)
        self.assertIn("bool *ok = nullptr);", read("MQTTstuff.h"))

    def migration_moves_on(self, step):
        """The TASK-648 migration must always end: an ID that keeps being refused may not hold it for ever.
        Without the flag the ID is passed after one try; with it (TASK-3705) only a bounded number of retries is allowed."""
        clear_bit = "g_topoCleanup.bitmap[otId >> 5] &= ~(1UL << (otId & 31));"
        if clear_bit not in step:
            return False
        if "&ok" not in step:
            return True
        after = step[step.index("&ok"):step.index(clear_bit)]
        limit = re.search(r"constexpr uint8_t\s+TOPO_MAX_TRIES = (\d+);", step)
        bounded = "if (!ok && ++g_topoCleanup.tries < TOPO_MAX_TRIES) {"
        return bool(limit) and int(limit.group(1)) <= 60 and bounded in after and after.count("return;") == 1

    def test_topology_migration_never_waits_for_ever(self):
        step = fn(read("MQTTstuff.ino"), "static void runTopologyCleanupStep() {")
        self.assertTrue(self.migration_moves_on(step))
        if "&ok" not in step:
            return
        bounded = "if (!ok && ++g_topoCleanup.tries < TOPO_MAX_TRIES) {"
        for name, old, new in (("retry without a limit", bounded, "if (!ok) {"),
                               ("limit out of reach", "TOPO_MAX_TRIES = 30;", "TOPO_MAX_TRIES = 255;"),
                               ("second way to wait", bounded, "if (!ok && cleared == 0) return;\n  " + bounded)):
            with self.subTest(mutant=name):
                self.assertEqual(step.count(old), 1, "mutant changed nothing")
                self.assertFalse(self.migration_moves_on(step.replace(old, new)))

    def test_rest_and_docs(self):
        r = read("restAPI.ino")
        self.assertIn('strcmp_P(words[4], PSTR("cleanup")) == 0', r)
        self.assertIn("startOrphanDiscoveryCleanup(true)", r)
        self.assertIn('\\"cleanup\\":{\\"active\\":%s,\\"done\\":%s,\\"ids\\":%u,\\"topics\\":%u}', r)
        api = (REPO / "docs" / "api" / "openapi.yaml").read_text(encoding="utf-8")
        self.assertIn("/v2/discovery/cleanup:", api)
        self.assertIn("operationId: cleanupDiscovery", api)
        self.assertIn("/api/v2/discovery/cleanup", (REPO / "docs" / "api" / "README.md").read_text(encoding="utf-8"))
        self.assertIn("/api/v2/discovery/cleanup", (REPO / "docs" / "api" / "MQTT.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
