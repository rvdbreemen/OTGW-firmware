#!/usr/bin/env python3
"""TASK-3784: MsgID 15 overwrites the boiler power settings once it is stable.

Robert, 2026-12-23: "En als er na de onboarding dus msgid 15 voorkomt, en dat is anders dan het ingestelde, dan pas je het
aan aan wat de ketel zelf via ID15 kenbaar maakt." (choice: overwrite the setting). The test cuts
satSyncBoilerLimitsFromId15() out of the real SATcontrol.ino, compiles it with small stubs and drives it with a
scripted sequence of (MsgID 15 value, time) readings.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import hostcc  # noqa: E402

CORE_INO = Path(os.environ.get("OTGW_CORE_INO") or REPO / "src" / "OTGW-firmware" / "OTGW-Core.ino")
SAT_INO = Path(os.environ.get("OTGW_SAT_INO") or REPO / "src" / "OTGW-firmware" / "SATcontrol.ino")

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <cstring>
#define PSTR(s) s
static int g_dirty = 0;
static int g_echo = 0;
static void settingsMarkDirty() { g_dirty++; }
#define DebugTf(...) ((void)0)
static int g_events = 0;
static char* dtostrf(double v, int, int dec, char* out) { sprintf(out, "%.*f", dec, v); return out; }
static void remoteTelemetryEvSetting(const char*, const char*) { g_events++; }
enum { OTGW_BOILER = 1, OTGW_THERMOSTAT, OTGW_ANSWER_THERMOSTAT, OTGW_REQUEST_BOILER };   // names as in OTGW-Core.h, values arbitrary
enum { OT_READ_ACK = 4, OT_WRITE_ACK = 5, OT_DATA_INVALID = 6 };
enum { OT_MaxCapacityMinModLevel = 15 };
struct Frame { int id, rsptype, type; bool skipthis, bLocalAnswer, bReplayed; uint16_t v; uint16_t u16() const { return v; } };
struct SatSettings { float fBoilerCapacity = 24.0f; float fBoilerMinPower = 0.0f; };
struct Settings { SatSettings sat; };
static Settings settings;
struct SatState { uint8_t iId15Minute = 0xFF; uint16_t iId15Last = 0; int8_t iId15Count = 0; uint16_t iId15Boiler = 0; };
struct State { SatState sat; };
static State state;
"""

