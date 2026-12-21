#!/usr/bin/env python3
"""TASK-3339 / ADR-335 U1 (pure decisions, no wiring): an OTGW32 tries Ethernet before the WiFi setup portal.

Units 1 and 2 (AC1, AC2, AC9): the real boot-decision code, src/OTGW-firmware/BootEarlyPath.h, is compiled on the host
(nothing is re-implemented here; the header has no Arduino dependency on purpose).
  - bootEarlyPathAllowed(): the four conditions of ADR-335 Decision 1; each false on its own gives the
    portal-first order of today.
  - bootLinkRule(): the three link outcomes of Decision 3, decided on the physical link first.
  - the boot-loop guard of Decision 5 as Robert decided it (option B, DM 1580900184504672380): only a crash counts.
    bootResetKind() classifies a reset (power-on / crash / other); bootGuardNormalise() applies it.
  - RawCodes: every raw ESP32-S3 reset code (and, for a software reset, every stored hint) goes through the REAL
    platformExccause() and platformIsResetButtonOrPowerOn(), sliced out of src/libraries/Platform/src/platform_esp32.h,
    and through bootResetKind(), so a change in either shim breaks this test. The step raw code -> esp_reset_reason() is
    IDF code, not ours: it is a FIXTURE here (idf_fold in RAWMAIN), transcribed from framework-espidf 3.50501
    components/esp_system/port/soc/esp32s3/reset_reason.c, the nearest readable source: the pinned Arduino libs are the
    prebuilt 5.5.0+sha.9bb7aa84fe, so the fixture is not proven byte-identical to them. test_fixture_matches_idf_source
    compares the fixture with that file when it is installed and skips only that comparison when it is not.
OTGW_BOOT_EARLY_H points at another copy (old-vs-fix runs). Against the header of option A (every restart counts) the
build fails (BootResetKind does not exist): that red is structural. The behavioural red is MutantGate: it proves the
checks go red on a decision that drops a condition, on a link rule that trusts the address without the physical link,
on option A itself (a software restart counts like a crash), and on each wrong way to count.

Not covered here (bench, ADR-335 Verification): the real W5500, WiFiManager, the portal itself, the order of
setup() (source-order guards live in tests/test_boot_early_order.py), and a real crash of the unit (no deliberate-crash
command exists in the firmware).

Run: python tests/test_boot_early_ethernet.py
"""
import itertools
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
HDR = Path(os.environ.get("OTGW_BOOT_EARLY_H", REPO / "src" / "OTGW-firmware" / "BootEarlyPath.h"))

MAIN = r"""
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include "HDR"
int main(int argc, char** argv) {
  if (argc >= 7 && !strcmp(argv[1], "early")) {
    printf("%d\n", bootEarlyPathAllowed(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), atoi(argv[6])) ? 1 : 0);
  } else if (argc >= 10 && !strcmp(argv[1], "net")) {
    printf("%d\n", (int)bootNetworkChoice(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), atoi(argv[6]),
                                           atoi(argv[7]), atoi(argv[8]), (uint32_t)atol(argv[9])));
  } else if (argc >= 6 && !strcmp(argv[1], "link")) {
    printf("%d\n", (int)bootLinkRule(atoi(argv[2]), atoi(argv[3]), (uint32_t)atol(argv[4]), (uint32_t)atol(argv[5])));
  } else if (!strcmp(argv[1], "kind") && argc >= 4) {
    printf("%d\n", (int)bootResetKind(atoi(argv[2]) != 0, (uint32_t)atol(argv[3])));
  } else if (!strcmp(argv[1], "guard")) {
    // one token per boot, in order. P power-on boot; W boot after a software restart or a USB reset (exccause 0);
    // C boot after a crash (exccause 1); M like W with a corrupted magic; n like W but this boot does not take the
    // early path (stored WiFi, forced portal): prints '-'; s = the previous early boot reached BOOT_STABLE_MS.
    // Output: 1 = the boot takes the early path, 0 = portal first, - = a boot that was never eligible.
    static BootEarlyGuard g = { 0x12345678UL, 77, 9, {0, 0} };   // random RTC_NOINIT content
    for (int i = 2; i < argc; i++) {
      const char c = argv[i][0];
      if (c == 's') { bootGuardStable(g); continue; }
      if (c == 'M') g.magic = 0xDEADBEEFUL;
      bootGuardNormalise(g, bootResetKind(c == 'P', c == 'C' ? 1u : 0u));
      if (c == 'n') { printf("-"); continue; }
      const bool allowed = bootGuardAllows(g);
      if (allowed) bootGuardEnterEarly(g);
      printf("%d", allowed ? 1 : 0);
    }
    printf("\n");
  } else if (!strcmp(argv[1], "stable")) {
    printf("%d\n", bootGuardStableDue((uint32_t)atol(argv[2])) ? 1 : 0);
  } else if (!strcmp(argv[1], "size")) {
    printf("%u\n", (unsigned)sizeof(BootEarlyGuard));
  } else if (!strcmp(argv[1], "consts")) {
    printf("%lu\n", (unsigned long)BOOT_ETH_DHCP_WAIT_MS);
  } else if (!strcmp(argv[1], "poll") && argc >= 6) {
    // TASK-3339 AC2 / ADR-363: the DHCP wait is a deadline the caller polls, one call per loop pass. argv: stored policy
    // linkLostAtMs addressAtMs stepMs (a negative time = never). Prints "<choice> <at ms> <calls>": the first pass whose
    // answer is not WAIT. Every call returns at once: the function has no clock and no delay, the caller passes the time.
    const long lost = atol(argv[4]), addr = atol(argv[5]), step = argc >= 7 ? atol(argv[6]) : 50;
    long t = 0, calls = 0; int c = 2;
    for (; t <= 60000; t += step) {
      calls++;
      c = (int)bootNetworkChoice(atoi(argv[2]), 0, 1, 1, atoi(argv[3]), !(lost >= 0 && t >= lost), addr >= 0 && t >= addr, (uint32_t)t);
      if (c != 2) break;
    }
    printf("%d %ld %ld\n", c, t, calls);
  }
  return 0;
}
"""


