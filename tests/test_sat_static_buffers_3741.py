#!/usr/bin/env python3
"""TASK-3741: the static SAT statistics buffers are smaller and the published figures stay the same.

The real satCycleInit()/satCycleOnFlameChange()/satCycleSample()/satGetWindow4hStats() of SATcycles.ino run in the harness of
tests/test_sat_telemetry_wire.py on the real record of SATtypes.h and the real ring size of boards.h. The expected 4 h figures come
from a Python list of the cycles that were fed in (sorted(), sum()), not from the firmware's own way of counting.

Size tests: red on the code before TASK-3741, green after it. Figure tests: green on both, which shows that nothing changed.
Old-vs-fix run: OTGW_SATCYCLES_INO, OTGW_SATTYPES_H and OTGW_BOARDS_H point at copies of the old files.

Run: python tests/test_sat_static_buffers_3741.py
"""
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_cycle_classifier as tcc  # noqa: E402
import test_sat_telemetry_wire as wire  # noqa: E402
import subprocess  # noqa: E402

H4 = 4 * 3600 * 1000

MAIN = r"""
int main(int argc, char** argv) {
  if (argc > 1 && strcmp(argv[1], "size") == 0) {
    printf("record=%u slots=%u ring=%u\n", (unsigned)sizeof(SATWindowRecord), (unsigned)SAT_WIN4H_SIZE, (unsigned)sizeof(_win4h));
    return 0;
  }
  FILE* f = fopen(argv[1], "r");
  if (!f) return 2;
  char op; unsigned long t;
  settings.sat.fPwmSwitchMargin = 3.0f;
  state.sat.fFinalSetpoint = 50.0f; _sat_requestedSetpoint = 50.0f; state.sat.fPidOutput = 50.0f;
  while (fscanf(f, " %c %lu", &op, &t) == 2) {
    if (op != 'F') g_ms = (uint32_t)t;
    if (op == 'I') satCycleInit();
    else if (op == 'S') {   // S t flame flow ret
      int flame;
      if (fscanf(f, "%d %f %f", &flame, &g_flow, &g_ret) != 3) return 3;
      OTcurrentSystemState.Statusflags = flame ? 0x010A : 0x0102;
      state.sat.eControlMode = (SATControlMode)1;
      if ((flame != 0) != _cycle_flameOn) satCycleOnFlameChange(flame != 0);
      satCycleSample();
    } else if (op == 'X') {   // X t: a flush between two passes of the loop task
      satFlushCycleWindow();
    } else if (op == 'F') {   // F n: a flush from another task right after n more reads of the head or the count
      g_flushAfter = (long)t;
    } else if (op == 'Q') {
      satGetWindow4hStats();
      satGetWindow24hStats();
      printf("os24=%.9g uh24=%.9g ", (double)state.sat.f24hOvershootFraction, (double)state.sat.f24hUnderheatFraction);
      printf("n=%d on=%.9g off=%.9g flow=%.9g duty=%.9g os=%.9g uh=%.9g p50=%.9g p90=%.9g\n", (int)state.sat.i4hCycles,
             (double)state.sat.f4hAvgOnSec, (double)state.sat.f4hAvgOffSec, (double)state.sat.f4hAvgFlow, (double)state.sat.f4hDutyRatio,
             (double)state.sat.f4hOvershootFraction, (double)state.sat.f4hUnderheatFraction,
             (double)state.sat.f4hFlowRetDeltaP50, (double)state.sat.f4hFlowRetDeltaP90);
    }
  }
  return 0;
}
"""

# Head and count of the ring as the firmware's other task sees them. POST /api/v2/sat/flush runs on async_tcp and can interrupt the loop
# task between any read of them and the next step; "F n" lets the real satFlushCycleWindow() run right after the n-th read from now.
# A read through a volatile pointer (the code before the flush flag) is one read of `v` and is not counted.
SHARED = """static long g_flushAfter = -1;
void satFlushCycleWindow();
static void g_otherTask() { if (g_flushAfter >= 0 && g_flushAfter-- == 0) satFlushCycleWindow(); }
struct SharedIdx {
  uint16_t v;   // first, so a volatile pointer to the count reads it
  operator uint16_t() { const uint16_t r = v; g_otherTask(); return r; }
  SharedIdx& operator=(int n) { v = (uint16_t)n; return *this; }
  void operator++(int) { const uint16_t r = v; g_otherTask(); v = (uint16_t)(r + 1); }
};
#define FPSTR(x) x
#define SAT_CYCLES_FILE "/sat/sat_cycles.json"
static struct { void remove(const char*) {} } LittleFS;
"""


