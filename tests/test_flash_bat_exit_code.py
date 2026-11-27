#!/usr/bin/env python3
"""TASK-2996: flash_otgw.bat returns its error exit code when started with cmd /c.

Started like PowerShell (cmd.exe /c ""x.bat"") or like cmd (cmd.exe /c x.bat), the tool printed
'[ERROR] No merged-full bin found.' and cmd returned 0, so a script or CI step could not see a failed
flash. The test runs the REAL flash_otgw.bat from a temp folder that holds a placeholder (empty)
esptool.exe and no image, with an explicit --factory (a bare run now shows a menu first) and a
port that does not exist. Nothing is downloaded and esptool never starts.

Windows only (cmd.exe). Run: python tests/test_flash_bat_exit_code.py
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flash_tool_fakes import CMD, run_cmd  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FLASH_BAT = Path(os.environ.get("OTGW_FLASH_BAT", REPO / "flash_otgw.bat"))


@unittest.skipUnless(os.name == "nt", "cmd.exe launcher behaviour: Windows only")
class FlashBatExitCode(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="otgw-bat-rc-"))
        self.bat = self.tmp / "flash_otgw.bat"
        shutil.copyfile(FLASH_BAT, self.bat)
        tools = self.tmp / "tools" / "esptool"
        tools.mkdir(parents=True)
        (tools / "esptool.exe").write_bytes(b"")
        # Never run from a folder that could hold a real image or a real esptool.
        self.assertTrue((tools / "esptool.exe").exists())
        self.assertEqual(list(self.tmp.glob("*.bin")), [])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def check(self, command_line, text="No merged-full bin found", want=1):
        rc, out = run_cmd(command_line, self.tmp)
        self.assertIn(text, out)
        self.assertEqual(rc, want, out)

    def test_no_image_error_exit_code_like_powershell(self):
        self.check(f'"{CMD}" /c ""{self.bat}" --factory --port COM250"')

    def test_no_image_error_exit_code_like_cmd(self):
        self.check(f'"{CMD}" /c "{self.bat}" --factory --port COM250')

    def test_no_image_error_exit_code_with_call(self):
        self.check(f'"{CMD}" /c call "{self.bat}" --factory --port COM250')

    def test_other_error_paths_keep_their_exit_code(self):
        bat = self.bat
        for args, text, want in (
            ("--update --app missing.bin --port COM250", "--app file not found", 1),
            ("--update --port COM250", "neither a firmware nor a filesystem image", 1),
            ("--migrate --port COM250", "--migrate needs --host", 2),
            ("--bogus", "Unknown argument", 2),
        ):
            for form in (f'"{CMD}" /c ""{bat}" {args}"', f'"{CMD}" /c "{bat}" {args}'):
                with self.subTest(args=args, form=form[:30]):
                    self.check(form, text, want)


if __name__ == "__main__":
    unittest.main(verbosity=2)
