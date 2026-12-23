#!/usr/bin/env python3
"""TASK-3694 (ADR-320 P3): the day-part of a tuner hour and the simulated outside temperature use the time zone of the settings, not UTC.

REAL CODE: the whole SATcontrol.ino as tests/test_sat_loop_integration.py compiles it. Called here: satTuneLocalHourOfStart(), satSimOutdoorTemp()
and satLocalClock(). STUBS: time() gives the instant the test sets; localtime_r() gives UTC, as on the firmware, where no TZ is set; AceTime is the
small model in sat_loop_stubs.h (UTC, Europe/Amsterdam, unknown zone). What the real AceTime library returns is not tested here.

The expected hours come from zoneinfo-free constants: CET = UTC+1, CEST = UTC+2, change at 01:00 UTC on 28 March and 31 October 2027.
Old-vs-fix: OTGW_SAT_INO points at another copy of SATcontrol.ino; the old code gives UTC hours and goes red.

Run: python tests/test_sat_local_hour_3694.py
"""
import calendar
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
import test_sat_loop_integration as I  # noqa: E402

_TMP = tempfile.TemporaryDirectory()
_EXE = {}
AMS = "Europe/Amsterdam"


def utc(y, mo, d, h, mi=0):
    return calendar.timegm((y, mo, d, h, mi, 0))


def source():
    p = os.environ.get("OTGW_SAT_INO")
    return Path(p).read_text(encoding="utf-8", errors="replace") if p else B.rd(B.FW / "SATcontrol.ino")


def build(name="base", src=None):
    if name in _EXE:
        return _EXE[name]
    drv = I.driver_with_tuner()
    old = "    else return 2;"
    assert drv.count(old) == 1
    drv = drv.replace(old, """    else if (!strcmp(cmd, "wall")) { g_wallBase = (time_t)atoll(a); g_wallBaseMs = g_ms; }
    else if (!strcmp(cmd, "zone")) strlcpy(settings.ntp.sTimezone, a, sizeof(settings.ntp.sTimezone));
    else if (!strcmp(cmd, "ntpset")) g_ntp = atoi(a) != 0;
    else if (!strcmp(cmd, "hourof")) { uint8_t h = 99; const bool ok = satTuneLocalHourOfStart((uint32_t)atoll(a), h); printf("HOUR %d %d\\n", (int)ok, (int)h); }
    else if (!strcmp(cmd, "simout")) { state.sat.weather.bValid = false; printf("SIMOUT %.3f\\n", (double)satSimOutdoorTemp()); }
""" + old)
    d = Path(_TMP.name) / name
    d.mkdir()
    cpp = I.with_tuner_environment(B.assemble(driver=drv, overrides={"SATcontrol.ino": src or source()}))
    (d / "t.cpp").write_text(cpp, encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler (MSVC) found")
    if rc != 0:
        raise RuntimeError("host compile failed for %s:\n%s" % (name, out[-3000:]))
    _EXE[name] = d / "t.exe"
    return _EXE[name]


def ask(lines, name="base", src=None):
    r = subprocess.run([str(build(name, src))], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, (r.returncode, r.stdout[-500:], r.stderr[-500:])
    return r.stdout


def hour(at, ago_s=0, zone=AMS, extra=(), **kw):
    m = re.search(r"^HOUR (\d) (\d+)$", ask(["zone " + zone, "wall %d" % at, *extra, "hourof %d" % (ago_s * 1000)], **kw), re.M)
    return int(m.group(2)) if m.group(1) == "1" else None


def simout(at, zone=AMS, **kw):
    return float(re.search(r"^SIMOUT (\S+)$", ask(["zone " + zone, "wall %d" % at, "simout"], **kw), re.M).group(1))


class LocalHour(unittest.TestCase):
    def test_winter_is_utc_plus_1(self):
        self.assertEqual(hour(utc(2027, 1, 15, 5, 30)), 6)

    def test_summer_is_utc_plus_2(self):
        self.assertEqual(hour(utc(2027, 7, 15, 4, 30)), 6)

    def test_the_age_is_taken_off_before_the_conversion(self):
        self.assertEqual(hour(utc(2027, 1, 15, 23, 10), ago_s=1800), 23)   # 22:40 UTC = 23:40 CET, while now is 00:10 CET

    def test_change_to_summer_time(self):
        t = utc(2027, 3, 28, 1)   # 02:00 CET becomes 03:00 CEST
        self.assertEqual((hour(t - 60), hour(t), hour(t + 1800, ago_s=3600)), (1, 3, 1))

    def test_change_to_winter_time(self):
        t = utc(2027, 10, 31, 1)   # 03:00 CEST becomes 02:00 CET: the hour 02 comes twice
        self.assertEqual((hour(t - 3601), hour(t - 60), hour(t), hour(t + 3600)), (1, 2, 2, 3))

    def test_utc_setting_and_unknown_zone_give_utc(self):
        self.assertEqual(hour(utc(2027, 7, 15, 4, 30), zone="Etc/UTC"), 4)
        self.assertEqual(hour(utc(2027, 7, 15, 4, 30), zone="Not/AZone"), 4)

    def test_no_clock_gives_no_hour(self):
        self.assertIsNone(hour(utc(2027, 1, 15, 5), extra=["ntpset 0"]))
        self.assertIsNone(hour(utc(2019, 12, 31, 23, 59)))
        self.assertEqual(hour(utc(2020, 1, 1, 0)), 1)


class SimulatedOutsideTemperature(unittest.TestCase):
    """8 C on average, 6 C swing, coldest at 05:00 local, warmest at 17:00 local."""

    def test_coldest_and_warmest_hour_are_local(self):
        self.assertAlmostEqual(simout(utc(2027, 1, 15, 4)), 2.0, places=2)
        self.assertAlmostEqual(simout(utc(2027, 7, 15, 3)), 2.0, places=2)
        self.assertAlmostEqual(simout(utc(2027, 7, 15, 15)), 14.0, places=2)

    def test_the_minutes_count(self):
        self.assertAlmostEqual(simout(utc(2027, 1, 15, 4, 30)), 2.5, places=2)


class Guards(unittest.TestCase):
    def test_mutant_unknown_zone_not_replaced_goes_red(self):
        src = source()
        old = "if (tz.isError()) tz = TimeZone();"
        if old not in src:
            self.skipTest("old code")
        self.assertNotEqual(hour(utc(2027, 7, 15, 4, 30), zone="Not/AZone", name="m_err", src=src.replace(old, "")), 4)

    def test_the_only_localtime_r_left_checks_the_year(self):
        code = re.sub(r"//[^\n]*", "", source())
        self.assertEqual(code.count("localtime_r("), 1)
        body = code[code.index("static uint32_t satTuneNowEpoch()"):]
        self.assertIn("localtime_r(", body[:body.index("\n}")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