def cycles_at(rng, count, on_s, off_s, ret_kind="mixed", t=1000000):
    """`count` cycles as (start, end, gap, flow, delta or None). Flow and return are f8.8 values, constant during the burn."""
    out, last_end = [], None
    for _ in range(count):
        t += rng.choice(off_s) * 1000
        on = rng.choice(on_s) * 1000
        flow = rng.randrange(35 * 256, 47 * 256) / 256.0
        ret = flow - rng.randrange(1, 9 * 256) / 256.0
        if ret_kind == "mixed" and rng.random() < 0.2:
            ret = 0.0                                  # no return sensor: no delta
        elif ret_kind == "mixed" and rng.random() < 0.1:
            ret = flow + 1.5                           # colder than the return: a negative average counts as no data
        delta = (flow - ret) if 10.0 < ret < 100.0 and flow >= ret else None
        out.append(dict(start=t, end=t + on, gap=None if last_end is None else t - last_end, flow=flow, ret=ret, delta=delta))
        t = last_end = t + on
    return out


def feed(cycles):
    # A flame-off sample right before the first burn is left out on purpose: the first gap is then unknown (entry 266).
    lines = ["I %d" % (cycles[0]["start"] - 1000)]
    for c in cycles:
        for ms in range(c["start"], c["end"], 1000):
            lines.append("S %d 1 %.9f %.9f" % (ms, c["flow"], c["ret"]))
        lines.append("S %d 0 %.9f %.9f" % (c["end"], c["flow"], c["ret"]))
    return lines


