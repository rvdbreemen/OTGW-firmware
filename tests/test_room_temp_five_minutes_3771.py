#!/usr/bin/env python3
"""TASK-3771: a room temperature that comes in over MQTT or REST is valid for 5 minutes; the PV surplus keeps its own 6 hours.

HOST evidence on the REAL code:
  Loop      the whole SAT loop (sat_loop_build.py: SATcontrol.ino, SATcycles.ino, SATpid.ino) on a test clock, with the default settings;
  Ble       satBLEUpdateState(), cut out of SATble.ino;
  Settings  the setter branches and the [sat-roomage-migrate] block, cut out of settingStuff.ino;
  Boiler    otdMqttSetRoomTemp(), the expiry block, the RT= branch and the override helpers, cut out of OTDirect.ino.
NOT run here: MQTT and HTTP themselves, the OpenTherm bus, the web page (tests/webui/sat-external-room-old-3771.test.mjs).
Red on the old code: OTGW_FW_DIR points at an older copy of src/OTGW-firmware.
Run: python tests/test_room_temp_five_minutes_3771.py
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
import sat_loop_build as B  # noqa: E402

if os.environ.get("OTGW_FW_DIR"):
    B.FW = Path(os.environ["OTGW_FW_DIR"])
FW = Path(B.FW)
os.environ["OTGW_OTD_INO"] = str(FW / "OTDirect.ino")   # test_otd_rt_room_temp cuts the same copy
import test_otd_rt_room_temp as rt  # noqa: E402
import test_sat_ble_pin_only as pin  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402


def text(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def default(field):
    m = re.search(r"uint32_t\s+%s\s*=\s*(\d+)" % field, text("SATtypes.h"))
    return int(m.group(1)) if m else None


LOOP = r"""
    else if (!strcmp(cmd, "roomage")) {
      settings.sat.bEnabled = false; settings.sat.bUseExternalTemp = true; settings.sat.iRoomSource = 0;
      OTcurrentSystemState.Tr = NAN; state.otBus.iTrThermostatMs = 0;
      auto room = [] { const float r = satGetRoomTemp(); return isnan(r) ? -99.0f : r; };
      satHandleExternalTemp("5.0"); const float t0 = room();
      g_ms += 299000u; const float t299 = room();
      g_ms += 2000u;   const float t301 = room();
      ev("AGE", "t0=%.1f t299=%.1f t301=%.1f", t0, t299, t301);
      satHandleExternalTemp("5.0"); int kept = 0;                       // the same value every 4 minutes, one hour long
      for (int i = 0; i < 15; i++) { g_ms += 240000u; kept += room() == 5.0f; satHandleExternalTemp("5.0"); }
      ev("REPEAT", "kept=%d", kept);
      satHandleExternalTemp("5.0"); g_ms += 600000u;                    // frost guard, SAT off: one value, then silence
      int on = 0; uint32_t t = g_ms;
      while ((uint32_t)(g_ms - t) < 90000u) { loopOnce(); on += _sat_frostActive; }
      ev("FROSTOLD", "on=%d", on);
      t = g_ms; on = 0;
      while ((uint32_t)(g_ms - t) < 90000u) { satHandleExternalTemp("5.0"); loopOnce(); on += _sat_frostActive; }
      ev("FROSTNEW", "on=%d", on > 0);
    }
    @EXPIRED@
    else if (!strcmp(cmd, "oldwrap")) {                                 // one cold reading, SAT off, and millis() is back at it 49.7 days later
      settings.sat.bEnabled = false; settings.sat.bUseExternalTemp = true; settings.sat.iRoomSource = 0; settings.sat.iSensorMaxAgeS = 900;
      g_muteTr = true; g_dt = 500; int on = 0;
      auto pass = [&](uint32_t ms) { const uint32_t t = g_ms; while ((uint32_t)(g_ms - t) < ms) { state.otBus.bThermostatState = false; loopOnce(); on += _sat_frostActive; } };
      pass(70000u); state.otBus.bThermostatState = false; settings.sat.bUseExternalTemp = false; satHandleExternalTemp("5.0"); const uint32_t at = g_ms;
      g_ms += 400000u; settings.sat.bUseExternalTemp = true; pass(600000u);   // older than 5 minutes for the guard, then older than 900 s
      g_ms = at + 10000u; pass(20000u);
      ev("OLDWRAP", "on=%d", on);
    }
    else if (!strcmp(cmd, "hold")) {                                    // hold <case>: a guard that is on and a room temperature that falls away
      const int c = atoi(a); const uint32_t H = 3600000u;
      settings.sat.bEnabled = false; settings.sat.bUseExternalTemp = true; settings.sat.iRoomSource = 0;
      settings.sat.iSensorMaxAgeS = c == 5 ? 3600 : 300;                // set here: the older firmware stops after 5 minutes with 300 too
      state.otBus.bThermostatState = false; g_muteTr = true; g_dt = 500;       // 8 hours in passes of 0.5 s
      auto pass = [](uint32_t ms) { const uint32_t t = g_ms; while ((uint32_t)(g_ms - t) < ms) { state.otBus.bThermostatState = false; loopOnce(); } };
      uint32_t last = 0;
      auto temp = [&](const char* v) { satHandleExternalTemp(v); last = g_ms; };
      pass(70000u);
      if (c == 4) g_ms = 0u - 2u * H;                                   // millis() starts again 2 hours later
      if (c == 6) { temp("6.5"); pass(20000u); g_ms += 300000u; }       // never on: 6.5 does not start it, and then nothing
      else { temp("5.9"); pass(20000u); }
      const int on = _sat_frostActive;
      pass(400000u); const int min7 = _sat_frostActive;
      if (c == 2) { pass(3u * H); temp("6.5"); pass(20000u); }
      if (c == 3) { pass(3u * H); temp("7.0"); pass(10000u); }
      const int next = _sat_frostActive;
      while (_sat_frostActive && (uint32_t)(g_ms - last) < 21000000u) pass(10000u);
      const int h550 = _sat_frostActive;
      while (_sat_frostActive && (uint32_t)(g_ms - last) < 22000000u) pass(1000u);
      const long offS = _sat_frostActive ? -1 : (long)((uint32_t)(g_ms - last) / 1000u);
      pass(2u * H);
      ev("HOLD", "on=%d min7=%d next=%d h550=%d off=%ld later=%d", on, min7, next, h550, offS, (int)_sat_frostActive);
    }
    else if (!strcmp(cmd, "retained")) {                                // the broker sends the last 5.9 C of a dead sensor again on every reconnect
      const uint32_t H = 3600000u;
      auto rest = [](const char* v) { satHandleExternalTemp(v); };
      auto again = [](const char* v) { @RETAINED@; };
      settings.sat.bEnabled = false; settings.sat.bUseExternalTemp = true; settings.sat.iRoomSource = 0; settings.sat.iSensorMaxAgeS = 300;
      OTcurrentSystemState.Tr = NAN; state.otBus.iTrThermostatMs = 0; state.otBus.bThermostatState = false; g_muteTr = true; g_dt = 500;
      auto pass = [](uint32_t ms) { const uint32_t t = g_ms; while ((uint32_t)(g_ms - t) < ms) { state.otBus.bThermostatState = false; loopOnce(); } };
      pass(70000u); again("5.9"); pass(20000u); const int off = _sat_frostActive;
      const float r = satGetRoomTemp();                                 // SAT itself uses it as before
      rest("5.9"); pass(20000u); const int live = _sat_frostActive;     // the same value, sent live
      rest("7.2"); again("5.9"); pass(10000u); const int mixed = _sat_frostActive;   // between two evaluations: the live 7.2 C still counts
      rest("5.9"); pass(20000u); const int on = _sat_frostActive;
      const uint32_t last = g_ms - 20000u;                              // now silence, and a retained value every 5 minutes
      while (_sat_frostActive && (uint32_t)(g_ms - last) < 7u * H) { again("5.9"); const uint32_t t = g_ms; while (_sat_frostActive && (uint32_t)(g_ms - t) < 300000u) pass(5000u); }
      const long offS = _sat_frostActive ? -1 : (long)((uint32_t)(g_ms - last) / 1000u);
      ev("RETAINED", "off=%d sat=%.1f live=%d mixed=%d on=%d end=%ld", off, isnan(r) ? -99.0f : r, live, mixed, on, offS);
    }
    else if (!strcmp(cmd, "switchoff")) {                               // switchoff <case>: the user switches a room sensor off while the guard heats
      const int c = atoi(a); const bool bleRead = c >= 2; bool ble = bleRead;
      settings.sat.bEnabled = false; settings.sat.bUseExternalTemp = true; settings.sat.bBleEnable = true; settings.sat.iRoomSource = 0; settings.sat.iSensorMaxAgeS = 300;
      state.otBus.bThermostatState = false; g_muteTr = true; g_dt = 500;
      auto pass = [&](uint32_t ms) { const uint32_t t = g_ms; while ((uint32_t)(g_ms - t) < ms) { state.otBus.bThermostatState = false;
        state.sat.bBleTempValid = ble; if (ble) { state.sat.fBleTemp = 5.9f; state.sat.iBleTempLastMs = g_ms; } loopOnce(); } };
      pass(70000u); if (!bleRead) satHandleExternalTemp("5.9"); pass(20000u);
      const int on = _sat_frostActive;
      if (c == 1 || c == 3 || c == 4 || c == 6 || c == 7 || c == 8) { ble = false; pass(600000u); }   // the sensor went silent 10 minutes ago
      const int hold = _sat_frostActive;
      if (c == 0 || c == 1 || c == 2 || c == 3) settings.sat.bUseExternalTemp = false;
      if (c == 4 || c == 5 || c == 7) settings.sat.bBleEnable = false;
      if (c == 5) ble = false;
      if (c == 6) settings.sat.iRoomSource = SAT_ROOMSRC_EXTERNAL;      // another choice is not "switched off"
      if (c == 8) snprintf(settings.sat.sBleMAC, sizeof(settings.sat.sBleMAC), "AA:AA:AA:AA:AA:02");   // another BLE sensor, not heard yet: not "switched off" either
      if (c == 7) satHandleExternalTemp("5.5");                         // the other sensor still has a valid reading
      pass(6000u); const int after = _sat_frostActive;
      ev("SWITCHOFF", "on=%d hold=%d after=%d", on, hold, after);
    }
    else if (!strcmp(cmd, "behindble")) {                               // a BLE sensor is first, the external sensor sent one cold value 49.7 days ago
      settings.sat.bEnabled = false; settings.sat.bUseExternalTemp = true; settings.sat.iRoomSource = 0; settings.sat.iSensorMaxAgeS = 300;
      settings.sat.bBleEnable = true; g_muteTr = true; g_dt = 500;
      auto pass = [](uint32_t ms, bool ble) { const uint32_t t = g_ms; while ((uint32_t)(g_ms - t) < ms) { state.otBus.bThermostatState = false;
        state.sat.bBleTempValid = ble; if (ble) { state.sat.fBleTemp = 20.0f; state.sat.iBleTempLastMs = g_ms; } loopOnce(); } };
      pass(70000u, true); satHandleExternalTemp("5.0"); const uint32_t at = g_ms;
      pass(600000u, true); const int stopped = !state.sat.bExternalTempValid;
      g_ms = at + 10000u; pass(20000u, false);                          // BLE falls away just when millis() is back
      ev("BEHINDBLE", "stopped=%d on=%d", stopped, (int)_sat_frostActive);
    }
    else if (!strcmp(cmd, "pvage")) {
      settings.sat.bPvBoostEnabled = true; satHandlePvSurplus("3000");
      g_ms += 21599000u; satUpdatePvBoost(); const int in6h = state.sat.bExternalPvSurplusValid;
      g_ms += 2000u;     satUpdatePvBoost();
      ev("PV", "in6h=%d after=%d", in6h, (int)state.sat.bExternalPvSurplusValid);
    }
