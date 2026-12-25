#!/usr/bin/env python3
"""TASK-1918: scripts/check_rtc_layout.py goes red when a main-firmware RTC_NOINIT record lands in safeboot's
0x50000200-0x5000021f, and green on the guarded layout.

The synthetic nm listings are the real beta.243+c6dc184 layout (old) and that layout shifted by the 32 B guard
(fix). When the archived beta.243 ELF and the toolchain nm are present, the real ELF must be red too.

TASK-3828: the same script compares every record with the last public release (scripts/rtc_layout_release.json). The listings
below are the real layout of beta.855; the wrong ones are that listing with one change. With the archived ELF files of beta.835
and beta.855 the real move of that release has to be reported.

Run: python tests/test_rtc_layout_check.py
"""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import check_rtc_layout as chk  # noqa: E402

MARKERS = "50000200 A _rtc_noinit_start\n"

OLD = MARKERS + """50000200 00000034 B _ZL17g_rtcRebootReason$lto_priv$0
50000234 00000008 B _ZL21g_rtcWifiDeadRestarts$lto_priv$0
5000023c 00000008 B _ZL19g_rtcWifiSkipPortal$lto_priv$0
50000244 00001d10 B _ZL10g_fsOtaRtc$lto_priv$0
50001f54 A _rtc_noinit_end
50001f54 00000020 d s_sleep_sub_mode_ref_cnt
"""

FIX = """50000200 A _rtc_data_start
50000200 00000020 D g_rtcSafebootGuard
50000220 A _rtc_data_end
50000220 A _rtc_noinit_start
50000220 00000034 B _ZL17g_rtcRebootReason$lto_priv$0
50000254 00000008 B _ZL21g_rtcWifiDeadRestarts$lto_priv$0
5000025c 00000008 B _ZL19g_rtcWifiSkipPortal$lto_priv$0
50000264 00001d10 B _ZL10g_fsOtaRtc$lto_priv$0
50001f74 A _rtc_noinit_end
50001f74 00000020 d s_sleep_sub_mode_ref_cnt
"""

# The first fix attempt (an RTC_NOINIT guard): the linker put it after the static records (real ELF, beta.247
# lane build): this layout must be red.
NOINIT_GUARD_AFTER_STATICS = MARKERS + """50000200 00000034 B _ZL17g_rtcRebootReason$lto_priv$0
50000234 00000008 B _ZL21g_rtcWifiDeadRestarts$lto_priv$0
5000023c 00000008 B _ZL19g_rtcWifiSkipPortal$lto_priv$0
50000244 00000020 B g_rtcSafebootGuard
50000264 00001d10 B _ZL10g_fsOtaRtc$lto_priv$0
50001f74 A _rtc_noinit_end
"""

ARCHIVE_ELF = (REPO.parent / "OTGW-build-archive" / "beta.243-1930" /
               "OTGW-firmware-esp32-combo-2.0.0-beta.243+c6dc184.elf")