def build(hdr: Path, tmp: Path, name: str) -> Path:
    if not hdr.exists():
        raise unittest.SkipTest("no header") if False else AssertionError("header missing: " + str(hdr))
    cpp = tmp / (name + ".cpp")
    cpp.write_text(MAIN.replace("HDR", hdr.as_posix()), encoding="utf-8")
    exe = compile_cpp(cpp, tmp / (name + ".exe"))
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    return exe


def run(exe: Path, *args) -> str:
    return subprocess.run([str(exe), *map(str, args)], capture_output=True, text=True, check=True).stdout.strip()


# BootLinkOutcome values, as declared in the header
WAIT, SKIP_PORTAL, PORTAL_NO_LINK, PORTAL_NO_ADDRESS = 0, 1, 2, 3


class Base(unittest.TestCase):
    HDR = HDR
    NAME = "real"

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(cls.HDR, Path(cls.tmp.name), cls.NAME)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()


class EarlyPath(Base):
    def test_the_conditions_with_the_wire_first_policy_off(self):
        # args: storedWifi forcePortal guardAllows hwPossible earlyWithStoredWifi=0 (ADR-335 as accepted: without stored WiFi only)
        for stored, force, guard, hw in itertools.product((0, 1), repeat=4):
            want = (not stored) and (not force) and guard and hw
            self.assertEqual(run(self.exe, "early", stored, force, guard, hw, 0), "1" if want else "0", (stored, force, guard, hw))

    def test_the_conditions_with_the_wire_first_policy_on(self):
        # earlyWithStoredWifi=1 (the task's every-boot scope): the stored WiFi term no longer blocks
        for stored, force, guard, hw in itertools.product((0, 1), repeat=4):
            want = (not force) and guard and hw
            self.assertEqual(run(self.exe, "early", stored, force, guard, hw, 1), "1" if want else "0", (stored, force, guard, hw))

    def test_each_condition_false_on_its_own_gives_portal_first_in_both_policies(self):
        for policy in (0, 1):
            base = dict(stored=0, force=0, guard=1, hw=1)
            self.assertEqual(run(self.exe, "early", *base.values(), policy), "1")
            for k, bad in (("force", 1), ("guard", 0), ("hw", 0)):
                args = dict(base); args[k] = bad
                self.assertEqual(run(self.exe, "early", *args.values(), policy), "0", (policy, k))

    def test_stored_wifi_only_matters_when_the_policy_is_off(self):
        self.assertEqual(run(self.exe, "early", 1, 0, 1, 1, 0), "0")
        self.assertEqual(run(self.exe, "early", 1, 0, 1, 1, 1), "1")