def expected(cycles, now, slots):
    win = [c for c in cycles if now - c["end"] <= H4]
    burned = sum(c["end"] - c["start"] for c in win)   # entry 268: every flame of the 4 hours, also those the ring lost
    win = win[-slots:]
    gaps = [c["gap"] for c in win if c["gap"] is not None]
    deltas = sorted(c["delta"] for c in win if c["delta"] is not None)
    rank = lambda p: deltas[p * (len(deltas) - 1) // 100] if deltas else 0.0  # noqa: E731
    on = sum(c["end"] - c["start"] for c in win)
    return dict(n=len(win), on=on / len(win) / 1000.0, off=sum(gaps) / len(gaps) / 1000.0 if gaps else 0.0,
                flow=sum(c["flow"] for c in win) / len(win), duty=min(1.0, burned / H4), p50=rank(50), p90=rank(90))


class StaticBuffers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.wd = Path(cls.tmp.name)
        real_main, real_stubs, real_src = wire.MAIN2, tcc.STUBS, wire.CYCLES_INO
        text = real_src.read_text(encoding="utf-8")
        text, n = re.subn(r"^static SAT_RING_IDX_T\s+(_win4hHead|_win4hCount)\s*= 0;[^\n]*$", r"static SharedIdx \1 = {0};", text, flags=re.M)
        assert n == 2, "the head and the count of the 4 h ring were not found"
        flush = re.search(r"^void satFlushCycleWindow\(\)\s*\{.*?^\}", text, re.S | re.M)
        assert flush, "satFlushCycleWindow() was not found"
        patched = cls.wd / "SATcycles_counted.ino"
        patched.write_text(text, encoding="utf-8")
        old = "static float satGetReturnTemp() { return 30.0f; }"
        assert old in real_stubs
        try:
            wire.MAIN2 = flush.group(0) + "\n" + MAIN
            wire.CYCLES_INO = patched
            tcc.STUBS = real_stubs.replace(old, SHARED + "static float g_ret = 30.0f;\nstatic float satGetReturnTemp() { return g_ret; }")
            cls.exe = wire.build_cycle_exe(cls.wd)
        finally:
            wire.MAIN2, tcc.STUBS, wire.CYCLES_INO = real_main, real_stubs, real_src
        out = subprocess.run([str(cls.exe), "size"], capture_output=True, text=True, timeout=20).stdout
        cls.size = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", out)}
        cls.src = tcc.CYCLES_INO.read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def query(self, lines, *times):
        p = self.wd / "feed.txt"
        p.write_text("\n".join(lines + ["Q %d" % t for t in times]) + "\n")
        r = subprocess.run([str(self.exe), str(p)], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-300:])
        return [{k: float(v) for k, v in re.findall(r"(\w+)=(\S+)", ln)} for ln in r.stdout.splitlines()]

    def compare(self, cycles, now, slots=None, loose=1e-3, duty=1e-3):
        got = self.query(feed(cycles), now)[0]
        want = expected(cycles, now, slots or self.size["slots"])
        for k, v in want.items():
            self.assertAlmostEqual(got[k], v, delta=duty if k == "duty" else max(loose, abs(v) * 1e-5), msg="%s: %s against %s" % (k, got, want))
        return got

    # --- the size (red before TASK-3741) ---------------------------------------------------------------------------------
    def test_window_ring_is_240_records_of_16_bytes(self):
        self.assertEqual(self.size, {"record": 16, "slots": 240, "ring": 3840})

    def test_no_second_copy_of_the_deltas(self):
        self.assertNotRegex(self.src, r"static float\s+deltas\[")

    def test_no_second_ring_with_the_same_flow_samples(self):
        self.assertNotRegex(self.src, r"static float\s+_tail_samples\[")

    def test_no_history_that_nobody_reads(self):
        self.assertNotIn("_cycleHistory", self.src)

    # --- the figures (green before and after) ----------------------------------------------------------------------------
    def test_random_cycles_match_the_list(self):
        for seed in range(8):
            rng = random.Random(seed)
            cyc = cycles_at(rng, rng.randrange(1, 90), (5, 30, 120, 200), (10, 60, 300))
            self.compare(cyc, cyc[-1]["end"] + 1000)

    def test_exactly_240_cycles_of_one_minute(self):
        cyc = cycles_at(random.Random(42), 240, (20, ), (40, ), "all")
        got = self.compare(cyc, cyc[-1]["end"] + 1000)
        self.assertEqual(got["n"], 240)

    def test_records_leave_at_four_hours(self):
        cyc = cycles_at(random.Random(3), 12, (60, ), (600, ), "all")
        self.compare(cyc, cyc[5]["end"] + H4)          # cycle 5 ends exactly 4 h ago and still counts
        self.compare(cyc, cyc[5]["end"] + H4 + 1)

    def test_an_empty_window_gives_zeros(self):
        cyc = cycles_at(random.Random(9), 3, (60, ), (600, ), "all")
        got = self.query(feed(cyc), cyc[-1]["end"] + H4 + 1)[0]
        self.assertEqual({v for k, v in got.items() if not k.endswith("24")}, {0.0}, got)   # the 24 h window still holds the cycles

    def test_equal_deltas_and_no_deltas(self):
        cyc = cycles_at(random.Random(1), 9, (30, ), (60, ), "all")
        for c in cyc:
            c["flow"], c["ret"], c["delta"] = 45.0, 40.0, 5.0
        self.assertEqual(self.compare(cyc, cyc[-1]["end"])["p90"], 5.0)
        for c in cyc:
            c["ret"], c["delta"] = 0.0, None
        self.assertEqual(self.compare(cyc, cyc[-1]["end"])["p50"], 0.0)

    def test_a_gap_of_more_than_six_days_stays_a_known_gap(self):
        cyc = cycles_at(random.Random(5), 1, (60, ), (60, ), "all")
        day7 = cyc[0]["end"] + 7 * 86400 * 1000
        cyc.append(dict(cyc[0], start=day7, end=day7 + 60000, gap=7 * 86400 * 1000))
        got = self.query(feed(cyc), cyc[-1]["end"])[0]
        self.assertGreater(got["off"], 6 * 86400)      # stored in 29 bits: capped at 6.2 days, never "unknown"

    def test_temperatures_between_the_steps_are_rounded_to_a_256th(self):
        rng = random.Random(11)
        cyc = cycles_at(rng, 40, (30, ), (60, ), "all")
        for c in cyc:
            c["flow"], c["delta"] = rng.uniform(35.0, 47.0), rng.uniform(0.5, 9.0)
            c["ret"] = c["flow"] - c["delta"]
        self.compare(cyc, cyc[-1]["end"], loose=1.0 / 512 + 1e-3)

    def test_the_class_fractions_match_the_hourly_buckets(self):
        rng = random.Random(12)
        cyc = cycles_at(rng, 30, (200, ), (60, ), "all")
        for c in cyc:
            c["flow"] = rng.choice((40.0, 50.0, 57.0))
            c["ret"], c["delta"] = c["flow"] - 5.0, 5.0
        got = self.compare(cyc, cyc[-1]["end"])        # all within 4 h: both windows hold the same cycles
        self.assertGreater(got["os"], 0.0)
        self.assertGreater(got["uh"], 0.0)
        self.assertAlmostEqual(got["os"], got["os24"], delta=1e-6)
        self.assertAlmostEqual(got["uh"], got["uh24"], delta=1e-6)

    # --- a flush over REST in the middle of the statistics (red when the count is read more than once) --------------------------
    def test_a_flush_in_between_gives_no_impossible_delta(self):
        cyc = cycles_at(random.Random(13), 6, (30, ), (60, ), "all")
        now, top = cyc[-1]["end"], max(c["delta"] for c in cyc)
        for n in (0, 1, 3, 6, 7, 8, 20, 60, 110, 111, 150, 200):
            got = self.query(feed(cyc) + ["F %d" % n], now)[0]
            self.assertLessEqual(max(got["p50"], got["p90"]), top + 1e-3, "flush after %d reads: %s" % (n, got))

    # --- a flush over REST while a cycle is written (red before the flush flag: the head came back and the count started again) ---
    def test_a_flush_during_the_write_of_a_cycle_loses_no_later_cycle(self):
        cyc = cycles_at(random.Random(14), 12, (30, 40, 50), (60, 90), "all")
        now = cyc[-1]["end"] + 1000
        off4 = "S %d 0 " % cyc[4]["end"]
        for n in range(0, 40):
            with self.subTest(reads=n):
                lines = feed(cyc)
                at = next(i for i, ln in enumerate(lines) if ln.startswith(off4))
                got = self.query(lines[:at] + ["F %d" % n] + lines[at:], now)[0]
                # The flush falls before or after one of the cycles 4 .. 11: what is left must be exactly the newest cycles after it.
                first = len(cyc) - int(got["n"])
                self.assertIn(first, range(4, len(cyc) + 1), "flush after %d reads: %s" % (n, got))
                if first == len(cyc):
                    continue
                want = expected(cyc[first:], now, self.size["slots"])
                for k, v in want.items():
                    self.assertAlmostEqual(got[k], v, delta=max(1e-3, abs(v) * 1e-5), msg="flush after %d reads, %s: %s against %s" % (n, k, got, want))

    def test_a_flush_empties_the_window_and_new_cycles_count_again(self):
        cyc = cycles_at(random.Random(15), 9, (30, 40), (60, ), "all")
        lines, now = feed(cyc), cyc[-1]["end"] + 1000
        self.assertEqual(self.query(lines + ["X %d" % now], now)[0]["n"], 0.0)
        at = next(i for i, ln in enumerate(lines) if ln.startswith("S %d 0 " % cyc[5]["end"])) + 1
        got, want = self.query(lines[:at] + ["X %d" % (cyc[5]["end"] + 1)] + lines[at:], now)[0], expected(cyc[6:], now, 240)
        for k, v in want.items():
            self.assertAlmostEqual(got[k], v, delta=max(1e-3, abs(v) * 1e-5), msg="%s: %s against %s" % (k, got, want))

    # --- extreme short cycling (red before TASK-3741: the uint8_t count wrapped above 255) ---------------------------------
    def test_more_than_255_cycles_do_not_wrap_the_count(self):
        cyc = cycles_at(random.Random(7), 300, (10, ), (20, ), "all")
        got = self.compare(cyc, cyc[-1]["end"] + 1000)
        self.assertEqual(got["n"], self.size["slots"])

    def test_duty_counts_the_cycles_the_ring_lost(self):
        cyc = cycles_at(random.Random(8), 700, (10, ), (30, ), "all")      # 7.8 h, 360 cycles in every 4 h
        # The oldest hour counts in proportion. That is right within one cycle while the burns are spread evenly over that hour (505, 699).
        # At 400 the oldest hour is the hour of the start, with no burn in its first 1000 s: the share is then 0.0041 too low (calculated
        # apart from the firmware). Without the hourly buckets the duty is 0.083 too low at all three.
        for i, off in ((400, 0.005), (505, 0.001), (699, 0.001)):
            self.compare(cyc[:i + 1], cyc[i]["end"] + 500, duty=off)


if __name__ == "__main__":
    unittest.main(verbosity=2)