class RtcLayoutCheck(unittest.TestCase):
    def test_old_layout_is_red(self):
        bad = chk.check(OLD)
        self.assertTrue(any("g_rtcRebootReason" in b and "0x50000200" in b for b in bad), bad)

    def test_guarded_layout_is_green(self):
        self.assertEqual(chk.check(FIX), [])

    def test_missing_guard_is_red(self):
        no_guard = FIX.replace("50000200 00000020 D g_rtcSafebootGuard\n", "")
        self.assertNotEqual(no_guard, FIX)
        self.assertTrue(any("is not in the ELF" in b for b in chk.check(no_guard)))

    def test_noinit_moved_down_is_red(self):
        # a smaller guard would let .rtc_noinit start inside safeboot's range
        moved = FIX.replace("50000220 A _rtc_noinit_start", "50000210 A _rtc_noinit_start").replace(
            "50000220 00000034 B _ZL17g_rtcRebootReason", "50000210 00000034 B _ZL17g_rtcRebootReason")
        bad = chk.check(moved)
        self.assertTrue(any("g_rtcRebootReason" in b for b in bad), bad)
        self.assertTrue(any("_rtc_noinit_start" in b for b in bad), bad)

    def test_noinit_moved_up_is_red(self):
        # one more RTC_DATA_ATTR variable would shift every record: the old firmware's reason, written at
        # 0x50000220, would then not be found by the new firmware after an OTA (coordinator 2026-11-14)
        shifted = FIX.replace("50000220 A _rtc_data_end", "50000240 A _rtc_data_end").replace(
            "50000220 A _rtc_noinit_start", "50000240 A _rtc_noinit_start")
        self.assertTrue(any("_rtc_noinit_start" in b for b in chk.check(shifted)))

    def test_guard_not_first_is_red(self):
        bad = chk.check(NOINIT_GUARD_AFTER_STATICS)
        self.assertTrue(any("must start at 0x50000200" in b for b in bad), bad)
        self.assertTrue(any("g_rtcRebootReason" in b for b in bad), bad)

    def test_symbols_outside_rtc_noinit_are_ignored(self):
        # main's own .rtc.force_slow variable sits after _rtc_noinit_end and is not a record
        self.assertFalse(any("s_sleep_sub_mode_ref_cnt" in b for b in chk.check(FIX)))

    @unittest.skipUnless(ARCHIVE_ELF.exists() and chk.find_nm(), "archived beta.243 ELF or toolchain nm not present")
    def test_real_old_elf_is_red(self):
        r = subprocess.run([sys.executable, str(REPO / "scripts" / "check_rtc_layout.py"), str(ARCHIVE_ELF)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("g_rtcRebootReason", r.stdout)


BASE = """50000200 00000020 D g_rtcSafebootGuard
50000220 A _rtc_noinit_start
50000220 00000034 B _ZL17g_rtcRebootReason$lto_priv$0
50000254 0000000c B _ZL12g_rtcEthDead$lto_priv$0
50000260 00000008 B _ZL21g_rtcWifiDeadRestarts$lto_priv$0
50000268 00000008 B _ZL19g_rtcWifiSkipPortal$lto_priv$0
50000270 00000008 B _ZL14g_rtcBootGuard$lto_priv$0
50000278 00000008 b g_rtcBoardHint
50000280 00001d10 B _ZL10g_fsOtaRtc$lto_priv$0
50001f90 A _rtc_noinit_end
50001f90 00000020 d s_sleep_sub_mode_ref_cnt
"""
END = "50001f90 A _rtc_noinit_end\n"
BUILDS = REPO.parent / "OTGW-field-data" / "_builds"


def archived(pattern):
    return next(iter(sorted(BUILDS.glob(pattern))), None) if BUILDS.is_dir() else None


ELF_835, ELF_855 = archived("artifacts-835-*/*.elf"), archived("artifacts-855-*/*.elf")


class AgainstTheLastPublicRelease(unittest.TestCase):
    release = {"version": "2.0.0-beta.855+3ede088", "records": chk.records(BASE), "moved_on_purpose": []}

    def bad(self, *changes, release=None):
        text = BASE
        for old, new in changes:
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        self.assertEqual(chk.check(text), [])          # the older check sees none of these
        return chk.compare(chk.records(text), release or self.release)

    def test_unchanged_is_green_and_the_names_have_no_compiler_additions(self):
        self.assertEqual(self.bad(), [])
        self.assertEqual([r["name"] for r in self.release["records"]],
                         ["g_rtcRebootReason", "g_rtcEthDead", "g_rtcWifiDeadRestarts", "g_rtcWifiSkipPortal", "g_rtcBootGuard",
                          "g_rtcBoardHint", "g_fsOtaRtc"])
        self.assertEqual(self.bad(("_ZL12g_rtcEthDead$lto_priv$0", "g_rtcEthDead.lto_priv.3")), [])

    def test_a_new_record_at_the_end_is_green(self):
        self.assertEqual(self.bad((END, "50001f90 00000008 B _ZL8g_rtcNew$lto_priv$0\n50001f98 A _rtc_noinit_end\n")), [])

    def test_moved_is_red(self):
        bad = self.bad(("50000270 00000008 B _ZL14g_rtcBootGuard", "50000278 00000008 B _ZL14g_rtcBootGuard"),
                       ("50000278 00000008 b g_rtcBoardHint", "50000270 00000008 b g_rtcBoardHint"))
        self.assertEqual(len(bad), 2, bad)
        self.assertTrue(any("g_rtcBoardHint moved from 0x50000278 to 0x50000270" in b for b in bad), bad)

    def test_grown_is_red(self):
        bad = self.bad(("50000280 00001d10 B", "50000280 00001d18 B"), (END, "50001f98 A _rtc_noinit_end\n"))
        self.assertEqual(len(bad), 1, bad)
        self.assertIn("g_fsOtaRtc at 0x50000280 changed size from 7440 to 7448 B", bad[0])

    def test_inserted_is_red(self):
        bad = self.bad(("50000280 00001d10 B", "50000280 00000008 B _ZL8g_rtcNew$lto_priv$0\n50000288 00001d10 B"),
                       (END, "50001f98 A _rtc_noinit_end\n"))
        self.assertEqual(len(bad), 2, bad)
        self.assertTrue(any("new record g_rtcNew at 0x50000280 starts before the end of the last old one" in b for b in bad), bad)
        self.assertTrue(any("g_fsOtaRtc moved" in b for b in bad), bad)

    def test_removed_with_its_place_empty_is_green_and_filled_is_red(self):
        line = "50000270 00000008 B _ZL14g_rtcBootGuard$lto_priv$0\n"
        self.assertEqual(self.bad((line, "")), [])
        bad = self.bad((line, "50000270 00000008 B _ZL8g_rtcNew$lto_priv$0\n"))
        self.assertEqual(len(bad), 1, bad)
        self.assertIn("lies in the place of g_rtcBootGuard, which was removed", bad[0])

    def test_a_move_on_purpose_needs_a_reason_and_covers_one_place_only(self):
        move = (("50000270 00000008 B _ZL14g_rtcBootGuard$lto_priv$0\n", ""),
                (END, "50001f90 00000008 B _ZL14g_rtcBootGuard$lto_priv$0\n50001f98 A _rtc_noinit_end\n"))
        line = {"name": "g_rtcBootGuard", "address": "0x50001f90", "size": 8}
        for reason, wrong in (("moved behind the snapshot", 0), ("", 1), ("  ", 1), (None, 1)):
            entry = dict(line) if reason is None else dict(line, reason=reason)
            self.assertEqual(len(self.bad(*move, release=dict(self.release, moved_on_purpose=[entry]))), wrong, reason)
        other = dict(line, address="0x50001fa0", reason="another place")
        self.assertEqual(len(self.bad(*move, release=dict(self.release, moved_on_purpose=[other]))), 1)

    def test_the_file_in_the_repo_is_complete(self):
        release = json.loads(chk.RELEASE_FILE.read_text(encoding="utf-8"))
        self.assertRegex(release["version"], r"^\d+\.\d+\.\d+(-[a-z]+\.\d+)?\+[0-9a-f]{7,}$")
        self.assertIn("g_fsOtaRtc", [r["name"] for r in release["records"]])
        for r in release["records"] + release["moved_on_purpose"]:
            self.assertGreaterEqual(chk.span(r)[0], chk.SAFEBOOT_RTC_END, r)
        for r in release["moved_on_purpose"]:
            self.assertTrue(r["reason"].strip(), r)

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = chk.main(["check_rtc_layout.py", *map(str, args)])
        return rc, out.getvalue()

    @unittest.skipUnless(ELF_835 and ELF_855 and chk.find_nm(), "archived ELF files of beta.835 and beta.855 or toolchain nm not present")
    def test_real_elf_files_write_compare_accept(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(chk, "RELEASE_FILE", Path(d) / "release.json"):
            self.assertEqual(self.run_main(ELF_855)[0], 2)                     # no file yet: not a silent pass
            self.assertEqual(self.run_main("--write", ELF_835)[0], 0)
            self.assertEqual(self.run_main(ELF_835)[0], 0)
            rc, out = self.run_main(ELF_855)
            self.assertEqual(rc, 1, out)
            self.assertIn("g_rtcBoardHint moved from 0x50000270 to 0x50000278", out)
            self.assertIn("g_fsOtaRtc moved from 0x50000278 to 0x50000280", out)
            self.assertEqual(out.count(" moved from "), 2, out)
            self.assertIn("--accept", out)
            self.assertEqual(self.run_main("--accept", ELF_855, " ")[0], 2)
            self.assertEqual(self.run_main("--accept", ELF_855, "the linker chose another order")[0], 0)
            self.assertEqual(self.run_main(ELF_855)[0], 0)
            self.assertEqual(self.run_main("--write", ELF_855)[0], 0)
            self.assertEqual(json.loads(chk.RELEASE_FILE.read_text(encoding="utf-8"))["moved_on_purpose"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
