#!/usr/bin/env python3
"""TASK-3628: the record of a dead wired link that survives a power cycle, and the heartbeat that guards it.

Runs the real code: the WiFi state machine with the dead-link check cut out of networkStuff.ino (same cut and fakes as
test_wifi_deadlink.py) plus LinkDeadRecord.h as it is. Fakes: the flash slot, the lwIP thread (it can stop answering or
refuse a post), the driver task's run time and the clock. A power cycle is a new run that gets the flash of the last one.

Covered: the fields, the version byte, the size, a slot of its own, the write cap, a failed write that is reported, a new
boot that replaces the old pair, the chip state (after the record is in flash, once per boot, not while the driver task
stands still or never pauses, a read that fails, a silent chip), a version 1 record that stays readable, no flash read
before the first device/info request, no call into lwIP while its thread
does not answer (with a verdict all the same), at most one heartbeat outstanding, and nothing written on WiFi.
Not covered: the real lwIP, NVS and W5500 driver task (field check, no cabled unit on the bench).

OTGW_NETWORK_INO and OTGW_FW_DIR point at other sources (old code, mutants).
Run: python tests/test_link_dead_record_3628.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402
from test_wifi_deadlink import FW_DIR, MIN, NET_INO, PLATFORM_H, STATE_STUBS, TIMERS, cut_state_machine, strip_comments  # noqa: E402

RECORD_H = FW_DIR / "LinkDeadRecord.h"

MAIN = r"""
static void dumpRtc(const char *) {}
static uint32_t g_stuckAt = 0;
static void runFor(uint32_t seconds) {
  const uint32_t end = g_ms + seconds * 1000UL;
  while (g_ms < end) {
    loopWifi();
    // a heartbeat may be out for a moment when the thread stops: calls in the first 1.5 s are the documented window
    if (!g_lwipStuck) g_shimCallsStuck = 0;
    else if (g_ms < g_stuckAt + 1500) g_shimCallsStuck = 0;
    g_ms += 100;
  }
}
static void stick() { g_lwipStuck = true; g_stuckAt = g_ms; ev("lwip_stuck"); }
static void show(const char *tag) {
  LinkDeadRecord r; linkDeadRecordSnapshot(&r);
  char b[LINK_DEAD_TEXT_SIZE];
  if (!linkDeadRecordValid(r)) { printf("%s|none\n", tag); return; }
  linkDeadEntryText(b, sizeof(b), r.first);  printf("%s_FIRST|%s\n", tag, b);
  linkDeadEntryText(b, sizeof(b), r.latest); printf("%s_LATEST|%s\n", tag, b);
#if LINK_DEAD_RECORD_VERSION >= 2
  if (r.chip.state == LINK_CHIP_NONE) { printf("%s_CHIP|none\n", tag); return; }
  linkDeadChipText(b, sizeof(b), r.chip);    printf("%s_CHIP|%s\n", tag, b);
#endif
}
#if LINK_DEAD_RECORD_VERSION >= 2
static void chipSetup() {   // a W5500 with an open MACRAW socket and an empty send buffer of 16 KB
  g_chip[0][0x39] = 0x04; g_chip[1][0x00] = 0xA4; g_chip[1][0x03] = 0x42; g_chip[1][0x01] = 0; g_chip[1][0x02] = 0x10;
  g_chip[1][0x20] = 0x40; g_chip[1][0x21] = 0x00;
}
static void chipSeen() {
  printf("CHIPREADS|%d\nCHIPBAD|%d\n", g_chipReads, g_chipBad);
  const LinkDeadRecord *r = (const LinkDeadRecord *)g_chipNvs;
  if (g_chipReads) printf("ATREAD|%u %u %u\n", (unsigned)g_chipNvsLen, (unsigned)r->first.verdictNr, (unsigned)r->chip.state);
}
#endif
static void deadStreak() { g_ethTraffic = false; runFor(12 * 60); g_ethTraffic = true; runFor(3 * 60); }

