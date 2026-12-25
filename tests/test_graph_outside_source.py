#!/usr/bin/env python3
"""TASK-1937: the 24 h graph ring (ADR-193) stores the weather value only while it is fresh, and nothing while a simulation runs (TASK-3855).

    python tests/test_graph_outside_source.py                        # the working tree
    OTGW_GRAPH_REV=<sha> python tests/test_graph_outside_source.py   # another revision (old vs fix)

graphHistoryTick() picks the "outside" value of a slot: the weather API value when valid, else MsgID 27. Before the
fix "valid" was state.sat.weather.bValid alone, which only ever goes true (SATweather.ino), so after the weather fetch
stopped the ring kept writing the last value forever. SAT uses a freshness rule (SATcontrol.ino: bValid, a timestamp,
younger than SAT_OUTSIDE_VALID_MS = 1 h, Sergeant D entry 57); the ring now uses the same rule.

The code under test is sliced from the revision's src/OTGW-firmware/graphHistoryStuff.ino, from the
"// Outside follows the browser rule" comment up to the platformMutexLock(graphHistMutex) line, and compiled with that
revision's real graphHistoryStuff.h and jsonEmit.h and the Arduino/platform stubs of tests/stubs. Only the state it
reads is stubbed: the weather record, OTcurrentSystemState.Toutside, graphHistSeen(27) and millis().

Run: python tests/test_graph_outside_source.py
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
from test_sat_published_curve import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FW = "src/OTGW-firmware/"
REV = os.environ.get("OTGW_GRAPH_REV")


def read(path):
    if REV is None:
        return (REPO / path).read_text(encoding="utf-8").replace("\r\n", "\n")
    return subprocess.run(["git", "-C", str(REPO), "show", f"{REV}:{path}"], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.replace("\r\n", "\n")


HARNESS = r"""
#include "Arduino.h"
#include "jsonEmit.h"
#include "graphHistoryStuff.h"
#include <cstdio>

struct { struct { struct { bool bValid; float fTemperature; uint32_t iLastUpdateMs; } weather; } sat; struct { bool bOTGWSimulation; } debug; } state;
struct { struct { bool bSimulation; } sat; } settings;
struct { float Toutside; } OTcurrentSystemState;
static bool g_otSeen = false;
static uint32_t g_now = 0;
static bool g_replayed = false, g_boilerSilent = false;   // the origin of the values; a boiler that does not answer MsgID 0
static uint16_t getMsgLastUpdated(uint8_t id) { return id == 27 && g_otSeen ? 1 : 0; }
static bool otValueReplayed(uint8_t) { return g_replayed; }
static int32_t boilerAnswerAgeS(uint8_t, uint32_t) { return g_boilerSilent ? 40 : 0; }
@@SEEN@@
static char _sat_roomSrc = 'T';
static float satGetRoomTemp() { return 20.5f; }
static bool satRoomTempUsable(float v) { return !isnan(v); }
@@SATROOM@@
static uint32_t millis_() { return g_now; }
#define millis millis_

static int16_t outsideOf(bool valid, float wx, uint32_t ageMs, bool everFetched, float ot, bool otSeen) {
  g_now = 10UL * 3600000UL;   // ten hours after boot
  state.sat.weather.bValid = valid;
  state.sat.weather.fTemperature = wx;
  state.sat.weather.iLastUpdateMs = everFetched ? g_now - ageMs : 0;
  OTcurrentSystemState.Toutside = ot;
  g_otSeen = otSeen;
  GraphHistSlot s = graphHistEmptySlot();
@@SLICE@@
  return s.outside;
}

// The first lines of graphHistoryTick(): what one second adds to the interval. One interval with a commit after the ticks.
static GraphHistClock graphHistClock;
static bool isFlameStatus() { return true; }
static bool isDomesticHotWaterActive() { return false; }
static bool isCentralHeatingActive() { return true; }
static void tick(bool replay, bool boilerSim) {
  state.debug.bOTGWSimulation = replay; settings.sat.bSimulation = boilerSim;
@@TICK@@
}
static int16_t flowAfter(bool replay, bool boilerSim) {   // a simulation in the first second only, then the real bus
  GraphHistSlot store[10]; GraphHistRing ring; graphHistInit(ring, graphHistClock, store, 10, 30);
  graphHistIntervalsDue(ring, graphHistClock, 1000);
  tick(replay, boilerSim); tick(false, false);
  GraphHistSlot s = graphHistEmptySlot(); s.flow = 400;
  graphHistCommit(ring, graphHistClock, graphHistIntervalsDue(ring, graphHistClock, 31000), s);
  return ring.count == 1 ? (store[0].flow == 400 && store[0].flags == 5 ? 1 : (store[0].flow == GRAPH_HIST_NO_TEMP && store[0].flags == 0 ? 0 : -1)) : -2;
}

static int flagsAfterReplay() {   // the flags of the second interval, after a replay that ran in the first one
  GraphHistSlot store[10]; GraphHistRing ring; graphHistInit(ring, graphHistClock, store, 10, 30);
  graphHistIntervalsDue(ring, graphHistClock, 1000);
  tick(true, false);
  graphHistCommit(ring, graphHistClock, graphHistIntervalsDue(ring, graphHistClock, 31000), graphHistEmptySlot());
  tick(false, false);
  graphHistCommit(ring, graphHistClock, graphHistIntervalsDue(ring, graphHistClock, 61000), graphHistEmptySlot());
  return store[1].flags;
}