MAIN = r"""
void satEchoRearm() { g_echo++; }
// "sweep": every MsgID 15 value, then a restart with the limits and decimals of settings.ini; prints values that save more than once
// "flap": MsgID 15 changes every 4 minutes for 24 hours; prints the number of saves
// argv: capacity minPower then pairs "hb,lb,seconds"
static float stored(float v, float lo) { v = roundf(v * 100.0f) / 100.0f; return v < lo ? lo : v > 100.0f ? 100.0f : v; }
static uint16_t hook(Frame OTdata) { state = State();
@HOOK@
  return state.sat.iId15Boiler; }
static void feed(uint16_t v) { Frame OTdata = {15, OTGW_BOILER, OT_READ_ACK, false, false, false, v};
@HOOK@
}
int main(int argc, char** argv) {
  if (!strcmp(argv[1], "badframe")) {   // argv: minute of the first right frame. Minute 0: one wrong frame (60 kW, 10 %); the right one is 35 kW, 25 %
    const int right = atoi(argv[2]); int saves = 0;
    for (int m = 0; m < 240; m++) {
      if (m == 0) feed(0x3C0A);
      if (m == right) feed(0x2319);     // one frame each, as on a board that sees MsgID 15 once
      satSyncBoilerLimitsFromId15(state.sat.iId15Boiler, (uint32_t)m * 60000u);
      if (g_dirty != saves) { saves = g_dirty; printf("%d:%.2f/%.2f ", m, settings.sat.fBoilerCapacity, settings.sat.fBoilerMinPower); }
    }
    printf("\n"); return 0;
  }
  if (!strcmp(argv[1], "frame")) {   // one digit per frame: 1 = taken as the boiler's own value
    const Frame ok = {15, OTGW_BOILER, OT_READ_ACK, false, false, false, 0x2319};
    Frame f[9]; for (auto& x : f) x = ok;
    f[1].rsptype = OTGW_ANSWER_THERMOSTAT; f[2].bLocalAnswer = true; f[3].bReplayed = true; f[4].skipthis = true;
    f[5].type = OT_DATA_INVALID; f[6].id = 14; f[7].rsptype = OTGW_THERMOSTAT; f[8].rsptype = OTGW_REQUEST_BOILER;
    for (auto& x : f) printf("%d", hook(x) == 0x2319 ? 1 : 0);
    printf("\n"); return 0;
  }
  if (!strcmp(argv[1], "wrap")) {    // the readings go over the 49.7 day wrap of millis()
    for (int m = 0; m < 5; m++) satSyncBoilerLimitsFromId15(0x2319, 0xFFFFFFFFu - 90000u + (uint32_t)m * 60000u);
    printf("%d\n", g_dirty); return 0;
  }
  if (!strcmp(argv[1], "edit")) {    // the user types 5 kW after the save: put back once, after the hour
    uint32_t m = 0; for (; m < 5; m++) satSyncBoilerLimitsFromId15(0x2319, m * 60000u);
    settings.sat.fBoilerMinPower = 5.0f;
    for (; m < 50; m++) satSyncBoilerLimitsFromId15(0x2319, m * 60000u);
    const int within = g_dirty; for (; m < 300; m++) satSyncBoilerLimitsFromId15(0x2319, m * 60000u);
    printf("%d%d\n", within, g_dirty); return 0;
  }
  if (!strcmp(argv[1], "sweep")) {
    int bad = 0; uint32_t t = 0;
    for (uint32_t id = 0; id < 65536; id++) {
      settings = Settings(); g_dirty = 0;
      for (int boot = 0; boot < 3; boot++) {
        state = State();
        for (int m = 0; m < 200; m++) satSyncBoilerLimitsFromId15((uint16_t)id, t += 60000u);
        settings.sat.fBoilerCapacity = stored(settings.sat.fBoilerCapacity, 1.0f);
        settings.sat.fBoilerMinPower = stored(settings.sat.fBoilerMinPower, 0.0f);
      }
      if (g_dirty > 1) bad++;
    }
    printf("%d\n", bad); return 0;
  }
  if (!strcmp(argv[1], "flap")) {
    for (uint32_t m = 0; m < 1440; m++) satSyncBoilerLimitsFromId15((m / 4) % 2 ? 0x2319 : 0x1E0A, m * 60000u);
    printf("%d\n", g_dirty); return 0;
  }
  settings.sat.fBoilerCapacity = (float)atof(argv[1]);
  settings.sat.fBoilerMinPower = (float)atof(argv[2]);
  for (int i = 3; i < argc; i++) {
    int hb = 0, lb = 0, sec = 0;
    if (sscanf(argv[i], "%d,%d,%d", &hb, &lb, &sec) != 3) return 2;
    satSyncBoilerLimitsFromId15((uint16_t)((hb << 8) | lb), (uint32_t)sec * 1000u);
  }
  if (g_echo != g_dirty) { printf("echo %d dirty %d\n", g_echo, g_dirty); return 3; }
  if ((g_events > 0) != (g_dirty > 0)) { printf("events %d dirty %d\n", g_events, g_dirty); return 4; }
  printf("%.2f %.2f %d\n", settings.sat.fBoilerCapacity, settings.sat.fBoilerMinPower, g_dirty);
  return 0;
}
"""


def extract() -> str:
    src = SAT_INO.read_text(encoding="utf-8")
    consts = re.findall(r"^(?:static const \w+\s+SAT_ID15_SYNC_\w+\s*=[^\n]*|void satEchoRearm\(\);)$", src, re.M)
    m = re.search(r"^static bool satSyncBoilerLimitsFromId15\(uint16_t id15, uint32_t nowMs\)\s*\{.*?^\}\s*$", src, re.S | re.M)
    if not m:
        return ""
    ev = re.search(r"^static void satId15SettingEvent\(.*?^\}\s*$", src, re.S | re.M)
    return "\n".join(consts + ([ev.group(0)] if ev else []) + [m.group(0)])


