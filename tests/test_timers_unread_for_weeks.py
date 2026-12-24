#!/usr/bin/env python3
"""TASK-3786: a due time that was not looked at for weeks has passed; it is not "in the future".

Runs the real code on a test clock: __Due__() from safeTimers.h, isDripDeferred() from MQTTstuff.ino and satHeartbeatDue()
from SATmqttPublish.cpp. STUB: millis(), random() and isStatusBurstActive() (always false).
The whole SAT path (switch off, wait, switch on) is in test_sat_switch_on_after_long_off.py.

Run: python tests/test_timers_unread_for_weeks.py
OTGW_FW_DIR=<folder> takes the three source files from another copy of the firmware.
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hostcc  # noqa: E402

FW = Path(os.environ.get("OTGW_FW_DIR") or HERE.parent / "src" / "OTGW-firmware")


def rd(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def func(src, head):
    """The function that starts with `head`, up to its closing brace in column 0."""
    a = src.index(head)
    return src[a:src.index("\n}\n", a) + 3]


def number(src, name):
    return re.search(r"constexpr uint32_t " + name + r"\s*=\s*([^;]+);", src).group(1)


PROGRAM = r"""
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <initializer_list>
typedef uint8_t byte;
static uint32_t g_ms = 0;
static uint32_t millis() { return g_ms; }
static long random(long a, long) { return a; }
@TIMERS@
static const uint32_t STATUS_BURST_COOLDOWN_MS = 250;
static unsigned long burstCooldownUntilMs = 0;
static bool isStatusBurstActive() { return false; }
@DRIP@
static const uint32_t SAT_HEARTBEAT_MAX_MS = @HEARTBEAT_MAX@;
@HEARTBEAT@

// the rule before TASK-3786, for the normal range only: same answer and same next due time
static uint32_t before(uint32_t &due, uint32_t iv, byte type) {
  const uint32_t now = millis();
  if ((int32_t)(now - due) < 0) return 0;
  if ((int32_t)(now - due) > (int32_t)(10 * iv)) { due = now + iv; return 0; }
  const uint32_t passed = (now - due) / iv;
  switch (type) {
    case CATCH_UP_MISSED_TICKS:       due += iv; break;
    case SKIP_MISSED_TICKS_WITH_SYNC: due += (passed + 1) * iv; break;
    case TIMER_TYPE_4: { const bool late = (now - due) >= (uint32_t)(iv * 0.05); due += (passed + 1) * iv; if (late) return 0; break; }
    default:                          due = now + iv;
  }
  return due;
}
static uint32_t rnd32() { static uint32_t x = 2463534242u; x ^= x << 13; x ^= x >> 17; x ^= x << 5; return x; }

