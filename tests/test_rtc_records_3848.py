#!/usr/bin/env python3
"""TASK-3848: the seven RTC records are one struct with fixed places (src/OTGW-firmware/RtcRecords.h).

Part 1 compiles the real header on the laptop. It must compile as it is, and must NOT compile when a record moves, grows, is put in
between, or is added without its own line. The message of the compiler has to name the cause.
Part 2 feeds scripts/check_rtc_layout.py an ELF listing with the struct: it must find the seven records at the places of beta.883,
and go red on each wrong form. With the archived ELF of beta.883 the places are compared with that real build.
Part 3: no other RTC_NOINIT variable is left in the firmware.
NOT covered: a real update on a unit (the bench).

Run: python tests/test_rtc_records_3848.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "tests"))
import check_rtc_layout as chk  # noqa: E402
import hostcc  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
TEXT = (FW / "RtcRecords.h").read_text(encoding="utf-8").replace("\r\n", "\n")
SKIP = "  WifiSkipPortalRtc  wifiSkipPortal;\n"
GUARD = "  BootEarlyGuard     bootGuard;       // Ethernet.ino\n"
LAST = "RTC_RECORD(BootEarlyGuard,     g_rtcBootGuard,        bootGuard,        0x1D68, 8);\n"
TOTAL = "static_assert(sizeof(RtcRecords) == 0x1D70"
PLACES_883 = [("g_rtcBoardHint", 0x50000220, 8), ("g_fsOtaRtc", 0x50000228, 7440), ("g_rtcRebootReason", 0x50001F38, 52),
              ("g_rtcEthDead", 0x50001F6C, 12), ("g_rtcWifiDeadRestarts", 0x50001F78, 8), ("g_rtcWifiSkipPortal", 0x50001F80, 8),
              ("g_rtcBootGuard", 0x50001F88, 8)]
BUILDS = REPO.parent / "OTGW-field-data" / "_builds"
ELF_883 = next(iter(sorted(BUILDS.glob("artifacts-883-*/*.elf"))), None) if BUILDS.is_dir() else None


def change(*reps):
    s = TEXT
    for old, new in reps:
        if s.count(old) != 1:
            raise AssertionError("%d times in RtcRecords.h: %r" % (s.count(old), old))
        s = s.replace(old, new)
    return s


class Compile(unittest.TestCase):
    def compile(self, header):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "RtcRecords.h").write_text(header, encoding="utf-8")
            (d / "t.cpp").write_text('#define RTC_NOINIT_ATTR\n#include "RtcRecords.h"\n#include <cstdio>\n'
                                     "int main() { g_rtcBootGuard.magic = 7; g_fsOtaRtc.crc = 9;\n"
                                     '  printf("%d %d\\n", (int)g_rtcRecords.bootGuard.magic, (int)g_rtcRecords.fsOta.crc); }\n', encoding="utf-8")
            exe = hostcc.compile_cpp(d / "t.cpp", d / "t.exe", includes=[FW], workdir=d)
            if exe is None:
                self.skipTest("no host C++ compiler")
            return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split()

    def refused(self, header, words):
        try:
            self.compile(header)
        except AssertionError as e:                  # MSVC: tests/hostcc.py puts the text of the compiler in it
            self.assertIn(words, str(e))
        except subprocess.CalledProcessError as e:   # the other compilers print it themselves; exit code 1 is a compile error
            self.assertEqual(e.returncode, 1)
        else:
            self.fail("the compiler took it")

    def test_the_header_compiles_and_a_name_is_the_member_itself(self):
        self.assertEqual(self.compile(TEXT), ["7", "9"])

    def test_two_records_swapped_does_not_compile(self):
        self.refused(change((SKIP + GUARD, GUARD + SKIP)), "g_rtcBootGuard moved")

    def test_a_record_that_grows_does_not_compile(self):
        self.refused(change(("#define FS_OTA_RTC_DATA_BYTES 7424 ", "#define FS_OTA_RTC_DATA_BYTES 7432 ")), "g_fsOtaRtc changed size")

    def test_a_record_put_in_between_does_not_compile(self):
        self.refused(change((GUARD, "  uint32_t           added[2];\n" + GUARD)), "g_rtcBootGuard moved")

    def test_a_record_without_its_own_line_does_not_compile(self):
        self.refused(change((GUARD, GUARD + "  uint32_t           added[2];\n")), "a new record needs its own RTC_RECORD line")

    def test_a_new_record_behind_the_last_one_compiles(self):
        self.assertEqual(self.compile(change(
            (GUARD, GUARD + "  WifiSkipPortalRtc  added;\n"), (TOTAL, "static_assert(sizeof(RtcRecords) == 0x1D78"),
            (LAST, LAST + "RTC_RECORD(WifiSkipPortalRtc,  g_rtcAdded,            added,            0x1D70, 8);\n"))), ["7", "9"])


def as_records(places):
    return [{"name": n, "address": "0x%08x" % a, "size": s} for n, a, s in places]


class Check(unittest.TestCase):
    release = {"version": "2.0.0-beta.883+240132f", "records": as_records(PLACES_883), "moved_on_purpose": []}

    def run_check(self, header=TEXT, size=0x1D70, extra=""):
        nm = ("50000200 00000020 D g_rtcSafebootGuard\n50000220 A _rtc_noinit_start\n50000220 %08x B _ZL12g_rtcRecords$lto_priv$0\n%s"
              "50001ff0 A _rtc_noinit_end\n" % (size, extra))
        self.assertEqual(chk.check(nm), [])
        now, bad = chk.expand(chk.records(nm), header)
        return now, bad + chk.compare(now, self.release)

    def test_the_struct_has_the_places_of_beta_883(self):
        now, bad = self.run_check()
        self.assertEqual((now, bad), (as_records(PLACES_883), []))

    def test_a_line_that_is_gone_and_a_new_record_in_its_place(self):
        # a record that is no longer used keeps its line; without it the check is red now, not first after the next release
        self.assertIn("8 B at 0x1d68 of g_rtcRecords have no RTC_RECORD line", self.run_check(change((LAST, "")))[1][0])
        bad = self.run_check(change((LAST, LAST.replace("g_rtcBootGuard,", "g_rtcAdded,    "))))[1]
        self.assertEqual(len(bad), 1, bad)
        self.assertIn("lies in the place of g_rtcBootGuard, which was removed", bad[0])

    def test_a_new_record_at_the_end_needs_a_line(self):
        self.assertIn("8 B at 0x1d70 of g_rtcRecords have no RTC_RECORD line", self.run_check(size=0x1D78)[1][0])
        self.assertEqual(self.run_check(change((LAST, LAST + "RTC_RECORD(WifiSkipPortalRtc, g_rtcAdded, added, 0x1D70, 8);\n")), 0x1D78)[1], [])

    def test_a_wrong_place_in_the_header_is_red(self):
        bad = self.run_check(change(("0x1D60, 8", "0x1D68, 8")))[1]
        self.assertTrue(any("g_rtcWifiSkipPortal moved from 0x50001f80 to 0x50001f88" in b for b in bad), bad)

    def test_a_separate_record_next_to_the_struct(self):
        new = "%08x 00000008 B _ZL8g_rtcNew$lto_priv$0\n"
        self.assertEqual(self.run_check(extra=new % 0x50001F90)[1], [])
        self.assertTrue(any("g_rtcNew" in b for b in self.run_check(extra=new % 0x50001F88)[1]))

    @unittest.skipUnless(ELF_883 and chk.find_nm(), "archived ELF of beta.883 or toolchain nm not present")
    def test_the_places_are_those_of_the_real_beta_883(self):
        nm = subprocess.run([chk.find_nm(), "-n", "-S", "-C", str(ELF_883)], capture_output=True, text=True, check=True).stdout
        self.assertEqual(chk.records(nm), as_records(PLACES_883))


class Source(unittest.TestCase):
    def test_there_is_one_rtc_noinit_variable(self):
        hits = []
        for p in sorted(FW.glob("*")):
            if p.suffix in (".ino", ".h", ".cpp"):
                code = re.sub(r"//[^\n]*|/\*.*?\*/", "", p.read_text(encoding="utf-8", errors="replace"), flags=re.S)
                hits += [(p.name, m) for m in re.findall(r"RTC_NOINIT_ATTR\s+[^;]*;", code)]
        self.assertEqual(hits, [("RtcRecords.h", "RTC_NOINIT_ATTR RtcRecords g_rtcRecords;")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