class NetworkChoice(Base):
    """bootNetworkChoice(): the one decision the boot takes before startWiFi (TASK-3339 AC1). 0 today, 1 wire, 2 wait."""
    def net(self, stored, force, guard, hw, policy, link, addr, waited):
        return int(run(self.exe, "net", stored, force, guard, hw, policy, link, addr, waited))

    def test_the_wire_is_taken_when_link_and_address_are_there_with_and_without_stored_wifi(self):
        self.assertEqual(self.net(0, 0, 1, 1, 0, 1, 1, 0), 1)
        self.assertEqual(self.net(0, 0, 1, 1, 1, 1, 1, 0), 1)
        self.assertEqual(self.net(1, 0, 1, 1, 1, 1, 1, 0), 1)     # stored WiFi, wire first policy: the wire wins
        self.assertEqual(self.net(1, 0, 1, 1, 0, 1, 1, 0), 0)     # stored WiFi, ADR text policy: today's order

    def test_no_link_goes_on_at_once_and_no_address_after_the_wait_gives_todays_order(self):
        w = 10000
        for stored in (0, 1):
            self.assertEqual(self.net(stored, 0, 1, 1, 1, 0, 0, 0), 0)          # no link at the probe: no wait at all (ADR-363)
            self.assertEqual(self.net(stored, 0, 1, 1, 1, 0, 0, w - 1), 0)
            self.assertEqual(self.net(stored, 0, 1, 1, 1, 1, 0, 0), 2)          # link up: the DHCP wait runs
            self.assertEqual(self.net(stored, 0, 1, 1, 1, 1, 0, w - 1), 2)
            self.assertEqual(self.net(stored, 0, 1, 1, 1, 1, 0, w), 0)          # link without address when the wait ends
            self.assertEqual(self.net(stored, 0, 1, 1, 1, 0, 1, 0), 0)          # an address without the physical link

    def test_a_forced_portal_a_closed_guard_and_a_classic_never_take_the_wire(self):
        for policy in (0, 1):
            self.assertEqual(self.net(0, 1, 1, 1, policy, 1, 1, 0), 0)   # triple reset
            self.assertEqual(self.net(0, 0, 0, 1, policy, 1, 1, 0), 0)   # boot-loop guard closed
            self.assertEqual(self.net(0, 0, 1, 0, policy, 1, 1, 0), 0)   # Classic or LOLIN module

    def test_one_wait_the_same_with_and_without_stored_wifi(self):
        self.assertEqual(run(self.exe, "consts").split(), ["10000"])   # ONE named constant (ADR-363, not measured)
        for stored in (0, 1):
            self.assertEqual(self.net(stored, 0, 1, 1, 1, 1, 0, 5000), 2)   # link up, no address: still waiting at 5 s
            self.assertEqual(self.net(stored, 0, 1, 1, 1, 1, 0, 9999), 2)
            self.assertEqual(self.net(stored, 0, 1, 1, 1, 1, 0, 10000), 0)

    def poll(self, stored, policy, lost, addr, step=50):
        c, at, calls = run(self.exe, "poll", stored, policy, lost, addr, step).split()
        return int(c), int(at), int(calls)

    def test_the_wait_is_a_deadline_polled_per_loop_pass_never_a_blocking_wait(self):
        # One call per simulated loop pass (50 ms apart). Every call before the deadline answers WAIT and returns, so
        # neither setup() nor a loop pass waits inside the decision (ADR-363 clarification 2026-12-21).
        self.assertEqual(self.poll(1, 1, -1, -1), (0, 10000, 201))      # link, never an address: today's order AT the deadline
        self.assertEqual(self.poll(1, 1, -1, 1200), (1, 1200, 25))      # the address arrives at 1.2 s: the wire, that pass
        self.assertEqual(self.poll(0, 1, -1, 9950), (1, 9950, 200))     # just inside the wait
        self.assertEqual(self.poll(1, 1, 3000, -1), (0, 3000, 61))      # the cable goes at 3 s: on to WiFi at once
        self.assertEqual(self.poll(1, 1, 0, -1), (0, 0, 1))             # no link at the probe: the first call, no wait
        self.assertEqual(self.poll(1, 1, -1, -1, 5), (0, 10000, 2001))  # a faster loop only means more calls

    def test_the_decision_code_has_no_clock_and_no_delay(self):
        src = re.sub(r"//[^\n]*", "", HDR.read_text(encoding="utf-8"))
        for word in ("delay(", "millis(", "while (", "while(", "vTaskDelay", "yield("):
            self.assertNotIn(word, src, "BootEarlyPath.h must stay a pure decision: " + word)