"""

EXPIRED = r"""
    else if (!strcmp(cmd, "expired")) {
      settings.sat.bUseExternalTemp = true; state.sat.iExternalTempLastMs = 0; state.sat.bExternalTempValid = false;
      const int never = satExternalTempExpired();
      satHandleExternalTemp("20.0"); g_ms += 299000u; const int fresh = satExternalTempExpired();
      g_ms += 2000u; const int aged = satExternalTempExpired() && state.sat.bExternalTempValid;   // no one asked for the source yet
      state.sat.bExternalTempValid = false; const int dropped = satExternalTempExpired();
      settings.sat.bUseExternalTemp = false; const int off = satExternalTempExpired();
      settings.sat.bUseExternalTemp = true; satHandleExternalTemp("20.0");
      ev("EXPIRED", "never=%d fresh=%d aged=%d dropped=%d off=%d again=%d", never, fresh, aged, dropped, off, (int)satExternalTempExpired());
    }
"""


class Loop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = B.rd(HERE / "sat_loop_driver.inc")
        old = "    else return 2;"
        assert d.count(old) == 1
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        t = Path(tmp.name)
        has = "static bool satExternalTempExpired()" in text("SATcontrol.ino")
        two = "satHandleExternalTemp(const char* value, bool retained)" in text("SATcontrol.ino")   # older code cannot be told that a message is retained
        loop = LOOP.replace("@EXPIRED@", EXPIRED if has else "").replace("@RETAINED@", "satHandleExternalTemp(v%s)" % (", true" if two else ""))
        (t / "t.cpp").write_text(B.assemble(driver=d.replace(old, loop + old)), encoding="utf-8")
        rc, out = B.cl_compile(t / "t.cpp", t / "t.exe")
        if rc is None:
            raise unittest.SkipTest("no host C++ compiler found")
        assert rc == 0, out[-3000:]
        cls.exe = t / "t.exe"

    def run_cmd(self, cmd):
        return subprocess.run([str(self.exe)], input=cmd + "\n", capture_output=True, text=True, timeout=100).stdout

    def test_an_external_room_temperature_ends_after_300_s(self):
        self.assertRegex(self.run_cmd("roomage"), r"AGE t0=5\.0 t299=5\.0 t301=-99\.0")

    def test_a_value_repeated_unchanged_stays_valid(self):
        self.assertIn("REPEAT kept=15", self.run_cmd("roomage"))

    def test_the_frost_guard_does_not_start_on_an_old_value(self):
        out = self.run_cmd("roomage")
        self.assertIn("FROSTOLD on=0", out)
        self.assertIn("FROSTNEW on=1", out)   # the same test does start it on a fresh value

    # ADR-379 point 8: the guard goes on for at most 6 hours after the last reading; 355 min after the last evaluation with a valid one
    def hold(self, case):
        m = re.search(r"HOLD on=(\d) min7=(\d) next=(\d) h550=(\d) off=(-?\d+) later=(\d)", self.run_cmd("hold %d" % case))
        self.assertIsNotNone(m)
        return tuple(map(int, m.groups()))

    def test_a_guard_that_is_on_goes_on_for_6_hours_at_most(self):
        for case, name in ((1, "one reading of 5.9 C, then silence"), (2, "a reading of 6.5 C after 3 hours starts the time again"),
                           (4, "over the wrap of millis"), (5, "SATsensormaxage of an hour: still 6 hours after the reading")):
            with self.subTest(name):
                on, min7, nxt, h550, off, later = self.hold(case)
                self.assertEqual((on, min7, nxt, h550, later), (1, 1, 1, 1, 0))
                self.assertTrue(355 * 60 <= off <= 360 * 60 + 10, off)   # seconds; one evaluation (5 s) and one pass of the test on top

    def test_a_reading_of_49_days_ago_does_not_count_as_new(self):
        self.assertIn("OLDWRAP on=0", self.run_cmd("oldwrap"))

    def test_the_same_behind_a_ble_sensor_that_works(self):
        self.assertIn("BEHINDBLE stopped=1 on=0", self.run_cmd("behindble"))

    # ADR-396: a retained value can be of any age, so the guard has its own value and time that only a live message writes
    def retained(self):
        m = re.search(r"RETAINED off=(\d) sat=(\S+) live=(\d) mixed=(\d) on=(\d) end=(-?\d+)", self.run_cmd("retained"))
        self.assertIsNotNone(m)
        return m.groups()

    def test_a_retained_value_does_not_start_the_guard(self):
        off, sat, live, _, _, _ = self.retained()
        self.assertEqual((off, sat, live), ("0", "5.9", "1"))   # SAT still uses it, and the same value sent live does start the guard

    def test_a_retained_value_does_not_hide_a_live_7_2(self):
        self.assertEqual(self.retained()[3], "0")

    def test_a_retained_value_does_not_renew_the_6_hours(self):
        on, end = self.retained()[4:]
        self.assertEqual(on, "1")
        self.assertTrue(355 * 60 <= int(end) <= 360 * 60 + 10, end)

    # ADR-396, Robert 2026-12-24: "Meteen stoppen"
    def test_a_sensor_that_is_switched_off_ends_the_guard_at_once(self):
        for case, after, name in ((0, 0, "external off, its reading is still fresh"), (1, 0, "external off during the hold on an external reading"),
                                  (2, 1, "external off, BLE gives a valid 5.9 C"), (3, 1, "external off during the hold on a BLE reading"),
                                  (4, 0, "BLE off during the hold on a BLE reading"), (5, 0, "BLE off, its reading is still fresh"),
                                  (6, 1, "another room source chosen during the hold"), (8, 1, "another BLE sensor chosen during the hold"), (7, 1, "BLE off during its hold, external gives a valid 5.5 C")):
            with self.subTest(name):
                self.assertIn("SWITCHOFF on=1 hold=1 after=%d" % after, self.run_cmd("switchoff %d" % case))

    def test_the_retained_flag_comes_from_the_message(self):
        """Text check, not a run: the MQTT callback itself is not compiled here."""
        m = text("MQTTstuff.ino")
        self.assertRegex(m, r"_mqttMsgRetained = properties\.retain;\n  handleMQTTcallback\(")
        self.assertIn("satHandleExternalTemp(v, _mqttMsgRetained);", m)

    def test_a_reading_of_7_ends_it_at_once(self):
        self.assertEqual(self.hold(3)[:4], (1, 1, 0, 0))

    def test_a_guard_that_is_off_stays_off_without_a_reading(self):
        self.assertEqual(self.hold(6)[:4], (0, 0, 0, 0))

    def test_the_status_says_that_the_value_is_too_old(self):
        self.assertIn("EXPIRED never=0 fresh=0 aged=1 dropped=1 off=0 again=0", self.run_cmd("expired"))
        s = text("SATcontrol.ino")   # text check: computed once for the whole answer, before the first piece
        self.assertEqual(s.count("snap->extTempExpired = satExternalTempExpired();"), 1)
        self.assertIn('je.field(F("external_temp_expired"), snap->extTempExpired);', s)

    def test_the_pv_surplus_keeps_six_hours(self):
        self.assertIn("PV in6h=1 after=0", self.run_cmd("pvage"))


class Ble(unittest.TestCase):
    """The real satBLEUpdateState() with the harness of test_sat_ble_pin_only.py: a pinned sensor that went silent, 49.7 days later."""

    def test_a_silent_sensor_does_not_come_back(self):
        src = pin.build_ble(text("SATble.ino"))
        old = '  if (!strcmp(sc, "nopin"))'
        self.assertEqual(src.count(old), 1)
        src = src.replace(old, """  if (!strcmp(sc, "wrap")) {
    const char* mac = "AA:AA:AA:AA:AA:01"; strcpy(settings.sat.sBleMAC, mac); seen(0, mac, 5.0f, 0); const uint32_t at = g_ms;
    satBLEUpdateState(); const int fresh = state.sat.bBleTempValid;
    g_ms = at + 299000u; satBLEUpdateState(); const int in5 = state.sat.bBleTempValid;
    g_ms = at + 301000u; satBLEUpdateState(); const int after = state.sat.bBleTempValid;
    g_ms = at + 10000u;  satBLEUpdateState(); const int wrap = state.sat.bBleTempValid;
    seen(0, mac, 21.0f, 0); satBLEUpdateState();
    printf("fresh=%d in5=%d after=%d wrap=%d again=%d\\n", fresh, in5, after, wrap, (int)state.sat.bBleTempValid); return 0;
  }
