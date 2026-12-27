#!/usr/bin/env python3
"""TASK-3779 (ADR-383, amended by ADR-422): on OT-Direct in gateway mode the gateway also reads MsgID 25, the flow temperature, in a supported thermostat slot.

SAT needs the flow temperature: without a valid one for 60 s it hands the boiler back. A thermostat that never asks MsgID 25 and asks only
values the boiler supports leaves no free slot, so SAT never regulated there. Now the slot of ADR-224 (MsgID 28) carries 25 as well, first.

REAL code: the slot block of OTDirect.ino, with otdFlowReadHasNoSlot(), through the harness of tests/test_otd_gateway_alt_slots.py. FAKE: the
bus, a thermostat that sends one frame per second, a boiler that stamps the feeds of SAT as processOT() does. Not covered: SAT itself (its
hand-back is only the flag bActive here; that SAT resumes on a fresh flow temperature is in tests/test_sat_flow_missing_handback_3036.py),
the bus timing and how a real thermostat takes an answer of up to 30 s old.
Old-vs-fix: OTGW_OTD_INO=<older OTDirect.ino>. Run: python tests/test_otd_flow_temp_slot_3779.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402
import test_otd_gateway_alt_slots as h  # noqa: E402

MAIN = r"""
static void start(bool active) {
  resetAll();
  state.otBus.feedTboiler.sampleMs = state.otBus.feedTret.sampleMs = 0;
  g_satEnabled = true; state.sat.bActive = active; settings.sat.bSimulation = false;
  state.otBus.feedTboiler = state.otBus.feedTret = SatBoilerFeed();
  g_ret28Unsupported = g_flow25Unsupported = false; g_invalidFrom = 0;
  memset(g_noValue, 0, sizeof(g_noValue));
  g_upBefore = 60;   // the gateway is up for a minute already, so a thermostat that never asked MsgID 25 counts as one that does not
  otdRetCandidateId = 0; otdRetCandidateMs = 0; otdRetLastSlotMs = 0;
#ifdef HAS_FLOW
  otdFlowLastSlotMs = 0;
#endif
#ifdef HAS_ROW
  otdFlowUnknownRow = 0;
#endif
}
static void no28() { g_ret28Unsupported = true; for (int i = 0; i < 3; i++) incUnknownCount(28); }   // three times Unknown-DataID before the scene
// a thermostat that never asks 25 or 28; one read of MsgID 17 every `every` frames (seconds), for the rest status and setpoint
static void stream(int every) {
  g_stream.clear(); g_stream.push_back(frameOf(0, 17, 0));
  for (int i = 1; i < every; i++) g_stream.push_back(i % 2 ? frameOf(0, 0, 0x0200) : frameOf(1, 1, 0x2800));
}
static long gapOf(unsigned id, long end) {   // the longest time without a read of id, from the first one to the end
  long last = -1, gap = 0;
  for (size_t i = 0; i < otMaster.sent.size(); i++) if (idOf(otMaster.sent[i]) == id) {
    const long at = (long)otMaster.sentAt[i];
    if (last >= 0 && at - last > gap) gap = at - last;
    last = at;
  }
  if (last >= 0 && end - last > gap) gap = end - last;
  return gap;
}
static void report(const char* name, const Run& r) {
  int n25 = 0, n28 = 0, first = 0, cached = 0, bad = 0;
  for (unsigned long q : otMaster.sent) { if (idOf(q) == 25) n25++; if (idOf(q) == 28) n28++; if (!first && (idOf(q) == 25 || idOf(q) == 28)) first = idOf(q); }
  for (size_t i = 1; i < g_log.size(); i++) {
    if (g_log[i].prefix != 'A' || g_log[i - 1].prefix != 'T' || typeOf(g_log[i].frame) != 4) continue;
    const unsigned long t = g_log[i - 1].frame, a = g_log[i].frame;
    cached++;
    if (typeOf(t) != 0 || idOf(t) != idOf(a) || idOf(t) != 17 || (a & 0xFFFF) != 0x1000 + 17 || OpenTherm::parity(a)) bad++;
  }
  uint32_t seq = 2166136261u;   // every frame to the boiler and every answer to the thermostat, in order
  for (const auto& e : g_log) if (e.prefix == 'R' || e.prefix == 'A' || e.prefix == 'T') { seq = (seq ^ (uint8_t)e.prefix) * 16777619u; for (int b = 0; b < 32; b += 8) seq = (seq ^ ((e.frame >> b) & 0xFF)) * 16777619u; }
  for (unsigned long f : otMaster.sent) for (int b = 0; b < 32; b += 8) seq = (seq ^ ((f >> b) & 0xFF)) * 16777619u;
  printf("%s tframes=%d bframes=%d replies=%d n25=%d n28=%d first=%d gap25=%ld gap28=%ld cached=%d bad=%d seq=%lu\n", name, r.tframes, r.bframes, (int)otSlave.sent.size(),
         n25, n28, first, gapOf(25, (long)g_now), gapOf(28, (long)g_now), cached, bad, (unsigned long)seq);
}
#ifndef HAS_FLOW
static bool otdFlowReadHasNoSlot() { return false; }
#endif
#ifndef HAS_ROW
static uint8_t otdFlowUnknownRow = 0;
#endif
// no read that repeats: status, control setpoint, room setpoint; then the thermostat reads MsgID 17 every 3 s after all
static void noSlotScene() {
  start(false); g_stream = { frameOf(0, 0, 0x0200), frameOf(1, 1, 0x2800), frameOf(1, 16, 0x1400) };
  simulate(true, 100000); const int at100 = otdFlowReadHasNoSlot();
  simulate(true, 60000); const int at160 = otdFlowReadHasNoSlot();
  g_flow25Unsupported = true; const int marked = otdFlowReadHasNoSlot(); g_flow25Unsupported = false;
  otdFlowUnknownRow = 3; const int unsupported = otdFlowReadHasNoSlot(); otdFlowUnknownRow = 0;
  state.otd.bThermostatConnected = false; const int alone = otdFlowReadHasNoSlot(); state.otd.bThermostatConnected = true;
  stream(3); simulate(true, 20000); const int reads = otdFlowReadHasNoSlot();
  start(false); g_satEnabled = false; g_stream = { frameOf(0, 0, 0x0200), frameOf(1, 1, 0x2800), frameOf(0, 25, 0) };   // no read of our own: only the thermostat asks 25
  simulate(true, 160000);
  printf("noslot at100=%d at160=%d marked=%d unsupported=%d alone=%d reads=%d asks25=%d\n", at100, at160, marked, unsupported, alone, reads, (int)otdFlowReadHasNoSlot());
}
// ---- ADR-422. The thermostats of stream() never ask 25 or 28, so every read of 25 or 28 on the boiler's side is one of the gateway.
static Run then(const Run& a, Run b) { b.tframes += a.tframes; return b; }   // simulate() counts bframes from the start of the scene, tframes from its own start
static int sentOf(unsigned id) { int n = 0; for (unsigned long q : otMaster.sent) if (idOf(q) == id) n++; return n; }
static void every41Scene() {   // the thermostat asks 25 every 41 s, the first time 41 s after the start of the gateway
  start(true); g_upBefore = 0; no28(); g_stream.clear();
  for (int i = 0; i < 40; i++) g_stream.push_back(i % 3 == 0 ? frameOf(0, 17, 0) : i % 3 == 1 ? frameOf(0, 0, 0x0200) : frameOf(1, 1, 0x2800));
  g_stream.push_back(frameOf(0, 25, 0));
  const Run r = simulate(true, 600000); int asks = 0;
  for (const auto& e : g_log) if (e.prefix == 'T' && idOf(e.frame) == 25) asks++;
  printf("every41 asks=%d ", asks); report("n", r);
}
static void firstReadScene() {   // never asked, just started: the time counts from the start
  start(true); g_upBefore = 0; stream(3); simulate(true, 100000); long at = -1;
  for (size_t i = 0; i < otMaster.sent.size() && at < 0; i++) if (idOf(otMaster.sent[i]) == 25) at = (long)otMaster.sentAt[i];
  printf("firstread at=%ld\n", at);
}
static void lostScene(const char* name, int* how, int lost) {   // so many reads of 25 get no answer (g_lost) or an answer without a valid value (g_noValue)
  start(true); stream(3); const Run a = simulate(true, 100000); g_gapOk[25] = 0; how[25] = lost;
  const Run r = then(a, simulate(true, 300000));
  printf("%s oldest=%lu left=%d ", name, (unsigned long)g_gapOk[25], how[25]); report("n", r);
}
static void silentScene(const char* name, int* how) {   // from now on no read of 25 gets a valid value
  start(true); stream(3); const Run a = simulate(true, 100000); how[25] = 100000; const long t0 = (long)g_lastOk[25];
  const Run r = then(a, simulate(true, 300000)); std::vector<long> at; int most = 0;
  for (size_t i = 0; i < otMaster.sent.size(); i++) if (idOf(otMaster.sent[i]) == 25 && (long)otMaster.sentAt[i] > t0) at.push_back((long)otMaster.sentAt[i] - t0);
  for (size_t i = 0; i < otMaster.sent.size(); i++) { int n = 0;   // our own reads in the 30 s that start here
    for (size_t j = i; j < otMaster.sent.size() && otMaster.sentAt[j] - otMaster.sentAt[i] < 30000; j++) if (idOf(otMaster.sent[j]) == 25 || idOf(otMaster.sent[j]) == 28) n++;
    if (n > most) most = n; }
  long later = 1000000; for (size_t i = 3; i < at.size(); i++) if (at[i] - at[i - 1] < later) later = at[i] - at[i - 1];
  printf("%s n=%d r1=%ld r2=%ld r3=%ld later=%ld most=%d ", name, (int)at.size(), at.size() > 0 ? at[0] : -1, at.size() > 1 ? at[1] : -1, at.size() > 2 ? at[2] : -1, later, most); report("n", r);
}
static void unknownScene(const char* name, int first, int second) {   // so many Unknown-DataID answers to 25, a pause, and so many again
  start(true); stream(3); const Run a = simulate(true, 100000); g_refuse[25] = first; const int before = sentOf(25);
  const Run b = then(a, simulate(true, 200000)); g_refuse[25] += second;
  const Run r = then(b, simulate(true, 200000));
  printf("%s reads=%d left=%d usable=%d marked=%d noslot=%d ", name, sentOf(25) - before, g_refuse[25], (int)satFlowUsable(), (int)g_flow25Unsupported, (int)otdFlowReadHasNoSlot()); report("n", r);
}
static void storedMarkScene() {   // the boiler knows 25, but the mark of an earlier day is still stored
  start(true); g_flow25Unsupported = true; stream(3); const Run r = simulate(true, 100000);
  printf("storedmark usable=%d marked=%d ", (int)satFlowUsable(), (int)g_flow25Unsupported); report("n", r);
}
static void indexScene() {   // the thermostat walks through the entries of a MsgID with an index; 17 is the check that this stream does give slots
  int cached = 0, control = 0;
  for (int id : { 11, 13, 89, 91, 93, 94, 95, 106, 108, 17 }) {
    start(true); g_alsoKnows = (uint8_t)id; g_stream.clear();
    for (int i = 1; i <= 4; i++) { g_stream.push_back(frameOf(0, id, (uint16_t)(id == 17 ? 0 : i << 8))); g_stream.push_back(frameOf(0, 0, 0x0200)); }
    simulate(true, 100000);
    for (size_t i = 1; i < g_log.size(); i++) if (g_log[i].prefix == 'A' && g_log[i - 1].prefix == 'T' && idOf(g_log[i].frame) == (unsigned)id) (id == 17 ? control : cached)++;
  }
  printf("index cached=%d control=%d\n", cached, control);
}
static void flagsScene() {   // a thermostat that sends flags of its own in the question, and changes one after 50 s; 17 is the check that this stream does give slots
  for (int id : { 70, 101, 17 }) {
    start(true); g_alsoKnows = (uint8_t)id; g_stream = { frameOf(0, id, 0), frameOf(0, 0, 0x0200) }; simulate(true, 50000);
    if (id != 17) g_stream[0] = frameOf(0, id, 0x0100);
    simulate(true, 50000); int asked = 0, got = 0, changed = 0;
    for (const auto& e : g_log) if (e.prefix == 'T' && idOf(e.frame) == (unsigned)id) asked++;
    for (unsigned long q : otMaster.sent) if (idOf(q) == (unsigned)id) { got++; if (q & 0x0100) changed++; }
    printf("flags%d asked=%d got=%d changed=%d\n", id, asked, got, changed);
  }
}
int main() {
  noSlotScene(); every41Scene(); firstReadScene(); lostScene("lost1", g_lost, 1); lostScene("lost2", g_lost, 2); silentScene("silent", g_lost);
  lostScene("novalue2", g_noValue, 2); silentScene("novalue", g_noValue);
  unknownScene("unknown1", 1, 0); unknownScene("unknown2", 2, 0); unknownScene("unknown2and2", 2, 2); unknownScene("unknown3", 3, 0); storedMarkScene(); indexScene(); flagsScene();
  start(true); stream(3); report("both", simulate(true, 600000));
  start(true); stream(15); report("slow", simulate(true, 600000));
  start(true); stream(40); report("rare", simulate(true, 600000));
  start(false); stream(3); report("handedback", simulate(true, 600000));
  start(false); g_satEnabled = false; stream(3); report("off", simulate(true, 600000));
  start(true); settings.sat.bSimulation = true; stream(3); report("simulation", simulate(true, 600000));
  start(true); g_refuse[25] = 100000; stream(3); report("unsupported", simulate(true, 600000));
  start(true); no28(); stream(3); g_stream.push_back(frameOf(0, 25, 0)); report("asks25", simulate(true, 600000));
  start(true); stream(3); g_stream.push_back(frameOf(0, 127, 0)); report("freeslot", simulate(true, 600000));
  // MsgID 28 is missing here, so its read of ADR-224 takes slots: the frames must be the ones of before the read of 25 existed
  start(true); stream(3); g_stream.push_back(frameOf(0, 25, 0)); g_stream.push_back(frameOf(1, 16, 0x1400)); report("own25", simulate(true, 600000));
  return 0;
}
"""


# name: (anchor in OTDirect.ino, replacement). Each one breaks one rule of ADR-383 or ADR-422; the anchor must occur exactly once.
WRONG = {
    "28_goes_first": ("otdRetSlotTaken(25, otSlaveFrame) || otdRetSlotTaken(28, otSlaveFrame)", "otdRetSlotTaken(28, otSlaveFrame) || otdRetSlotTaken(25, otSlaveFrame)"),
    "one_shared_30_s": ("  const uint32_t last = want == 25 ? otdFlowLastSlotMs : otdRetLastSlotMs;\n",
                        "  const uint32_t last = (int32_t)(otdFlowLastSlotMs - otdRetLastSlotMs) > 0 ? otdFlowLastSlotMs : otdRetLastSlotMs;\n"),
    "stops_at_the_hand_back": ("(want == 28 && !state.sat.bActive)", "!state.sat.bActive"),
    "28_also_at_the_hand_back": ("(want == 28 && !state.sat.bActive)", "false"),
    "also_in_simulation": (" || settings.sat.bSimulation || (want == 28", " || (want == 28"),
    "also_without_sat": ("  if (!satIsEnabled() || settings.sat.bSimulation || (want == 28 && !state.sat.bActive)) return false;\n", ""),
    "asks_an_unsupported_value": ("  if ((want == 25 ? otdFlowUnknownRow : getUnknownCount(want)) >= 3) return false;\n", ""),
    "an_answer_of_any_age": (" || (uint32_t)(now - otdRetCandidateMs) >= OTD_RET_SLOT_INTERVAL_MS) return false;\n", ") return false;\n"),
    "asks_while_the_value_is_fresh": ("  if (satFeedFresh(want == 25 ? state.otBus.feedTboiler : state.otBus.feedTret, now, OTD_RET_SLOT_INTERVAL_MS)) return false;\n", ""),
    "no_time_between_two_tries": ("  return last == 0 || (uint32_t)(now - last) >= (want == 25 && satFlowUsable() ? OTD_FLOW_RETRY_MS : OTD_RET_SLOT_INTERVAL_MS);\n", "  (void)last;\n  return true;\n"),
    "reads_while_the_thermostat_asks": ("  if (want == 25 && otdFlowThermostatAsks(now)) return false;\n", ""),
    "does_not_wait_after_the_start": (" : platformUptimeSeconds() < OTD_FLOW_THERMOSTAT_MS / 1000UL;", " : false;"),
    "waits_30_s_for_the_thermostat": ("OTD_FLOW_THERMOSTAT_MS   = 45000UL", "OTD_FLOW_THERMOSTAT_MS   = 30000UL"),
    "always_30_s_between_two_tries": ("(want == 25 && satFlowUsable() ? OTD_FLOW_RETRY_MS : OTD_RET_SLOT_INTERVAL_MS)", "OTD_RET_SLOT_INTERVAL_MS"),
    "every_10_s_for_good": ("(want == 25 && satFlowUsable() ? ", "(want == 25 ? "),
    "every_10_s_without_a_valid_value": ("(want == 25 && satFlowUsable() ? ", "(want == 25 && (satFlowUsable() || state.otBus.feedTboiler.lastEvent == SatFeedEvent::DataInvalid) ? "),
    "stops_at_the_stored_mark": ("(want == 25 ? otdFlowUnknownRow : getUnknownCount(want)) >= 3", "isBoilerMsgIdUnsupportedRead(want)"),
    "stops_at_the_second_unknown": ("getUnknownCount(want)) >= 3", "getUnknownCount(want)) >= 2"),
    "a_value_does_not_end_the_row": ("otdFlowUnknownRow = !unknownDataId ? 0 : ", "otdFlowUnknownRow = !unknownDataId ? otdFlowUnknownRow : "),
    "an_index_from_memory": ("  switch (id) { case 11: case 13: case 89: case 91: case 93: case 94: case 95: case 106: case 108: return false; }\n", ""),
    "flags_from_memory": (" || id == 70 || id == 101", ""),
    "the_thermostats_own_read_not_counted": ("    if (type == 0 && !otSchedule[i].isWrite) otSchedule[i].lastSentMs = now;\n", ""),
    "no_slot_never_reported": (">= 120000UL;\n  }\n  return false;", ">= 4000000000UL;\n  }\n  return false;"),
    "no_slot_after_an_unknown_data_id": (" || otdFlowUnknownRow >= 3) return false;\n  for", ") return false;\n  for"),
}


# the code of before TASK-3779 in this one respect: MsgID 28 is the only value that takes a slot
WITHOUT_25 = ("otdRetSlotTaken(25, otSlaveFrame) || otdRetSlotTaken(28, otSlaveFrame)", "otdRetSlotTaken(28, otSlaveFrame)")


# The boiler knows MsgID 25 but has no valid value: a Data-Invalid answer, which the library reports as INVALID (OpenTherm.cpp).
NO_VALUE = (
    ("static int g_lost[256], g_refuse[256];", "static int g_noValue[256], g_lost[256], g_refuse[256];"),
    ("  if (type == 0 && g_refuse[id] > 0) {", "  const bool noValue = type == 0 && g_noValue[id] > 0;\n  if (noValue) { g_noValue[id]--; r = frameOf(6, id, 0); }\n  else if (type == 0 && g_refuse[id] > 0) {"),
    ("  otMaster.response = r;\n  otMaster.status = OpenThermResponseStatus::SUCCESS;", "  otMaster.response = r;\n  otMaster.status = noValue ? OpenThermResponseStatus::INVALID : OpenThermResponseStatus::SUCCESS;"),
)


def build_source(wrong=None):
    src = h.OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
    if wrong:
        old, new = WITHOUT_25 if wrong == "without_25" else WRONG[wrong]
        if src.count(old) != 1:
            raise RuntimeError("wrong variant %s: anchor found %d times" % (wrong, src.count(old)))
        src = src.replace(old, new)
    enums, statics, types = h.lib_and_types()
    pre = h.PRE.replace("@LIB_ENUMS@", enums).replace("@LIB_STATICS@", statics).replace("@TYPES@", types)
    boiler = h.MAIN[:h.MAIN.index("int main() {")]
    for old, new in NO_VALUE:
        if boiler.count(old) != 1:
            raise RuntimeError("the boiler of the test: %r found %d times" % (old, boiler.count(old)))
        boiler = boiler.replace(old, new)
    flag = "".join("#define %s 1\n" % f for f, name in (("HAS_FLOW", "otdFlowLastSlotMs"), ("HAS_ROW", "otdFlowUnknownRow")) if name in src)
    return flag + pre + h.slices(src) + boiler + MAIN


def rows_of(tmp, name, wrong=None):
    cpp = Path(tmp) / (name + ".cpp")
    cpp.write_text(build_source(wrong), encoding="utf-8")
    exe = compile_cpp(cpp, cpp.with_suffix(".exe" if os.name == "nt" else ""))
    if not exe:
        raise unittest.SkipTest("no host C++ compiler")
    out = subprocess.run([str(exe)], capture_output=True, text=True, check=True, timeout=300).stdout
    print(name + "\n" + out, file=sys.stderr)
    return {ln.split()[0]: {k: int(v) for k, v in (x.split("=") for x in ln.split()[1:] if x != "n")} for ln in out.splitlines()}


class FlowTempSlot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="otd_flow_")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cls.fixed = "otdFlowLastSlotMs" in h.OTD_INO.read_text(encoding="utf-8")
        cls.rows = rows_of(cls.tmp, "real")

    def test_the_boiler_gets_one_frame_per_thermostat_frame_and_every_frame_an_answer(self):
        for name, r in self.rows.items():
            if "tframes" not in r:
                continue
            with self.subTest(case=name):
                self.assertEqual(r["bframes"], r["tframes"])
                self.assertEqual(r["replies"], r["tframes"])
                self.assertEqual(r["bad"], 0, "an answer from the cache is the boiler's own value for the read that was replaced")

    def test_both_missing_25_goes_first_and_neither_gets_old(self):
        r = self.rows["both"]
        self.assertEqual(r["first"], 25)
        self.assertTrue(17 <= r["n25"] <= 21, r)
        self.assertLessEqual(r["gap25"], 36000)
        self.assertGreater(r["n28"], 0)
        self.assertLess(r["gap28"], 60000)

    def test_at_most_two_reads_per_30_s_are_answered_from_the_cache(self):
        for name in ("both", "slow", "handedback", "freeslot"):   # the boiler answers; a silent one: test_a_silent_boiler...
            with self.subTest(case=name):
                self.assertLessEqual(self.rows[name]["cached"], 2 * 600 // 30 + 2, self.rows[name])

    def test_a_read_that_repeats_every_15_s_keeps_25_young_enough(self):
        r = self.rows["slow"]
        self.assertGreater(r["n25"], 0)
        self.assertLess(r["gap25"], 60000, "SAT hands back after 60 s without MsgID 25")

    def test_a_read_that_comes_once_in_40_s_is_never_replaced(self):
        r = self.rows["rare"]
        self.assertEqual((r["n25"], r["n28"], r["cached"]), (0, 0, 0))

    def test_the_read_of_25_goes_on_while_sat_has_handed_the_boiler_back(self):
        r = self.rows["handedback"]
        self.assertGreaterEqual(r["n25"], 17)
        self.assertEqual(r["n28"], 0, "the condition for MsgID 28 stays: SAT regulates now")

    def test_no_read_of_our_own_without_sat_in_simulation_or_when_the_boiler_does_not_know_25(self):
        for name in ("off", "simulation"):
            with self.subTest(case=name):
                self.assertEqual((self.rows[name]["n25"], self.rows[name]["n28"], self.rows[name]["cached"]), (0, 0, 0))
        self.assertEqual(self.rows["unsupported"]["n25"], 3, "three times Unknown-DataID stops it (ADR-422)")
        self.assertGreater(self.rows["unsupported"]["n28"], 0)

    def test_a_thermostat_that_asks_25_itself_keeps_all_its_reads(self):
        self.assertEqual(self.rows["asks25"]["cached"], 0)

    def test_a_thermostat_that_asks_25_itself_gets_the_same_frames_as_before(self):
        if not self.fixed:
            self.skipTest("code from before the fix")
        before = rows_of(self.tmp, "without_25", "without_25")
        self.assertGreater(before["own25"]["n28"], 0, "the read of MsgID 28 must run in this scene")
        self.assertEqual(self.rows["own25"], before["own25"])
        self.assertNotEqual(self.rows["both"]["seq"], before["both"]["seq"], "the comparison can see a difference")

    def test_a_free_slot_still_goes_first(self):
        r = self.rows["freeslot"]
        self.assertLess(r["gap25"], 60000)
        self.assertGreater(r["n28"], 0)

    def test_a_thermostat_that_repeats_no_read_is_reported(self):
        r = self.rows["noslot"]
        self.assertEqual((r["at100"], r["at160"]), (0, 1), "no read of MsgID 25 for two minutes: %s" % r)
        self.assertEqual((r["unsupported"], r["alone"], r["reads"], r["asks25"]), (0, 0, 0, 0), r)
        self.assertEqual(r["marked"], 1, "the stored mark alone does not stop the read, so it is no reason to say nothing: %s" % r)

    # ---- ADR-422
    def test_a_thermostat_that_asks_25_every_41_s_keeps_all_its_reads(self):
        r = self.rows["every41"]
        self.assertGreaterEqual(r["asks"], 14, r)
        self.assertEqual((r["n25"], r["cached"]), (r["asks"], 0), "also not in the first 45 s after the start: %s" % r)

    def test_the_first_read_of_our_own_waits_45_s_after_the_start(self):
        self.assertTrue(45000 <= self.rows["firstread"]["at"] <= 49000, self.rows["firstread"])

    def test_one_or_two_lost_answers_leave_sat_a_fresh_value(self):
        for name in ("lost1", "lost2", "novalue2"):
            with self.subTest(case=name):
                self.assertEqual(self.rows[name]["left"], 0, "precondition: the reads did stay without a value")
                self.assertTrue(30000 < self.rows[name]["oldest"] < 60000, "SAT hands back at 60 s: %s" % self.rows[name])

    def test_a_silent_boiler_is_asked_three_times_and_then_every_30_s(self):
        r = self.rows["silent"]
        self.assertTrue(30000 <= r["r1"] <= 34000, r)
        self.assertTrue(10000 <= r["r2"] - r["r1"] <= 14000 and 10000 <= r["r3"] - r["r2"] <= 14000 and r["r3"] < 60000, r)
        self.assertTrue(30000 <= r["later"] <= 34000, "SAT has no usable value any more: %s" % r)
        self.assertLessEqual(r["most"], 4, "at most four reads of the thermostat replaced in 30 s: %s" % r)

    def test_a_boiler_without_a_valid_value_is_asked_as_often_as_a_silent_one(self):
        r = self.rows["novalue"]
        self.assertGreaterEqual(r["n"], 10, "precondition: the reads do go on: %s" % r)
        self.assertTrue(30000 <= r["r1"] <= 34000 and r["r3"] < 60000, r)
        self.assertTrue(30000 <= r["later"] <= 34000, "SAT has no usable value any more: %s" % r)
        self.assertLessEqual(r["most"], 4, "at most four reads of the thermostat replaced in 30 s: %s" % r)

    def test_one_or_two_unknown_data_ids_do_not_stop_it_and_three_in_a_row_do(self):
        for name in ("unknown1", "unknown2", "unknown2and2"):
            with self.subTest(case=name):
                r = self.rows[name]
                self.assertEqual((r["left"], r["usable"], r["marked"]), (0, 1, 0), r)
        r = self.rows["unknown3"]
        self.assertEqual((r["reads"], r["left"], r["usable"], r["noslot"]), (3, 0, 0, 0), r)

    def test_the_stored_mark_does_not_stop_it_after_a_restart(self):
        r = self.rows["storedmark"]
        self.assertGreaterEqual(r["n25"], 2, r)
        self.assertEqual((r["usable"], r["marked"]), (1, 0), r)

    def test_a_question_with_an_index_is_never_answered_from_memory(self):
        r = self.rows["index"]
        self.assertGreater(r["control"], 0, "the same stream with MsgID 17 does give a slot")
        self.assertEqual(r["cached"], 0, "the thermostat could get the value of another entry")

    def test_a_question_with_flags_of_the_thermostat_always_goes_to_the_boiler(self):
        self.assertLess(self.rows["flags17"]["got"], self.rows["flags17"]["asked"], "the same stream with MsgID 17 does give a slot")
        for name in ("flags70", "flags101"):
            with self.subTest(case=name):
                r = self.rows[name]
                self.assertGreater(r["changed"], 10, "precondition: the thermostat did change a flag: %s" % r)
                self.assertEqual(r["got"], r["asked"], "a changed flag must reach the boiler with that question: %s" % r)

    # every rule above can go red: name of the wrong variant -> the check that must see it
    SEEN_BY = {
        "28_goes_first": "test_both_missing_25_goes_first_and_neither_gets_old",
        "one_shared_30_s": "test_both_missing_25_goes_first_and_neither_gets_old",
        "stops_at_the_hand_back": "test_the_read_of_25_goes_on_while_sat_has_handed_the_boiler_back",
        "28_also_at_the_hand_back": "test_the_read_of_25_goes_on_while_sat_has_handed_the_boiler_back",
        "also_in_simulation": "test_no_read_of_our_own_without_sat_in_simulation_or_when_the_boiler_does_not_know_25",
        "also_without_sat": "test_no_read_of_our_own_without_sat_in_simulation_or_when_the_boiler_does_not_know_25",
        "asks_an_unsupported_value": "test_no_read_of_our_own_without_sat_in_simulation_or_when_the_boiler_does_not_know_25",
        "an_answer_of_any_age": "test_a_read_that_comes_once_in_40_s_is_never_replaced",
        "asks_while_the_value_is_fresh": "test_both_missing_25_goes_first_and_neither_gets_old",
        "no_time_between_two_tries": "test_a_silent_boiler_is_asked_three_times_and_then_every_30_s",
        "reads_while_the_thermostat_asks": "test_a_thermostat_that_asks_25_every_41_s_keeps_all_its_reads",
        "does_not_wait_after_the_start": "test_a_thermostat_that_asks_25_every_41_s_keeps_all_its_reads",
        "waits_30_s_for_the_thermostat": "test_a_thermostat_that_asks_25_every_41_s_keeps_all_its_reads",
        "always_30_s_between_two_tries": "test_one_or_two_lost_answers_leave_sat_a_fresh_value",
        "every_10_s_for_good": "test_a_silent_boiler_is_asked_three_times_and_then_every_30_s",
        "every_10_s_without_a_valid_value": "test_a_boiler_without_a_valid_value_is_asked_as_often_as_a_silent_one",
        "stops_at_the_stored_mark": "test_the_stored_mark_does_not_stop_it_after_a_restart",
        "stops_at_the_second_unknown": "test_one_or_two_unknown_data_ids_do_not_stop_it_and_three_in_a_row_do",
        "a_value_does_not_end_the_row": "test_one_or_two_unknown_data_ids_do_not_stop_it_and_three_in_a_row_do",
        "an_index_from_memory": "test_a_question_with_an_index_is_never_answered_from_memory",
        "flags_from_memory": "test_a_question_with_flags_of_the_thermostat_always_goes_to_the_boiler",
        "the_thermostats_own_read_not_counted": "test_a_thermostat_that_repeats_no_read_is_reported",
        "no_slot_never_reported": "test_a_thermostat_that_repeats_no_read_is_reported",
        "no_slot_after_an_unknown_data_id": "test_a_thermostat_that_repeats_no_read_is_reported",
    }

    def test_every_rule_can_go_red(self):
        if not self.fixed:
            self.skipTest("code from before the fix")
        self.assertEqual(set(self.SEEN_BY), set(WRONG))
        for name, check in self.SEEN_BY.items():
            with self.subTest(wrong=name):
                probe = FlowTempSlot(check)
                probe.rows = rows_of(self.tmp, name, name)
                with self.assertRaises(AssertionError, msg="%s stays green in %s" % (name, check)):
                    getattr(probe, check)()


if __name__ == "__main__":
    unittest.main(verbosity=2)