class LinkRule(Base):
    def rule(self, link, addr, waited, wait=None):
        w = wait if wait is not None else int(run(self.exe, "consts").split()[0])
        return int(run(self.exe, "link", link, addr, waited, w))

    def test_link_with_address_skips_the_portal_at_once(self):
        self.assertEqual(self.rule(1, 1, 0), SKIP_PORTAL)
        self.assertEqual(self.rule(1, 1, 5000), SKIP_PORTAL)

    def test_link_without_address_waits_then_opens_the_portal(self):
        w = int(run(self.exe, "consts").split()[0])
        self.assertEqual(self.rule(1, 0, w - 1), WAIT)
        self.assertEqual(self.rule(1, 0, w), PORTAL_NO_ADDRESS)
        self.assertEqual(self.rule(1, 0, w + 5000), PORTAL_NO_ADDRESS)

    def test_no_link_goes_on_at_once_without_a_wait(self):
        w = int(run(self.exe, "consts").split()[0])
        self.assertEqual(self.rule(0, 0, 0), PORTAL_NO_LINK)        # ADR-363: the probe is link-only, no wait for a cable
        self.assertEqual(self.rule(0, 0, w - 1), PORTAL_NO_LINK)
        self.assertEqual(self.rule(0, 0, w), PORTAL_NO_LINK)

    def test_an_address_without_the_physical_link_never_skips_the_portal(self):
        w = int(run(self.exe, "consts").split()[0])
        self.assertEqual(self.rule(0, 1, 0), PORTAL_NO_LINK)
        self.assertEqual(self.rule(0, 1, w), PORTAL_NO_LINK)

    def test_the_wait_is_one_named_starting_value(self):
        self.assertEqual(run(self.exe, "consts").split(), ["10000"])


class Guard(Base):
    def seq(self, *tokens):
        return run(self.exe, "guard", *tokens)

    def test_random_rtc_content_is_reset_by_the_wrong_magic(self):
        self.assertEqual(self.seq("W"), "1")

    def test_crash_software_restart_crash_closes_the_guard(self):
        # boot 1 early; boot 2 after a crash (count 1); boot 3 after a software restart (count kept); boot 4 after a crash (count 2)
        self.assertEqual(self.seq("P", "C", "W", "C", "W"), "11100")

    def test_two_crashed_early_boots_then_portal_first(self):
        self.assertEqual(self.seq("P", "C", "C", "C"), "1100")

    def test_any_number_of_software_restarts_never_closes_the_guard(self):
        # portal-timeout restarts, OTA and REST reboots read as a software reset: option A closed the guard after two of them
        self.assertEqual(self.seq("P", "W", "W", "W", "W", "W", "W"), "1111111")

    def test_a_usb_reset_keeps_the_count(self):
        # a USB reset has exccause 0 like a software restart (RawCodes proves raw 0x15 and 0x16 map to it)
        self.assertEqual(self.seq("P", "C", "W", "W", "C"), "11110")

    def test_a_power_on_clears_the_count_and_allows_a_new_round_of_two_early_tries(self):
        self.assertEqual(self.seq("P", "C", "C", "P", "C", "C"), "110110")

    def test_a_stable_run_clears_the_count(self):
        self.assertEqual(self.seq("P", "C", "s", "C", "C", "C"), "11110")
        self.assertEqual(self.seq("P", "C", "C", "C"), "1100")   # without the stable run the same crashes close it

    def test_a_wrong_magic_resets_the_guard(self):
        self.assertEqual(self.seq("P", "C", "C", "M", "C"), "11011")

    def test_a_blocked_unit_stays_portal_first_until_a_power_on(self):
        self.assertEqual(self.seq("P", "C", "C", "W", "W", "C", "W", "P"), "11000001")

    def test_a_crash_is_only_counted_for_the_boot_directly_after_an_early_boot(self):
        # boot 2 does not take the early path (stored WiFi): it consumes the flag, so the crash after it counts nothing
        self.assertEqual(self.seq("P", "n", "C", "C"), "1-11")

    def test_the_record_is_eight_bytes_and_carries_the_magic(self):
        # 8 B fits the RTC slow budget next to the FS-OTA snapshot (ADR-239); the magic makes random RTC content harmless
        self.assertEqual(run(self.exe, "size"), "8")
        self.assertIn("0x4F544542UL", HDR.read_text(encoding="utf-8"))

    def test_stable_means_120_s_of_uptime(self):
        self.assertEqual(run(self.exe, "stable", 119999), "0")
        self.assertEqual(run(self.exe, "stable", 120000), "1")

    def test_the_reset_kind_follows_the_two_platform_shims(self):
        # powerOn exccause -> kind (0 power-on, 1 crash, 2 other)
        for power_on, exc, want in ((1, 0, 0), (1, 3, 0), (0, 0, 2), (0, 1, 1), (0, 2, 1), (0, 3, 1), (0, 4, 1), (0, 5, 1), (0, 6, 2)):
            self.assertEqual(run(self.exe, "kind", power_on, exc), str(want), (power_on, exc))


