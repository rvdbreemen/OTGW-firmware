"""TASK-3339 (ADR-369, ADR-335 Decision 5): two crashes in a row in a start with Ethernet keep Ethernet off until the power was
off.

Runs on the model of test_boot_wire_first_3339.py: the real text of setup() from the [boot-net-order] block up to and including
initEthernet(). One process is one boot; the RTC record goes from boot to boot.

NOT proven here: the reset codes of a real crash, and that the RTC record survives a real crash.
Run: python tests/test_boot_guard_3339.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_boot_wire_first_3339 as wire  # noqa: E402
from test_net_switch_model import func  # noqa: E402

ETH, INO, FW, program = wire.ETH, wire.INO, wire.FW, wire.program


class Guard(wire.Boot):
    CRASH = "exc=1"

    def boots(self, *steps):
        e = None
        for s in steps:
            e = self.boot(s, e["rtc"] if e else None)
        return e

    def assertOff(self, e):
        self.assertEqual(e["chip"], 0, "the chip was started with a closed guard: " + self.out)
        self.assertEqual((e["net"], e["wifi"], e["wifi_ms"]), ("wifi", 1, 0), self.out)
        self.assertRegex(self.out, r"LOG\|\d+\|.*Ethernet.* off.*power", "no log line that says so")

    def test_the_flag_is_set_before_the_hardware_starts(self):
        for force in (0, 1):
            self.assertEqual(self.boot("power=1 link=2000 force=%d" % force)["flag"], 1, self.out)

    def test_two_crashes_keep_ethernet_off_until_the_power_was_off(self):
        two = ("power=1 link=2000", self.CRASH + " link=2000", self.CRASH + " link=2000")
        self.assertOff(self.boots(*two))
        self.assertOff(self.boots(*two, "link=2000"))                      # a software restart does not open it
        self.assertOff(self.boots(*two, "force=1 link=2000 saved=0"))      # by any route
        self.assertEqual(self.boots(*two, "power=1 link=2000")["chip"], 1, self.out)

    def test_a_software_restart_between_two_crashes_does_not_clear_the_count(self):
        self.assertOff(self.boots("power=1 link=2000", self.CRASH + " link=2000", "link=2000", self.CRASH + " link=2000"))

    def test_a_crash_in_a_forced_portal_boot_counts(self):
        self.assertOff(self.boots("power=1 force=1 link=2000", self.CRASH + " force=1 link=2000", self.CRASH + " link=2000"))

    def test_120_seconds_of_uptime_clear_it(self):
        e = self.boots("power=1 link=2000 up=121", self.CRASH + " link=2000 up=121", self.CRASH + " link=2000 up=121", self.CRASH + " link=2000")
        self.assertEqual(e["chip"], 1, self.out)

    def test_uptime_does_not_open_a_closed_guard(self):
        two = ("power=1 link=2000", self.CRASH + " link=2000", self.CRASH + " link=2000 up=121")
        self.assertOff(self.boots(*two, "link=2000 up=500", "link=2000"))

    def test_a_crash_without_the_chip_does_not_count(self):
        e = self.boots("power=1 chip=0", self.CRASH + " chip=0", self.CRASH + " chip=0", self.CRASH + " chip=0")
        self.assertEqual(e["chip"], 1, self.out)   # it still looks for the chip


    def test_a_crash_on_a_classic_does_not_count(self):
        c = self.CRASH + " otgw32=0"
        self.assertEqual(self.boots("power=1 otgw32=0", c, c, c, self.CRASH + " link=2000")["chip"], 1, self.out)

    def test_a_board_that_cannot_be_an_otgw32_leaves_the_record_alone(self):
        e = self.boot("possible=0 otgw32=0 exc=1", "0123456789abcdef")
        self.assertEqual(e["rtc"], "0123456789abcdef", self.out)


class Wiring(unittest.TestCase):
    """Read from the source: the banner and loop() are too wide to run here."""

    def test_the_telnet_banner_says_that_ethernet_is_off(self):
        net = (FW / "networkStuff.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertRegex(func(net, "static void sendTelnetBanner(const char* ip)\n{"),
                         r"if \(ethOffByGuard\(\)\) debugTelnet\.println\(F\(\"\s+Ethernet is off: [^\"]*power")

    def test_loop_keeps_the_time(self):
        self.assertEqual(INO.count("  bootGuardTick();"), 1)
        self.assertGreater(INO.index("  bootGuardTick();"), INO.index("\nvoid loop()"))


class Mutants(wire.Boot):
    """Every line of the guard has a wrong variant that changes what a list of starts does."""

    LISTS = (("power=1", "exc=1", "exc=1"),
             ("power=1 chip=0", "exc=1 chip=0", "exc=1 chip=0", "exc=1"),
             ("power=1 otgw32=0", "exc=1 otgw32=0", "exc=1 otgw32=0", "exc=1"),
             ("power=1", "exc=1", "exc=1 up=121", "up=121", ""),
             ("power=1 up=121", "exc=1 up=121", "exc=1 up=121", "exc=1"),
             ("power=1", "exc=1", "exc=1", "power=1"))
    WRONG = {
        "the flag is never set": ("  if (!ethOffByGuard()) bootGuardEnterEarly(g_rtcBootGuard);\n", ""),
        "a closed guard sets the flag": ("  if (!ethOffByGuard()) bootGuardEnterEarly", "  bootGuardEnterEarly"),
        "a missing chip counts": ("  else bootGuardDrop();\n", ""),
        "a Classic counts": ("  if (!isConfirmedOtgw32()) bootGuardDrop();\n  else if (", "  if ("),
        "the start does not ask the guard": ("  if (ethBegun || ethOffByGuard()) return;\n", "  if (ethBegun) return;\n"),
        "the wait does not ask the guard": ("  if (!isConfirmedOtgw32() || ethOffByGuard()) return false;\n", "  if (!isConfirmedOtgw32()) return false;\n"),
        "the uptime clears nothing": ("  if (bootGuardStableDue(millis())) bootGuardStable(g_rtcBootGuard);\n", ""),
        "a power-on is not looked at": ("bootResetKind(platformIsResetButtonOrPowerOn(),", "bootResetKind(false,"),
    }

    def chips(self, exe=None):
        out = []
        for steps in self.LISTS:
            rtc = None
            for s in steps:
                e = self.boot(s, rtc, exe)
                rtc = e["rtc"]
                out.append(e["chip"])
        return out

    def test_each_wrong_variant_is_seen(self):
        right = self.chips()
        missed = []
        for i, (name, (a, b)) in enumerate(self.WRONG.items()):
            self.assertEqual(ETH.count(a), 1, name)
            exe = self.build(program(ETH.replace(a, b)), "wrong%d" % i)
            if self.chips(exe) == right:
                missed.append(name)
        self.assertEqual(missed, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