""" + old)
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "ble.cpp"
            cpp.write_text(src, encoding="utf-8")
            exe = compile_cpp(cpp, Path(tmp) / "ble.exe")
            if exe is None:
                self.skipTest("no host C++ compiler found")
            out = subprocess.run([str(exe), "wrap"], capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "fresh=1 in5=1 after=0 wrap=0 again=1")


SETTINGS = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#ifdef _MSC_VER
#define strcasecmp_P _stricmp
#else
#include <strings.h>
#define strcasecmp_P strcasecmp
#endif
#define PSTR(x) x
#define F(x) x
#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))
static void DebugTln(const char*) {}
static bool settingsDirty = false, g_loadingSettingsFile = true, g_sawSatPvAgeKey = false;
struct { struct { uint32_t iSensorMaxAgeS = @ROOM@, iPvSurplusMaxAgeS = @PV@; } sat; } settings;
static void applyField(const char* field, const char* newValue) {
  if (false) {}
@BRANCH@
}
static void migrate() {
@MIGRATE@
}
int main(int argc, char** argv) {      // <key>=<value> lines of the file in order; "boot" ends the file; what follows is a user's change
  bool loaded = false;
  for (int i = 1; i < argc; i++) {
    if (!strcmp(argv[i], "boot")) { migrate(); g_loadingSettingsFile = false; loaded = true; continue; }
    char k[60]; snprintf(k, sizeof k, "%s", argv[i]); char* v = strchr(k, '='); *v++ = 0; applyField(k, v);
  }
  (void)loaded;
  printf("%u %u %d\n", (unsigned)settings.sat.iSensorMaxAgeS, (unsigned)settings.sat.iPvSurplusMaxAgeS, settingsDirty ? 1 : 0);
}
"""