# esp_reset_reason_t as declared in esp-idf esp_system.h
RST = dict(UNKNOWN=0, POWERON=1, EXT=2, SW=3, PANIC=4, INT_WDT=5, TASK_WDT=6, WDT=7, DEEPSLEEP=8, BROWNOUT=9, SDIO=10,
           USB=11, JTAG=12, EFUSE=13, PWR_GLITCH=14, CPU_LOCKUP=15)

PLATFORM_H = REPO / "src" / "libraries" / "Platform" / "src" / "platform_esp32.h"

RAWMAIN = r"""
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
enum esp_reset_reason_t { ESP_RST_UNKNOWN, ESP_RST_POWERON, ESP_RST_EXT, ESP_RST_SW, ESP_RST_PANIC, ESP_RST_INT_WDT,
  ESP_RST_TASK_WDT, ESP_RST_WDT, ESP_RST_DEEPSLEEP, ESP_RST_BROWNOUT, ESP_RST_SDIO, ESP_RST_USB, ESP_RST_JTAG,
  ESP_RST_EFUSE, ESP_RST_PWR_GLITCH, ESP_RST_CPU_LOCKUP };
static esp_reset_reason_t g_reason = ESP_RST_UNKNOWN;
static esp_reset_reason_t esp_reset_reason() { return g_reason; }
#include "HDR"

// ---- the two real shims, sliced out of platform_esp32.h ----
SLICES

// ---- FIXTURE: get_reset_reason() of framework-espidf 3.50501 esp32s3/reset_reason.c (not our code) ----
static esp_reset_reason_t idf_fold(unsigned raw, esp_reset_reason_t hint) {
  switch (raw) {
    case 0x01: return ESP_RST_POWERON;
    case 0x03: case 0x0C:
      if (hint == ESP_RST_PANIC || hint == ESP_RST_BROWNOUT || hint == ESP_RST_TASK_WDT || hint == ESP_RST_INT_WDT) return hint;
      return ESP_RST_SW;
    case 0x05: return ESP_RST_DEEPSLEEP;
    case 0x07: return ESP_RST_TASK_WDT;
    case 0x08: return ESP_RST_INT_WDT;
    case 0x09: case 0x10: case 0x12: case 0x0D: case 0x0B: case 0x11: return ESP_RST_WDT;
    case 0x0F: return ESP_RST_BROWNOUT;
    case 0x15: case 0x16: return ESP_RST_USB;
    default: return ESP_RST_UNKNOWN;
  }
}

int main(int argc, char** argv) {
  if (argc >= 4 && !strcmp(argv[1], "raw")) {
    g_reason = idf_fold((unsigned)strtoul(argv[2], nullptr, 0), (esp_reset_reason_t)atoi(argv[3]));
  } else if (argc >= 3 && !strcmp(argv[1], "enum")) {
    g_reason = (esp_reset_reason_t)atoi(argv[2]);
  } else {
    return 2;
  }
  printf("%d %d\n", (int)g_reason, (int)bootResetKind(platformIsResetButtonOrPowerOn(), platformExccause()));
  return 0;
}
"""


def slice_function(text: str, header: str) -> str:
    """The function that starts with `header` at column 0, up to the closing brace at column 0."""
    a = text.find(header)
    if a < 0:
        raise AssertionError("function not found in platform_esp32.h: " + header)
    b = text.find("\n}\n", a)
    if b < 0:
        raise AssertionError("function end not found: " + header)
    return text[a:b + 3]


