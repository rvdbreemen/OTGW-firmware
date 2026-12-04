"""The unit's partition layout is told by the size of app0, in flash_otgw.bat as in flash_otgw.sh (TASK-2980).

The batch file cannot run here without a unit, so the PowerShell command that classifies the table dump is cut out of
check_device_layout and run on real 4 KB table dumps (32-byte entries, built like the ones in
test_flash_otgw_sh_update.py). The names must agree with the shell script; the refusal text and the tool size are pinned
as source facts.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_flash_otgw_sh_update import partition_table  # noqa: E402

BAT = Path(os.environ.get("OTGW_FLASH_BAT", REPO / "flash_otgw.bat")).read_text(encoding="utf-8")   # OTGW_FLASH_BAT: run the tests on another copy (old-vs-fix)
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")


def classifier():
    m = re.search(r"""for /f "delims=" %%L in \('powershell -NoProfile -Command "(.*?)"'\) do set "DEVICE_LAYOUT=%%L"\s""", BAT)
    assert m, "the layout classifier line of check_device_layout is gone"
    return m.group(1)


class BatLayout(unittest.TestCase):
    def classify(self, layout):
        with tempfile.TemporaryDirectory(prefix="batlayout-") as d:
            p = Path(d) / "pt.bin"
            p.write_bytes(partition_table(layout))
            cmd = classifier().replace("%PT_FILE%", str(p))
            r = subprocess.run([POWERSHELL, "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout.strip()

    @unittest.skipUnless(POWERSHELL, "powershell not found")
    def test_the_three_tables_are_told_apart_by_the_app0_size(self):
        self.assertEqual(self.classify("legacy"), "legacy")
        self.assertEqual(self.classify("safeboot"), "safeboot")
        self.assertEqual(self.classify("safeboot2"), "safeboot2")
        self.assertEqual(self.classify("safeboot3"), "safeboot3")

    def test_the_tool_expects_a_table_by_size_and_a_mismatch_points_to_migrate(self):
        self.assertRegex(BAT, r'set "TOOL_APP0_SIZE=0x[0-9A-F]+"')
        self.assertIn("goto :layout_needs_migrate", BAT)
        self.assertIn("flash_otgw.bat --migrate --host", BAT)

    def test_batch_and_shell_name_the_layouts_alike(self):
        sh = (REPO / "flash_otgw.sh").read_text(encoding="utf-8")
        for size, name in (("0x230000", "safeboot"), ("0x240000", "safeboot2"), ("0x250000", "safeboot3")):
            self.assertIn(size, BAT)
            self.assertRegex(sh, r"%s\)\s+echo \"%s\"" % (size, name))
        self.assertRegex(sh, r'TOOL_APP0_SIZE="(0x230000|0x240000|0x250000)"')
        self.assertEqual(re.search(r'set "TOOL_APP0_SIZE=(0x[0-9A-F]+)"', BAT).group(1),
                         re.search(r'TOOL_APP0_SIZE="(0x[0-9A-F]+)"', sh).group(1))


@unittest.skipUnless(os.name == "nt" and shutil.which("powershell") and shutil.which("pwsh"), "needs Windows PowerShell 5.1 and PowerShell 7")
class BatEsptoolExtract(unittest.TestCase):
    """TASK-3220: the real extract step of flash_otgw.bat (from 'Extracting esptool' to 'esptool installed') runs in a harness.

    Started from a PowerShell 7 window, the 'powershell' (5.1) call inherits the PowerShell 7 PSModulePath, loads the wrong
    Microsoft.PowerShell.Archive and Expand-Archive fails with 'Cannot find an overload for ExtractToDirectory'. That error
    does not set the exit code, so the batch file said 'Extracted archive did not contain esptool.exe'.
    """

    def run_extract(self, zip_bytes_writer, ps_module_path=None):
        start = BAT.index("    echo [INFO] Extracting esptool...")
        end = BAT.index(chr(10), BAT.index("    echo [OK] esptool installed"))
        region = BAT[start:end]
        with tempfile.TemporaryDirectory(prefix="esptoolzip-") as d:
            tools = Path(d) / "tools"
            tools.mkdir()
            zpath = tools / "esptool.zip"
            zip_bytes_writer(zpath)
            head = ["@echo off", "setlocal enabledelayedexpansion", 'set "SYS=%SystemRoot%\\System32"',
                    'set "TOOLS_DIR=%s"' % tools, 'set "ZIP_FILE=%s"' % zpath, 'set "ESPTOOL_EXE=%s"' % (tools / "esptool_copy.exe")]
            harness = chr(10).join(head) + chr(10) + region + chr(10) + "exit /b 0" + chr(10)
            bat = Path(d) / "harness.bat"
            bat.write_bytes(harness.replace(chr(10), chr(13) + chr(10)).encode("utf-8"))
            env = dict(os.environ)
            if ps_module_path:
                env["PSModulePath"] = ps_module_path
            r = subprocess.run(["cmd", "/c", str(bat)], capture_output=True, text=True, env=env, timeout=120)
            return r.returncode, r.stdout + r.stderr, (tools / "esptool_copy.exe").exists()

    @staticmethod
    def good_zip(path):
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("esptool-win64/esptool.exe", b"MZ fake esptool")

    @staticmethod
    def bad_zip(path):
        # TASK-2966: the extraction is tar.exe now, which reports every error through its exit code; the old trick (a name Windows cannot
        # create, which Expand-Archive reported as a non-terminating error with exit code 0) is gone with PowerShell. A truncated zip
        # is the failure tar.exe has: the step must still say 'Could not extract esptool zip'.
        path.write_bytes(b"PK\x03\x04 truncated, not a complete zip")

    @staticmethod
    def pwsh7_module_path():
        r = subprocess.run(["pwsh", "-NoProfile", "-Command", "$env:PSModulePath"], capture_output=True, text=True, timeout=60)
        return r.stdout.strip()

    def test_extracts_under_a_powershell7_module_path(self):
        rc, out, copied = self.run_extract(self.good_zip, self.pwsh7_module_path())
        self.assertEqual(rc, 0, out)
        self.assertTrue(copied, out)
        self.assertNotIn("did not contain", out)

    def test_a_failed_extraction_says_could_not_extract_not_did_not_contain(self):
        rc, out, copied = self.run_extract(self.bad_zip)
        self.assertNotEqual(rc, 0, out)
        self.assertFalse(copied, out)
        self.assertIn("Could not extract esptool zip", out)
        self.assertNotIn("did not contain", out)


if __name__ == "__main__":
    unittest.main()