int main() {
  const uint32_t HOUR = 3600000u;
  const uint32_t ivs[] = {100, 500, 1000, 3000, 5000, 10000, 13000, 30000, 42000, 60000, 180000, 300000, 900000, 3600000};   // up to 1 hour
  // 1. unread for 1 hour to 120 days, from start times over the whole range of millis(): the next tick within interval + 60 s
  uint32_t worst = 0, cases = 0;
  for (uint32_t iv : ivs) for (int type = 0; type < 4; type++) for (uint32_t s = 0; s < 8; s++) for (uint32_t h = 1; h <= 120 * 24; h += 7) {
    g_ms = s * 536870912u + 12345u;
    uint32_t due = g_ms + iv;
    g_ms += h * HOUR;
    const uint32_t start = g_ms, step = iv / 100 > 500 ? 500 : iv / 100;   // at most 0.5 s between two reads
    while (!__Due__(due, iv, (byte)type) && g_ms - start <= iv + 2 * 60000u) g_ms += step;
    const uint32_t over = (g_ms - start > iv) ? g_ms - start - iv : 0;
    if (over > worst) worst = over;
    cases++;
  }
  printf("unread cases=%u worst=%u\n", cases, worst);
  // 1b. more than 10 intervals late is a fresh start: the first read gives no tick and 20 reads in a row give none either,
  //     so weeks unread never come back as a burst of catch-up ticks
  uint32_t burst = 0, far = 0;
  for (uint32_t iv : ivs) for (int type = 0; type < 4; type++) for (uint32_t s = 0; s < 8; s++) for (uint32_t h = 1; h <= 120 * 24; h += 7) {
    if ((uint32_t)(h * HOUR) <= 11ull * iv) continue;   // also just after a whole turn of millis(), where the age looks small
    g_ms = s * 536870912u + 12345u;
    uint32_t due = g_ms + iv;
    g_ms += h * HOUR;
    for (int k = 0; k < 20; k++) burst += __Due__(due, iv, (byte)type) != 0;
    far += (uint32_t)(due - g_ms) > iv + 60000u;
  }
  printf("restart burst=%u far=%u\n", burst, far);
  // 2. normal use: the old and the new rule agree, for a due time up to interval + 60 s ahead and up to 24 days late
  uint32_t diff = 0;
  for (uint32_t i = 0; i < 3000000; i++) {
    const uint32_t iv = ivs[rnd32() % (sizeof(ivs) / sizeof(ivs[0]))]; const byte type = (byte)(rnd32() % 4);
    g_ms = rnd32();
    const uint32_t r = rnd32();
    const uint32_t due = (i & 1) ? g_ms + r % (iv + 60001u) : g_ms - ((i & 2) ? r % (20 * iv) : r % (24u * 24u * HOUR));
    uint32_t a = due, b = due;
    const uint32_t ra = __Due__(a, iv, type), rb = before(b, iv, type);
    if (a != b || (ra != 0) != (rb != 0)) diff++;
  }
  printf("normal diff=%u\n", diff);
  // 3. the two hand-written checks, at a due time `h` hours ago and just before it
  uint32_t drip = 0, beat = 0;
  for (uint32_t h = 1; h <= 49 * 24; h++) {
    g_ms = 4000000000u; burstCooldownUntilMs = g_ms; const uint32_t next = g_ms; g_ms += h * HOUR;
    drip += isDripDeferred(); beat += !satHeartbeatDue(next);
  }
  printf("weeks drip=%u beat=%u\n", drip, beat);
  g_ms = 5000; burstCooldownUntilMs = g_ms + STATUS_BURST_COOLDOWN_MS; const uint32_t next = g_ms + SAT_HEARTBEAT_MAX_MS;
  int ok = isDripDeferred() && !satHeartbeatDue(next);
  g_ms = 5249; ok &= isDripDeferred();
  g_ms = 5250; ok &= !isDripDeferred();
  g_ms = next - 1; ok &= !satHeartbeatDue(next);
  g_ms = next; ok &= satHeartbeatDue(next);
  burstCooldownUntilMs = 0; g_ms = 0xFFFFFFF0u; ok &= !isDripDeferred();      // never armed
  g_ms = 0xFFFFFFF0u; burstCooldownUntilMs = 200; ok &= isDripDeferred();      // over the wrap of millis()
  g_ms = 200; ok &= !isDripDeferred();
  printf("edges ok=%d\n", ok);
  // 4. a timer that is legally set far ahead is never old: every interval in use, with and without the 60 s lead, set at moments
  // around the wrap of millis() and around the sign change at 2^31, and read at every step until it is due
  uint32_t early = 0, late = 0, moved = 0;
  const uint32_t at[] = {0u, 1u, 0x7FFFFFFFu, 0x80000000u, 0xFFFFFFFFu, 0u - 3660000u, 0u - 3600000u, 0u - 1800000u, 0u - 60000u, 0u - 1000u};
  for (uint32_t iv : ivs) for (uint32_t lead : {0u, 60000u}) for (uint32_t t0 : at) for (int type = 0; type < 4; type++) {
    const uint32_t wait = iv + lead; uint32_t due = t0 + wait;
    for (uint32_t k = 0; k < 1000; k++) {
      g_ms = t0 + (uint32_t)((uint64_t)wait * k / 1000);
      early += __Due__(due, iv, (byte)type) != 0; moved += due != t0 + wait;
    }
    g_ms = t0 + wait - 1; early += __Due__(due, iv, (byte)type) != 0; moved += due != t0 + wait;
    g_ms = t0 + wait;                                      // exactly on time; the answer is the next due time, which may be 0
    __Due__(due, iv, (byte)type); late += due != t0 + wait + iv;
  }
  printf("legal early=%u moved=%u late=%u\n", early, moved, late);
}
"""


class TimersUnreadForWeeks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prog = PROGRAM
        for tag, text in (("@TIMERS@", rd("safeTimers.h")),
                          ("@DRIP@", func(rd("MQTTstuff.ino"), "static bool isDripDeferred() {")),
                          ("@HEARTBEAT_MAX@", number(rd("SATmqttPublish.h"), "SAT_HEARTBEAT_MAX_MS")),
                          ("@HEARTBEAT@", func(rd("SATmqttPublish.cpp"), "static inline bool satHeartbeatDue(uint32_t nextRepublishMs) {"))):
            prog = prog.replace(tag, text)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "t.cpp").write_text(prog, encoding="utf-8")
            exe = hostcc.compile_cpp(Path(d) / "t.cpp", Path(d) / "t.exe", ["-O2"], ["/O2", "/utf-8"])
            if exe is None:
                raise unittest.SkipTest("no host C++ compiler found")
            cls.out = subprocess.run([str(exe)], capture_output=True, text=True, check=True, timeout=120).stdout

    def val(self, name):
        return int(re.search(r"\b" + name + r"=(\d+)", self.out).group(1))

    def test_a_timer_ticks_again_within_interval_plus_60_s(self):
        self.assertGreater(self.val("cases"), 100000)
        self.assertLessEqual(self.val("worst"), 61000)

    def test_normal_use_is_unchanged(self):
        self.assertEqual(self.val("diff"), 0)

    def test_discovery_is_not_held_by_a_cooldown_of_weeks_ago(self):
        self.assertEqual(self.val("drip"), 0)

    def test_sat_topics_are_repeated_after_weeks(self):
        self.assertEqual(self.val("beat"), 0)

    def test_weeks_unread_never_give_a_burst_of_ticks(self):
        self.assertEqual([self.val(n) for n in ("burst", "far")], [0, 0])

    def test_edges(self):
        self.assertEqual(self.val("ok"), 1)

    def test_a_timer_that_is_legally_far_ahead_is_not_old(self):
        self.assertEqual([self.val(n) for n in ("early", "moved", "late")], [0, 0, 0])

    def test_the_longest_interval_in_use_is_covered(self):
        """The program runs intervals up to 1 hour: no timer and no setting behind a timer may be longer."""
        src = "".join(rd(p.name) for p in sorted(FW.glob("*.ino")))
        unit = {"MS": 1, "SEC": 1000, "MIN": 60000}
        fixed = [int(n) * unit[u] for u, n in re.findall(r"DECLARE_TIMER_(MS|SEC|MIN)\(\w+,\s*(\d+)", src)]
        self.assertLessEqual(max(fixed), 3600000)
        named = sorted((u, n) for u, n in re.findall(r"^\s*DECLARE_TIMER_(MS|SEC|MIN)\(\w+,\s*([A-Za-z][\w.]*)", src, re.M) if not n.startswith("settings."))
        self.assertEqual(named, [("SEC", "DISCOVERY_INTERVAL_NORMAL"), ("SEC", "WEATHER_POLL_DEFAULT_SEC")])
        for name in ("DISCOVERY_INTERVAL_NORMAL", "DISCOVERY_INTERVAL_SLOW", "WEATHER_POLL_DEFAULT_SEC"):
            self.assertLessEqual(int(re.search(name + r"\s*=\s*(\d+)", src).group(1)), 3600)
        for field in ("sensors.iInterval", "s0.iInterval", "sat.iControlInterval", "sat.iWeatherInterval"):
            top = [int(n) for n in re.findall(r"settings\." + re.escape(field) + r"\s*=\s*constrain\([^;]*,\s*(\d+)\);", src)]
            self.assertTrue(top, field)
            self.assertLessEqual(max(top), 3600)

    def test_no_due_time_is_set_further_ahead_than_the_limit(self):
        """Only these lines may write a due time by hand; a new one must be checked against TIMER_MAX_LEAD_MS."""
        found = [(p.name, m.group(1)) for p in sorted(FW.iterdir()) if p.suffix in (".ino", ".h", ".cpp")
                 and p.name != "safeTimers.h" for m in re.finditer(r"^\s*(?:uint32_t\s+)?(\w+_due\s*=[^=;][^;]*);", rd(p.name), re.M)]
        self.assertEqual(found, [("MQTTstuff.ino", "timerMQTTwaitforretry_due = millis() + (3000UL * reconnectAttempts)"),
                                 ("OTGW-firmware.h", "timerFlushSettings_due = 0"),
                                 ("SATcontrol.ino", "timerSATControl_due = nowMs"), ("SATcontrol.ino", "timerSATControl_due = nowMs")])


if __name__ == "__main__":
    unittest.main(verbosity=1)