def build_raw(hdr: Path, tmp: Path) -> Path:
    if not hdr.exists():
        raise AssertionError("header missing: " + str(hdr))
    plat = PLATFORM_H.read_text(encoding="utf-8").replace("\r\n", "\n")
    slices = slice_function(plat, "inline uint32_t platformExccause() {") + "\n" + \
        slice_function(plat, "inline bool platformIsResetButtonOrPowerOn() {")
    cpp = tmp / "raw.cpp"
    cpp.write_text(RAWMAIN.replace("HDR", hdr.as_posix()).replace("SLICES", slices), encoding="utf-8")
    exe = compile_cpp(cpp, tmp / "raw.exe")
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    return exe


# Class of each reset: 0 power-on (clears), 1 crash (counts), 2 other (neither counts nor clears)
POWER_ON, CRASH, OTHER = 0, 1, 2
# (raw code, stored hint) -> expected class. The hint is what esp_reset_reason_set_hint() stored before a software restart.
RAW_CASES = [
    (0x01, "UNKNOWN", POWER_ON),   # power-on, reset button, chip brown-out, chip super watchdog: one code on the S3 (ADR-238)
    (0x03, "UNKNOWN", OTHER),      # esp_restart(): portal timeout, OTA, REST reboot
    (0x03, "PANIC", CRASH),        # panic and abort restart through a software reset plus the hint
    (0x03, "BROWNOUT", CRASH),
    (0x03, "TASK_WDT", CRASH),
    (0x03, "INT_WDT", CRASH),
    (0x0C, "UNKNOWN", OTHER),
    (0x0C, "PANIC", CRASH),
    (0x0C, "BROWNOUT", CRASH),
    (0x0C, "TASK_WDT", CRASH),
    (0x0C, "INT_WDT", CRASH),
    (0x05, "UNKNOWN", OTHER),      # deep-sleep wake
    (0x07, "UNKNOWN", CRASH),      # main watchdog 0 of the core: task watchdog
    (0x08, "UNKNOWN", CRASH),      # main watchdog 1 of the core: interrupt watchdog
    (0x09, "UNKNOWN", CRASH),      # RTC watchdog (core)       } esp_reset_reason() folds these six
    (0x0B, "UNKNOWN", CRASH),      # main watchdog 0 (CPU)     } into ESP_RST_WDT, "other watchdog"
    (0x0D, "UNKNOWN", CRASH),      # RTC watchdog (CPU)        }
    (0x10, "UNKNOWN", CRASH),      # RTC watchdog (digital core and RTC)
    (0x11, "UNKNOWN", CRASH),      # main watchdog 1 (CPU)
    (0x12, "UNKNOWN", CRASH),      # super watchdog, system level (the chip-level one reads as 0x01)
    (0x0F, "UNKNOWN", CRASH),      # brown-out (digital core); the chip-level one reads as 0x01
    (0x13, "UNKNOWN", OTHER),      # clock glitch: the IDF mapping has no case for it
    (0x14, "UNKNOWN", OTHER),      # eFuse CRC error
    (0x15, "UNKNOWN", OTHER),      # USB UART reset (a host toggling the CDC port, bench flashing)
    (0x16, "UNKNOWN", OTHER),      # USB JTAG reset
    (0x17, "UNKNOWN", OTHER),      # power glitch
    (0x02, "UNKNOWN", OTHER),      # a code the chip does not define
    (0xFF, "UNKNOWN", OTHER),
]
# every esp_reset_reason_t value, as platformExccause() / platformIsResetButtonOrPowerOn() see it
ENUM_CASES = [("POWERON", POWER_ON), ("EXT", POWER_ON), ("SW", OTHER), ("PANIC", CRASH), ("INT_WDT", CRASH),
              ("TASK_WDT", CRASH), ("WDT", CRASH), ("DEEPSLEEP", OTHER), ("BROWNOUT", CRASH), ("SDIO", OTHER),
              ("USB", OTHER), ("JTAG", OTHER), ("EFUSE", OTHER), ("PWR_GLITCH", OTHER), ("CPU_LOCKUP", OTHER),
              ("UNKNOWN", OTHER)]


