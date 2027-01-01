#!/usr/bin/env python3
"""ADR-265 cut 1 (TASK-2949.6): the SAT shadow gate asks the shared pacer mqttPaceAllows().

Compiles the REAL SATmqttPublish.cpp (the real publishIfChangedF helpers and satOutboxFull()) and the REAL
mqttPaceAllows() cut out of MQTTstuff.ino, against stubs for the MQTT client queue, the largest free block and the clock.
Scenarios (each prints one line, the tests assert on them):
  T1  150 first-seen SAT topics, outbox drained between passes (the loop() flush), no connect window (a takeover):
      packets queued per pass at most MQTT_PACE_MAX_OUTBOX + 1 (old code: up to 25), and every topic still gets published
  T3  outbox stuck at 10 (above the pacer limit, below the old limit of 24): nothing leaves for MQTT_PACE_MAX_WAIT_MS,
      then exactly ONE helper per pass (liveness without a burst)
  T4  kMqttPaceOn = false: the same packets per pass as the code before cut 1 (25)
  T5  largest free block below MQTT_PACE_MIN_BLOCK: the gate defers, the shadow stays first-seen, the flag is set
Red on the base (OTGW_SRC_REV, e.g. origin/dev): the base has no pacer, T1 sees 25 per pass.
Mutants (each must turn a test red): pacer always yes; liveness removed; liveness publishing the whole set.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_mqtt_state import body, read, strip_includes  # noqa: E402
from test_sat_published_curve import compile_cpp  # noqa: E402

PRELUDE = r"""
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cstdint>
class __FlashStringHelper;
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))
#define PSTR(s) (s)
#define snprintf_P snprintf
static uint32_t g_now = 1000;
static uint32_t millis() { return g_now; }
static uint32_t platformUptimeSeconds() { return g_now / 1000u; }   // TASK-3792: the clock of the repeat times
static char* dtostrf(double v, signed char w, unsigned char p, char* b) { sprintf(b, "%*.*f", w, p, v); return b; }
static size_t test_strlcpy(char* d, const char* s, size_t n) {
  size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy test_strlcpy
static uint32_t platformHardwareRandom() { return 12345u; }
static uint32_t g_outbox = 0;
static uint32_t g_maxblk = 100000;
static int g_sent = 0;
static bool g_stuck = false;       // the outbox does not grow with our publishes (it is held up elsewhere)
struct { uint32_t queueSize() const { return g_outbox; } } MQTTclient;
static uint32_t platformMaxFreeBlock() { return g_maxblk; }
uint32_t mqttOutboxDepth() { return g_outbox; }
static bool g_paceHold = false;
bool mqttConnectPaceHold() { return g_paceHold; }
static bool g_paceSatOn = true;    // state.debug.bPaceSat, the prerelease runtime switch
bool mqttPaceSatEnabled() { return g_paceSatOn; }
bool sendMQTTData(const char* topic, const char* json, const bool retain) {
  (void)topic; (void)json; (void)retain; ++g_sent; if (!g_stuck) ++g_outbox; return true; }
bool sendMQTTData(const __FlashStringHelper* topic, const char* json, const bool retain) {
  return sendMQTTData(reinterpret_cast<const char*>(topic), json, retain); }
"""

MAIN = r"""
#include <string>
static const int N = 150;
static SATShadowF g_sh[N];
static std::string g_topic[N];
// one pass = what satPublishMQTT() does: clear the flag, then offer every topic to its helper
static int one_pass() {
  satPublishDeferredClear();
  int sent = 0;
  for (int i = 0; i < N; ++i) if (publishIfChangedF(g_topic[i].c_str(), 1.0f, g_sh[i], 0.05f, 1, false)) ++sent;
  return sent;
}
int main() {
  for (int i = 0; i < N; ++i) g_topic[i] = "sat/t" + std::to_string(i);
  // T1
  int maxpp = 0, passes = 0, total = 0;
  while (passes < 400) {
    int s = one_pass(); ++passes; total += s; if (s > maxpp) maxpp = s;
    g_outbox = 0;          // loop() flushed the outbox
    g_now += 500;
    if (total >= N) break;
  }
  printf("t1 max_per_pass=%d passes=%d total=%d\n", maxpp, passes, total);
  // T3: stuck outbox of 10: above the pacer limit, below SAT_MQTT_OUTBOX_LIMIT
  for (int i = 0; i < N; ++i) g_sh[i] = SATShadowF{};
  g_outbox = 10; g_stuck = true; g_now = 1000;
  printf("t3");
  for (int p = 0; p < 14; ++p) { printf(" %d", one_pass()); g_now += 500; }
  printf("\n");
  g_stuck = false;
  // T5: free block below the pacer minimum
  for (int i = 0; i < N; ++i) g_sh[i] = SATShadowF{};
  g_outbox = 0; g_maxblk = MQTT_PACE_MIN_BLOCK - 1; g_now = 1000; g_sent = 0;
  int s5 = one_pass();
  printf("t5 sent=%d valid=%d deferred=%d\n", s5, (int)g_sh[0].valid, (int)satPublishDeferred());
  g_maxblk = 100000; g_outbox = 0;
  int s5b = one_pass();
  printf("t5b sent=%d valid=%d\n", s5b, (int)g_sh[0].valid);
  // T8: the runtime switch toggled in the MIDDLE of a pass (stuck outbox of 10: above the pacer limit, below the old one)
#ifdef HAS_PACE_COUNTERS
#define PNO() satPaceNoCount()
#define PLIVE() satPaceLiveCount()
#else
#define PNO() 0u
#define PLIVE() 0u
#endif
  for (int i = 0; i < N; ++i) g_sh[i] = SATShadowF{};
  g_paceSatOn = true; g_outbox = 10; g_stuck = true; g_maxblk = 100000; g_now = 1000;
  { const uint32_t no0 = PNO(), live0 = PLIVE();
    satPublishDeferredClear();
    int sent = 0, valid = 0;
    for (int i = 0; i < N; ++i) {
      if (i == 50) g_paceSatOn = false;                       // ON -> OFF after helper 50 of the pass
      if (publishIfChangedF(g_topic[i].c_str(), 1.0f, g_sh[i], 0.05f, 1, false)) ++sent;
    }
    for (int i = 0; i < N; ++i) valid += g_sh[i].valid ? 1 : 0;
    printf("t8a sent=%d valid=%d no=%u live=%u\n", sent, valid, (unsigned)(PNO() - no0), (unsigned)(PLIVE() - live0));
    g_paceSatOn = true; g_now += 60000;
    printf("t8b sent=%d\n", one_pass());                      // the old wait must not leak: nothing leaves yet
    int t8c = 0;   // passes 500 ms apart, as the retry timer runs them: one closed stretch
    for (int k = 0; k < 10; ++k) { g_now += 500; t8c += one_pass(); }
    printf("t8c sent=%d\n", t8c); }                    // now the liveness bound lets exactly one through
  for (int i = 0; i < N; ++i) g_sh[i] = SATShadowF{};
  g_paceSatOn = false; g_now = 1000;
  { const uint32_t no0 = PNO(), live0 = PLIVE();
    satPublishDeferredClear();
    int sent = 0, valid = 0;
    for (int i = 0; i < N; ++i) {
      if (i == 50) g_paceSatOn = true;                        // OFF -> ON after helper 50 of the pass
      if (publishIfChangedF(g_topic[i].c_str(), 1.0f, g_sh[i], 0.05f, 1, false)) ++sent;
    }
    for (int i = 0; i < N; ++i) valid += g_sh[i].valid ? 1 : 0;
    printf("t8d sent=%d valid=%d no=%u live=%u\n", sent, valid, (unsigned)(PNO() - no0), (unsigned)(PLIVE() - live0)); }
  g_stuck = false; g_paceSatOn = true; g_outbox = 0;
  // T6: the runtime switch off (state.debug.bPaceSat = false) in the SAME binary: the old gate alone
  for (int i = 0; i < N; ++i) g_sh[i] = SATShadowF{};
  g_outbox = 0; g_maxblk = 100000; g_paceSatOn = false; g_now = 1000;
  { int mx = 0, tot = 0, ps = 0;
    while (ps < 400) { int s = one_pass(); ++ps; tot += s; if (s > mx) mx = s; g_outbox = 0; g_now += 500; if (tot >= N) break; }
    printf("t6 max_per_pass=%d total=%d\n", mx, tot); }
  // T9 (TASK-3103): the gate asked OUTSIDE satPublishMQTT() (climate bridge, core state, BLE helpers: no pass boundary), largest
  // block under the minimum, outbox 0. 20 changed values in a row. Modes: 0 = asked every loop, no pass at all (SAT off or inactive);
  // 1 = asked every loop + a pass every 500 ms; 2 = every loop + a pass every 30 s; 3 = a slow asker every 2 s; 4 = a slow asker every 10 s.
  // Every change goes out within one ask period plus 1 s (modes 0-2: 6 s) and the liveness counter counts the forced ones.
  g_paceSatOn = true; g_stuck = false; g_outbox = 0; g_maxblk = MQTT_PACE_MIN_BLOCK - 1;   // under the minimum of the pacer
  for (int mode = 0; mode < 5; ++mode) {
    const uint32_t per = (mode == 3) ? 2000 : (mode == 4) ? 10000 : 2;
    SATShadowF sh; SATShadowF ble[6]; float val = 1.0f; int pub = 0, done = 0; uint32_t tch = 0, worst = 0;
    const uint32_t live0 = PLIVE();
    for (uint32_t t = 0; t < 400000; t += 2) {
      g_now = 100000 + t; g_outbox = 0;
      if (mode == 1 && t % 500 == 0) satPublishDeferredClear();
      if (mode == 2 && t % 30000 == 0) satPublishDeferredClear();
      if (t >= 8000 && t % 1000 == 0 && !tch && done < 20) { val += 1.0f; tch = t ? t : 1; }
      if (t % per != 0) continue;
      if (mode < 3) for (int i = 0; i < 6; ++i) publishIfChangedF("sat/ble", 1.0f, ble[i], 0.05f, 1, false);
      const int b = pub;
      if (publishIfChangedF("sat/climate_target", val, sh, 0.05f, 1, false)) ++pub;
      if (pub > b && tch) { const uint32_t l = t - tch; if (l > worst) worst = l; ++done; tch = 0; }
    }
    printf("t9_%d changes=%d worst_ms=%u live=%u\n", mode, done, (unsigned)worst, (unsigned)(PLIVE() - live0));
  }
  // T10: a slow-draining outbox (stuck at 10, above the pacer limit of 6, below the old limit): the refusal comes from the outbox,
  // an asker on every loop pass. After the 5 s wait at most one forced publish per 500 ms may leave: no stream that holds the outbox up.
  { SATShadowF sh[40]; int pubs = 0; g_outbox = 10; g_maxblk = 100000; g_stuck = true;
    const uint32_t live0 = PLIVE();
    for (uint32_t t = 0; t < 25000; t += 2) {
      g_now = 100000 + t; g_outbox = 10;
      for (int k = 0; k < 40; ++k) if (publishIfChangedF("sat/many", 1.0f + (float)(t / 1000), sh[k], 0.05f, 1, false)) ++pubs;
    }
    printf("t10 publishes=%d live=%u\n", pubs, (unsigned)(PLIVE() - live0));
    g_stuck = false; g_outbox = 0; }
  g_maxblk = MQTT_PACE_MIN_BLOCK - 1;
  // T9d: nothing changes, the block stays under the minimum: the periodic (heartbeat) publish of ADR-111 still goes out
  { SATShadowF sh; int pub = 0;
    g_maxblk = MQTT_PACE_MIN_BLOCK - 1;
    for (uint32_t t = 0; t < 2400000; t += 20) { g_now = 100000 + t; g_outbox = 0; if (publishIfChangedF("sat/hb", 1.0f, sh, 0.05f, 1, false)) ++pub; }
    printf("t9d publishes=%d\n", pub); }
  g_maxblk = 100000; g_paceSatOn = false;   // back to what T6 left for T7
#ifdef HAS_PACE_COUNTERS
  // T7: the counters. Stuck outbox of 10, 14 passes of 150 topics: every call is a "no"; the liveness bound fires from the 11th pass, once per pass
  for (int i = 0; i < N; ++i) g_sh[i] = SATShadowF{};
  g_outbox = 10; g_stuck = true; g_now = 1000;
  { uint32_t no0 = satPaceNoCount(), live0 = satPaceLiveCount();
    for (int p = 0; p < 14; ++p) { one_pass(); g_now += 500; }     // switch still off: nothing counts
    printf("t7_off no=%u live=%u\n", (unsigned)(satPaceNoCount() - no0), (unsigned)(satPaceLiveCount() - live0));
    for (int i = 0; i < N; ++i) g_sh[i] = SATShadowF{};
    g_paceSatOn = true; g_now = 1000; no0 = satPaceNoCount(); live0 = satPaceLiveCount();
    for (int p = 0; p < 14; ++p) { one_pass(); g_now += 500; }
    printf("t7_on no=%u live=%u\n", (unsigned)(satPaceNoCount() - no0), (unsigned)(satPaceLiveCount() - live0)); }
#endif
  return 0;
}
"""


def build(transform=None, tag="x"):
    h, cpp, ino = read("SATmqttPublish.h"), read("SATmqttPublish.cpp"), read("MQTTstuff.ino")
    rev = os.environ.get("OTGW_SRC_REV")
    has_pacer = "mqttPaceAllows" in h
    if has_pacer:
        pacer = "bool mqttPaceAllows() " + body(ino, "bool mqttPaceAllows()")
    else:  # the base: no pacer. Define the constants the harness prints, unused by the code under test.
        h += ("\nstatic constexpr uint32_t MQTT_PACE_MAX_OUTBOX = 6;\nstatic constexpr uint32_t MQTT_PACE_MIN_BLOCK = 20480;\n")
        pacer = ""
    text = strip_includes(h) + "\n" + pacer + "\n" + strip_includes(cpp)
    if "satPaceNoCount" in h:
        text = "#define HAS_PACE_COUNTERS 1\n" + text
    if transform:
        new = transform(text)
        assert new != text, "mutant changed nothing"
        text = new
    tmp = tempfile.TemporaryDirectory()
    src = Path(tmp.name) / f"pacer_{tag}.cpp"
    src.write_text(PRELUDE + text + "\n" + MAIN, encoding="utf-8")
    exe = compile_cpp(src, Path(tmp.name) / f"pacer_{tag}.exe")
    out = {}
    if exe:
        res = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        for line in res.splitlines():
            name, *rest = line.split()
            out[name] = rest
    return tmp, out


def kv(items):
    return dict(x.split("=", 1) for x in items)


class Pacer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.out = build(tag="fix")
        print("\n" + "\n".join(f"{k} {' '.join(v)}" for k, v in cls.out.items()))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def need(self):
        if not self.out:
            self.skipTest("no host C++ compiler")

    def test_t1_packets_per_pass_are_bounded_and_nothing_is_dropped(self):
        self.need()
        t1 = kv(self.out["t1"])
        self.assertLessEqual(int(t1["max_per_pass"]), 6 + 1, "outbox limit of the pacer plus the one that crosses it")
        self.assertEqual(int(t1["total"]), 150, "every topic is published in the end")

    def test_t3_stuck_outbox_liveness_is_one_helper_per_pass(self):
        self.need()
        sent = [int(x) for x in self.out["t3"]]
        # the wait starts at the first pass (t=1000); 5000 ms later is the 11th pass: nothing before, then exactly one per pass
        self.assertEqual(sent[:10], [0] * 10, sent)
        self.assertTrue(all(s == 1 for s in sent[10:]), sent)

    def test_t9_outside_a_pass_every_change_goes_out_within_6_s_with_the_block_under_the_minimum(self):
        self.need()
        for mode, bound in (("t9_0", 6000), ("t9_1", 6000), ("t9_2", 6000), ("t9_3", 3000), ("t9_4", 11000)):
            r = kv(self.out[mode])
            self.assertEqual(int(r["changes"]), 20, (mode, r))
            self.assertLessEqual(int(r["worst_ms"]), bound, (mode, r))
            self.assertGreaterEqual(int(r["live"]), 1, (mode, r))

    def test_t10_an_outbox_caused_refusal_is_never_forced_faster_than_every_500_ms(self):
        self.need()
        t10 = kv(self.out["t10"])
        # 25 s simulated, 5 s wait, then at most one forced ask per 500 ms: 40 publishes at the most (+1 for the first)
        self.assertGreaterEqual(int(t10["live"]), 1, t10)
        self.assertLessEqual(int(t10["live"]), 41, t10)
        self.assertEqual(t10["publishes"], t10["live"], t10)

    def test_t9d_the_periodic_publish_survives_a_closed_gate(self):
        self.need()
        self.assertGreaterEqual(int(kv(self.out["t9d"])["publishes"]), 4, self.out["t9d"])

    def test_t5_small_block_defers_and_keeps_the_shadow(self):
        self.need()
        t5 = kv(self.out["t5"])
        self.assertEqual((t5["sent"], t5["valid"], t5["deferred"]), ("0", "0", "1"))
        t5b = kv(self.out["t5b"])
        self.assertGreater(int(t5b["sent"]), 0)

    def test_runtime_switch_row_exists_only_in_prerelease_builds(self):
        # ADR-265 amendment: the REST/telnet row of the switch sits inside #if defined(_VERSION_PRERELEASE); the stable keeps
        # the compile-time default. test_debug_flags_api.py (every DebugSection bool is in the table) is run next to this one.
        text = read("debugFlags.h")
        m = re.search(r"#if defined\(_VERSION_PRERELEASE\)\n(.*?)#endif", text, re.S)
        self.assertIsNotNone(m, "no #if defined(_VERSION_PRERELEASE) block in debugFlags.h")
        self.assertIn('"pacesat"', m.group(1))
        self.assertEqual(text.count('"pacesat"'), 1)
        self.assertIn("bool     bPaceSat               = true;", read("debugStuff.h"), "default true, member always present")

    def test_pace_counters_are_on_the_heap_telemetry_lines(self):
        # the bench reads the [HEAP] lines (step 0 and the 15 min .61 bench): one 'pace sat' line after each summary
        ino = read("MQTTstuff.ino")
        self.assertIn('[HEAP] pace sat no=%lu live=%lu sw=%d', ino)
        for fn in ("static void satTakeoverHeapTraceFinish()", "static void bootHeapFinish(const char *pstrReason)", "static void heapBurstClose(const char *reason)"):
            self.assertIn(fn, ino)
            self.assertIn("heapPaceLine();", body(ino, fn), fn)
        self.assertGreaterEqual(ino.count("heapPaceLine();"), 3, "sat-takeover end, boot done and burst end")
        self.assertIn('hd_pace_sat_no', read("restAPI.ino"))
        self.assertIn('hd_pace_sat_live', read("restAPI.ino"))

    def test_t8_toggle_in_the_middle_of_a_pass(self):
        # architect review of cut 1: switch ON -> OFF and OFF -> ON after helper 50 of a pass. No double publish (sent equals
        # valid), consistent counters, and the pacer wait of the stretch before does not leak into the next one.
        self.need()
        if "t8a" not in self.out:
            self.skipTest("no t8")
        a = kv(self.out["t8a"])
        self.assertEqual((a["sent"], a["valid"]), ("100", "100"), "OFF half publishes through the old gate, ON half deferred")
        d = kv(self.out["t8d"])
        self.assertEqual((d["sent"], d["valid"]), ("50", "50"))
        if self.has_counters():
            self.assertEqual((a["no"], a["live"]), ("50", "0"))
            self.assertEqual((d["no"], d["live"]), ("100", "0"))
        self.assertEqual(kv(self.out["t8b"])["sent"], "0", "a stale wait would let one helper through at once")
        self.assertEqual(kv(self.out["t8c"])["sent"], "1", "after MQTT_PACE_MAX_WAIT_MS the liveness bound lets one through")

    def has_counters(self):
        return "satPaceNoCount" in read("SATmqttPublish.h")

    def test_t6_runtime_switch_off_is_the_old_gate_in_the_same_binary(self):
        self.need()
        t6 = kv(self.out["t6"])
        self.assertEqual((t6["max_per_pass"], t6["total"]), ("25", "150"))

    def test_t7_counters_count_no_and_liveness_only_while_the_switch_is_on(self):
        self.need()
        if "t7_on" not in self.out:
            self.skipTest("the base has no counters")
        self.assertEqual(kv(self.out["t7_off"]), {"no": "0", "live": "0"})
        # 10 passes x 150 calls, then the liveness bound lets one topic through per pass (4 passes), and a published topic
        # is not offered as "no" again: 1500 + 150 + 149 + 148 + 147 = 2094 calls said no, 4 were let through
        self.assertEqual(kv(self.out["t7_on"]), {"no": "2094", "live": "4"})

    # --- T4 and the mutants: each builds the code again -----------------------------------------
    def test_t4_switch_off_is_the_old_behaviour(self):
        tmp, out = build(lambda t: t.replace("kMqttPaceOn           = true", "kMqttPaceOn           = false"), "off")
        try:
            if not out:
                self.skipTest("no host C++ compiler")
            self.assertEqual(kv(out["t1"])["max_per_pass"], "25", "SAT_MQTT_OUTBOX_LIMIT 24 + the one that crosses it")
            sent = [int(x) for x in out["t3"]]
            self.assertEqual(sent[0], 150, "stuck outbox of 10 is under the old limit of 24: the old gate lets the whole set through")
        finally:
            tmp.cleanup()

    def mutant(self, name, transform, check):
        tmp, out = build(transform, name)
        try:
            if not out:
                self.skipTest("no host C++ compiler")
            self.assertTrue(check(out), f"mutant {name} still passes: {out}")
        finally:
            tmp.cleanup()

    def test_mutant_pacer_always_yes_breaks_t1_and_t5(self):
        def tf(t):
            return re.sub(r"(bool mqttPaceAllows\(\)\s*\{).*?\n\}", r"\1 return true; }", t, count=1, flags=re.S)
        self.mutant("alwaysyes", tf, lambda o: int(kv(o["t1"])["max_per_pass"]) > 7 and kv(o["t5"])["sent"] != "0")

    def test_mutant_runtime_switch_ignored_breaks_t6(self):
        self.mutant("switchignored", lambda t: t.replace("kMqttPaceOn && mqttPaceSatEnabled()", "kMqttPaceOn"),
                    lambda o: kv(o["t6"])["max_per_pass"] != "25")

    def test_mutant_liveness_counter_not_counted_breaks_t7(self):
        self.mutant("nolivecount", lambda t: t.replace("      ++s_satPaceLive;\n", ""),
                    lambda o: kv(o["t7_on"])["live"] != "4")

    def test_mutant_no_liveness_breaks_t3(self):
        self.mutant("noliveness", lambda t: t.replace("(uint32_t)(now - s_satPaceWaitSinceMs) >= MQTT_PACE_MAX_WAIT_MS &&", "false &&"),
                    lambda o: all(int(x) == 0 for x in o["t3"]))

    def test_mutant_allowance_consumed_once_breaks_t9(self):
        # the defect of beta.450: one forced publish, then every ask outside a pass refused for good
        self.mutant("consumedonce", lambda t: t.replace("(s_satPaceLastForcedMs == 0 || (uint32_t)(now - s_satPaceLastForcedMs) >= SAT_PACE_FORCE_EVERY_MS)", "s_satPaceLastForcedMs == 0"),
                    lambda o: int(kv(o["t9_0"])["changes"]) < 20 or int(kv(o["t9_1"])["changes"]) < 20)

    def test_mutant_liveness_publishes_the_whole_set_breaks_t3(self):
        self.mutant("wholeset", lambda t: t.replace("      s_satPaceLastForcedMs = now;\n", ""),
                    lambda o: any(int(x) > 1 for x in o["t3"]))


FLAGS_MAIN = r"""
int main() {
  DebugSection d;
  int err = -9;
  printf("default|%d|%d\n", (int)state.debug.bPaceSat, (int)mqttPaceSatEnabled());
  const DebugFlagDef* f = debugFlagSet(d, "pacesat", "false", &err);
  printf("set|%d|%d\n", err, f ? 1 : 0);
  if (f) state.debug.bPaceSat = d.bPaceSat;
  printf("after|%d|%d\n", (int)d.bPaceSat, (int)mqttPaceSatEnabled());
  const DebugFlagDef* k = debugFlagByKey('x');
  printf("key|%s\n", k ? k->name : "-");
  // cut 2: the discovery drip switch
  printf("drip_default|%d\n", (int)state.debug.bPaceDrip);
  int errd = -9;
  const DebugFlagDef* fd = debugFlagSet(d, "pacedrip", "false", &errd);
  printf("drip_set|%d|%d|%d\n", errd, fd ? 1 : 0, (int)d.bPaceDrip);
  const DebugFlagDef* kd = debugFlagByKey('y');
  printf("drip_key|%s\n", kd ? kd->name : "-");
  // cut 3: the connect-stage switch
  printf("conn_default|%d\n", (int)state.debug.bPaceConn);
  int errc = -9;
  const DebugFlagDef* fc = debugFlagSet(d, "paceconn", "false", &errc);
  printf("conn_set|%d|%d|%d\n", errc, fc ? 1 : 0, (int)d.bPaceConn);
  const DebugFlagDef* kc = debugFlagByKey('c');
  printf("conn_key|%s\n", kc ? kc->name : "-");
  // cut 4: the override sweep and stats switch
  printf("tail_default|%d\n", (int)state.debug.bPaceTail);
  int errt = -9;
  const DebugFlagDef* ft = debugFlagSet(d, "pacetail", "false", &errt);
  printf("tail_set|%d|%d|%d\n", errt, ft ? 1 : 0, (int)d.bPaceTail);
  const DebugFlagDef* kt = debugFlagByKey('k');
  printf("tail_key|%s\n", kt ? kt->name : "-");
  return 0;
}
"""


class PrereleaseFlag(unittest.TestCase):
    """ADR-265 amendment: the pacer switch row exists with _VERSION_PRERELEASE and is absent without it; without it the
    behaviour is the flag ON (state.debug.bPaceSat stays true and cannot be changed). Real debugFlags.h, real DebugSection,
    real mqttPaceSatEnabled(), compiled twice."""

    def run_variant(self, prerelease):
        dbg = read("debugStuff.h")
        struct = re.search(r"struct DebugSection \{.*?\n\};", dbg, re.S).group(0)
        gate = "bool mqttPaceSatEnabled() " + body(read("MQTTstuff.ino"), "bool mqttPaceSatEnabled()")
        head = "#include <cstdint>\n#include <cstddef>\n#include <cstdio>\n#define HAS_SAT_BLE 1\n"
        if prerelease:
            head += "#define _VERSION_PRERELEASE beta.1\n"
        src = (head + struct + "\nstatic struct { DebugSection debug; } state;\n" + read("debugFlags.h") + "\n" + gate
               + "\nvoid debugFlagSensorSimChanged(bool) {}\nvoid debugFlagOtgwSimChanged(bool) {}\n" + FLAGS_MAIN)
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "flags.cpp"
            cpp.write_text(src, encoding="utf-8")
            exe = compile_cpp(cpp, Path(tmp) / "flags.exe")
            if exe is None:
                self.skipTest("no host C++ compiler")
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        return {line.split("|")[0]: line.split("|")[1:] for line in out.splitlines()}

    def test_with_prerelease_the_row_and_the_key_exist_and_the_switch_works(self):
        o = self.run_variant(True)
        self.assertEqual(o["default"], ["1", "1"])
        self.assertEqual(o["set"], ["0", "1"])
        self.assertEqual(o["after"], ["0", "0"], "off through the table reaches the gate")
        self.assertEqual(o["key"], ["pacesat"])
        self.assertEqual(o["drip_default"], ["1"])
        self.assertEqual(o["drip_set"], ["0", "1", "0"])
        self.assertEqual(o["drip_key"], ["pacedrip"])
        self.assertEqual(o["conn_default"], ["1"])
        self.assertEqual(o["conn_set"], ["0", "1", "0"])
        self.assertEqual(o["conn_key"], ["paceconn"])
        self.assertEqual(o["tail_default"], ["1"])
        self.assertEqual(o["tail_set"], ["0", "1", "0"])
        self.assertEqual(o["tail_key"], ["pacetail"])

    def test_without_prerelease_there_is_no_row_and_the_gate_is_the_flag_on(self):
        o = self.run_variant(False)
        self.assertEqual(o["default"], ["1", "1"])
        self.assertEqual(o["set"], ["1", "0"], "unknown name: the stable cannot switch the pacer off")
        self.assertEqual(o["after"], ["1", "1"])
        self.assertEqual(o["key"], ["-"])
        self.assertEqual(o["drip_default"], ["1"])
        self.assertEqual(o["drip_set"], ["1", "0", "1"], "unknown name, the drip switch stays true")
        self.assertEqual(o["drip_key"], ["-"])
        self.assertEqual(o["conn_default"], ["1"])
        self.assertEqual(o["conn_set"], ["1", "0", "1"], "unknown name, the connect switch stays true")
        self.assertEqual(o["conn_key"], ["-"])
        self.assertEqual(o["tail_default"], ["1"])
        self.assertEqual(o["tail_set"], ["1", "0", "1"], "unknown name, the tail switch stays true")
        self.assertEqual(o["tail_key"], ["-"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