int main() {
  g_boilerSilent = true;  printf("flags_no_boiler|%d\n", flagsAfterReplay());
  g_boilerSilent = false; printf("flags_boiler|%d\n", flagsAfterReplay());
  g_replayed = true;
  printf("replayed_outside|%d\n", outsideOf(false, 0.0f, 0, false, 9.0f, true) == graphHistEncTemp(0, false));
  printf("replayed_satroom|%d\n", isnan(satRoomForHistory()) ? 1 : 0);
  _sat_roomSrc = 'B'; printf("ble_satroom|%d\n", satRoomForHistory() == 20.5f ? 1 : 0); _sat_roomSrc = 'T';
  g_replayed = false;
  printf("real_satroom|%d\n", satRoomForHistory() == 20.5f ? 1 : 0);
  printf("sim_none|%d\n", flowAfter(false, false));
  printf("sim_replay|%d\n", flowAfter(true, false));
  printf("sim_boiler|%d\n", flowAfter(false, true));
  const int16_t WX = graphHistEncTemp(4.5f, true), OT = graphHistEncTemp(9.0f, true), NONE = graphHistEncTemp(0, false);
  printf("fresh|%d\n", outsideOf(true, 4.5f, 10UL * 60000UL, true, 9.0f, true) == WX);
  printf("stale_ot|%d\n", outsideOf(true, 4.5f, 2UL * 3600000UL, true, 9.0f, true) == OT);
  printf("stale_none|%d\n", outsideOf(true, 4.5f, 2UL * 3600000UL, true, 9.0f, false) == NONE);
  printf("never|%d\n", outsideOf(false, 0.0f, 0, false, 9.0f, true) == OT);
  printf("valid_no_stamp|%d\n", outsideOf(true, 4.5f, 0, false, 9.0f, true) == OT);
  printf("edge_59min|%d\n", outsideOf(true, 4.5f, 3599000UL, true, 9.0f, true) == WX);
  return 0;
}
"""


class GraphOutsideSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ino = read(FW + "graphHistoryStuff.ino")
        a = ino.find("  // Outside follows the browser rule")
        b = ino.find("  platformMutexLock(graphHistMutex);", a)
        t = ino.find("  uint8_t f = 0;\n")
        seen = re.search(r"^static inline bool graphHistSeen.*$", ino, re.M).group(0)
        sat = read(FW + "SATcontrol.ino")
        r = sat.index("float satRoomForHistory()\n{")
        room = sat[r:sat.index("\n}\n", r) + 3]
        u = ino.find("  const uint32_t k = graphHistIntervalsDue(", t)
        if a < 0 or b < 0 or t < 0 or u < 0:
            raise AssertionError("outside-source block not found in graphHistoryTick()")
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        for stub in ("Arduino.h", "platform.h"):
            shutil.copy(REPO / "tests" / "stubs" / stub, d / stub)
        for h in ("graphHistoryStuff.h", "jsonEmit.h"):
            # the shared compile helper takes no include path: quoted includes find the copies in this directory
            text = re.sub(r"#include\s*<(Arduino|platform)\.h>", r'#include "\1.h"', read(FW + h))
            (d / h).write_text(text, encoding="utf-8")
        cpp = d / "t.cpp"
        cpp.write_text(HARNESS.replace("@@SLICE@@", ino[a:b]).replace("@@TICK@@", ino[t:u]).replace("@@SEEN@@", seen).replace("@@SATROOM@@", room), encoding="utf-8")
        exe = compile_cpp(cpp, d / "t.exe")
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        print(out)
        cls.rows = dict(l.split("|", 1) for l in out.splitlines())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_an_interval_with_a_simulation_is_an_empty_slot(self):
        # ADR-405, TASK-3855: the replay of a recording and the simulated boiler of SAT were stored as measured values
        self.assertEqual([self.rows[k] for k in ("sim_none", "sim_replay", "sim_boiler")], ["1", "0", "0"])

    def test_after_a_replay_its_last_values_are_not_stored(self):
        # they stay in memory until the real bus replaces them
        self.assertEqual([self.rows[k] for k in ("replayed_outside", "replayed_satroom")], ["1", "1"])
        self.assertEqual([self.rows[k] for k in ("real_satroom", "ble_satroom")], ["1", "1"], "a real room, and another source than MsgID 24, is stored")
        self.assertEqual(self.rows["flags_no_boiler"], "0", "the flame of the recording")

    def test_the_flags_are_back_once_the_boiler_answers(self):
        self.assertEqual(self.rows["flags_boiler"], "5")

    def test_fresh_weather_value_is_stored(self):
        self.assertEqual(self.rows["fresh"], "1")
        self.assertEqual(self.rows["edge_59min"], "1")

    def test_stale_weather_value_falls_back_to_msgid_27(self):
        self.assertEqual(self.rows["stale_ot"], "1", "a weather value two hours old was stored")

    def test_stale_weather_without_msgid_27_stores_no_value(self):
        self.assertEqual(self.rows["stale_none"], "1")

    def test_never_fetched_or_no_timestamp_uses_msgid_27(self):
        self.assertEqual(self.rows["never"], "1")
        self.assertEqual(self.rows["valid_no_stamp"], "1")

    @unittest.skipIf(REV is not None, "constant check runs on the working tree")
    def test_window_equals_sat_rule(self):
        h = read(FW + "graphHistoryStuff.h")
        sat = read(FW + "SATcontrol.ino")
        g = re.search(r"#define GRAPH_HIST_WEATHER_VALID_MS\s+(\d+)UL", h)
        s = re.search(r"SAT_OUTSIDE_VALID_MS\s*=\s*(\d+)UL", sat)
        self.assertTrue(g and s, "GRAPH_HIST_WEATHER_VALID_MS or SAT_OUTSIDE_VALID_MS not found")
        self.assertEqual(g.group(1), s.group(1), "the ring and SAT use different freshness windows")


if __name__ == "__main__":
    unittest.main(verbosity=2)
