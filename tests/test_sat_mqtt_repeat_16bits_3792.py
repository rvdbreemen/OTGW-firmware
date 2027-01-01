#!/usr/bin/env python3
"""TASK-3792 (ADR-384): the time of the next repeat of a SAT value on MQTT is kept in 16 bits, in whole seconds.

REAL CODE, compiled: SATmqttPublish.h and .cpp, all nine typed helpers. STUBS: the MQTT client, the random source (the test
chooses the wait) and the clock: 64 bits in milliseconds, so platformUptimeSeconds() goes past the wrap of its low 16 bits
(65536 s, 18.2 hours) and past the 49.7 days of millis().

What each scenario is for:
  on_time_*    an unchanged value repeats after the planned 7 to 11 minutes, also when that time lies over a wrap
  gap_*        nobody looked at the record for hours (SAT off, MQTT down): it repeats within 11 minutes after that
  planned_0_*  a planned time that computes to 0 does not count as "never published"
The repeat itself was also right before this task, with 32 bits. So the proof that these scenarios can fail is in the mutants
below. What was different before is the size of the records: tests/test_sat_mqtt_state.py test_shadow_sizes.

Whole seconds (ADR-384 point 6): the shortest repeat is just over 6:59 and the longest 11:01.
Run: python tests/test_sat_mqtt_repeat_16bits_3792.py
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_mqtt_refused_retry_3705 import CHECK, run  # noqa: E402
from test_sat_mqtt_state import GATE_PRELUDE, read, strip_includes  # noqa: E402

HELPERS = ("F_flash", "F_ram", "I_flash", "I_ram", "B_flash", "B_ram", "S_flash", "S_ram", "BStr")

CLOCK = r"""static uint64_t g_ms = 1000;   // the uptime
static uint32_t millis() { return (uint32_t)g_ms; }
static uint32_t platformUptimeSeconds() { return (uint32_t)(g_ms / 1000u); }
"""

MAIN = r"""
static const uint32_t WRAP_S = 65536;
// A new record of which the next repeat is waitMs ahead: the first publish plans its repeat at once, and that repeat plans waitMs.
template <typename Shadow, typename Fn> static bool seed(Shadow& s, Fn call, uint32_t waitMs) {
  g_outbox = 0; g_random = 0;
  const bool first = call(s);
  g_random = waitMs - SAT_HEARTBEAT_MIN_MS;
  return call(s) && first;
}
// A pass every 500 ms, as satControlLoopRun() does. Returns the time until the value goes out again, -1 when it does not.
template <typename Shadow, typename Fn> static int32_t untilRepeat(Shadow& s, Fn call, uint32_t maxMs) {
  for (uint32_t t = 0; t <= maxMs; t += 500) { g_outbox = 0; if (call(s)) return (int32_t)t; g_ms += 500; }
  return -1;
}
// The wait and the second of the publish are both rounded down, so a repeat can come almost 2 s before the planned wait.
static bool about(int32_t got, uint32_t waitMs) { return got > (int32_t)waitMs - 2000 && got <= (int32_t)waitMs + 1000; }

