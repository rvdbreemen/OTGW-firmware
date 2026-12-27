#!/usr/bin/env python3
"""TASK-3774 (ADR-378): as master about one frame per second, as the PIC, and every value still in time.

Before: a frame every 100 ms, MsgID 0 every 800 ms, the whole table every 60 s. Now the gap is 1000 ms and the entries share those turns:
MsgID 0 fills a turn in which nothing is due, a changed master status bit takes the next turn, queued commands and the table take turns, the gap is
500 ms during SAT's start-up flood, and after a boot every ID is asked once before an unknown one is asked again.

REAL code: scheduleMasterRequest(), its constants, the whole table otSchedule[], the command ring and the Unknown-DataID counters, with the harness of
tests/test_otd_offline_retry.py. FAKE: time (steps of 10 ms, the timer of the scheduler), the bus, a boiler that answers after 100 ms and
knows either every ID or the 25 of a normal boiler (16 of them are in the table as a read). Not covered: a real boiler and the loop delays (bench).
Old-vs-fix: OTGW_OTD_INO=<older OTDirect.ino>. Run: python tests/test_otd_slow_sending_3774.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402
import test_otd_mode_switch_queue_reset as msq  # noqa: E402
import test_otd_offline_retry as ofr  # noqa: E402

MAIN = r"""
static const uint8_t KNOWN[] = { 0, 1, 2, 3, 5, 6, 9, 14, 15, 16, 17, 18, 24, 25, 26, 27, 28, 48, 49, 56, 57, 115, 116, 120, 124 };   // 16 of these are reads of our table
static bool g_all = true, g_no5 = false, g_firstRoundBroken = false;
static uint32_t g_late = 0, g_loop = 0, g_turns = 0, g_maxTurns = 0, g_before25 = 0, g_two25 = 0;   // late stamp, loop delay, turns between two status frames, time over two reads of 25
static uint32_t g_last[256], g_gap[256], g_count[256], g_asked[256], g_reqAt = 0, g_lastStart = 0, g_maxStart = 0, g_frames = 0, g_goneAt = 0;
static unsigned g_req = 0;
static bool known(uint8_t id) { if (g_no5 && id == 5) return false; if (g_all) return true; for (uint8_t k : KNOWN) if (k == id) return true; return false; }
static bool active(const OTScheduleEntry& e) { return !e.disabled && (!e.isWrite || e.valueSet); }
static void answer(uint8_t id) {   // as otdNoteBoilerAnswer(): three times Unknown-DataID takes the entry out
  if (known(id)) return;
  incUnknownCount(id);
  if (getUnknownCount(id) >= 3) for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) if (otSchedule[i].msgId == id && !otSchedule[i].isWrite) { otSchedule[i].disabled = true; g_goneAt = g_now; }
}
static void clearCounts() { for (int i = 0; i < 256; i++) { g_count[i] = 0; g_gap[i] = 0; g_last[i] = g_now; } g_maxStart = 0; g_frames = 0; g_lastStart = 0; g_turns = g_maxTurns = g_before25 = g_two25 = 0; }
// one step of 10 ms; returns the MsgID of the frame that started, or -1
static int step() {
  int id = -1;
  if (otMasterRequestActive) { if (g_now - g_reqAt >= 100) { otMasterRequestActive = false; otdLastConvEndMs = g_now; answer((uint8_t)g_req); } }
  else if (g_now >= otdLastConvEndMs + 50) {
    g_sent = 0; scheduleMasterRequest();
    if (g_sent) {
      id = (int)((g_sentFrames[0] >> 16) & 0xFF); g_req = (unsigned)id; g_reqAt = g_now; otLastAnySendMs = g_now + g_late; g_frames++;
      g_turns++; if (id == 0) { if (g_turns > g_maxTurns) g_maxTurns = g_turns; g_turns = 0; }
      if (id == 25) { if (g_before25 && g_now - g_before25 > g_two25) g_two25 = g_now - g_before25; g_before25 = g_last[25]; }
      if (g_lastStart && g_now - g_lastStart > g_maxStart) g_maxStart = g_now - g_lastStart;
      g_lastStart = g_now;
      if (g_now - g_last[id] > g_gap[id]) g_gap[id] = g_now - g_last[id];
      g_last[id] = g_now; g_count[id]++;
      if (++g_asked[id] == 2 && !known((uint8_t)id))   // an unknown ID is asked again only after every read was asked once
        for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) if (!otSchedule[i].isWrite && !g_asked[otSchedule[i].msgId]) g_firstRoundBroken = true;
    }
  }
  static uint32_t rnd = 1; rnd = rnd * 1103515245u + 12345u;
  g_now += 10 + (g_loop && (rnd >> 16) % 8 == 0 ? (rnd >> 20) % g_loop : 0);   // now and then the loop comes late
  return id;
}
static void runFor(uint32_t ms) { for (const uint32_t end = g_now + ms; g_now < end;) step(); for (int i = 0; i < 256; i++) if (g_now - g_last[i] > g_gap[i]) g_gap[i] = g_now - g_last[i]; }
static void report() {
  uint32_t least = 0xFFFFFFFF, act = 0, g60 = 0, slow = 0;
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) if (active(otSchedule[i])) { act++; if (g_count[otSchedule[i].msgId] < least) least = g_count[otSchedule[i].msgId];
    uint32_t& group = otSchedule[i].intervalMs() == 60000 ? g60 : slow;
    if (otSchedule[i].intervalMs() >= 60000 && g_gap[otSchedule[i].msgId] > group) group = g_gap[otSchedule[i].msgId]; }
  printf("frames=%u maxstart=%u gap0=%u gap25=%u gap28=%u gap17=%u gap1=%u least=%u active=%u gone=%u early=%d turns0=%u two25=%u gap18=%u gap60s=%u gapslow=%u\n", (unsigned)g_frames, (unsigned)g_maxStart, (unsigned)g_gap[0],
         (unsigned)g_gap[25], (unsigned)g_gap[28], (unsigned)g_gap[17], (unsigned)g_gap[1], (unsigned)least, (unsigned)act, (unsigned)g_goneAt, g_firstRoundBroken ? 1 : 0, (unsigned)g_maxTurns, (unsigned)g_two25, (unsigned)g_gap[18], (unsigned)g60, (unsigned)slow);
}
// GW=L, or a simulation that holds every frame back: the scheduler every 10 ms for ten minutes, with the REAL branch of
// sendMasterRequestAsync(); nothing here stamps the send for it
static int realBranch(bool simulation) {
  g_realBranch = true; g_simulation = simulation; otCurrentMode = simulation ? OTD_MODE_MASTER : OTD_MODE_LOOPBACK; clearCounts();
  uint32_t frames = 0, last = g_now, longest = 0;
  for (const uint32_t end = g_now + 600000; g_now < end; g_now += 10) {
    const uint32_t before = g_loopFrames; scheduleMasterRequest();
    if (g_loopFrames == before) continue;
    frames += g_loopFrames - before; if (g_now - last > longest) longest = g_now - last;
    last = g_now; if (g_loopId == 25) g_count[25]++;
  }
  printf("frames=%u longest=%u flow=%u\n", (unsigned)frames, (unsigned)longest, (unsigned)g_count[25]);
  return 0;
}
// argv: <case> <boiler: all | normal> <MI> [<ms that the stamp of a send is late> <largest loop delay in ms>]
int main(int argc, char** argv) {
  if (argc > 5) { g_late = (uint32_t)atoi(argv[4]); g_loop = (uint32_t)atoi(argv[5]); }
  const char what = argv[1][0]; g_all = argv[2][0] == 'a';
  settings.otd.iMsgInterval = (uint16_t)atoi(argv[3]); otMinIntervalMs = settings.otd.iMsgInterval;
  otCurrentMode = OTD_MODE_MASTER; state.otBus.bOnline = true;
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) if (otSchedule[i].isWrite && (g_all || otSchedule[i].msgId == 1 || otSchedule[i].msgId == 14)) otSchedule[i].valueSet = true;
  g_now = 5000; clearCounts();
  if (what == 'L' || what == 'S') return realBranch(what == 'S');
  if (what == 'b') { runFor(1200000); report(); return 0; }            // boot: the first 20 minutes
  if (what == 'i') { g_no5 = true; otCmdEnqueue(5UL << 16); }          // a fault right after the boot: the read of MsgID 5 (otdFaultEdge()), on a boiler that does not know it
  if (what == 'u') { g_refuse = true; for (const uint32_t end = g_now + 3600000; g_now < end;) step(); g_refuse = false; }   // refused from the boot on
  else runFor(what == 'w' ? 150000 : 1200000);
  clearCounts();
  if (what == 's') runFor(1800000);                                     // steady: half an hour after that
  if (what == 'y') { g_refuse = true; for (const uint32_t end = g_now + 3600000; g_now < end;) step(); g_refuse = false; }   // SAT simulation: every send is refused for an hour
  if (what == 'a' || what == 'x') g_now += 3600000;                     // an hour in which the scheduler was not called, as in monitor mode
  if (what == 'x' || what == 'z' || what == 'w') {                                                    // and then the REAL loop of resetTransientState()
@RESET@
  }
  if (what == 'o') { state.otBus.bOnline = false; runFor(1800000); state.otBus.bOnline = true; }   // half an hour without a boiler
  if (what != 's' && what != 'q' && what != 'l' && what != 'k' && what != 'c' && what != 'f' && what != 'r') { clearCounts(); runFor(1800000); }
  if (what == 'q' || what == 'l') for (uint32_t t = 0; t < (what == 'l' ? 21600000 : 1800000); t += 10) {         // a command always waits
    if (otCmdQueueEmpty()) otCmdEnqueue(0x10000000UL | (200UL << 16));
    step();
  }
  if (what == 'k') {                                                    // the same queue, until every entry had a turn
    const uint32_t t0 = g_now; uint32_t least = 0;
    while (!least && g_now - t0 < 6UL * 3600000UL) {
      if (otCmdQueueEmpty()) otCmdEnqueue(0x10000000UL | (200UL << 16));
      step(); least = 1;
      for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) if (active(otSchedule[i]) && !g_count[otSchedule[i].msgId]) least = 0;
    }
    printf("everyone=%u ", (unsigned)(g_now - t0));
  }
  if (what == 'c') {                                                    // the status changes while ten commands wait
    const char* const name[3] = {"heating", "hotwater", "cooling"};       // the bits 0, 1 and 2 of the master status
    for (int bit = 0; bit < 3; bit++) {
    uint32_t worst = 0;
    for (int k = 0; k < 50; k++) {
      runFor(20000 + 130 * k);
      for (uint32_t i = 0; i < 10; i++) otCmdEnqueue(0x10000000UL | ((200UL + i) << 16));
      for (int n = k % 3; n; ) if (step() >= 0) n--;
      g_status ^= 0x0100U << bit;
      const uint32_t t0 = g_now; while (step() != 0) {}
      if (g_now - t0 > worst) worst = g_now - t0;
      while (!otCmdQueueEmpty()) step();
    }
    printf("%s=%u ", name[bit], (unsigned)worst);
    }
  }
  if (what == 'f') {                                                    // SAT's flood: CS= at t = 0, 2, 4 ... and PM=25 at t = 1, 3, 5 ...
    uint32_t cs = 0, pm = 0, csAt = 0, pmAt = 0; clearCounts(); g_flood = true;
    for (uint32_t t = 0; t < 20000; t += 10) {
      if (t % 2000 == 0) { otCmdEnqueue(0x10000000UL | (201UL << 16) | (t / 2000)); csAt = g_now; }
      if (t % 2000 == 1000) { for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) if (otSchedule[i].msgId == 25) { @PM@ } pmAt = g_now; }
      const int id = step();
      if (id == 201 && g_now - csAt > cs) cs = g_now - csAt;
      if (id == 25 && pmAt && g_now - pmAt > pm) { pm = g_now - pmAt; } if (id == 25) pmAt = 0;
    }
    printf("cs=%u pm=%u ", (unsigned)cs, (unsigned)pm);
  }
  if (what == 'r') {                                                    // 15 different commands at once: the queue holds 11
    uint32_t refused = 0, sent = 0; clearCounts();
    for (uint32_t i = 0; i < 15; i++) if (!otCmdEnqueue(0x10000000UL | ((200UL + i) << 16))) refused++;
    const uint32_t t0 = g_now;
    while (!otCmdQueueEmpty() && g_now - t0 < 120000) step();
    for (int i = 200; i < 215; i++) sent += g_count[i];
    printf("refused=%u sent=%u empty=%u ", (unsigned)refused, (unsigned)sent, (unsigned)(g_now - t0));
  }
  for (int i = 0; i < 256; i++) if (g_now - g_last[i] > g_gap[i]) g_gap[i] = g_now - g_last[i];
  report();
  return 0;
}
"""


def build_source():
    full = ofr.build_source()
    src = ofr.OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    def swap(old, new):
        nonlocal full
        assert full.count(old) == 1, "scheduler harness changed: " + old[:70]
        full = full.replace(old, new)

    a = src.index("struct OTScheduleEntry {")
    table = src[a:src.index("\n", src.index("static constexpr uint8_t OT_SCHEDULE_SIZE", a)) + 1]
    a = src.index("static uint8_t otUnknownCounters[32]")
    counters = src[a:src.index("\n}\n", src.index("static void clearUnknownCount(uint8_t msgId)", a)) + 3]
    consts = "\n".join(re.findall(r"^static constexpr uint32_t OT_(?!VENT|OFFLINE)\w+_(?:GAP|INTERVAL|FIRST|RETRY)_MS .*$", src, re.M))
    # the constants, the table and the counters of the firmware in the place of the small stand-ins
    full = re.sub(r"static constexpr uint32_t OT_(?:STATUS|TEMP|WRITE|MID|READ)_INTERVAL_MS\s*=\s*\d+;\n?", "", full)
    full = re.sub(r"static constexpr uint32_t OT_SLOW_INTERVAL_MS = \d+;.*\n", "", full)
    full = re.sub(r"static constexpr uint32_t OT_FRAME_GAP_MS = .*\n", "", full)
    s0 = full.index("struct OTScheduleEntry {")
    full = full[:s0] + consts + "\n" + table + full[full.index("struct OTFrameOverride {"):]
    swap("static constexpr uint8_t OT_SCHEDULE_SIZE = 4;\n", "")
    swap("static OTScheduleEntry otSchedule[OT_SCHEDULE_SIZE];\n", "")
    swap("static uint8_t otUnknownCounters[32];\n", counters)
    swap("static uint8_t g_unknown[256];\nstatic uint8_t getUnknownCount(uint8_t id) { return g_unknown[id]; }\n", "")
    swap("static unsigned long buildStatusRequest() { return 0x00000300UL; }", "static uint32_t g_status = 0x0100;\nstatic unsigned long buildStatusRequest() { return g_status; }")
    head = "static bool sendMasterRequestAsync(unsigned long request, OTDirectRequestOrigin) {\n"
    # GW=L and the simulation: the branches of the firmware itself, their helpers are stand-ins
    branch = msq.cut_braced(src, "if (IS_LOOPBACK_MODE()) {\n    bridgeSentRequest(")
    held = msq.cut_braced(src[src.index("static bool sendMasterRequestAsync(unsigned long request, OTDirectRequestOrigin origin) {"):], "{\n    char otCmd[24];")
    real = ("static bool g_realBranch = false, g_simulation = false; static uint32_t g_loopFrames = 0; static uint8_t g_loopId = 0;\n"
            "#ifndef IS_LOOPBACK_MODE\n#define IS_LOOPBACK_MODE() (otCurrentMode == OTD_MODE_LOOPBACK)\n#endif\n"
            "#ifndef snprintf_P\n#define snprintf_P snprintf\n#endif\n"
            "static bool satSimulationBlocksBusTx(const char* cmd, const char*) { if (g_simulation) { g_loopFrames++; g_loopId = (uint8_t)atoi(cmd + 4); } return g_simulation; }\n"
            "static bool sendRealBranch(unsigned long request, OTDirectRequestOrigin origin) {\n"
            "  auto bridgeSentRequest = [](unsigned long r, OTDirectRequestOrigin) { g_loopFrames++; g_loopId = (uint8_t)(r >> 16); };\n"
            "  auto simulateLoopbackResponse = [](unsigned long r) { return r; }; auto bridgeFrameToParser = [](char, unsigned long) {};\n"
            "  auto otBoilerCacheStore = [](unsigned long) {}; auto otdNoteMsgId3Source = [](unsigned long, bool) {};\n"
            "  auto replyToThermostat = [](OTDirectRequestOrigin, unsigned long, unsigned long) {};\n  " + branch + "\n  " + held + "\n  return false;\n}\n")
    swap(head, real + "static bool g_refuse = false;\n" + head + "  if (g_refuse) return false;\n  if (g_realBranch) return sendRealBranch(request, OT_DIRECT_ORIGIN_GATEWAY);\n")
    enqueue = msq.cut_braced(src, "static bool otCmdEnqueue(uint32_t frame)")
    a = src.index("  // Force all schedule entries to poll immediately on next cycle\n")
    b = src.index("  // Clear all schedule disable flags (re-enable all MsgIDs)\n", a)
    c = src.index("  memset(otUnknownCounters, 0, sizeof(otUnknownCounters));\n", a)
    assert c < b, "the reset clears the counters of the unknown IDs"
    reset = src[a:src.index("\n  }\n", a) + 5] + src[c:src.index("\n  }\n", b) + 5]   # the marks, the counters and the disabled flags
    pm = re.findall(r"^ +(otSchedule\[i\]\.lastSentMs = .*;)", src[src.index("else if (cmd0 == 'P' && cmd1 == 'M') {"):], re.M)[0]   # what PM= itself does
    return "#include <cstdlib>\n" + full.replace(ofr.MAIN, enqueue + "\n" + MAIN.replace("@PM@", pm).replace("@RESET@", reset))


# SAT hands the boiler back when the last good MsgID 25 is this old. two25 is the longest time over two reads: the age of the value when one answer is lost.
_SAT = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "SATcontrol.ino").read_text(encoding="utf-8")
SAT_FLOW_VALID_MS = int(re.search(r"^static const uint32_t SAT_FLOW_VALID_MS\s*=\s*(\d+)UL;", _SAT, re.M).group(1))
SAT_LIMIT = "SAT hands back after SAT_FLOW_VALID_MS without MsgID 25, also when one answer is lost"
# The table of ADR-378, longest time in seconds: the first 20 minutes (or the time after a pause or a reset), and after that. It guards against getting worse.
COLUMNS = ("gap0", "gap25", "gap28", "gap17", "gap1", "gap18", "gap60s", "gapslow")
TABLE = {("first", "normal"): (3, 15, 22, 23, 21, 44, 85, 604), ("first", "all"): (3, 21, 29, 29, 29, 58, 113, 851),
         ("after", "normal"): (3, 12, 17, 17, 18, 33, 63, 605), ("after", "all"): (3, 17, 24, 24, 24, 48, 95, 860)}


class SlowSending(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="otd_slow_")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cpp = Path(cls.tmp) / "t.cpp"
        cpp.write_text(build_source(), encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp) / ("t.exe" if os.name == "nt" else "t"))
        if not cls.exe:
            raise unittest.SkipTest("no host C++ compiler")

    def go(self, case, boiler="normal", mi=1000, late=0, loop=0):
        out = subprocess.run([str(self.exe), case, boiler, str(mi), str(late), str(loop)], capture_output=True, text=True, check=True, timeout=120).stdout.strip()
        print(f"{case} {boiler} MI={mi} late={late} loop={loop}: {out}", file=sys.stderr)
        return {k: int(v) for k, v in (x.split("=") for x in out.split())}

    def in_time(self, r, period, boiler, columns=COLUMNS):
        self.assertLess(r["two25"], SAT_FLOW_VALID_MS, SAT_LIMIT)
        slower = {c: (r[c] / 1000, limit) for c, limit in zip(COLUMNS, TABLE[period, boiler]) if c in columns and r[c] > limit * 1000}
        self.assertEqual(slower, {}, "slower than the table of ADR-378: value: (measured, table) in seconds")

    def test_about_one_frame_per_second_and_never_longer_than_the_spec_allows(self):
        for boiler in ("all", "normal"):
            with self.subTest(boiler=boiler):
                r = self.go("steady", boiler)
                self.assertLessEqual(r["maxstart"], 1150, "spec v4.2 :1101")
                self.assertGreaterEqual(r["frames"], 1700)
                self.assertLessEqual(r["frames"], 1810, "half an hour is 1800 s")

    def test_the_loopback_mode_has_the_same_pace(self):
        # GW=L answers itself at once. Without its own stamp of the send every call of the scheduler sent a frame: 100 per second
        r = self.go("L")
        self.assertTrue(570 <= r["frames"] <= 600, r)
        self.assertLessEqual(r["longest"], 1150, r)
        self.assertGreaterEqual(r["flow"], 40, r)

    def test_a_simulation_that_holds_the_frames_back_is_asked_once_per_second(self):
        # SAT simulation or replay: the frame that is held back was tried again at every call, 100 times per second, each with a trace line
        r = self.go("S")
        self.assertTrue(570 <= r["frames"] <= 600, r)
        self.assertLessEqual(r["longest"], 1150, r)

    def test_the_values_that_sat_needs_come_in_time(self):
        for boiler in ("all", "normal"):
            with self.subTest(boiler=boiler):
                r = self.go("steady", boiler)
                self.in_time(r, "after", boiler)
                self.assertGreaterEqual(r["least"], 1, "every entry in use gets its turn")

    def test_the_status_is_never_more_than_three_turns_away(self):
        # A send is stamped a few ms after the time that the scheduler took, and the loop can come late; both may not cost a fourth turn.
        for case in ("steady", "boot"):
            for boiler in ("all", "normal"):
                for late, loop in ((0, 0), (3, 0), (7, 140)):
                    with self.subTest(case=case, boiler=boiler, late=late, loop=loop):
                        r = self.go(case, boiler, 1000, late, loop)
                        self.assertLessEqual(r["turns0"], 3)
                        self.assertLessEqual(r["gap0"], 3 * 1150)
                        # 1150 ms, or 1155 ms when the loop is late (TASK-3774 criterion 2). 1155 ms belongs to this made-up delay of 140 ms.
                        self.assertLessEqual(r["maxstart"], 1155 if loop else 1150)
                        self.assertLess(r["two25"], SAT_FLOW_VALID_MS, SAT_LIMIT)

    def test_with_a_queue_that_is_never_empty_every_value_still_gets_a_turn(self):
        for boiler in ("all", "normal"):
            with self.subTest(boiler=boiler):
                r = self.go("k-until-all", boiler)
                self.assertGreaterEqual(r["least"], 1)
                self.assertLessEqual(r["turns0"], 4)

    def test_known_exception_a_lost_flow_temperature_with_a_queue_that_is_never_empty(self):
        # KNOWN EXCEPTION of ADR-378, not a pass of the 60 s: a queue that is never empty, a boiler that knows every ID and one lost answer to MsgID 25.
        # 88 s, and 66 s without the 3 s rule. SAT then hands the boiler back (CS=0, CH=1, MM=T) and its PID starts again from zero.
        # The figures are written down so that a change is noticed; they are no requirement.
        r = self.go("queue", "all")
        print(f"KNOWN EXCEPTION: MsgID 25 with one lost answer {r['two25'] / 1000:.0f} s, SAT hands back after 60 s", file=sys.stderr)
        self.assertEqual((r["gap25"], r["two25"]), (44000, 88000), "the figures in ADR-378 changed: tell the maintainer, then update both")
        for boiler in ("all", "normal"):
            self.go("long-queue", boiler)   # six hours, printed only

    def test_after_a_boot_every_id_is_asked_before_an_unknown_one_is_asked_again(self):
        self.in_time(self.go("boot", "all"), "first", "all")
        r = self.go("boot")
        self.assertEqual(r["early"], 0)
        self.in_time(r, "first", "normal")
        self.assertLessEqual(r["gone"], 1000000, "the IDs that this boiler does not know are out of the table")
        self.assertEqual(r["active"], 18, "16 reads and the two writes with a value")

    def test_after_a_time_without_turns_the_status_and_the_flow_temperature_come_first(self):
        # away = the scheduler was not called for an hour, offline = no boiler for half an hour, x = a reset
        # y = sends refused for an hour (SAT simulation), u = the same from the boot on, z = a reset without a pause, w = a reset 150 s after the boot,
        # i = a boiler fault right after the boot: MsgID 5 counts as unknown before its first turn in the schedule
        for case in ("away", "offline", "x-reset", "y-refused", "u-refused", "z-reset", "w-reset", "id-counted-early"):
            for boiler in ("all", "normal"):
                with self.subTest(case=case, boiler=boiler):
                    r = self.go(case, boiler)
                    self.assertLessEqual(r["maxstart"], 1150)
                    # the slow group is not checked here: it was due for all of the pause, so it comes later than in the table
                    self.in_time(r, "first", boiler, COLUMNS[:-1])
                    self.assertGreaterEqual(r["least"], 1, "every entry in use gets its turn")
                    self.assertEqual(r["active"], (104 if boiler == "all" else 18) - (case[0] == "i"), "the IDs that this boiler does not know are out of the table")

    def test_a_changed_status_bit_goes_out_within_two_seconds_with_a_full_queue(self):
        # one waiting command goes first, then the status; 50 changes of each bit
        r = self.go("change")
        for bit in ("heating", "hotwater", "cooling"):
            with self.subTest(bit=bit):
                self.assertLessEqual(r[bit], 2000)

    def test_commands_and_the_table_take_turns(self):
        for boiler in ("all", "normal"):
            with self.subTest(boiler=boiler):
                r = self.go("queue", boiler)
                self.assertLessEqual(r["gap0"], 4000, "3 s, and one turn for a command")
                self.assertLess(r["gap25"], SAT_FLOW_VALID_MS, SAT_LIMIT)   # with a lost answer: the known exception below
                if boiler == "normal":   # with 104 values and half of the turns a slow one can wait longer than this half hour
                    self.assertGreaterEqual(r["least"], 1)

    def test_the_start_up_flood_of_sat_goes_out_and_the_status_with_it(self):
        for boiler in ("all", "normal"):
            with self.subTest(boiler=boiler):
                r = self.go("flood", boiler)
                if boiler == "all":   # a normal boiler has less to ask: 10 x CS=, 10 x PM=25 and the status every 2 s, so some turns stay empty
                    self.assertGreaterEqual(r["frames"], 38, "20 s at 500 ms")
                self.assertLessEqual(r["maxstart"], 1150)
                self.assertLessEqual(r["cs"], 1150)
                self.assertLessEqual(r["pm"], 1150)
                self.assertLessEqual(r["gap0"], 4000, "SAT sees the flame through MsgID 0")

    def test_more_commands_than_the_queue_holds_are_refused_and_the_others_all_go_out(self):
        # At one frame per second the queue empties about seven times slower than at MI=100, so a burst fills it sooner. The size is unchanged.
        for boiler in ("all", "normal"):
            with self.subTest(boiler=boiler):
                r = self.go("refused", boiler)
                self.assertEqual(r["refused"], 4, "15 commands, the queue holds 11")
                self.assertEqual(r["sent"], 11, "what was accepted goes out, once")
                self.assertLessEqual(r["empty"], 24000, "every second turn at the most is for the table")

    def test_a_shorter_mi_sends_faster_and_a_longer_one_works_as_1000(self):
        self.assertGreaterEqual(self.go("steady", "all", 100)["frames"], 2500)
        r = self.go("steady", "all", 1275)
        self.assertLessEqual(r["maxstart"], 1150)


if __name__ == "__main__":
    unittest.main(verbosity=2)
