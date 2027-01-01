#!/usr/bin/env python3
"""TASK-3522 AC5: the bin and counter arithmetic of the OT timing statistics, src/OTGW-firmware/OTTimingStats.h.

The real header is compiled on the host (it has no Arduino dependency on purpose; nothing is re-implemented here).
  - otTimingBinIndex(): 32 bins of 10 us, the last bin takes everything from 310 us up.
  - otTimingLateUs(): lateness of an interrupt entry from the timer count, for a count read before and after the
    auto-reload of the alarm.
  - otTimingElapsedUs(): elapsed microseconds across the 2^32 wrap of the clock.
  - otTimingRecordEdge/Frame/Relay(): counters, maximum, longest gap, stall count.
  - otTimingPercentileUs(): p50 and p99 from the bins (upper edge of the bin; the maximum for the last bin).
MutantGate proves the checks go red on a wrong bin width, an off-by-one at a bin edge, a missing clamp of the last
bin, a missing wrap, a stall rule that counts the first frame and a maximum that is not kept.

Wiring (AC1, AC6, text pins): the statistics, the interrupt wrapper, the endpoint, its route and the telnet line sit inside
prerelease guards; the interrupt has no logging, allocation or floating point and calls the library callback unchanged.
NOT covered here (build and bench): that it compiles, what the IDF puts in the alarm event, the JSON as served, and
the numbers themselves. The tool measures interrupt entry on the unit's own clock, not the line.
Run: python tests/test_ot_timing_stats_3522.py   (OTGW_OT_TIMING_H points at another copy)
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
HDR = Path(os.environ.get("OTGW_OT_TIMING_H", REPO / "src" / "OTGW-firmware" / "OTTimingStats.h"))

MAIN = r"""
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include "HDR"
int main(int argc, char** argv) {
  if (argc >= 3 && !strcmp(argv[1], "bin")) {
    printf("%u\n", (unsigned)otTimingBinIndex((uint32_t)strtoul(argv[2], 0, 10)));
  } else if (argc >= 3 && !strcmp(argv[1], "late")) {
    printf("%lu\n", (unsigned long)otTimingLateUs(strtoull(argv[2], 0, 10)));
  } else if (argc >= 4 && !strcmp(argv[1], "elapsed")) {
    printf("%lu\n", (unsigned long)otTimingElapsedUs((uint32_t)strtoul(argv[2], 0, 10), (uint32_t)strtoul(argv[3], 0, 10)));
  } else if (argc >= 3 && !strcmp(argv[1], "unpack")) {
    // argv[2] = how many lengths fit; then one token per symbol: d0:d1
    static uint32_t w[128]; static uint16_t d[256];
    uint32_t ns = 0;
    for (int i = 3; i < argc && ns < 128; i++) {
      char* q = argv[i];
      const uint32_t d0 = strtoul(q, &q, 10); const uint32_t d1 = strtoul(q + 1, 0, 10);
      w[ns++] = (d0 & 0x7FFFU) | 0x8000U | ((d1 & 0x7FFFU) << 16);      // level bits set: they must not leak into a length
    }
    const uint32_t n = otPadUnpack(w, ns, d, (uint32_t)strtoul(argv[2], 0, 10));
    for (uint32_t i = 0; i < n; i++) printf("%s%u", i ? "," : "", (unsigned)d[i]);
    printf("\n");
  } else if (argc >= 2 && !strcmp(argv[1], "pad")) {
    // tokens: a comma separated list of level lengths in ticks = one capture; z = reset
    static OTPadStats p;
    otPadReset(p);
    for (int i = 2; i < argc; i++) {
      if (argv[i][0] == 'z') { otPadReset(p); continue; }
      static uint16_t d[256];
      uint32_t n = 0;
      for (char* q = argv[i]; *q && n < 256; ) { d[n++] = (uint16_t)strtoul(q, &q, 10); if (*q == ',') q++; }
      otPadProcessFrame(p, d, n);
    }
    printf("frames=%lu bad=%lu periods=%lu below=%lu above=%lu min=%lu max=%lu sumdev=%lld sumsq=%llu mean=%lu sd=%lu bins=",
           (unsigned long)p.frames, (unsigned long)p.badFrames, (unsigned long)p.periods, (unsigned long)p.below,
           (unsigned long)p.above, (unsigned long)p.minTicks, (unsigned long)p.maxTicks, (long long)p.sumDev,
           (unsigned long long)p.sumSqDev, (unsigned long)otPadMeanCentiUs(p), (unsigned long)otPadStdDevCentiUs(p));
    for (unsigned b = 0; b < OT_PAD_BINS; b++) printf("%s%lu", b ? "," : "", (unsigned long)p.bins[b]);
    printf(" tpu=%u\n", (unsigned)OT_PAD_TICKS_PER_US);
  } else if (argc >= 2 && !strcmp(argv[1], "run")) {
    // tokens: e<lateUs> edge, f<nowUs> master frame start, r<relayUs> relay latency, z reset
    static OTTimingStats s;
    otTimingReset(s);
    for (int i = 2; i < argc; i++) {
      const char c = argv[i][0];
      const uint32_t v = (uint32_t)strtoul(argv[i] + 1, 0, 10);
      if (c == 'e') otTimingRecordEdge(s, v);
      else if (c == 'f') otTimingRecordFrame(s, v);
      else if (c == 'r') otTimingRecordRelay(s, v);
      else if (c == 'z') otTimingReset(s);
    }
    printf("edges=%lu frames=%lu max=%lu gap=%lu relay=%lu stalls=%lu p50=%lu p99=%lu bins=",
           (unsigned long)otTimingEdges(s), (unsigned long)s.frames, (unsigned long)s.maxLateUs, (unsigned long)s.maxGapUs,
           (unsigned long)s.maxRelayUs, (unsigned long)s.stalls,
           (unsigned long)otTimingPercentileUs(s, 50), (unsigned long)otTimingPercentileUs(s, 99));
    for (unsigned b = 0; b < OT_TIMING_BINS; b++) printf("%s%lu", b ? "," : "", (unsigned long)s.bins[b]);
    printf(" first=%lu size=%u\n", (unsigned long)s.firstFrameUs, (unsigned)sizeof(OTTimingStats));
  }
  return 0;
}
"""


def build(hdr: Path, tmp: Path) -> Path:
    if not hdr.exists():
        raise AssertionError("header missing: " + str(hdr))
    cpp = tmp / "t.cpp"
    cpp.write_text(MAIN.replace("HDR", hdr.as_posix()), encoding="utf-8")
    exe = compile_cpp(cpp, tmp / "t.exe")
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    return exe


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(HDR, Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def out(self, *args) -> str:
        return subprocess.run([str(self.exe), *map(str, args)], capture_output=True, text=True, check=True).stdout.strip()

    def fields(self, *tokens) -> dict:
        d = dict(kv.split("=") for kv in self.out("run", *tokens).split())
        d["bins"] = [int(x) for x in d["bins"].split(",")]
        return d


class Bins(Base):
    def test_bin_edges(self):
        for late, want in ((0, 0), (9, 0), (10, 1), (19, 1), (20, 2), (155, 15), (309, 30), (310, 31), (319, 31)):
            self.assertEqual(int(self.out("bin", late)), want, late)

    def test_last_bin_takes_everything_above(self):
        for late in (320, 321, 5000, 4294967295):
            self.assertEqual(int(self.out("bin", late)), 31, late)

    def test_32_bins_and_struct_stays_small(self):
        d = self.fields("e0")
        self.assertEqual(len(d["bins"]), 32)
        self.assertLessEqual(int(d["size"]), 200)     # AC2 expectation: about 200 bytes of RAM


class Late(Base):
    def test_the_count_at_entry_is_the_lateness(self):
        # The alarm reloads the count to 0 in hardware; the driver reads it at interrupt entry. So the count is the
        # lateness, also past one alarm period of 500 us: a flash write can hold the interrupt off that long, and
        # those are the entries the histogram is for (review finding: an earlier version subtracted 500 there).
        for count in (0, 37, 499, 500, 512, 600, 1700, 20000):
            self.assertEqual(int(self.out("late", count)), count)

    def test_a_huge_64_bit_count_saturates(self):
        self.assertEqual(int(self.out("late", 18446744073709551615)), 4294967295)
        self.assertEqual(int(self.out("late", 4294967296)), 4294967295)

    def test_elapsed_across_the_32_bit_wrap(self):
        self.assertEqual(int(self.out("elapsed", 1000, 400)), 600)
        self.assertEqual(int(self.out("elapsed", 100, 4294967196)), 200)
        self.assertEqual(int(self.out("elapsed", 0, 4294967295)), 1)


class Counters(Base):
    def test_edges_land_in_their_bins_and_the_maximum_is_kept(self):
        d = self.fields("e3", "e12", "e12", "e157", "e400", "e25")
        self.assertEqual(int(d["edges"]), 6)
        self.assertEqual(int(d["max"]), 400)
        self.assertEqual((d["bins"][0], d["bins"][1], d["bins"][2], d["bins"][15], d["bins"][31]), (1, 2, 1, 1, 1))
        self.assertEqual(sum(d["bins"]), 6)

    def test_the_first_frame_makes_no_gap_and_no_stall(self):
        d = self.fields("f5000000")
        self.assertEqual((int(d["frames"]), int(d["gap"]), int(d["stalls"])), (1, 0, 0))

    def test_longest_gap_and_stalls(self):
        # frames 1.00 s apart, then 1.15 s (the limit, no stall), then 1.150001 s (stall), then 3 s (stall)
        d = self.fields("f1000000", "f2000000", "f3150000", "f4300001", "f7300001")
        self.assertEqual(int(d["frames"]), 5)
        self.assertEqual(int(d["gap"]), 3000000)
        self.assertEqual(int(d["stalls"]), 2)

    def test_gap_across_the_clock_wrap(self):
        d = self.fields("f4294467296", "f500000")     # 1 000 000 us apart across 2^32
        self.assertEqual((int(d["gap"]), int(d["stalls"])), (1000000, 0))

    def test_relay_maximum(self):
        d = self.fields("r800", "r20000", "r1500")
        self.assertEqual(int(d["relay"]), 20000)

    def test_reset_clears_everything(self):
        d = self.fields("e400", "f1", "f9000000", "r5", "z")
        self.assertEqual((int(d["edges"]), int(d["frames"]), int(d["max"]), int(d["gap"]), int(d["relay"]), int(d["stalls"])),
                         (0, 0, 0, 0, 0, 0))
        self.assertEqual(sum(d["bins"]), 0)
        d = self.fields("f1", "z", "f9000000")         # the frame before the reset is forgotten: no gap, no stall
        self.assertEqual((int(d["gap"]), int(d["stalls"])), (0, 0))


class Percentiles(Base):
    def test_empty_is_zero(self):
        d = self.fields()
        self.assertEqual((int(d["p50"]), int(d["p99"])), (0, 0))

    def test_upper_edge_of_the_bin(self):
        d = self.fields(*["e5"] * 98, "e42", "e157")          # 98 in bin 0, 1 in bin 4, 1 in bin 15
        self.assertEqual(int(d["p50"]), 10)                    # bin 0 -> below 10 us
        self.assertEqual(int(d["p99"]), 50)                    # 99 of 100 reached in bin 4 -> below 50 us

    def test_the_last_bin_reports_the_maximum(self):
        d = self.fields(*["e5"] * 9, "e777")
        self.assertEqual(int(d["p99"]), 777)

    def test_one_sample(self):
        d = self.fields("e23")
        self.assertEqual((int(d["p50"]), int(d["p99"])), (30, 30))


class MutantGate(unittest.TestCase):
    """Each wrong arithmetic must turn the checks above red."""

    def red(self, old, new):
        src = HDR.read_text(encoding="utf-8")
        self.assertIn(old, src, "mutation anchor moved; update the test")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        h = Path(tmp.name) / "OTTimingStats.h"
        h.write_text(src.replace(old, new, 1), encoding="utf-8")
        r = subprocess.run([sys.executable, str(Path(__file__)), "Bins", "Late", "Counters", "Percentiles"],
                           env=dict(os.environ, OTGW_OT_TIMING_H=str(h)), capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0, "mutant survived: " + new)

    def test_wrong_bin_width(self):
        self.red("#define OT_TIMING_BIN_US 10U", "#define OT_TIMING_BIN_US 9U")

    def test_off_by_one_at_the_bin_edge(self):
        self.red("lateUs / OT_TIMING_BIN_US;", "(lateUs + 1U) / OT_TIMING_BIN_US;")

    def test_no_clamp_of_the_last_bin(self):
        self.red("b >= OT_TIMING_BINS ? OT_TIMING_BINS - 1U : b", "b & (OT_TIMING_BINS - 1U)")

    def test_lateness_folded_by_the_alarm_period(self):
        self.red("return count > 0xFFFFFFFFULL ? 0xFFFFFFFFUL : (uint32_t)count;",
                 "return count > 0xFFFFFFFFULL ? 0xFFFFFFFFUL : (uint32_t)(count >= 500U ? count - 500U : count);")

    def test_no_saturation_of_the_64_bit_count(self):
        self.red("return count > 0xFFFFFFFFULL ? 0xFFFFFFFFUL : (uint32_t)count;", "return (uint32_t)count;")

    def test_the_first_frame_counted_as_a_gap(self):
        self.red("if (s.haveFrame) {", "{")

    def test_stall_at_the_limit(self):
        self.red("gap > OT_TIMING_STALL_GAP_US", "gap >= OT_TIMING_STALL_GAP_US")

    def test_maximum_not_kept(self):
        self.red("if (lateUs > s.maxLateUs) s.maxLateUs = lateUs;", "s.maxLateUs = lateUs;")

    def test_percentile_lower_edge(self):
        self.red("(b + 1U) * OT_TIMING_BIN_US", "b * OT_TIMING_BIN_US")


# ---- AC1, AC2 (text part), AC6: wiring pins on the firmware sources ------------------------------------------------
OTD = Path(os.environ.get("OTGW_OTD_INO", REPO / "src" / "OTGW-firmware" / "OTDirect.ino"))
REST = REPO / "src" / "OTGW-firmware" / "restAPI.ino"
DBG = REPO / "src" / "OTGW-firmware" / "handleDebug.ino"
PRE = "#if defined(_VERSION_PRERELEASE)"


def guard_stack(src: str, needle: str):
    """Preprocessor conditions that are open at the first line containing needle."""
    stack = []
    for line in src.splitlines():
        s = line.strip()
        if needle in line:
            return stack
        if s.startswith("#if"):
            stack.append(s)
        elif s.startswith("#else") or s.startswith("#elif"):
            stack.append("!" + stack.pop())
        elif s.startswith("#endif"):
            stack.pop()
    raise AssertionError("not found: " + needle)


def wiring_problems(otd: str, rest: str, dbg: str):
    out = []
    for needle in ("static OTTimingStats otdTiming", "void handleDebugOtTiming(HTTPMethod method)", "void otdTimingTelnetLine()",
                   "bool IRAM_ATTR OTDTimingAccess::txIsr(", "otdTimingRelayPending = true;", "otdTimingAcceptedUs = otSlave.lastRxEdgeUs();"):
        if not any(g.startswith(PRE) for g in guard_stack(otd, needle)):
            out.append("not inside a prerelease guard: " + needle)
    if not any(g.startswith(PRE) for g in guard_stack(rest, 'PSTR("ottiming")')):
        out.append("route not inside a prerelease guard")
    if not any(g.startswith(PRE) for g in guard_stack(dbg, "otdTimingTelnetLine();")):
        out.append("telnet line not inside a prerelease guard")
    a = otd.index("bool IRAM_ATTR OTDTimingAccess::txIsr(")
    isr = otd[a:otd.index("\n}\n", a)]
    for bad in ("Debug", "printf", "malloc", "new ", "float", "double", "String", "millis()", "micros()"):
        if bad in isr:
            out.append("forbidden in the interrupt: " + bad)
    call = "OpenTherm::onTxTimer(timer, eData, uData);"
    if call not in isr:
        out.append("the library callback is not called unchanged")
    elif any(isr.find(w) != -1 and isr.find(w) < isr.find(call) for w in ("otTimingRecord", "esp_timer_get_time", "otdTimingRelayPending")):
        out.append("bookkeeping in front of the library callback delays the edge")
    if otd.count("  otdTimingHook();") != otd.count("otMaster.begin(masterISR);"):
        out.append("a begin() of the boiler line without the hook")
    a = otd.index("void handleDebugOtTiming(HTTPMethod method)")
    h = otd[a:otd.index("\n}\n", a)]
    for f in ("late_bins", "bin_us", "max_late_us", "frames", "max_gap_us", "max_relay_us", "stalls", "hook"):
        if 'F("%s")' % f not in h:
            out.append("field missing in the answer: " + f)
    if "ArduinoJson" in h or "JsonDocument" in h or "checkHttpAuth()" not in h:
        out.append("answer not built with JsonEmit behind the auth check")
    a = otd.index("void otdTimingTelnetLine()")
    tl = otd[a:otd.index("\n}\n", a)]
    if "max_gap_us=" not in tl or "stalls=" not in tl:
        out.append("telnet line lacks the gap or the stall count")
    if "static OpenTherm& otMaster = *new (otMasterStore) OpenTherm(" not in otd:
        out.append("otMaster is no longer a plain library OpenTherm")
    send = otd.index("otMasterRequestActive = otMaster.sendRequestAsync(request);")
    if "if (!otMasterRequestActive) otdTimingRelayPending = false;" not in otd[send:otd.index("\n}\n", send)]:
        out.append("a relay stamp survives a send that did not happen")
    hook = otd[otd.index("static void otdTimingHook() {"):]
    hook = hook[:hook.index("\n}\n")]
    if "gptimer_disable" in hook or "gptimer_enable" in hook or "gptimer_stop" in hook or "gptimer_del" in hook:
        out.append("the hook changes the state of the TX timer")
    if "otTimingForgetLastFrame(otdTiming);" not in hook:
        out.append("a restart of the line would count as a stall")
    # AC7: the pad capture
    for needle in ("static void otdPadStart() {\n  if (otdPadRx", "static bool IRAM_ATTR otdPadRxDone(", "static void otdPadLoop() {\n  if (!otdPadDone)"):
        # TASK-3651: the capture sits under OTD_PAD_CAPTURE, which itself requires _VERSION_PRERELEASE and the bench flag
        # (pinned by tests/test_pad_capture_gate_3651.py).
        if not any(g.startswith(PRE) or g.startswith("#if OTD_PAD_CAPTURE") for g in guard_stack(otd, needle.split("\n")[0])):
            out.append("not inside a prerelease guard: " + needle.split("\n")[0])
    a = otd.index("// TASK-3522 pad capture begin"); b = otd.index("// TASK-3522 pad capture end")
    pad = otd[a:b]
    cb = pad[pad.index("static bool IRAM_ATTR otdPadRxDone("):]
    cb = cb[:cb.index("\n}\n")]
    for bad in ("otPad", "Debug", "rmt_receive", "memcpy", "for ("):
        if bad in cb:
            out.append("work in the capture interrupt: " + bad)
    for bad in ("noInterrupts", "portENTER_CRITICAL", "io_loop_back", "gpio_set_direction", "pinMode(", "digitalWrite(", "gpio_set_level", "rmt_new_tx_channel"):
        if bad in pad:
            out.append("the pad capture must not mask interrupts or drive the pad: " + bad)
    if "gpio_pullup_dis((gpio_num_t)pin);" not in pad:
        out.append("the pull-up the RMT driver switches on is left on the TX pad")
    if "cfg.mem_block_symbols = OTD_PAD_SYMBOLS;" not in pad or "#define OTD_PAD_SYMBOLS 48 " not in pad:
        out.append("the capture must take one RMT memory block")
    import re as _re
    if _re.search(r"^[a-z_ ]*\b\w+\((?:[^()]*\b)?OT(?:Pad|Timing)Stats\s*&", otd, _re.M):
        out.append("a function at the left margin takes the statistics struct: its hoisted prototype comes before the include")
    clr = pad[pad.index("static bool otdPadClear() {"):]
    clr = clr[:clr.index("\n}\n")]
    if "otPadReset" in clr or "otdPadSeq" in clr:
        out.append("the endpoint task writes the pad statistics: only the loop task may")
    if "!otdPadArmed && (uint32_t)(millis() - otdPadArmRetryMs) >= 1000UL) otdPadArm();" not in pad:
        out.append("a refused arm leaves the capture dead")
    if otd.count("  otdPadStart();") != 1 or otd.count("  otdPadLoop();") != 1:
        out.append("pad capture not started once and serviced once")
    for f in ("err", "frames", "bad_frames", "periods", "below", "above", "min_ticks", "max_ticks", "mean_cus", "sd_cus",
              "sum_dev_ticks", "sumsq_dev_ticks", "ticks_per_us", "period_bins", "torn", "clear_pending"):
        if 'F("%s")' % f not in h:
            out.append("pad field missing in the answer: " + f)
    if "interrupt ENTRY, not the line" not in otd or "relative tool" not in otd:
        out.append("limits of the tool not in the endpoint doc comment")
    return out


class Wiring(unittest.TestCase):
    otd = OTD.read_text(encoding="utf-8").replace("\r\n", "\n")
    rest = REST.read_text(encoding="utf-8").replace("\r\n", "\n")
    dbg = DBG.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_the_real_sources_are_clean(self):
        self.assertEqual(wiring_problems(self.otd, self.rest, self.dbg), [])

    def test_endpoint_outside_the_prerelease_guard_is_caught(self):
        m = self.otd.replace("#if defined(_VERSION_PRERELEASE)\n// TASK-3522 timing endpoint begin", "#if 1\n// TASK-3522 timing endpoint begin", 1)
        self.assertNotEqual(m, self.otd)
        self.assertTrue(any("handleDebugOtTiming" in p for p in wiring_problems(m, self.rest, self.dbg)))

    def test_route_outside_the_prerelease_guard_is_caught(self):
        m = self.rest.replace("#if defined(_VERSION_PRERELEASE) && HAS_DIRECT_OT\n  if (wc > 4 && strcasecmp_P(words[4], PSTR(\"ottiming\"))",
                              "#if HAS_DIRECT_OT\n  if (wc > 4 && strcasecmp_P(words[4], PSTR(\"ottiming\"))", 1)
        self.assertNotEqual(m, self.rest)
        self.assertIn("route not inside a prerelease guard", wiring_problems(self.otd, m, self.dbg))

    def test_bookkeeping_before_the_edge_is_caught(self):
        rec = "  otTimingRecordEdge(otdTiming, otTimingLateUs(eData->count_value));\n"
        call = "  const bool yield = OpenTherm::onTxTimer(timer, eData, uData);\n"
        self.assertIn(call + rec, self.otd)
        m = self.otd.replace(call + rec, rec + call, 1)
        self.assertIn("bookkeeping in front of the library callback delays the edge", wiring_problems(m, self.rest, self.dbg))

    def test_logging_in_the_interrupt_is_caught(self):
        m = self.otd.replace("  return yield;", "  DebugTln(F(\"x\"));\n  return yield;", 1)
        self.assertIn("forbidden in the interrupt: Debug", wiring_problems(m, self.rest, self.dbg))

    def test_a_begin_without_the_hook_is_caught(self):
        m = self.otd.replace("  otdTimingHook();   // TASK-3522, prerelease only", "  // (hook removed)", 1)
        self.assertIn("a begin() of the boiler line without the hook", wiring_problems(m, self.rest, self.dbg))

    def test_a_stale_relay_stamp_is_caught(self):
        m = self.otd.replace("  if (!otMasterRequestActive) otdTimingRelayPending = false;", "  // (removed)", 1)
        self.assertIn("a relay stamp survives a send that did not happen", wiring_problems(m, self.rest, self.dbg))

    def test_a_hook_that_disables_the_timer_is_caught(self):
        m = self.otd.replace("  if (tmr == NULL) { otdTimingHookErr = 1; return; }", "  if (tmr == NULL) { otdTimingHookErr = 1; return; }\n  gptimer_disable(tmr);", 1)
        self.assertIn("the hook changes the state of the TX timer", wiring_problems(m, self.rest, self.dbg))

    def test_pad_capture_that_masks_interrupts_is_caught(self):
        m = self.otd.replace("  otdPadSeq = otdPadSeq + 1;\n  otPadProcessFrame(otdPad, dur, n);", "  noInterrupts();\n  otPadProcessFrame(otdPad, dur, n);", 1)
        self.assertNotEqual(m, self.otd)
        self.assertIn("the pad capture must not mask interrupts or drive the pad: noInterrupts", wiring_problems(m, self.rest, self.dbg))

    def test_pad_arithmetic_in_the_capture_interrupt_is_caught(self):
        m = self.otd.replace("  otdPadDone = true;\n  return false;", "  otdPadDone = true;\n  otPadReset(otdPad);\n  return false;", 1)
        self.assertNotEqual(m, self.otd)
        self.assertIn("work in the capture interrupt: otPad", wiring_problems(m, self.rest, self.dbg))

    def test_a_hoisted_prototype_with_the_struct_is_caught(self):
        m = self.otd.replace("static bool otdPadCopy(void* out) {", "static bool otdPadCopy(OTPadStats& out) {", 1)
        self.assertNotEqual(m, self.otd)
        self.assertTrue(any("hoisted prototype" in p for p in wiring_problems(m, self.rest, self.dbg)))

    def test_a_second_writer_of_the_pad_statistics_is_caught(self):
        m = self.otd.replace("  otdPadClearReq = true;\n  for (uint8_t i = 0;", "  otPadReset(otdPad);\n  for (uint8_t i = 0;", 1)
        self.assertNotEqual(m, self.otd)
        self.assertIn("the endpoint task writes the pad statistics: only the loop task may", wiring_problems(m, self.rest, self.dbg))

    def test_a_pull_up_left_on_the_tx_pad_is_caught(self):
        m = self.otd.replace("  gpio_pullup_dis((gpio_num_t)pin);", "  ", 1)
        self.assertIn("the pull-up the RMT driver switches on is left on the TX pad", wiring_problems(m, self.rest, self.dbg))

    def test_a_missing_field_is_caught(self):
        m = self.otd.replace('je.field(F("stalls"), s.stalls);', "", 1)
        self.assertIn("field missing in the answer: stalls", wiring_problems(m, self.rest, self.dbg))


# ---- AC7: the mid-bit period from a hardware capture of the TX pad ----------------------------------------------------
TPU = 4            # ticks per microsecond, as OT_PAD_TICKS_PER_US (checked against the binary in test_resolution)


def ot_frame(payload: int) -> str:
    """34 bits on the wire: start 1, 32 bits MSB first, stop 1."""
    return "1" + format(payload & 0xFFFFFFFF, "032b") + "1"


def levels(bits: str, edge_shift=None):
    """Level lengths in ticks of a Manchester frame. Bit 1 = active then idle, bit 0 = idle then active; the line idles
    before and after. edge_shift maps an edge position in half bits (0 = frame start) to a shift in ticks."""
    edge_shift = edge_shift or {}
    lvl, edges = 0, []                                  # 0 = idle
    for i, b in enumerate(bits):
        first = 1 if b == "1" else 0
        if first != lvl:
            edges.append(2 * i)
        edges.append(2 * i + 1)                         # the edge in the middle of the bit
        lvl = 1 - first
    assert lvl == 0, "a frame ends idle (stop bit 1)"
    at = [h * 500 * TPU + edge_shift.get(h, 0) for h in edges]
    return edges, [b - a for a, b in zip(at, at[1:])]


def cap(durs) -> str:
    return ",".join(str(d) for d in durs)


class Pad(Base):
    def pad(self, *captures) -> dict:
        d = dict(kv.split("=") for kv in self.out("pad", *captures).split())
        d["bins"] = [int(x) for x in d["bins"].split(",")]
        return d

    def test_resolution(self):
        self.assertEqual(int(self.pad()["tpu"]), TPU)

    def test_a_perfect_frame_gives_33_periods_of_1000_us(self):
        for payload in (0x00000000, 0xFFFFFFFF, 0x80190000, 0xA5A5A5A5, 0x00110000):
            _, durs = levels(ot_frame(payload))
            d = self.pad(cap(durs))
            self.assertEqual((int(d["frames"]), int(d["bad"]), int(d["periods"])), (1, 0, 33), hex(payload))
            self.assertEqual((int(d["min"]), int(d["max"])), (1000 * TPU, 1000 * TPU))
            self.assertEqual((int(d["below"]), int(d["above"]), int(d["sumdev"]), int(d["sumsq"])), (0, 0, 0, 0))
            self.assertEqual(d["bins"][10], 33)                 # 1000 us = bin (1000 - 900) / 10
            self.assertEqual((int(d["mean"]), int(d["sd"])), (100000, 0))

    def test_only_the_mid_bit_edges_count(self):
        # A late BOUNDARY edge (even half bit) must not change any period; a late MID edge moves two periods.
        edges, _ = levels(ot_frame(0x00000000))
        boundary = next(h for h in edges if h % 2 == 0 and h > 0)
        _, durs = levels(ot_frame(0x00000000), {boundary: 60 * TPU})
        d = self.pad(cap(durs))
        self.assertEqual((int(d["frames"]), int(d["min"]), int(d["max"])), (1, 1000 * TPU, 1000 * TPU))
        _, durs = levels(ot_frame(0x00000000), {21: 60 * TPU})   # the mid edge of bit 10, 60 us late
        d = self.pad(cap(durs))
        self.assertEqual((int(d["min"]), int(d["max"])), (940 * TPU, 1060 * TPU))
        self.assertEqual((d["bins"][4], d["bins"][16], d["bins"][10]), (1, 1, 31))
        self.assertEqual(int(d["sumdev"]), 0)
        self.assertEqual(int(d["sumsq"]), 2 * (60 * TPU) ** 2)

    def test_window_edges(self):
        def one(shift_us):
            _, durs = levels(ot_frame(0), {21: shift_us * TPU})
            return self.pad(cap(durs))
        d = one(150)                                            # 1150 and 850
        self.assertEqual((int(d["above"]), int(d["below"]), d["bins"][24]), (0, 1, 1))
        _, durs = levels(ot_frame(0), {21: 150 * TPU + 1})      # one tick over 1150 us
        d = self.pad(cap(durs))
        self.assertEqual((int(d["above"]), int(d["below"])), (1, 1))
        d = one(-100)                                           # 900 and 1100: both inside
        self.assertEqual((int(d["above"]), int(d["below"]), d["bins"][0], d["bins"][20]), (0, 0, 1, 1))
        _, durs = levels(ot_frame(0), {21: -100 * TPU - 1})     # one tick under 900 us
        d = self.pad(cap(durs))
        self.assertEqual(int(d["below"]), 1)
        self.assertEqual(int(d["periods"]), 33)                 # outside the window still counts as a period

    def test_mean_and_standard_deviation(self):
        # every second mid edge 8 us late: periods alternate 1008, 992 -> mean 1000, sd 8.00 us
        _, durs = levels(ot_frame(0x12345678), {h: 8 * TPU for h in range(3, 68, 4)})
        d = self.pad(cap(durs))
        self.assertEqual(int(d["periods"]), 33)
        self.assertIn(int(d["mean"]), (99976, 100024, 100000))
        self.assertTrue(790 <= int(d["sd"]) <= 800, d["sd"])
        # a whole frame stretched by 1 %: all periods 1010 us, sd 0
        _, durs = levels(ot_frame(0x12345678))
        d = self.pad(cap([x * 101 // 100 for x in durs]))
        self.assertEqual((int(d["mean"]), int(d["sd"]), d["bins"][11]), (101000, 0, 33))

    def test_captures_that_are_not_one_frame_add_nothing(self):
        _, good = levels(ot_frame(0x80190000))
        for name, durs in (("empty", []), ("truncated", good[:-6]), ("glitch", good[:5] + [40] + good[5:]),
                           ("a level of three half bits", good[:7] + [1500 * TPU] + good[8:]),
                           ("two frames in one capture", good + [900 * TPU] + good),
                           ("starts in the middle of a bit", good[1:])):
            d = self.pad(cap(durs)) if durs else self.pad("0")
            self.assertEqual((int(d["frames"]), int(d["bad"]), int(d["periods"]), sum(d["bins"])), (0, 1, 0, 0), name)

    def test_a_missing_mid_bit_edge_is_not_hidden_by_an_extra_bit(self):
        # 35 bits with one mid-bit edge missing has 34 mid-bit edges too: the count alone would accept it.
        edges, durs = levels(ot_frame(0x00000000) + "1")
        i = next(k for k in range(len(durs) - 1) if edges[k] % 2 == 0 and edges[k] > 4 and durs[k] == 500 * TPU and durs[k + 1] == 500 * TPU)
        merged = durs[:i] + [1000 * TPU] + durs[i + 2:]
        d = self.pad(cap(merged))
        self.assertEqual((int(d["frames"]), int(d["bad"]), int(d["periods"])), (0, 1, 0))

    def test_unpack_of_the_symbol_words(self):
        u = lambda cap_, *syms: self.out("unpack", cap_, *syms)
        self.assertEqual(u(96, "2000:2000", "4000:2000", "2000:0"), "2000,2000,4000,2000,2000")     # odd number of levels
        self.assertEqual(u(96, "2000:2000", "4000:2000", "0:0"), "2000,2000,4000,2000")             # even: an end word
        self.assertEqual(u(96, "2000:2000", "2000:0", "1234:5678"), "2000,2000,2000")               # stale words after the end
        self.assertEqual(u(96, "0:0"), "")
        self.assertEqual(u(3, "2000:2000", "4000:2000"), "2000,2000,4000")                          # never past the buffer
        self.assertEqual(u(96, "32767:1"), "32767,1")                                               # 15 bit, level bit not in the length

    def test_a_captured_frame_through_unpack(self):
        _, durs = levels(ot_frame(0x80190000))
        syms = [f"{durs[i]}:{durs[i + 1] if i + 1 < len(durs) else 0}" for i in range(0, len(durs), 2)]
        if len(durs) % 2 == 0:
            syms.append("0:0")
        self.assertEqual(self.out("unpack", 96, *syms), cap(durs))

    def test_frames_add_up_and_reset_clears(self):
        _, a = levels(ot_frame(0x00000000))
        _, b = levels(ot_frame(0xFFFFFFFF), {33: 20 * TPU})
        d = self.pad(cap(a), cap(b), cap(a[:-3]))
        self.assertEqual((int(d["frames"]), int(d["bad"]), int(d["periods"])), (2, 1, 66))
        self.assertEqual((int(d["min"]), int(d["max"])), (980 * TPU, 1020 * TPU))
        d = self.pad(cap(b), "z")
        self.assertEqual((int(d["frames"]), int(d["periods"]), int(d["min"]), int(d["max"]), int(d["sumsq"])), (0, 0, 0, 0, 0))


class PadMutants(unittest.TestCase):
    def red(self, old, new):
        src = HDR.read_text(encoding="utf-8")
        self.assertIn(old, src, "mutation anchor moved; update the test")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        h = Path(tmp.name) / "OTTimingStats.h"
        h.write_text(src.replace(old, new, 1), encoding="utf-8")
        r = subprocess.run([sys.executable, str(Path(__file__)), "Pad"],
                           env=dict(os.environ, OTGW_OT_TIMING_H=str(h)), capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0, "mutant survived: " + new)

    def test_boundary_edges_counted(self):
        self.red("if (halfBits & 1U) {                                    // an edge in the middle of a bit", "if (true) {")

    def test_wrong_parity(self):
        self.red("if (halfBits & 1U) {                                    // an edge in the middle of a bit", "if ((halfBits & 1U) == 0U) {")

    def test_long_level_accepted(self):
        self.red("if (k < 1U || k > 2U) { ok = false; break; }", "if (k < 1U) { ok = false; break; }")

    def test_skipped_mid_edge_accepted(self):
        self.red("if ((halfBits & 1U) == 0U && k == 2U) { ok = false; break; }", "")

    def test_short_frame_accepted(self):
        self.red("if (ok && mids != OT_PAD_FRAME_BITS) ok = false;", "")

    def test_window_upper_edge(self):
        self.red("if (ticks > OT_PAD_WIN_HI_US * OT_PAD_TICKS_PER_US) { s.above++; return; }",
                 "if (ticks >= OT_PAD_WIN_HI_US * OT_PAD_TICKS_PER_US) { s.above++; return; }")

    def test_window_lower_edge(self):
        self.red("if (ticks < OT_PAD_WIN_LO_US * OT_PAD_TICKS_PER_US) { s.below++; return; }",
                 "if (ticks <= OT_PAD_WIN_LO_US * OT_PAD_TICKS_PER_US) { s.below++; return; }")

    def test_bin_width(self):
        self.red("/ (OT_PAD_BIN_US * OT_PAD_TICKS_PER_US);", "/ (OT_PAD_BIN_US * OT_PAD_TICKS_PER_US + 1U);")

    def test_unsigned_deviation(self):
        self.red("const int64_t dev = (int64_t)ticks - (int64_t)OT_PAD_NOMINAL_TICKS;",
                 "const int64_t dev = (int64_t)(uint32_t)(ticks - OT_PAD_NOMINAL_TICKS);")

    def test_variance_without_the_mean(self):
        self.red("double var = (double)s.sumSqDev / n - m * m;", "double var = (double)s.sumSqDev / n;")

    def test_unpack_keeps_the_level_bit(self):
        self.red("const uint16_t d0 = (uint16_t)(symWords[i] & 0x7FFFU);", "const uint16_t d0 = (uint16_t)(symWords[i] & 0xFFFFU);")

    def test_unpack_reads_past_the_end_mark(self):
        self.red("if (d1 == 0 || n >= maxDur) break;", "if (n >= maxDur) break;")

    def test_bad_frame_still_recorded(self):
        self.red("if (!ok) { s.badFrames++; return false; }", "if (!ok) { s.badFrames++; }")


if __name__ == "__main__":
    unittest.main()
