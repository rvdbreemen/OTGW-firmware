#!/usr/bin/env python3
"""TASK-3950 (GitHub #754): a closed thermostat port stays closed.

In master mode with OTDenableslave off at boot the thermostat port is never opened. loopOTDirect() still called process()
on it, and the OpenTherm library takes a port with no last edge for a broken reception and makes it ready. So on every
pass otdCloseThermostatPort() (TASK-1728, since beta.815) saw an open port and closed it again: end() writes the
output pin, which was never a GPIO, and the Arduino core logs "IO 11 is not set as GPIO", one line per pass.
Not a matter of the DIYLESS pins: any board in that mode does it, with its own pin number.

Real code under test: the whole library (src/libraries/OpenTherm/src/OpenTherm.cpp, unchanged), class OTDSlaveLine and
otdCloseThermostatPort() cut out of OTDirect.ino. Not real: the clock, the timer driver and the pins; digitalWrite()
follows the rule of the core (esp32-hal-gpio.c: an error line when the pin was never set as GPIO).
test_the_old_class_is_red runs the same scenes with the two overrides of OTDSlaveLine taken out.
Not shown here: the rate on a real unit (one line per pass of the loop task).

Skipped, not passed, without MSVC (the library needs a 32-bit unsigned long, as on the ESP32).

Run: python tests/test_otd_closed_port_3950.py
"""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402
import test_otd_master_line_stale_delay as lib  # noqa: E402  (the stub Arduino.h and driver/gptimer.h)

OTD = lib.OTD_INO.read_text(encoding="utf-8")
PASSES = 1000


def swap(text, old, new):
    assert text.count(old) == 1, f"{old!r} found {text.count(old)} times"
    return text.replace(old, new)


def cut(text, start, end):
    assert text.count(start) == 1, f"{start!r} found {text.count(start)} times"
    a = text.index(start)
    return text[a:text.index(end, a) + len(end)] + "\n"


ARDUINO_H = swap(swap(swap(lib.ARDUINO_H,
                           "inline void pinMode(int, int) {}", "extern bool g_isGpio[64];\ninline void pinMode(int p, int) { g_isGpio[p] = true; }"),
                      "inline void digitalWrite(int, int) {}", "extern int g_errors;\ninline void digitalWrite(int p, int) { if (!g_isGpio[p]) g_errors++; }"),
                 "inline void detachInterrupt(int) {}", "extern int g_detached;\ninline void detachInterrupt(int) { g_detached++; }")

MAIN = r"""
#include "OpenTherm.h"
#include <cstdio>
#include <new>
unsigned long g_us = 1000;
gptimer_t g_timer;
bool g_isGpio[64];
int g_errors = 0, g_detached = 0;
static unsigned long millis() { return g_us / 1000; }
static bool g_master = true;
#define IS_MASTER_MODE() (g_master)
static struct { struct { bool bEnableSlave = false; } otd; } settings;
static struct { struct { bool bThermostatConnected = false; } otd; } state;
static bool otSlaveFramePending = false;
static unsigned long otLastThermostatMs = 0;
static void checkThermostatTimeout() { state.otd.bThermostatConnected = false; }
/*CLASS*/
alignas(OTDSlaveLine) static unsigned char store[sizeof(OTDSlaveLine)];
static OTDSlaveLine* line;
#define otSlave (*line)
/*CLOSE*/
static int g_ok = 0, g_bad = 0;
static void onFrame(unsigned long, OpenThermResponseStatus s) { if (s == OpenThermResponseStatus::SUCCESS) g_ok++; else g_bad++; }
static void isr() {}
static void fresh() {                                   // as at boot: static storage, pins not set up
  memset(store, 0, sizeof(store));
  line = new (store) OTDSlaveLine(13, 11, true);
  for (bool& b : g_isGpio) b = false;
  g_errors = g_detached = g_ok = g_bad = 0;
}
static void passes(int n) { for (int i = 0; i < n; i++) { g_us += 3000; otSlave.process(); otdCloseThermostatPort(); } }   // as loopOTDirect()
static void show(const char* name) {
  printf("%s errors %d detached %d ok %d bad %d ready %d\n", name, g_errors, g_detached, g_ok, g_bad, otSlave.isReady() ? 1 : 0);
}
int main() {
  g_us = 5000000;
  fresh(); passes(@N@); show("never_opened");
  fresh(); otSlave.end(); show("closed_without_being_opened");           // GW=S or the settings page picks master mode
  fresh(); settings.otd.bEnableSlave = true; otSlave.begin(isr, onFrame); passes(100); show("open");
  settings.otd.bEnableSlave = false; passes(@N@); show("switched_off");
  settings.otd.bEnableSlave = true; otSlave.begin(isr, onFrame); passes(100); show("opened_again");
  g_ok = g_bad = 0; otSlave.rxStatus = OpenThermRxStatus::DATA_INVALID; otSlave.process(); show("open_port_reports_a_bad_frame");
  return 0;
}
"""


def run_scenes(otd):
    """{scene: {name: number}} for one text of OTDirect.ino; None without a compiler."""
    main = MAIN.replace("@N@", str(PASSES)).replace("/*CLASS*/", cut(otd, "class OTDSlaveLine : public OpenTherm {", "\n};"))
    main = main.replace("/*CLOSE*/", cut(otd, "static void otdCloseThermostatPort() {", "\n}"))
    with mock.patch.multiple(lib, ARDUINO_H=ARDUINO_H, MAIN_CPP="#include <cstring>\n" + main):
        return lib.run_library(lib.read_lib("OpenTherm.cpp"), lib.read_lib("OpenTherm.h"))


def old_class(otd):
    """OTDirect.ino as it was: OTDSlaveLine without its own process() and end()."""
    text = re.sub(r"^  void (process|end)\(\) \{[^\n]*OpenTherm::\1\(\)[^\n]*\n", "", otd, flags=re.M)
    assert len(otd.splitlines()) - len(text.splitlines()) == 2, "the overrides of OTDSlaveLine were not found"
    return text


class ClosedPort(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = run_scenes(OTD)
        if cls.rows is None:
            raise unittest.SkipTest("no MSVC")

    def test_a_port_that_was_never_opened_is_left_alone(self):
        self.assertEqual(self.rows["never_opened"], {"errors": 0, "detached": 0, "ok": 0, "bad": 0, "ready": 0})

    def test_closing_a_port_that_was_never_opened_writes_no_pin(self):
        self.assertEqual(self.rows["closed_without_being_opened"]["errors"], 0)

    def test_an_open_port_is_closed_once_when_the_setting_goes_off(self):
        self.assertEqual(self.rows["open"]["ready"], 1)
        row = self.rows["switched_off"]
        self.assertEqual((row["errors"], row["detached"], row["ready"]), (0, 1, 0))
        self.assertEqual(row["bad"], self.rows["open"]["bad"], "a closed port reported a frame")

    def test_a_closed_port_opens_again_and_still_hears_frames(self):
        self.assertEqual(self.rows["opened_again"]["ready"], 1)
        self.assertEqual(self.rows["open_port_reports_a_bad_frame"]["bad"], 1)

    def test_the_old_class_is_red(self):
        old = run_scenes(old_class(OTD))
        self.assertEqual(old["never_opened"]["errors"], PASSES, "one error line per pass")
        self.assertEqual(old["switched_off"]["detached"], PASSES, "closed again on every pass")


if __name__ == "__main__":
    unittest.main(verbosity=2)