class Settings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = text("settingStuff.ino")
        branch = ""
        for key in ("SATsensormaxage", "SATpvsurplusmaxage"):
            m = re.search(r"\n  else if \(strcasecmp_P\(field, PSTR\(\"%s\"\)\) == 0\).*?(?=\n  else if|\n  //)" % key, src, re.S)
            branch += m.group(0) if m else ""
        b = re.search(r"// \[sat-roomage-migrate:begin\][^\n]*\n(.*?)// \[sat-roomage-migrate:end\]", src, re.S)
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cpp = Path(tmp.name) / "s.cpp"
        cpp.write_text(SETTINGS.replace("@ROOM@", str(default("iSensorMaxAgeS"))).replace("@PV@", str(default("iPvSurplusMaxAgeS") or 0))
                       .replace("@BRANCH@", branch).replace("@MIGRATE@", b.group(1) if b else ""), encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(tmp.name) / "s.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler found")

    def load(self, *lines):
        return tuple(map(int, subprocess.run([str(self.exe), *lines], capture_output=True, text=True, check=True).stdout.split()))

    def test_defaults(self):
        self.assertEqual((default("iSensorMaxAgeS"), default("iPvSurplusMaxAgeS")), (300, 21600))

    def test_the_old_default_becomes_300_and_the_surplus_keeps_it(self):
        self.assertEqual(self.load("SATsensormaxage=21600", "boot"), (300, 21600, 1))

    def test_any_other_stored_value_stays_and_the_surplus_takes_it(self):
        for v in (60, 300, 3600, 21599, 21601, 86400):
            self.assertEqual(self.load("SATsensormaxage=%d" % v, "boot"), (v, v, 1), v)

    def test_a_file_without_the_old_key_gets_the_defaults(self):
        self.assertEqual(self.load("boot"), (300, 21600, 1))

    def test_it_runs_once(self):
        """The second start reads the new key too, in either order: nothing is changed and nothing is written."""
        for lines in (("SATsensormaxage=21600", "SATpvsurplusmaxage=21600"), ("SATpvsurplusmaxage=21600", "SATsensormaxage=21600")):
            self.assertEqual(self.load(*lines, "boot"), (21600, 21600, 0), lines)
        for lines in (("SATsensormaxage=3600", "SATpvsurplusmaxage=7200"), ("SATpvsurplusmaxage=7200", "SATsensormaxage=3600")):
            self.assertEqual(self.load(*lines, "boot"), (3600, 7200, 0), lines)

    def test_a_change_by_the_user_does_not_move_the_other_one(self):
        self.assertEqual(self.load("SATsensormaxage=21600", "boot", "SATsensormaxage=21600"), (21600, 21600, 1))
        self.assertEqual(self.load("SATsensormaxage=21600", "boot", "SATsensormaxage=900"), (900, 21600, 1))
        self.assertEqual(self.load("SATsensormaxage=21600", "boot", "SATpvsurplusmaxage=900"), (300, 900, 1))

    def test_the_range(self):
        self.assertEqual(self.load("boot", "SATsensormaxage=5", "SATpvsurplusmaxage=5")[:2], (60, 60))
        self.assertEqual(self.load("boot", "SATsensormaxage=90000", "SATpvsurplusmaxage=90000")[:2], (86400, 86400))

    def test_wiring(self):
        """Text checks, not a run."""
        ss = text("settingStuff.ino")
        self.assertIn('writeJsonIntKV(file, F("SATpvsurplusmaxage"), settings.sat.iPvSurplusMaxAgeS);', ss)
        load = ss[ss.index("void readSettings(bool show)"):]
        self.assertIn("g_sawSatPvAgeKey = false;", load[:load.index("if (!LittleFS.exists(SETTINGS_FILE))")])


