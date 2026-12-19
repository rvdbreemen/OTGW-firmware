#!/usr/bin/env python3
"""TASK-2903: the remote telemetry recorder's status classification, send queue and telemetry mode (src/OTGW-firmware/RemoteTelemetryPolicy.h).

The real header is compiled into a small C++ program; nothing is re-implemented here.
  1-2. The backoff schedule is checked by tests/test_remote_telemetry_backoff.py.
  3. HTTP statuses map to OK / REFUSED / AUTH / DOWN; only a 403 whose body holds "otgw-blocked" is BLOCKED.
  4. The send queue: one slot without PSRAM, two with; a full queue loses the record; the oldest goes first.
  5. The telemetry mode (TASK-2906): parsed from a real login reply; full / full+trace / custom / default; back to
     default at mode_until; the simulation switches can never be set.
"""
import os, shutil, subprocess, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = r'''
#include <cstdio>
#include <cstring>
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#endif
#include "@HDR@"
int main() {
  const int st[] = {0, 200, 400, 401, 403, 404, 429, 500, 502, 503};
  for (int x : st) printf("C %d %d\n", x, (int)rtel::classify(x));
  const char *bodies[] = {"{\"message\":\"Gateway blocked (otgw-blocked): telemetry opt-in off.\",\"status\":403}",
                          "{\"message\":\"The request requires valid record authorization token.\",\"status\":403}", ""};
  const int rs[] = {403, 401, 400};
  for (int x : rs) for (int i = 0; i < 3; i++) printf("R %d %d %d\n", x, i, (int)rtel::classifyReply(x, bodies[i]));
  printf("R 403 9 %d\n", (int)rtel::classifyReply(403, nullptr));
  // TASK-2906: telemetry mode from a real PocketBase login reply (captured 2026-11-15), and variants.
  const char *rec = "{\"record\":{\"blocked\":false,\"flags\":[\"sat\",\"mqtt\"],\"id\":\"k6wsnb20w3ns7yi\","
                    "\"mode\":\"custom\",\"mode_note\":\"mode \\\"full\\\" for issue \\\"mode\\\":\\\"full\\\"\","
                    "\"mode_until\":\"2030-01-02 03:04:05.000Z\",\"uid\":\"otgw-859030f1724d\"},\"token\":\"x\"}";
  rtel::RemoteCfg c = rtel::parseRemote(rec);
  printf("M custom %d %u %lld\n", (int)c.mode, (unsigned)c.flags, (long long)c.untilEpoch);
  printf("M eff-before %u\n", (unsigned)rtel::remoteEffective(c, c.untilEpoch - 1));
  printf("M eff-after %u\n", (unsigned)rtel::remoteEffective(c, c.untilEpoch));
  const char *variants[] = {
      "{\"record\":{\"flags\":[],\"mode\":\"\",\"mode_until\":\"\"}}",
      "{\"record\":{\"flags\":[],\"mode\":\"full\",\"mode_until\":\"\"}}",
      "{\"record\":{\"flags\":[\"sat\"],\"mode\":\"full+trace\",\"mode_until\":\"\"}}",
      "{\"record\":{\"flags\":[\"otgwsim\",\"sensorsim\",\"ntp\"],\"mode\":\"custom\",\"mode_until\":\"\"}}",
      "{\"record\":{\"mode\":\"default\",\"mode_until\":\"2000-01-01 00:00:00.000Z\"}}",
      "{\"record\":{\"flags\":[],\"mode\":\"full\",\"mode_until\":\"garbage\"}}"};
  for (int i = 0; i < 6; i++) {
    rtel::RemoteCfg v = rtel::parseRemote(variants[i]);
    printf("V %d %d %u %lld %u\n", i, (int)v.mode, (unsigned)v.flags, (long long)v.untilEpoch,
           (unsigned)rtel::remoteEffective(v, 1763200000));
  }
  // TASK-3213 P4/P5: the maintainer's stop flag, a real boolean of the record and nothing else.
  const char *stp[] = {"{\"record\":{\"stopped\":true,\"mode\":\"full\"}}", "{\"record\":{\"stopped\":false}}", "{\"record\":{\"mode\":\"full\"}}",
                       "{\"record\":{\"mode_note\":\"x \\\"stopped\\\":true y\"}}", "{\"record\":{\"stopped\":\"true\"}}",
                       "{\"record\":{\"blocked\":false,\"stopped\":true,\"flags\":[\"sat\"],\"mode\":\"custom\"}}"};
  for (int i = 0; i < 6; i++) printf("T %d %d\n", i, (int)rtel::parseRemote(stp[i]).stopped);
  static uint8_t b0[4], b1[4];
  for (int two = 0; two < 2; two++) {                      // one slot (no PSRAM) and two slots (PSRAM)
    rtel::Slot q[2] = {{b0, 0, 0, 0, false, false}, {two ? b1 : nullptr, 0, 0, 0, false, false}};
    uint64_t seq = 10;
    int lost = 0;
    for (int step = 0; step < 6; step++) {                 // close three records, send one, close three more
      if (step == 3) { rtel::Slot *o = rtel::stageOldest(q, 2); printf("S %d sent %llu\n", two, (unsigned long long)o->seq); o->busy = false; }
      rtel::Slot *f = rtel::stageFree(q, 2);
      if (!f) { lost++; seq++; continue; }
      f->seq = seq++; f->busy = true;
    }
    rtel::Slot *o = rtel::stageOldest(q, 2);
    printf("S %d lost %d oldest %llu\n", two, lost, (unsigned long long)(o ? o->seq : 0));
  }
}
'''.replace("@HDR@", os.path.join(ROOT, "src", "OTGW-firmware", "RemoteTelemetryPolicy.h").replace("\\", "/"))



