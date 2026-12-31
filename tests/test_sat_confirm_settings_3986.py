#!/usr/bin/env python3
"""TASK-3986 / ADR-439 step 2: the two settings of the SAT confirmation timeout.

SATconfirmtimeout (minutes, 0 = off, the default) is a normal setting. SATstopreason (1 = the confirmation was missing) is internal: it is
stored, but nobody can set it from outside. No setting has an MQTT command: a retained 0 would take the protection away at each reconnect.

HOST evidence: the real settings structs, the real lines of writeSettings() and the real updateSetting() branches are compiled and
run a round trip. The lists (GET, POST, whole numbers, MQTT, hidden row) are read from the sources.
NOT run here: the settings file itself on LittleFS.
Run: python tests/test_sat_confirm_settings_3986.py
"""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import sat_loop_build as loop  # real_types(), cl_compile(): g++, clang++ or MSVC

FW = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
KEYS = ("SATconfirmtimeout", "SATstopreason")

CPP = r"""
#include <Arduino.h>
#include <platform.h>
#include <string>
@@TYPES@@
#include "SATconfirm.h"
static void satConfirmStartPeriod() {}   // STUB: tests/test_sat_confirm_stop_3986.py
struct File {};
static std::string g_file;
static void writeJsonIntKV(File&, const __FlashStringHelper* key, long v) { g_file += std::string(reinterpret_cast<const char*>(key)) + "=" + std::to_string(v) + "\n"; }
static void writeBoth() { File file; g_file.clear();
@@WRITE@@
}
static void updateSetting(const char* field, const char* newValue) {
@@SET@@
}
// each argument: <key>=<value> sets one, "write" prints the lines of the file, "boot" starts again from the defaults and that file
int main(int argc, char** argv) {
  writeBoth();
  for (int i = 1; i < argc; i++) {
    std::string a(argv[i]);
    if (a == "boot") {
      settings = OTGWSettings();
      for (size_t p = 0, e; (e = g_file.find('\n', p)) != std::string::npos; p = e + 1) {
        const std::string line = g_file.substr(p, e - p); const size_t eq = line.find('=');
        updateSetting(line.substr(0, eq).c_str(), line.substr(eq + 1).c_str());
      }
    } else { const size_t eq = a.find('='); updateSetting(a.substr(0, eq).c_str(), a.substr(eq + 1).c_str()); writeBoth(); }
  }
  writeBoth();
  fputs(g_file.c_str(), stdout);
  return 0;
}
"""


def text(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def listed(src, name):
    """The names in a PROGMEM list of texts."""
    i = src.index("%s[] = {" % name)
    return re.findall(r'"([^"]+)"', re.sub(r"//[^\n]*", "", src[i:src.index("};", i)]))


class Settings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.st, cls.rest, cls.mqtt = text("settingStuff.ino"), text("restAPI.ino"), text("MQTTstuff.ino")
        write = "".join(re.search(r'^  writeJsonIntKV\(file, F\("%s"\).*\n' % k, cls.st, re.M).group(0) for k in KEYS)
        sets = "  if (false) {}\n" + "".join(re.search(r'^  else if \(strcasecmp_P\(field, PSTR\("%s"\)\) == 0\)(?: \{[^\n]*\n.*?^  \}\n| [^\n]*\n)' % k, cls.st, re.M | re.S).group(0) for k in KEYS)
        cls.tmp = tempfile.TemporaryDirectory(prefix="confirmset_")
        cpp, cls.exe = Path(cls.tmp.name) / "t.cpp", Path(cls.tmp.name) / "t.exe"
        cpp.write_text(CPP.replace("@@TYPES@@", loop.real_types()).replace("@@WRITE@@", write).replace("@@SET@@", sets), encoding="utf-8")
        rc, out = loop.cl_compile(cpp, cls.exe)
        if rc is None:
            raise unittest.SkipTest(out)
        if rc:
            raise AssertionError("the harness does not compile:\n" + "\n".join(ln for ln in out.splitlines() if "error" in ln)[:3000])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def stored(self, *steps):
        out = subprocess.run([str(self.exe), *steps], capture_output=True, text=True, check=True).stdout
        return tuple(int(dict(ln.split("=") for ln in out.splitlines())[k]) for k in KEYS)

    def test_a_file_without_the_keys_gives_off_and_no_reason(self):
        self.assertEqual(self.stored(), (0, 0))

    def test_both_are_the_same_after_a_restart(self):
        self.assertEqual(self.stored("SATconfirmtimeout=15", "SATstopreason=1", "boot"), (15, 1))
        self.assertEqual(self.stored("SATconfirmtimeout=240", "boot", "boot"), (240, 0))

    def test_the_timeout_is_stored_within_its_limits(self):
        got = {v: self.stored("SATconfirmtimeout=" + v)[0] for v in ("0", "1", "2", "2.0", "240", "241", "99999", "-1")}
        self.assertEqual(got, {"0": 0, "1": 2, "2": 2, "2.0": 2, "240": 240, "241": 240, "99999": 240, "-1": 0})

    def test_the_reason_goes_when_the_timeout_goes_to_0(self):
        """The block of SATmqttfallback after a stop ends then (ADR-439 point 14); another timeout keeps it."""
        self.assertEqual(self.stored("SATconfirmtimeout=15", "SATstopreason=1", "SATconfirmtimeout=0"), (0, 0))
        self.assertEqual(self.stored("SATconfirmtimeout=15", "SATstopreason=1", "SATconfirmtimeout=30"), (30, 1))

    def test_the_timeout_is_in_the_get_and_may_be_posted(self):
        self.assertRegex(self.rest, r'addInt ?\(F\("satconfirmtimeout"\), settings\.sat\.\w+, "i", 0, 240\);')
        self.assertIn("satconfirmtimeout", listed(self.rest, "knownSettings"))

    def test_the_reason_cannot_be_read_or_set_from_outside(self):
        self.assertNotIn("satstopreason", listed(self.rest, "knownSettings"))
        self.assertNotIn("satstopreason", self.rest.lower())

    def test_neither_has_an_mqtt_command(self):
        for k in KEYS:
            self.assertNotIn(k.lower(), self.mqtt.lower())

    def test_both_take_a_whole_number_only(self):
        ints = listed(self.st, "intSettings")
        for k in KEYS:
            self.assertIn(k.lower(), ints)

    def test_the_page_does_not_show_the_timeout_yet(self):
        """The protection is only half there until the last step; before that nobody may switch it on by accident."""
        js = text("data/v2.js")
        self.assertRegex(js, r"var SET_HIDE_ROW = \{[^}]*\bsatconfirmtimeout: 1\b")


if __name__ == "__main__":
    unittest.main(verbosity=2)