BOILER = r"""
static uint32_t g_ms = 1000;
static uint32_t millis() { return g_ms; }
static bool isOTDirectEnabled() { return true; }
#define F(s) (s)
#define OTDDebugTln(x) do {} while (0)
static bool g_full = false;
static struct { float Tr = NAN; } OTcurrentSystemState;
static struct { struct { uint32_t iTrThermostatMs = 0; } otBus; } state;
static void clearWriteOverride(uint8_t msgId);
"""
BOILER_MAIN = r"""
static void second() {                    // the 1 s block of loopOTDirect(), and the boiler write the schedule sends while a value is set
  @EXPIRE@
  if (otSchedule[0].valueSet) OTcurrentSystemState.Tr = (int16_t)otSchedule[0].cachedValue / 256.0f;   // print_f88() of the R frame
}
static void wait(uint32_t s) { while (s--) { g_ms += 1000; second(); } }
static void show(const char* tag) {
  bool mod = false; const unsigned long sent = applyOverrides(0x90181400UL, mod);   // the thermostat writes 20.00 C
  printf("%s set=%d cache=%04X thermostat=%d tr=%.1f\n", tag, otSchedule[0].valueSet, otSchedule[0].cachedValue, sent == 0x90181400UL, isnan(OTcurrentSystemState.Tr) ? -99.0 : OTcurrentSystemState.Tr);
}
int main(int argc, char** argv) {         // m<temp> MQTT, r<temp> RT=, w<seconds>, s<tag>, f1/f0 queue full, t a thermostat was heard, z<ms> clock
  for (int i = 1; i < argc; i++) {
    const char* a = argv[i];
    switch (*a) {
      case 'm': otdMqttSetRoomTemp((float)atof(a + 1)); break;
      case 'r': cmd("RT", a + 1); break;
      case 'w': wait(atoi(a + 1)); break;
      case 's': show(a + 1); break;
      case 'f': g_full = a[1] == '1'; break;
      case 't': state.otBus.iTrThermostatMs = millis(); break;
      case 'z': g_ms = strtoul(a + 1, nullptr, 0); break;
    }
  }
}
"""