def hook() -> str:
    """The statement of processOT() that takes MsgID 15 over as the boiler's own value; empty on code without it."""
    m = re.search(r"^  if \(OTdata\.id == OT_MaxCapacityMinModLevel && .*?^  \}\s*$", CORE_INO.read_text(encoding="utf-8"), re.S | re.M)
    return m.group(0) if m else ""


class SatId15Sync(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = extract()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = None
        if cls.code:
            cpp = Path(cls.tmp.name) / "t.cpp"
            cpp.write_text(STUBS + cls.code + MAIN.replace("@HOOK@", hook()), encoding="utf-8")
            cls.exe = hostcc.compile_cpp(cpp, Path(cls.tmp.name) / "t.exe", ["-O2"], ["/O2"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.code:
            self.fail("satSyncBoilerLimitsFromId15() not found in SATcontrol.ino (TASK-3784)")
        if not self.exe:
            self.fail("no host C++ compiler: nothing was tested (a skip would look like a pass)")

    def run_seq(self, cap, min_kw, readings):
        args = [str(self.exe), str(cap), str(min_kw)] + [f"{hb},{lb},{t}" for hb, lb, t in readings]
        out = subprocess.run(args, capture_output=True, text=True, check=True).stdout.split()
        return float(out[0]), float(out[1]), int(out[2])

    def stable(self, hb, lb, n=3, t0=0):
        return [(hb, lb, t0 + 60 * i) for i in range(n)]

    def test_stable_id15_overwrites_both_settings(self):
        self.assertEqual(self.run_seq(24, 0, self.stable(35, 25)), (35.0, 8.75, 1))

    def test_onboarding_estimate_is_replaced(self):
        # 'I don't know' wrote 20 % of 28 kW = 5.6 kW; the boiler reports 28 kW / 30 %
        self.assertEqual(self.run_seq(28, 5.6, self.stable(28, 30)), (28.0, 8.4, 1))

    def test_two_readings_are_not_enough(self):
        self.assertEqual(self.run_seq(24, 0, self.stable(35, 25, n=2)), (24.0, 0.0, 0))

    def test_readings_closer_than_60_s_do_not_count(self):
        self.assertEqual(self.run_seq(24, 0, [(35, 25, 0), (35, 25, 10), (35, 25, 20), (35, 25, 59)]), (24.0, 0.0, 0))

    def test_a_changed_value_starts_the_count_again(self):
        seq = [(35, 25, 0), (35, 25, 60), (30, 25, 120), (35, 25, 180), (35, 25, 240)]
        self.assertEqual(self.run_seq(24, 0, seq), (24.0, 0.0, 0))

    def test_equal_values_write_nothing(self):
        self.assertEqual(self.run_seq(35, 8.75, self.stable(35, 25, n=5)), (35.0, 8.75, 0))

    def test_difference_below_half_a_kw_writes_nothing(self):
        self.assertEqual(self.run_seq(35.3, 8.5, self.stable(35, 25)), (35.3, 8.5, 0))

    def test_per_byte_not_zero(self):
        self.assertEqual(self.run_seq(28, 5, self.stable(0, 10)), (28.0, 2.8, 1))    # only the minimum, % of the typed maximum
        self.assertEqual(self.run_seq(28, 3, self.stable(30, 0)), (30.0, 3.0, 1))    # only the maximum
        self.assertEqual(self.run_seq(28, 3, self.stable(0, 0)), (28.0, 3.0, 0))     # nothing reported

    def test_impossible_minimum_and_large_maximum(self):
        self.assertEqual(self.run_seq(24, 0, self.stable(30, 150)), (30.0, 0.0, 1))
        self.assertEqual(self.run_seq(24, 0, self.stable(200, 10)), (100.0, 20.0, 1))

    def one(self, mode):
        return int(subprocess.run([str(self.exe), mode], capture_output=True, text=True, check=True).stdout)

    def test_no_value_is_saved_twice_also_after_a_restart(self):
        self.assertEqual(self.one("sweep"), 0)

    def test_a_flapping_boiler_costs_at_most_one_save_per_hour(self):
        self.assertLessEqual(self.one("flap"), 24)
        self.assertGreaterEqual(self.one("flap"), 2)      # it still follows the boiler

    def test_a_new_reported_value_waits_for_the_hour_after_a_save(self):
        # saved in minute 2; the boiler reports 30 kW from minute 3 on: not saved within the hour, saved after it
        early = self.stable(35, 25) + self.stable(30, 25, n=30, t0=180)
        self.assertEqual(self.run_seq(24, 0, early), (35.0, 8.75, 1))
        late = self.stable(35, 25) + self.stable(30, 25, n=70, t0=180)
        self.assertEqual(self.run_seq(24, 0, late), (30.0, 7.5, 2))

    def test_no_static_ram_of_its_own_and_called_from_the_loop(self):
        self.assertNotRegex(self.code, r"(?m)^[ \t]+static ")            # no static inside a function
        src = SAT_INO.read_text(encoding="utf-8")
        body = src[src.index("\nvoid satControlLoop()"):]
        self.assertIn("satSyncBoilerLimitsFromId15(state.sat.iId15Boiler, millis());", body[:body.index("\n}")])

    def text(self, mode):
        return subprocess.run([str(self.exe), mode], capture_output=True, text=True, check=True).stdout.strip()

    def test_only_the_boilers_own_answer_counts(self):
        # Every frame is the same B Read-Ack with one thing changed, so the source decides, not the letter B:
        # unchanged; then: A frame (SR=), B of the loopback boiler, B of a replayed log, parity error, Data-Invalid, other id, T frame, R frame
        self.assertEqual(self.text("frame"), "100000000")

    def test_the_threshold_is_half_a_kw(self):
        self.assertEqual(self.run_seq(34.55, 8.75, self.stable(35, 25)), (34.55, 8.75, 0))
        self.assertEqual(self.run_seq(34.45, 8.75, self.stable(35, 25)), (35.0, 8.75, 1))

    def test_a_small_minimum_replaces_unknown(self):
        self.assertEqual(self.run_seq(35, 0, self.stable(35, 1)), (35.0, 0.35, 1))     # 0 = unknown, not 0 kW

    def test_millis_wrap(self):
        self.assertEqual(self.text("wrap"), "1")

    def test_a_typed_value_is_replaced_once_after_the_hour(self):
        self.assertEqual(self.text("edit"), "12")

    def bad_frame(self, right_minute):
        """One wrong frame in minute 0, one right frame in right_minute; the saves as 'minute:maximum/minimum'."""
        self.assertIn("iId15Boiler", hook(), "processOT() does not take MsgID 15 over")
        return subprocess.run([str(self.exe), "badframe", str(right_minute)], capture_output=True, text=True, check=True).stdout.split()

    def test_a_saved_wrong_value_is_replaced_when_the_boiler_reports_the_right_one(self):
        # AC8: one wrong frame is saved in minute 2. Right frame in minute 10: saved after the hour (60 minutes) and three looks.
        self.assertEqual(self.bad_frame(10), ["2:60.00/6.00", "65:35.00/8.75"])
        # Right frame after the hour: the three looks only
        self.assertEqual(self.bad_frame(120), ["2:60.00/6.00", "122:35.00/8.75"])

    def test_a_wrong_value_is_not_saved_when_the_right_one_follows_in_time(self):
        self.assertEqual(self.bad_frame(1), ["3:35.00/8.75"])

    def test_one_write_per_change(self):
        self.assertEqual(self.run_seq(24, 0, self.stable(35, 25, n=10)), (35.0, 8.75, 1))


if __name__ == "__main__":
    sys.exit(0 if unittest.main(exit=False).result.wasSuccessful() else 1)