template <typename Shadow, typename Fn> static void helper(const char* n, Fn call) {   // call(s): offer the same value again
  char b[96];
  auto is = [&](bool ok, const char* what) { snprintf(b, sizeof(b), "%s/%s", n, what); check(ok, b); };
  const uint32_t waits[] = { 420000, 543210, 660000 }, parts[] = { 0, 900 };   // parts: how far into a second the publish is
  const uint32_t limitMs = 661000;   // 11 minutes, and one second for the rounding

  struct { const char* name; uint32_t fromS; } starts[] = {
    { "on_time_after_boot", 10 }, { "on_time_over_the_wrap", WRAP_S - 300 }, { "on_time_after_three_wraps", 3 * WRAP_S + 5 },
    { "on_time_over_49_days", 4294967u - 200u } };
  for (auto& x : starts) {
    bool ok = true;
    for (uint32_t w : waits) for (uint32_t part : parts) {
      Shadow s{}; g_ms = x.fromS * 1000ull + part;
      ok &= seed(s, call, w);
      const int32_t t = untilRepeat(s, call, limitMs);
      ok &= about(t, w) && t > 419000 && t <= (int32_t)limitMs;       // 7 to 11 minutes, each end one second wider
    }
    is(ok, x.name);
  }

  struct { const char* name; uint32_t gapS; } gaps[] = {
    { "gap_10h", 36000 }, { "gap_18h", 65880 }, { "gap_20h", 72000 }, { "gap_40h", 144000 },
    { "gap_one_wrap", WRAP_S } };      // the worst one: the time looks as if it still has to come, for the whole wait
  for (auto& x : gaps) {
    bool ok = true;
    for (uint32_t w : waits) {
      Shadow s{}; g_ms = 5000000;
      ok &= seed(s, call, w);
      g_ms += x.gapS * 1000ull;
      const int32_t t = untilRepeat(s, call, limitMs);
      ok &= t >= 0 && t <= (int32_t)limitMs;
    }
    is(ok, x.name);
  }

  { Shadow s{}; g_ms = 10000; g_outbox = 0; g_random = 300000;          // the first repeat: 0 to 11 minutes after the first publish
    is(call(s) && about(untilRepeat(s, call, limitMs), 300000), "first_repeat_on_time"); }
  { Shadow s{}; g_ms = (WRAP_S - 300) * 1000ull; g_outbox = 0; g_random = 300000;
    const bool sent = call(s);
    g_ms += 1000;
    const bool again = call(s);
    is(sent && !again && about(untilRepeat(s, call, limitMs), 300000), "planned_0_is_not_never_published"); }
  { Shadow s{}; g_ms = (WRAP_S - 660) * 1000ull;                        // the longest wait, and one second more because 0 becomes 1
    is(seed(s, call, 660000) && about(untilRepeat(s, call, limitMs), 660000), "planned_0_after_the_longest_wait"); }
}
int main() {
#define H(name, T, ...) helper<T>(name, [](T& s) { return __VA_ARGS__; });
  H("F_flash", SATShadowF, publishIfChangedF(F("t"), 1.5f, s, 0.05f, 1, false))
  H("F_ram",   SATShadowF, publishIfChangedF("t", 1.5f, s, 0.05f, 1, false))
  H("I_flash", SATShadowI, publishIfChangedI(F("t"), 7, s, false))
  H("I_ram",   SATShadowI, publishIfChangedI("t", 7, s, false))
  H("B_flash", SATShadowB, publishIfChangedB(F("t"), false, s, false))
  H("B_ram",   SATShadowB, publishIfChangedB("t", false, s, false))
  H("S_flash", SATShadowS, publishIfChangedS(F("t"), "a", s, false))
  H("S_ram",   SATShadowS, publishIfChangedS("t", "a", s, false))
  H("BStr",    SATShadowB, publishIfChangedBStr(F("t"), false, s, "ON", "OFF", false))
  return 0;
}
"""
SCENARIOS = 4 + 5 + 3


def source(edit=lambda s: s):
    pre, n = re.subn(r"static uint32_t g_now = 1000;\nstatic uint32_t millis\(\).*?\nstatic uint32_t platformUptimeSeconds\(\)[^\n]*\n", lambda m: CLOCK, GATE_PRELUDE)
    pre, k = re.subn(r"static uint32_t platformHardwareRandom\(\) \{ return 12345u; \}",
                     "static uint32_t g_random = 0;\nstatic uint32_t platformHardwareRandom() { return g_random; }", pre)
    assert (n, k) == (1, 1), "the shared prelude changed"
    return pre + strip_includes(read("SATmqttPublish.h")) + "\n" + strip_includes(edit(read("SATmqttPublish.cpp").replace("\r\n", "\n"))) + CHECK + MAIN


class RepeatTime(unittest.TestCase):
    def bad(self, edit=lambda s: s):
        got, _ = run(source(edit), "repeat")
        self.assertEqual(len(got), len(HELPERS) * SCENARIOS)
        return sorted(k for k, ok in got.items() if not ok)

    def test_every_helper(self):
        self.assertEqual(self.bad(), [])

    def mutant(self, old, new):
        self.assertEqual(read("SATmqttPublish.cpp").count(old), 1, "the line of this mutant changed")
        return self.bad(lambda s: s.replace(old, new))

    def test_mutant_signed_difference(self):
        # The usual form of this check. It is wrong from 9.1 to 18.2 hours after the planned time, so the 10 hours show it.
        self.assertEqual(self.mutant("return left == 0 || left > SAT_REPEAT_LONGEST_S;", "return (int16_t)left <= 0;"),
                         sorted(h + "/gap_10h" for h in HELPERS))

    def test_mutant_planned_time_0(self):
        # Only the record of a bool has no field of its own for "was published".
        self.assertEqual(self.mutant("return at != 0 ? at : 1;", "return at;"),
                         sorted(h + "/" + s for h in ("B_flash", "B_ram", "BStr")
                                for s in ("planned_0_is_not_never_published", "planned_0_after_the_longest_wait")))

    def test_mutant_limit_without_the_extra_second(self):
        bad = self.mutant("SAT_HEARTBEAT_MAX_MS / 1000UL + 1;", "SAT_HEARTBEAT_MAX_MS / 1000UL;")
        self.assertEqual(bad, sorted(h + "/planned_0_after_the_longest_wait" for h in HELPERS))


class OneCheckForAllRecords(unittest.TestCase):
    def test_every_typed_helper_uses_the_shared_check(self):
        cpp = read("SATmqttPublish.cpp")
        self.assertEqual(cpp.count("satRepeatDue(shadow.nextRepublishS)"), len(HELPERS))
        self.assertEqual(cpp.count("= satNextRepeatS(firstSeen);"), len(HELPERS))
        self.assertNotIn("shadow.nextRepublishMs", cpp)

    def test_json_blobs_keep_32_bits_in_milliseconds(self):
        self.assertRegex(read("SATmqttPublish.h"), r"publishJsonAttrIfChanged\([^)]*uint32_t& nextRepublishMs")

    def test_sizes_are_guarded_in_the_source(self):
        h = read("SATmqttPublish.h")
        for name, size in (("F", 8), ("I", 8), ("B", 4), ("S", 28)):
            with self.subTest(name):
                self.assertIn("static_assert(sizeof(SATShadow%s) == %d," % (name, size), h)


if __name__ == "__main__":
    unittest.main(verbosity=2)