class Boiler(unittest.TestCase):
    """MsgID 24 on the OTGW32."""
    @classmethod
    def setUpClass(cls):
        src = rt.build_source()
        main = src.index("int main() {")
        otd = text("OTDirect.ino")
        room = rt.braced(otd, r"^void otdMqttSetRoomTemp\(float tempC\) \{")
        f88 = rt.braced(otd, r"^static inline uint16_t floatToF88\(float celsius\) \{")
        v = re.search(r"^// --- otdRoom24 begin\n(.*?)^// --- otdRoom24 end", otd, re.S | re.M)
        assert not v or "\n    otdRoom24Expire();" in rt.braced(otd, r"^void loopOTDirect\(\) \{")
        enq = ("static bool enqueueWriteCommand(uint8_t id, uint16_t v, const char*) { if (g_full) return false; updateWriteCache(id, v); setOverride(id, v); return true; }\n")
        head = src.index("static bool cmd(const char* buf")
        pre = re.sub(r"static void otdRoom24OnRt\(bool\) \{\}[^\n]*\n", "", src[:head]) if v else src[:head]
        cpp_text = (pre.replace("struct OTScheduleEntry", BOILER + (v.group(1) if v else "") + "struct OTScheduleEntry", 1) + enq + f88 + "\n" + room + "\n"
                    + src[head:main] + BOILER_MAIN.replace("@EXPIRE@", "otdRoom24Expire();" if v else ""))
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cpp = Path(tmp.name) / "b.cpp"
        cpp.write_text(cpp_text, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(tmp.name) / "b.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler found")

    def go(self, *steps):
        out = subprocess.run([str(self.exe), *steps], capture_output=True, text=True, check=True).stdout
        return {ln.split()[0]: ln.split(" ", 1)[1] for ln in out.splitlines()}

    ON = "set=1 cache=1480 thermostat=0 tr=20.5"

    def test_an_mqtt_value_ends_after_5_minutes(self):
        r = self.go("m20.5", "w299", "sbefore", "w10", "safter")
        self.assertEqual(r["before"], self.ON)
        self.assertEqual(r["after"], "set=0 cache=1480 thermostat=1 tr=-99.0", "nothing is written, the thermostat's own value passes, SAT does not see the old value")

    def test_a_repeated_value_stays(self):
        self.assertEqual(self.go("m20.5", "w290", "m20.5", "w290", "m20.5", "w290", "send")["end"], self.ON)

    def test_rt_has_no_limit(self):
        for steps in (("r20.5",), ("m19", "w100", "r20.5"), ("m20.5", "w100", "r20.5")):
            self.assertEqual(self.go(*steps, "w3600", "send")["end"], self.ON, steps)

    def test_the_last_sender_counts(self):
        self.assertTrue(self.go("r19", "w100", "m20.5", "w310", "send")["end"].startswith("set=0"))
        self.assertTrue(self.go("m20.5", "w10", "r0", "send")["end"].startswith("set=0"))

    def test_rt0_also_ends_it_for_sat(self):
        """Without a thermostat SAT would go on with the last value; also RT=0 in the seconds after the 5 minutes, and after RT=20.5."""
        for steps in (("m20.5", "w10", "r0"), ("m20.5", "w302", "r0"), ("r20.5", "w10", "r0")):
            self.assertTrue(self.go(*steps, "w10", "send")["end"].endswith("tr=-99.0"), steps)
        self.assertEqual(self.go("m19", "w10", "r0", "w2", "r20.5", "w10", "send")["end"], self.ON)

    def test_a_new_value_after_the_end_works_again(self):
        self.assertEqual(self.go("m19", "w400", "m20.5", "w10", "send")["end"], self.ON)
        self.assertEqual(self.go("m19", "w301", "m20.5", "w10", "send")["end"], self.ON)

    def test_a_value_that_did_not_fit_in_the_queue_does_not_extend_the_old_one(self):
        self.assertTrue(self.go("m20.5", "w200", "f1", "m21", "w110", "send")["end"].startswith("set=0"))

    def test_a_room_temperature_of_a_thermostat_is_not_erased(self):
        self.assertTrue(self.go("t", "m20.5", "w310", "send")["end"].endswith("thermostat=1 tr=20.5"))

    def test_over_the_wrap_of_millis(self):
        r = self.go("z0xFFFFFFFF", "m20.5", "w299", "sbefore", "w10", "safter")
        self.assertEqual(r["before"], self.ON)
        self.assertTrue(r["after"].startswith("set=0"))
        self.assertTrue(self.go("z0", "m20.5", "w310", "send")["end"].startswith("set=0"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
