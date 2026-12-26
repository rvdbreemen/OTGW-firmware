#!/usr/bin/env python3
"""TASK-3705: a publish that MQTT refuses (low heap, link just lost) stays due and is sent later.

REAL CODE, cut out and compiled: SATmqttPublish.h/.cpp (all nine helpers and the JSON blob helper), configSensors(), the Dallas branch
of loopMQTTDiscovery(), clearRetiredSatEntityAt(), publishAllPICsettings() and the end of the PR= answer handler, publishBoilerUnsupportedMsgids()
with its two callers (connect stage 4 and the minute tick), and runTopologyCleanupStep(). STUBS: the MQTT client (accepts or refuses on
demand), the clock and the tables. The discovery drip itself is not here: tests/test_discovery_drip_per_entity.py.

Old-vs-fix: OTGW_SRC_REV=origin/dev (before TASK-3705) runs the same program on the old code and goes red.
Run: python tests/test_mqtt_refused_retry_3705.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_mqtt_state import GATE_PRELUDE, body, read, strip_includes  # noqa: E402
from test_sat_published_curve import compile_cpp  # noqa: E402

CHECK = r"""
static void check(bool ok, const char* name) { printf("%s %s\n", ok ? "ok" : "BAD", name); }
"""

SAT_MAIN = r"""
static void later(uint32_t ms) { g_now += ms; g_outbox = 0; }
template <typename Fn> static void helper(const char* n, Fn call) {   // call(k): publish value number k
  char b[96];
  auto is = [&](bool ok, const char* what) { snprintf(b, sizeof(b), "%s/%s", n, what); check(ok, b); };
  later(5000); g_accept = false; g_sent = g_tried = 0;
  is(!call(0) && g_tried == 1 && g_sent == 0, "first_value_refused");
  is(satPublishDeferred(), "refusal_asks_for_another_pass");
  later(500);  is(!call(0) && g_tried == 1, "no_new_try_after_500_ms");
  later(4000); g_accept = true;
  is(call(0) && g_sent == 1, "first_value_sent_later");
  later(100);  is(!call(0) && g_sent == 1, "first_value_sent_once");
  g_accept = false; is(!call(1), "change_refused");
  later(4000); g_accept = true;
  is(call(1) && g_sent == 2, "change_sent_later");
  later(100);  is(!call(1) && g_sent == 2, "change_sent_once");
  later(12 * 60000); g_accept = false; is(!call(1), "heartbeat_refused");
  later(4000); g_accept = true;
  is(call(1) && g_sent == 3, "heartbeat_sent_later");
}
int main() {
#define P(name, T, expr) { static T s{}; helper(name, [&](int k) { return expr; }); }
  P("F_flash",  SATShadowF, publishIfChangedF(F("t"), 1.5f + k, s, 0.05f, 1, false))
  P("F_ram",    SATShadowF, publishIfChangedF("t", 1.5f + k, s, 0.05f, 1, false))
  P("I_flash",  SATShadowI, publishIfChangedI(F("t"), 7 + k, s, false))
  P("I_ram",    SATShadowI, publishIfChangedI("t", 7 + k, s, false))
  P("B_flash",  SATShadowB, publishIfChangedB(F("t"), k == 0, s, false))
  P("B_ram",    SATShadowB, publishIfChangedB("t", k == 0, s, false))
  P("S_flash",  SATShadowS, publishIfChangedS(F("t"), k ? "b" : "a", s, false))
  P("S_ram",    SATShadowS, publishIfChangedS("t", k ? "b" : "a", s, false))
  P("BStr",     SATShadowB, publishIfChangedBStr(F("t"), k == 0, s, "ON", "OFF", false))
  { static uint32_t s = 0; static int last = -1;   // the caller's change signal lasts one pass only
    helper("JSON", [&](int k) { const bool ch = last != k; last = k; return publishJsonAttrIfChanged(F("t"), "{}", s, ch, false); }); }

  // a topic that is refused every time does not hold up the ones behind it
  { static SATShadowI a{}, b{}, c{}; later(5000); g_accept = true; g_refuseTopic = "bad"; g_sent = 0; int t = 0;
    for (; t < 12000 && g_sent < 2; t += 500) { later(500);
      publishIfChangedI(F("bad"), 1, a, false); publishIfChangedI(F("b"), 1, b, false); publishIfChangedI(F("c"), 1, c, false); }
    check(g_sent == 2 && t <= 5000, "fair/topics_behind_a_refused_one_go_out");
    g_refuseTopic = nullptr; later(5000);
    check(publishIfChangedI(F("bad"), 1, a, false), "fair/refused_one_goes_out_at_last"); }
  // everything refused for a minute, 20 topics due, a pass every 500 ms
  { static SATShadowI s[20]{}; later(5000); g_accept = false; g_tried = 0;
    for (int t = 0; t < 120; t++) { later(500); for (auto& x : s) publishIfChangedI(F("t"), 1, x, false); }
    printf("tries_per_minute=%d\n", g_tried);
    check(g_tried >= 10 && g_tried <= 30, "rate/at_most_one_try_per_2_s"); }
  // the client calls back into the same helper during the publish
  { static SATShadowI s{}; later(5000); g_accept = true; g_sent = 0;
    g_reenter = [] { publishIfChangedI(F("t"), 1, s, false); };
    publishIfChangedI(F("t"), 1, s, false); g_reenter = nullptr; later(100); publishIfChangedI(F("t"), 1, s, false);
    check(g_sent == 1, "reentry/accepted_value_sent_once"); }
  return 0;
}
"""

REST_PRELUDE = r"""
#include <cstdarg>
#include <map>
#include <set>
#include <string>
#define PROGMEM
#define CSTR(x) (x)
#define memcpy_P memcpy
#define DebugTln(...) ((void)0)
#define DebugTf(...) ((void)0)
#define MQTTDebugTln(...) ((void)0)
#define OTDebugTf(...) ((void)0)
#define DEBUG_GATED(...) ((void)0)
#define bitClear(v, b) ((v) &= ~(1UL << (b)))
static bool g_accept = true, g_uplink = true;
static int g_tried = 0, g_sent = 0;
static bool sendMQTTData(const __FlashStringHelper*, const char*, const bool = false) { ++g_tried; if (g_accept) ++g_sent; return g_accept; }
static bool isPICEnabled() { return true; }
static bool hasWebSocketClients() { return false; }
static void sendEventToWebSocket(char, const char*) {}
static void feedWatchDog() {}
static bool canPublishMQTT() { return true; }
static struct { bool connected() { return true; } } MQTTclient;
static struct { struct { bool bEnable = true, bLegacyMode = true, bLastPublishedLegacy = false, bSeparateSources = false; const char *sHaprefix = "ha", *sUniqueid = "o"; } mqtt; } settings;
static int g_written = 0;
static void writeSettings(bool) { ++g_written; }
// Dallas
static const uint8_t OTGWdallasdataid = 246;
static int DallasrealDeviceCount = 4;
static struct { int addr; } DallasrealDevice[4] = {{0}, {1}, {2}, {3}};
static const char* getDallasAddress(int a) { static const char* n[] = {"0", "1", "2", "3"}; return n[a]; }
static int g_cfg[4], g_badSensor = -1;
static bool sensorAutoConfigure(uint8_t, bool, const char* a) { const int i = a[0] - '0'; if (!g_accept || i == g_badSensor) return false; ++g_cfg[i]; return true; }
static bool g_done = false;
static void setMQTTConfigDone(uint8_t) { g_done = true; }
@CURSOR@
constexpr uint8_t DRIP_MAX_TRIES = 5;
static DiscoveryDripCursor sDripCursor;
static bool g_room = true, g_portions = false;
static bool discoveryCanPublishNow() { return g_room; }
static bool mqttConnectPortionsBusy() { return g_portions; }
static uint32_t heapDripTickBegin() { return 0; }
static void heapDripTickEnd(uint8_t, bool, uint32_t) {}
static uint32_t MQTTautoCfgPendingMap[8];
// retired SAT entities
#define STREAM_TOPIC_MAX 200
struct HaDiscoveryContext { const char *haPrefix = "ha", *nodeId = "o", *mqttPubTopic = "v/o"; };
static int g_refuseClear = -1, g_clearNo = 0;
static bool publishEmptyRetained(const char*) { return g_clearNo++ != g_refuseClear; }
// boiler list
static bool g_unsup = false;
static bool isBoilerMsgIdUnsupportedRead(uint8_t id) { return g_unsup && id == 14; }
static bool isBoilerMsgIdUnsupportedWrite(uint8_t) { return false; }
static bool g_boilerDirty = false;
static bool getBoilerUnsupportedDirty() { return g_boilerDirty; }
static void clearBoilerUnsupportedDirty() { g_boilerDirty = false; }
static void markBoilerUnsupportedDirty() { g_boilerDirty = true; }
static void publishCommandDroppedState() {}
// topology
#define MQTT_HA_INDEX_NONE 0xFFFF
static uint16_t readSensorIndex(uint8_t id) { return id == 3 || id == 25 ? 1 : MQTT_HA_INDEX_NONE; }
static uint16_t readBinSensorIndex(uint8_t) { return MQTT_HA_INDEX_NONE; }
static std::map<int, int> g_cleared;
static int g_clearCalls = 0;
static uint8_t clearTopologyDiscoveryForOTId(uint8_t id, bool, const char*, const char*, bool, bool* ok = nullptr) {
  ++g_clearCalls; if (ok) *ok = g_accept; if (g_accept) ++g_cleared[id]; return g_accept ? 1 : 0; }
