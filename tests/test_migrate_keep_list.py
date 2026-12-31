"""TASK-2980: flash_otgw --migrate saves and restores the same runtime files the firmware keeps across a filesystem OTA.

Before: --migrate saved settings.ini and dallas_labels.ini only, so a USB migration lost the self-learned SAT heating curve
(sat_hcr.json), the PID state, the energy counters, the SAT markers and the reboot counter and log, while the OTA flow kept them
(OTGW-ModUpdateServer-esp32.h KEEP_LIST). What this test checks (text on the real files): the list in flash_otgw.sh and the list in
flash_otgw.bat equal the firmware KEEP_LIST, same names in the same order; both scripts loop over their list on the save side and on the
restore side (no hard-coded dallas_labels.ini upload left); a file in a subfolder is uploaded with ?path=<its folder>. What it cannot
prove: the HTTP round trip on a unit (the bench-tester does that with the migration on .63).
Red on the tree before the change: the lists do not exist. A mutant list with one file missing is turned red below.
"""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HDR = (REPO / "src" / "OTGW-firmware" / "OTGW-ModUpdateServer-esp32.h").read_text(encoding="utf-8").replace("\r\n", "\n")
SH = (REPO / "flash_otgw.sh").read_text(encoding="utf-8").replace("\r\n", "\n")
BAT = (REPO / "flash_otgw.bat").read_text(encoding="utf-8").replace("\r\n", "\n")


def firmware_list(src=HDR):
    m = re.search(r"KEEP_LIST\[\]\s*=\s*\{(.*?)\n\s*\};", src, re.S)
    assert m, "KEEP_LIST not found"
    return re.findall(r'\{\s*"(/[^"]+)"\s*,', m.group(1))


def sh_list(src=SH):
    m = re.search(r"^MIGRATE_KEEP_FILES=\((.*?)\)\s*$", src, re.M)
    assert m, "MIGRATE_KEEP_FILES not found in flash_otgw.sh"
    return re.findall(r'"(/[^"]+)"', m.group(1))


def bat_list(src=BAT):
    m = re.search(r'set "MIGRATE_KEEP_FILES=([^"]+)"', src)
    assert m, "MIGRATE_KEEP_FILES not found in flash_otgw.bat"
    return m.group(1).split()


class KeepList(unittest.TestCase):
    def test_firmware_list_is_what_we_think_it_is(self):
        fw = firmware_list()
        self.assertGreaterEqual(len(fw), 10)
        self.assertIn("/sat/sat_hcr.json", fw)
        self.assertIn("/dallas_labels.ini", fw)

    def test_shell_list_equals_the_firmware_list(self):
        self.assertEqual(sh_list(), firmware_list())

    def test_batch_list_equals_the_firmware_list(self):
        self.assertEqual(bat_list(), firmware_list())

    def test_mutant_with_a_file_missing_is_red(self):
        mutated = SH.replace('"/sat/sat_hcr.json" ', "", 1)
        self.assertNotEqual(sh_list(mutated), firmware_list(), "a script list that lost sat_hcr.json must differ from the firmware list")

    def test_shell_saves_and_restores_every_file_of_the_list(self):
        self.assertIn('for kf in "${MIGRATE_KEEP_FILES[@]}"; do', SH)
        self.assertEqual(SH.count('for kf in "${MIGRATE_KEEP_FILES[@]}"; do'), 3, "one loop to save, one to fill up from an earlier copy (TASK-3789), one to restore")
        self.assertNotIn("dallas_labels.ini;filename=dallas_labels.ini", SH)
        # a file in /sat/ goes back into /sat/ (TASK-3219: through upload_with_retry <file> <dir> <name>)
        self.assertIn('upload_with_retry "$backup/keep$kf" "$kdir" "$(basename "$kf")"', SH)
        self.assertIn('upload?path=$2', SH)
        self.assertIn('filename=$3', SH)

    def test_batch_saves_and_restores_every_file_of_the_list(self):
        self.assertEqual(BAT.count("for %%F in (%MIGRATE_KEEP_FILES%) do ("), 3, "one loop to save, one to fill up from an earlier copy (TASK-3789), one to restore")
        self.assertNotIn('filename=dallas_labels.ini', BAT)
        self.assertIn('upload?path=!UP_DIR!', BAT)
        self.assertIn('set "UP_NAME=%%~nxF"', BAT)

    def test_batch_list_is_defined_before_it_is_used_and_reachable(self):
        # the set sits inside the migrate step (before 'call :settings_to_keep', TASK-3789), not between two routines behind an 'exit /b'
        i_set = BAT.index('set "MIGRATE_KEEP_FILES=')
        self.assertLess(i_set, BAT.index("call :settings_to_keep"))
        self.assertLess(BAT.rindex("\n", 0, i_set), i_set)
        self.assertTrue(BAT[:i_set].rstrip().splitlines()[-2].lstrip().startswith("REM TASK-2980") or "REM TASK-2980" in BAT[i_set - 400:i_set])
        self.assertLess(BAT.index("call :settings_to_keep"), BAT.index("\n:settings_to_keep\n"))
        self.assertIn("goto :migrate_backup\n", BAT)            # the save loop, reached through :settings_to_keep


if __name__ == "__main__":
    unittest.main()