def run():
    cxx = shutil.which("g++") or shutil.which("c++") or shutil.which("clang++")
    d = tempfile.mkdtemp(prefix="crpol-")
    src, exe = os.path.join(d, "p.cpp"), os.path.join(d, "p")
    open(src, "w").write(SRC)
    if not cxx:                                   # no GNU compiler (Windows): the MSVC fallback of the shared helper, or skip
        import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from pathlib import Path
        from test_sat_pwm_override import compile_cpp
        out = compile_cpp(Path(src), Path(exe + ".exe"))
        if not out:
            return None
        return subprocess.run([str(out)], capture_output=True, text=True, check=True).stdout.split("\n")
    subprocess.run([cxx, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-o", exe, src], check=True)
    return subprocess.run([exe], capture_output=True, text=True, check=True).stdout.split("\n")


OUT = run()


@unittest.skipIf(OUT is None, "no C++ compiler")
class RemoteTelemetryPolicyTest(unittest.TestCase):
    def rows(self, k):
        return [list(map(int, l.split()[1:])) for l in OUT if l.startswith(k + " ")]

    # The backoff schedule (TASK-2901 poc.25: 1 min first, cap 15 min also while paused since TASK-3213 P6, 50-100 % spread) is checked by
    # tests/test_remote_telemetry_backoff.py; the 5 min / 24 h schedule these tests checked was replaced.

    def test_classify(self):
        got = {s: o for s, o in self.rows("C")}
        self.assertEqual(got, {0: 3, 200: 0, 400: 1, 401: 2, 403: 2, 404: 3, 429: 3, 500: 3, 502: 3, 503: 3})

    def test_blocked_reply(self):
        got = {(s, i): o for s, i, o in self.rows("R")}
        self.assertEqual(got[(403, 0)], 4)                       # the hook's message: BLOCKED
        self.assertEqual(got[(403, 1)], 2)                       # an ordinary 403: log in again
        self.assertEqual(got[(403, 2)], 2)
        self.assertEqual(got[(403, 9)], 2)                       # no body
        self.assertEqual(got[(401, 0)], 2)                       # only a 403 counts
        self.assertEqual(got[(400, 0)], 1)


@unittest.skipIf(OUT is None, "no C++ compiler")
class RemoteTelemetryRemoteModeTest(unittest.TestCase):
    """TASK-2906: rtel::parseRemote / remoteEffective on the real header."""
    SAT, MQTT, NTP, TRACE = 1 << 4, 1 << 2, 1 << 9, 1 << 7

    def row(self, *key):
        for l in OUT:
            p = l.split()
            if p[:1 + len(key)] == ["M" if key[0].startswith(("custom", "eff")) else "V", *key]:
                return p[1 + len(key):]
        raise AssertionError(key)

    def test_real_reply(self):
        import calendar
        mode, flags, until = map(int, self.row("custom"))
        self.assertEqual(mode, 3)                                          # custom
        self.assertEqual(flags, self.SAT | self.MQTT)
        self.assertEqual(until, calendar.timegm((2030, 1, 2, 3, 4, 5)))   # the date, exact to the second
        self.assertEqual(int(self.row("eff-before")[0]), self.SAT | self.MQTT)
        self.assertEqual(int(self.row("eff-after")[0]), (1 << 10) - 1)    # back to default (= full) at mode_until

    def test_stopped_flag(self):
        """TASK-3213 P4/P5 (Robert 2026-12-03): stopped is a boolean field of the record; text that merely contains it is not a stop."""
        t = {int(p[1]): int(p[2]) for p in (l.split() for l in OUT) if p[:1] == ["T"]}
        self.assertEqual(t, {0: 1, 1: 0, 2: 0, 3: 0, 4: 0, 5: 1})

    def test_variants(self):
        rows = {int(p[1]): list(map(int, p[2:])) for p in (l.split() for l in OUT) if p[:1] == ["V"]}
        all10 = (1 << 10) - 1
        self.assertEqual(rows[0], [0, 0, 0, all10])                       # empty mode = default = full (TASK-2901)
        self.assertEqual(rows[1][3], all10)                               # full: all ten, sattrace included (TASK-2901)
        self.assertEqual(rows[2][3], all10)                               # full+trace: all ten, flags ignored
        self.assertEqual(rows[3][3], self.NTP)                            # custom: simulation names never map
        self.assertEqual(rows[4][3], all10)                               # default, and long expired: full
        self.assertEqual(rows[5][2:], [0, all10])                         # unreadable date: no end, mode holds


@unittest.skipIf(OUT is None, "no C++ compiler")
class RemoteTelemetrySlotTest(unittest.TestCase):
    def test_queue(self):
        rows = [l.split() for l in OUT if l.startswith("S ")]
        got = {(r[1], r[2]): r[3:] for r in rows}
        # one slot: 10 queued, 11 and 12 lost, 10 sent, 13 queued, 14 and 15 lost -> 4 lost, 13 waiting
        self.assertEqual(got[("0", "sent")], ["10"])
        self.assertEqual(got[("0", "lost")], ["4", "oldest", "13"])
        # two slots: 10 and 11 queued, 12 lost, 10 sent, 13 queued, 14 and 15 lost -> 3 lost, 11 is the oldest
        self.assertEqual(got[("1", "sent")], ["10"])
        self.assertEqual(got[("1", "lost")], ["3", "oldest", "11"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