int main(int argc, char **argv) {
  const char *sc = argv[1];
  g_ms = 20000;
  captureWifiDeadRestarts();
#ifdef ETH_DEAD_MAGIC
  g_rtcEthDead.count = WIFI_DEAD_RESTART_CAP;   // no stored WiFi and the cap reached: a verdict without a recovery step
#endif
  state.net.eMode = NET_ETHERNET;
  state.uptime.iRebootCount = 41;
#if LINK_DEAD_RECORD_VERSION >= 2
  chipSetup();
  if (!strncmp(sc, "chip_", 5)) {
    if (!strcmp(sc, "chip_fail"))    g_chipFail = 0x0803;
    if (!strcmp(sc, "chip_moves"))   g_chipMoves = 0x0820;
    if (!strcmp(sc, "chip_zero"))    g_chipSilent = true;
    if (!strcmp(sc, "chip_ff"))      { g_chipSilent = true; g_chipFill = 0xFF; }
    if (!strcmp(sc, "chip_lost"))    { memset(g_chip[1], 0, 64); g_chip[1][0x20] = 0x08; }
    if (!strcmp(sc, "chip_closed"))  g_chip[1][0x03] = 0;
    runFor(5 * 60);
    if (!strcmp(sc, "chip_still"))   g_driverRuns = false;
    if (!strcmp(sc, "chip_busy"))    g_driverUs = 900000;
    if (!strcmp(sc, "chip_nostore")) g_nvsFail = true;
    deadStreak();
    if (!strcmp(sc, "chip_twice")) { g_chip[1][0x03] = 0; deadStreak(); }
    show("REC"); chipSeen();
  } else if (!strcmp(sc, "v1")) {              // flash holds a record of the version 1 build
    runFor(5 * 60); deadStreak();
    LinkDeadRecord *r = (LinkDeadRecord *)g_nvs;
    r->version = 1; g_nvsLen = 92; memset(g_nvs + 92, 0xEE, sizeof(g_nvs) - 92);
    linkDeadRecord = LinkDeadRecord{}; linkDeadLoaded = false; linkDeadVerdicts = linkDeadWrites = 0; g_nvsReads = 0;
    show("OLD"); show("AGAIN"); printf("READS|%d\n", g_nvsReads);
    deadStreak(); show("NEW");
  } else
#endif
  if (!strcmp(sc, "one")) {
    state.mqtt.iLastConnectedMs = 100000; g_restLast = 200000; runFor(5 * 60); deadStreak(); show("REC");
  } else if (!strcmp(sc, "four")) {
    runFor(5 * 60); for (int i = 0; i < 4; i++) deadStreak(); show("RAM"); printf("NVSNR|%u\n", (unsigned)((LinkDeadRecord *)g_nvs)->latest.verdictNr);
  } else if (!strcmp(sc, "writefail")) {
    g_nvsFail = true; runFor(5 * 60); deadStreak();
  } else if (!strcmp(sc, "writefail_later")) {   // the second write fails: the flash still holds the first record
    runFor(5 * 60); deadStreak(); g_nvsFail = true; deadStreak();
  } else if (!strcmp(sc, "next_boot")) {      // boot 41 leaves two verdicts, boot 42 finds them, then has its own
    runFor(5 * 60); deadStreak(); deadStreak();
    linkDeadRecord = LinkDeadRecord{}; linkDeadLoaded = false; linkDeadVerdicts = linkDeadWrites = 0;   // power cycle: RAM is gone
    state.uptime.iRebootCount = 42; g_nvsReads = 0;
    show("OLD"); show("AGAIN"); printf("READS|%d\n", g_nvsReads);
    deadStreak(); show("NEW");
  } else if (!strcmp(sc, "quiet")) {          // nothing dead: no flash access at all from the loop
    runFor(30 * 60); printf("LOOPREADS|%d\n", g_nvsReads); show("REC");
  } else if (!strcmp(sc, "bad_version") || !strcmp(sc, "bad_size")) {
    runFor(5 * 60); deadStreak();
    LinkDeadRecord *r = (LinkDeadRecord *)g_nvs;
    if (!strcmp(sc, "bad_version")) r->version++; else r->entrySize--;
    linkDeadRecord = LinkDeadRecord{}; linkDeadLoaded = false; show("REC");
  } else if (!strcmp(sc, "stuck")) {          // the lwIP thread stops: no call into it, a verdict all the same
    runFor(5 * 60 + 30); g_ethTraffic = false; stick(); runFor(12 * 60); show("REC");
  } else if (!strcmp(sc, "stuck_open")) {     // it stops while a probe is open and comes back
    while (!g_probeOpen) runFor(1);
    stick(); runFor(3 * 60); printf("PARKED|%d\n", g_probeOpen ? 1 : 0);
    const int before = g_begun;
    g_lwipStuck = false; g_ackCount++; runFor(5 * 60); printf("NEWPROBES|%d\n", g_begun - before); show("REC");
  } else if (!strcmp(sc, "refused")) {        // a full queue refuses the post
    runFor(5 * 60 + 30); g_ethTraffic = false; g_lwipRefuse = true; g_stuckAt = g_ms; runFor(12 * 60); show("REC");
  } else if (!strcmp(sc, "driver_still")) {
    runFor(5 * 60); g_driverRuns = false; deadStreak(); show("REC");
  } else if (!strcmp(sc, "wifi")) {
    state.net.eMode = NET_WIFI; runFor(5 * 60); g_traffic = false; g_dhcpWorks = true; runFor(9 * 60); show("REC");
    printf("POSTS|%d\n", g_posts);
  } else return 3;
  printf("WRITES|%d\nSTUCKCALLS|%d\nMAXOUT|%d\nFORCED|%d\nVIOL|%d\nSLOTS|%u\nSIZE|%u\n", g_nvsWrites, g_shimCallsStuck, g_maxOutstanding, g_forced,
         g_violations, (unsigned)g_nvsSlot, (unsigned)g_nvsLen);
  return 0;
}
"""


def fields(text):
    return {k: int(v) for k, v in (p.split("=") for p in text.split())}


class LinkDeadRecordRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cut = cut_state_machine(NET_INO.read_text(encoding="utf-8"))
        cls.exe = None
        if "linkDeadRecordVerdict(" not in cut or not RECORD_H.is_file():
            return
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(STATE_STUBS.replace("@TIMERS@", TIMERS) + cut + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def run_sc(self, sc):
        if self.exe is None:
            self.fail("a dead verdict on the wire leaves no record")
        out = subprocess.run([str(self.exe), sc], capture_output=True, text=True, check=True).stdout
        rows = {"LOG": []}
        for line in out.splitlines():
            k, _, v = line.partition("|")
            if k == "LOG":
                rows["LOG"].append(v)
            elif k != "EV":
                rows[k] = v
        self.assertEqual(rows["FORCED"] if sc != "wifi" else "0", "0", "a recovery step ran")
        return rows

    def test_fields_of_the_first_verdict(self):
        r = self.run_sc("one")
        self.assertEqual(r["REC_FIRST"], r["REC_LATEST"])
        f = fields(r["REC_FIRST"])
        want = dict(nr=1, boot=41, link=1, ip=1, wired=1, probes=8, post_fail=0, stream=-1, heap=56448, block=31732,
                    begins=1, renews=2, dns_lost=3, blips=4, step=0)
        self.assertEqual({k: f[k] for k in want}, want)
        self.assertGreaterEqual(f["up"], 5 * MIN + 7 * MIN)
        self.assertEqual(f["mqtt"], f["up"] - 100, "seconds since MQTT was last connected")
        self.assertEqual(f["rest"], f["up"] - 200)
        self.assertLessEqual(f["lwip"], 1, "the lwIP thread answered until the end")
        self.assertLessEqual(f["drv"], 1)
        self.assertGreater(f["t"], 1600000000)
        self.assertEqual((r["WRITES"], r["SLOTS"], r["SIZE"]), ("2", "97", "112"), "the record, then the chip state")

    def test_at_most_three_verdicts_and_the_chip_state_are_written_per_boot(self):
        r = self.run_sc("four")
        self.assertEqual(r["WRITES"], "4")
        self.assertEqual(r["NVSNR"], "3")
        self.assertEqual((fields(r["RAM_FIRST"])["nr"], fields(r["RAM_LATEST"])["nr"]), (1, 4))
        self.assertEqual(len([s for s in r["LOG"] if "not stored (limit 3 per boot)" in s]), 1)

    def test_a_failed_write_is_reported(self):
        r = self.run_sc("writefail")
        self.assertEqual(len([s for s in r["LOG"] if "NOT stored, the flash write failed" in s]), 1)
        self.assertEqual([s for s in r["LOG"] if s.endswith("boot stored")], [])

    def test_a_failed_later_write_is_not_taken_for_the_old_record(self):
        r = self.run_sc("writefail_later")
        self.assertEqual([s.split("boot ")[1] for s in r["LOG"] if "Eth: dead verdict" in s],
                         ["stored", "NOT stored, the flash write failed"])

    def test_the_record_survives_a_power_cycle_and_the_next_boot_replaces_it(self):
        r = self.run_sc("next_boot")
        self.assertEqual((fields(r["OLD_FIRST"])["nr"], fields(r["OLD_LATEST"])["nr"], fields(r["OLD_FIRST"])["boot"]), (1, 2, 41))
        self.assertEqual(r["AGAIN_FIRST"], r["OLD_FIRST"])
        self.assertEqual(r["READS"], "1", "flash is read once, then the copy in RAM serves")
        for k in ("NEW_FIRST", "NEW_LATEST"):
            self.assertEqual((fields(r[k])["nr"], fields(r[k])["boot"]), (1, 42))

    def test_no_flash_access_without_a_verdict_or_a_request(self):
        r = self.run_sc("quiet")
        self.assertEqual((r["LOOPREADS"], r["WRITES"], r["REC"]), ("0", "0", "none"))

    OPEN = dict(state=2, busy=0, ver=4, ver_e=0, mr=0xA4, mr_e=0, sr=0x42, sr_e=0, cr=0, cr_e=0, ir=0x10, ir_e=0,
                fsr=16384, fsr_e=0)

    def chip(self, sc, **want):
        r = self.run_sc(sc)
        self.assertEqual(fields(r["REC_CHIP"]), dict(self.OPEN, **want))
        self.assertEqual(r["CHIPBAD"], "0", "a read outside the registers")
        return r

    def not_read(self, sc, **want):
        r = self.chip(sc, **{k: -1 for k in ("ver", "mr", "sr", "cr", "ir", "fsr")},
                      **{k + "_e": 3 for k in ("ver", "mr", "sr", "cr", "ir", "fsr")}, **want)
        self.assertEqual(r["CHIPREADS"], "0")
        return r

    def test_chip_state_is_read_after_the_record_is_in_flash(self):
        r = self.chip("chip_open")
        self.assertEqual(r["CHIPREADS"], "12", "six registers, twice")
        self.assertEqual(r["ATREAD"], "112 1 1", "flash held the first verdict and the state 'started' at the first read")
        self.assertEqual(r["WRITES"], "2")

    def test_chip_state_separates_the_three_candidates(self):
        self.chip("chip_lost", mr=0, sr=0, ir=0, fsr=2048)
        self.chip("chip_closed", sr=0)
        self.chip("chip_zero", ver=0, mr=0, sr=0, ir=0, fsr=0)
        self.chip("chip_ff", ver=255, mr=255, sr=255, cr=255, ir=255, fsr=65535)

    def test_a_read_that_fails_is_not_a_value(self):
        self.chip("chip_fail", sr=-1, sr_e=1)

    def test_a_register_that_moves_between_two_reads_shows(self):
        self.chip("chip_moves", fsr=16386, fsr_e=2)

    def test_chip_is_not_read_while_the_driver_task_stands_still(self):
        self.not_read("chip_still", state=3)

    def test_chip_is_not_read_while_the_driver_task_never_pauses(self):
        self.not_read("chip_busy", state=4, busy=90)

    def test_chip_is_not_read_when_the_record_is_not_in_flash(self):
        self.not_read("chip_nostore", state=1)

    def test_chip_state_belongs_to_the_first_verdict_only(self):
        r = self.chip("chip_twice")
        self.assertEqual((r["CHIPREADS"], fields(r["REC_LATEST"])["nr"], r["WRITES"]), ("12", 2, "3"))

    def test_a_version_1_record_stays_readable_until_the_next_verdict(self):
        r = self.run_sc("v1")
        self.assertEqual((fields(r["OLD_FIRST"])["nr"], fields(r["OLD_FIRST"])["boot"], r["OLD_CHIP"]), (1, 41, "none"))
        self.assertEqual((r["AGAIN_FIRST"], r["AGAIN_CHIP"]), (r["OLD_FIRST"], "none"))
        self.assertEqual(r["READS"], "2", "the new size, then the old one, then the copy in RAM serves")
        self.assertEqual((fields(r["NEW_FIRST"])["nr"], fields(r["NEW_CHIP"])["state"]), (1, 2))

    def test_another_version_or_size_reads_as_no_record(self):
        for sc in ("bad_version", "bad_size"):
            with self.subTest(sc):
                self.assertEqual(self.run_sc(sc)["REC"], "none")

    def test_no_call_into_lwip_while_its_thread_is_silent_and_still_a_verdict(self):
        r = self.run_sc("stuck")
        self.assertEqual(r["STUCKCALLS"], "0", "a probe shim was called: it would wait for the core lock without a limit")
        self.assertEqual(r["MAXOUT"], "1", "more than one heartbeat outstanding")
        f = fields(r["REC_FIRST"])
        self.assertGreaterEqual(f["lwip"], 7 * MIN)
        self.assertEqual((f["probes"], f["post_fail"]), (8, 0))

    def test_a_probe_that_was_open_is_parked_and_dropped(self):
        r = self.run_sc("stuck_open")
        self.assertEqual((r["PARKED"], r["REC"], r["VIOL"], r["STUCKCALLS"]), ("1", "none", "0", "0"))
        self.assertGreaterEqual(int(r["NEWPROBES"]), 4, "a probe left open blocks every later one")

    def test_a_refused_heartbeat_is_in_the_record(self):
        r = self.run_sc("refused")
        f = fields(r["REC_FIRST"])
        self.assertEqual(f["post_fail"], 1)
        self.assertGreaterEqual(f["lwip"], 7 * MIN)

    def test_a_driver_task_that_stands_still_shows(self):
        f = fields(self.run_sc("driver_still")["REC_FIRST"])
        self.assertGreaterEqual(f["drv"], 7 * MIN)
        self.assertLessEqual(f["lwip"], 1)

    def test_nothing_is_written_or_posted_on_wifi(self):
        r = self.run_sc("wifi")
        self.assertEqual((r["WRITES"], r["REC"], r["POSTS"]), ("0", "none", "0"))


class LinkDeadRecordSource(unittest.TestCase):
    def test_privacy_no_address_or_name_in_the_record(self):
        self.assertTrue(RECORD_H.is_file(), "no record header")
        code = strip_comments(RECORD_H.read_text(encoding="utf-8")).lower()
        code = code.replace("link_dead_f_address", "")
        self.assertIsNone(re.search(r"\b(char|mac|gateway|hostname|ssid|ipaddress)\s+\w+\s*[\[;]", code))
        struct = code[code.index("struct linkdeadentry"):code.index("struct linkdeadrecord")]
        self.assertEqual(set(re.findall(r"^\s*(\w+)\s+\w+;", struct, re.M)), {"uint32_t", "uint16_t", "uint8_t"})

    def test_slot_is_not_the_portal_slot(self):
        ino = (FW_DIR / "OTGW-firmware.ino").read_text(encoding="utf-8")
        portal = re.search(r"#define WIFI_PORTAL_RESET_RTC_SLOT\s+(\d+)", ino).group(1)
        self.assertTrue(RECORD_H.is_file(), "no record header")
        own = re.search(r"#define LINK_DEAD_RECORD_SLOT\s+(\d+)", RECORD_H.read_text(encoding="utf-8")).group(1)
        self.assertNotEqual(own, portal)

    def test_the_boot_path_does_not_read_the_record(self):
        users = {}
        for p in list(FW_DIR.glob("*.ino")) + list(FW_DIR.glob("*.cpp")):
            n = len(re.findall(r"\blinkDeadRecordSnapshot\(", strip_comments(p.read_text(encoding="utf-8"))))
            if n:
                users[p.name] = n
        # The definition, the device/info handler, and linkDeadRecordHoldsVerdict() for the off-wire chip reset: that one
        # comes after 60 s with a link and no address (ADR-382), never in setup().
        self.assertEqual(users, {"networkStuff.ino": 2, "restAPI.ino": 1})
        net = strip_comments(NET_INO.read_text(encoding="utf-8"))
        self.assertEqual(len(re.findall(r"\blinkDeadRecordHoldsVerdict\(", net)), 3, "definition, ethAwayRestart() and ethAwayPoll()")
        away = net[net.index("void ethAwayPoll("):]
        away = away[:away.index("\n}\n")]
        self.assertLess(away.index("ethAwayWantsReset("), away.index("linkDeadRecordHoldsVerdict("))

    def test_the_chip_is_read_in_one_file_only(self):
        users = {}
        for p in list(FW_DIR.glob("*.ino")) + list(FW_DIR.glob("*.cpp")) + list(FW_DIR.glob("*.h")):
            code = strip_comments(p.read_text(encoding="utf-8"))
            n = len(re.findall(r"\bw5500Driver\.(?:read|write)\(", code))
            if n:
                users[p.name] = n
            self.assertNotIn("w5500Driver.write(", code, "the record only reads")
        # The record, the register sample and the pointer (TASK-3740), and three in ethLogSample() (ADR-382, TASK-3831), loop task only.
        # W5500Driver::read() holds the SPI mutex: beginTransaction() takes it, SPI.cpp:29-32 and :186-187 of arduino-esp32 3.3.5.
        self.assertEqual(users, {"Ethernet.ino": 6})

    def test_the_heartbeat_post_does_not_wait(self):
        src = strip_comments(PLATFORM_H.read_text(encoding="utf-8"))
        m = re.search(r"inline bool platformLwipHeartbeatPost\(\) \{(.*?)\}", src, re.S)
        self.assertIsNotNone(m, "no heartbeat shim")
        self.assertIn("tcpip_try_callback(", m.group(1))
        self.assertNotIn("LOCK_TCPIP_CORE", m.group(1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