"""

REST_MAIN = r"""
int main() {
  auto pending = [] { return (MQTTautoCfgPendingMap[7] >> (246 & 31)) & 1u; };
  auto queue = [] { MQTTautoCfgPendingMap[7] |= 1UL << (246 & 31); g_done = false; sDripCursor = DiscoveryDripCursor(); for (int& c : g_cfg) c = 0; };
  queue(); dallasTick();
  check(!pending() && g_done && g_cfg[0] == 1 && g_cfg[3] == 1, "dallas/all_accepted_in_one_tick");
  queue(); g_badSensor = 2; dallasTick();
  check(pending() && !g_done, "dallas/refused_stays_pending");
  g_badSensor = -1; dallasTick();
  check(!pending() && g_done && g_cfg[0] == 1 && g_cfg[1] == 1 && g_cfg[2] == 1 && g_cfg[3] == 1, "dallas/refused_sensor_sent_later_and_each_once");
  queue(); g_badSensor = 1; int n = 0; while (pending() && n < 30) { dallasTick(); ++n; }
  check(n <= 6 && n > 1 && g_cfg[1] == 0 && g_cfg[3] == 1, "dallas/always_refused_is_given_up_and_does_not_block");
  g_badSensor = -1;
  queue(); g_room = false; g_accept = false; for (n = 0; n < 60; ++n) dallasTick();   // a minute without room: no try is counted
  g_room = true; g_accept = true; dallasTick();
  check(!pending() && g_cfg[0] == 1 && g_cfg[1] == 1 && g_cfg[2] == 1 && g_cfg[3] == 1, "dallas/no_room_for_a_minute_loses_no_sensor");

  HaDiscoveryContext ctx;
  g_clearNo = 0; g_refuseClear = -1; check(clearRetiredSatEntityAt(0, ctx) && g_clearNo == 2, "retired/accepted");
  g_clearNo = 0; g_refuseClear = 0;  check(!clearRetiredSatEntityAt(0, ctx) && g_clearNo == 2, "retired/config_refused_is_reported");
  g_clearNo = 0; g_refuseClear = 1;  check(!clearRetiredSatEntityAt(0, ctx), "retired/state_refused_is_reported");

  state.mqtt.bConnected = true;
  g_accept = false; prTail('S', "15.0"); g_accept = true; g_sent = 0; minuteTick();
  check(g_sent == 1, "pic/refused_setting_sent_at_the_minute_tick");
  minuteTick(); check(g_sent == 1, "pic/sent_once");
  g_accept = false; publishAllPICsettings(); g_accept = true; g_sent = 0; minuteTick();
  check(g_sent == 1, "pic/refused_at_connect_sent_at_the_minute_tick");
  g_accept = false; prTail('S', "16.0"); state.mqtt.bConnected = false; g_tried = 0; minuteTick();
  check(g_tried == 0, "pic/no_try_without_a_broker");
  state.mqtt.bConnected = true; g_accept = true; g_portions = true; minuteTick();
  check(g_tried == 0, "pic/not_next_to_the_portions_after_a_connect");
  g_portions = false; minuteTick();

  g_unsup = true; g_boilerDirty = true; g_accept = false; minuteTick(); check(g_boilerDirty, "boiler/refused_stays_dirty");
  g_accept = true; g_sent = 0; minuteTick(); check(g_sent == 1 && !g_boilerDirty, "boiler/sent_next_minute");
  g_accept = false; connectStage4(); g_accept = true; g_sent = 0; minuteTick();
  check(g_sent == 1 && !g_boilerDirty, "boiler/refused_at_connect_sent_at_the_minute_tick");

  armTopologyCleanup(false); g_accept = false;
  for (int i = 0; i < 100; i++) { g_now += 10; runTopologyCleanupStep(); }   // 1 s of loop passes
  check(g_clearCalls >= 1 && g_clearCalls <= 2, "topology/refused_is_not_tried_on_every_loop_pass");
  g_accept = true;
  for (int i = 0; i < 300; i++) { g_now += 10; runTopologyCleanupStep(); }
  check(g_cleared[3] == 1 && g_cleared[25] == 1, "topology/refused_id_cleared_later_and_once");
  check(g_written == 1 && settings.mqtt.bLastPublishedLegacy, "topology/stamp_after_the_last_id");
  armTopologyCleanup(false); g_accept = false; settings.mqtt.bLastPublishedLegacy = false;
  for (int i = 0; i < 7000; i++) { g_now += 10; runTopologyCleanupStep(); }   // 70 s, two IDs that never fit
  check(settings.mqtt.bLastPublishedLegacy, "topology/an_id_that_never_fits_does_not_block_the_end");
  return 0;
}
"""


def cut(text, start, end, plus=0):
    i = text.index(start)
    return text[i:text.index(end, i) + plus]


def sat_source(edit=lambda s: s):
    pre, n = re.subn(r"bool sendMQTTData\(const char\* topic, .*?return true; \}", r"""static bool g_accept = true;