def pio_packages():
    roots = []
    if os.environ.get("PLATFORMIO_CORE_DIR"):
        roots.append(Path(os.environ["PLATFORMIO_CORE_DIR"]))
    roots += [Path("D:/DevData/platformio"), Path.home() / ".platformio"]
    for r in roots:
        if (r / "packages").is_dir():
            return r / "packages"
    return None


class RawCodes(unittest.TestCase):
    NAME = "raw"
    HDR = HDR

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build_raw(cls.HDR, Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def classify(self, *args):
        reason, kind = run(self.exe, *args).split()
        return int(reason), int(kind)

    def test_every_raw_code_and_hint_lands_in_the_decided_class(self):
        for raw, hint, want in RAW_CASES:
            reason, kind = self.classify("raw", hex(raw), RST[hint])
            self.assertEqual(kind, want, f"raw 0x{raw:02X} hint {hint} -> esp_reset_reason {reason}")

    def test_every_esp_reset_reason_value_lands_in_the_decided_class(self):
        for name, want in ENUM_CASES:
            reason, kind = self.classify("enum", RST[name])
            self.assertEqual(kind, want, name)

    def test_a_panic_arrives_as_a_software_reset_plus_a_hint(self):
        # the most common crash must not be lost under "software restart does not count"
        self.assertEqual(self.classify("raw", "0x03", RST["UNKNOWN"])[1], OTHER)
        self.assertEqual(self.classify("raw", "0x03", RST["PANIC"])[1], CRASH)

    def test_fixture_matches_idf_source(self):
        pk = pio_packages()
        src = None if pk is None else pk / "framework-espidf" / "components" / "esp_system" / "port" / "soc" / "esp32s3" / "reset_reason.c"
        if src is None or not src.is_file():
            self.skipTest("framework-espidf reset_reason.c not installed: the IDF folding fixture is not cross-checked")
        txt = src.read_text(encoding="utf-8", errors="replace")
        hdr = (src.parents[4] / "soc" / "esp32s3" / "include" / "soc" / "reset_reasons.h")
        names = {m.group(1): int(m.group(2), 16) for m in re.finditer(r"(RESET_REASON_\w+)\s*=\s*(0x[0-9A-Fa-f]+)", hdr.read_text(encoding="utf-8", errors="replace"))}
        body = txt[txt.index("get_reset_reason("):]
        body = body[:body.index("\nstatic void")]
        got = {}
        for m in re.finditer(r"((?:\s*case RESET_REASON_\w+:)+)(.*?)return (ESP_RST_\w+);", body, re.S):
            cases = re.findall(r"RESET_REASON_\w+", m.group(1))
            if "reset_reason_hint" in m.group(2):
                continue   # the software-reset case: the hint is checked below
            for c in cases:
                got[names[c]] = m.group(3).replace("ESP_RST_", "")
        sw = re.search(r"case RESET_REASON_CPU0_SW:.*?case RESET_REASON_CORE_DEEP_SLEEP", body, re.S).group(0)
        for h in ("ESP_RST_PANIC", "ESP_RST_BROWNOUT", "ESP_RST_TASK_WDT", "ESP_RST_INT_WDT"):
            self.assertIn(h, sw, "software reset hint list in the IDF source changed: " + h)
        for raw, hint, want in RAW_CASES:
            if hint != "UNKNOWN" or raw in (0x03, 0x0C):
                continue
            reason, _ = self.classify("raw", hex(raw), RST[hint])
            idf = got.get(raw, "UNKNOWN")
            self.assertEqual(idf, {v: k for k, v in RST.items()}[reason], f"raw 0x{raw:02X}: fixture and IDF source disagree")


class MutantGate(unittest.TestCase):
    """The checks above must go red on a decision that drops a condition, on a link rule that trusts the address, on
    option A (a software restart counts like a crash) and on each wrong way to count."""

    def mutate(self, old, new):
        src = HDR.read_text(encoding="utf-8")
        self.assertIn(old, src)
        return src.replace(old, new, 1)

    def run_suite(self, name, text):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        h = Path(tmp.name) / "BootEarlyPath.h"
        h.write_text(text, encoding="utf-8")
        env = dict(os.environ, OTGW_BOOT_EARLY_H=str(h))
        r = subprocess.run([sys.executable, str(Path(__file__)), "EarlyPath", "NetworkChoice", "LinkRule", "Guard", "RawCodes"], env=env,
                           capture_output=True, text=True)
        return r.returncode, r.stderr[-400:]

    def test_dropping_the_stored_wifi_condition_goes_red(self):
        rc, _ = self.run_suite("m1", self.mutate("(!storedWifi || earlyWithStoredWifi) && ", ""))
        self.assertNotEqual(rc, 0)

    def test_ignoring_the_policy_goes_red(self):
        rc, _ = self.run_suite("m1b", self.mutate("(!storedWifi || earlyWithStoredWifi)", "!storedWifi"))
        self.assertNotEqual(rc, 0)

    def test_a_shorter_wait_with_stored_wifi_goes_red(self):
        rc, _ = self.run_suite("m1c", self.mutate("hasAddress, waitedMs, BOOT_ETH_DHCP_WAIT_MS)", "hasAddress, waitedMs, storedWifi ? 3000UL : BOOT_ETH_DHCP_WAIT_MS)"))
        self.assertNotEqual(rc, 0)

    def test_waiting_for_a_cable_that_is_not_there_goes_red(self):
        rc, _ = self.run_suite("m1e", self.mutate("  if (!linkUp) return BOOT_LINK_PORTAL_NO_LINK;", "  if (!linkUp && waitedMs >= waitMs) return BOOT_LINK_PORTAL_NO_LINK; if (!linkUp) return BOOT_LINK_WAIT;"))
        self.assertNotEqual(rc, 0)

    def test_a_choice_that_skips_the_policy_check_goes_red(self):
        rc, _ = self.run_suite("m1d", self.mutate("if (!bootEarlyPathAllowed(storedWifi, forcePortal, guardAllows, hwPossible, earlyWithStoredWifi)) return BOOT_NET_TODAY;", ""))
        self.assertNotEqual(rc, 0)


    def test_a_guard_that_never_trips_goes_red(self):
        rc, _ = self.run_suite("m3", self.mutate("g.crashed < BOOT_GUARD_MAX_CRASHES; }", "true; }"))
        self.assertNotEqual(rc, 0)

    def test_a_power_on_that_does_not_reset_the_guard_goes_red(self):
        rc, _ = self.run_suite("m4", self.mutate("if (kind == BootResetKind::PowerOn || g.magic", "if (g.magic"))
        self.assertNotEqual(rc, 0)

    def test_trusting_the_address_without_the_link_goes_red(self):
        rc, _ = self.run_suite("m2", self.mutate("if (!linkUp) return BOOT_LINK_PORTAL_NO_LINK;", "if (!linkUp && !hasAddress) return BOOT_LINK_PORTAL_NO_LINK;"))
        self.assertNotEqual(rc, 0)

    def test_option_a_a_software_restart_counts_like_a_crash_goes_red(self):
        rc, _ = self.run_suite("mA", self.mutate("if (exccause >= 1 && exccause <= 5) return", "if (true) return"))
        self.assertNotEqual(rc, 0)

    def test_a_software_restart_that_clears_the_count_goes_red(self):
        rc, _ = self.run_suite("mB", self.mutate("g.crashed++;", "g.crashed++; else if (kind == BootResetKind::Other) g.crashed = 0;"))
        self.assertNotEqual(rc, 0)

    def test_ignoring_that_the_previous_boot_was_early_goes_red(self):
        rc, _ = self.run_suite("mC", self.mutate("kind == BootResetKind::Crash && g.pending &&", "kind == BootResetKind::Crash &&"))
        self.assertNotEqual(rc, 0)

    def test_an_other_watchdog_that_does_not_count_goes_red(self):
        rc, _ = self.run_suite("mD", self.mutate("exccause >= 1 && exccause <= 5", "exccause >= 1 && exccause <= 5 && exccause != 4"))
        self.assertNotEqual(rc, 0)

    def test_a_brown_out_that_does_not_count_goes_red(self):
        rc, _ = self.run_suite("mE", self.mutate("exccause >= 1 && exccause <= 5", "exccause >= 1 && exccause <= 4"))
        self.assertNotEqual(rc, 0)

    def test_a_flag_that_is_not_consumed_goes_red(self):
        rc, _ = self.run_suite("mF", self.mutate("  g.pending = 0;   // the flag described the previous boot only\n", ""))
        self.assertNotEqual(rc, 0)

    def test_a_stable_run_that_does_not_clear_goes_red(self):
        rc, _ = self.run_suite("mG", self.mutate("{ g.crashed = 0; g.pending = 0; }", "{ g.pending = 0; }"))
        self.assertNotEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