static int g_tried = 0;
static const char* g_refuseTopic = nullptr;
static void (*g_reenter)() = nullptr;
bool sendMQTTData(const char* topic, const char*, const bool) {
  ++g_tried;
  if (!g_accept || (g_refuseTopic && !strcmp(topic, g_refuseTopic))) return false;
  ++g_sent;
  if (g_reenter) { auto f = g_reenter; g_reenter = nullptr; f(); }
  return true; }""", GATE_PRELUDE, count=1, flags=re.S)
    assert n == 1
    return pre + strip_includes(read("SATmqttPublish.h")) + "\n" + strip_includes(edit(read("SATmqttPublish.cpp"))) + CHECK + SAT_MAIN


def rest_source(edit=lambda s: s):
    head = GATE_PRELUDE[:GATE_PRELUDE.index("static uint32_t g_outbox")]
    core, mqtt, disc, sens, fw = (edit(read(f).replace("\r\n", "\n")) for f in
                                  ("OTGW-Core.ino", "MQTTstuff.ino", "MQTTHaDiscovery.cpp", "sensors_ext.ino", "OTGW-firmware.ino"))
    pic = read("picSettingValue.h").replace("#pragma once", "") + "\n" + re.search(r"struct PicSettingsSection \{.*?\n\};", read("PICtypes.h"), re.S).group(0)
    pic += "\nstatic struct { PicSettingsSection picSettings; struct { bool bConnected = true; } mqtt; } state;\n"
    dirty = re.search(r"static bool picSettingsMqttDirty.*?\n.*?\n", core)
    pic += dirty.group(0) if dirty else ""
    pic += "static void prTail(char reg, const char* value) {\n" + cut(core, "  // --- PIC settings registers ---", "\n}\n", 3)
    pic += "void publishAllPICsettings() " + body(core, "void publishAllPICsettings()") + "\n"
    sig = re.search(r"^(?:void|bool) configSensors\([^)]*\)", sens, re.M).group(0)
    dallas = sig + body(sens, sig) + "\nstatic void dallasTick() {\n  const uint8_t msgId = OTGWdallasdataid, group = 7, bit = 246 & 31;\n"
    dallas += "  if (!((MQTTautoCfgPendingMap[group] >> bit) & 1u)) return;\n" + cut(mqtt, "      if (msgId == OTGWdallasdataid) {", "\n      }\n\n", 9) + "}\n"
    retired = cut(disc, "struct RetiredSatEntity {", "void clearRetiredSatEntities(")
    sig = re.search(r"^(?:void|bool) publishBoilerUnsupportedMsgids\(\)", mqtt, re.M).group(0)
    boiler = sig + body(mqtt, sig) + "\nstatic void minuteTick() {\n" + cut(fw, "  if (getBoilerUnsupportedDirty()) {", "  // TASK-3000: the same") + "}\n"
    boiler += "static void connectStage4() {\n  switch (4) {\n" + cut(mqtt, "    case 4:\n      publishCommandDroppedState();", "    default: {") + "  }\n}\n"
    topo = cut(mqtt, "constexpr uint8_t TOPO_CLEANUP_MODE_IDLE", "\n// =====")
    cursor = re.search(r"struct DiscoveryDripCursor \{.*?\n\};", read("MQTTstuff.h").replace("\r\n", "\n"), re.S).group(0)
    return head + REST_PRELUDE.replace("@CURSOR@", cursor) + pic + dallas + retired + boiler + topo + CHECK + REST_MAIN


def run(source, name):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / (name + ".cpp")
        src.write_text(source, encoding="utf-8")
        exe = compile_cpp(src, Path(tmp) / (name + ".exe"))
        if not exe:
            raise unittest.SkipTest("no host C++ compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    rows = [line.split(" ", 1) for line in out.splitlines() if line.startswith(("ok ", "BAD "))]
    return {k: v == "ok" for v, k in rows}, out


class RefusedPublish(unittest.TestCase):
    def all_ok(self, source, name, count):
        got, out = run(source, name)
        print("\n" + "\n".join(line for line in out.splitlines() if not line.startswith("ok ")))
        self.assertEqual(len(got), count)
        self.assertEqual([k for k, ok in got.items() if not ok], [])

    def test_sat_helpers(self):
        self.all_ok(sat_source(), "sat", 10 * 10 + 4)

    def test_the_other_publishers(self):
        self.all_ok(rest_source(), "rest", 5 + 3 + 5 + 3 + 4)

    def mutant(self, make, file_text, old, new, expect):
        def edit(s):
            return s.replace(old, new)
        self.assertIn(old, read(file_text).replace("\r\n", "\n"), "mutant changed nothing")
        got, _ = run(make(edit), "mutant")
        self.assertIn(expect, [k for k, ok in got.items() if not ok])

    def test_mutant_shadow_not_put_back(self):
        self.mutant(sat_source, "SATmqttPublish.cpp", "  shadow = before;\n", "", "F_flash/first_value_sent_later")

    def test_mutant_no_pause(self):
        self.mutant(sat_source, "SATmqttPublish.cpp", "SAT_REFUSED_PAUSE_MS = 2000", "SAT_REFUSED_PAUSE_MS = 0", "rate/at_most_one_try_per_2_s")

    def test_mutant_refused_one_always_first(self):
        self.mutant(sat_source, "SATmqttPublish.cpp", "    if (shadow == s_satRefusedShadow) s_satRefusedPassed = true;\n    else if (s_satRefusedPassed) return false;\n",
                    "    return false;\n", "fair/topics_behind_a_refused_one_go_out")

    def test_mutant_dallas_never_given_up(self):
        self.mutant(rest_source, "MQTTstuff.ino", "++sDripCursor.tries >= DRIP_MAX_TRIES", "++sDripCursor.tries >= 200", "dallas/always_refused_is_given_up_and_does_not_block")

    def test_mutant_dallas_counts_a_lack_of_room(self):
        self.mutant(rest_source, "MQTTstuff.ino", "        if (!discoveryCanPublishNow()) return;   // TASK-3705", "        // TASK-3705", "dallas/no_room_for_a_minute_loses_no_sensor")

    def test_mutant_topology_never_gives_up(self):
        self.mutant(rest_source, "MQTTstuff.ino", "TOPO_MAX_TRIES = 30", "TOPO_MAX_TRIES = 255", "topology/an_id_that_never_fits_does_not_block_the_end")

    def test_mutant_topology_moves_on(self):
        self.mutant(rest_source, "MQTTstuff.ino", "  if (!ok && ++g_topoCleanup.tries < TOPO_MAX_TRIES) { g_topoCleanup.refusedMs = (uint16_t)millis(); return; }\n", "", "topology/refused_id_cleared_later_and_once")


if __name__ == "__main__":
    unittest.main(verbosity=2)
