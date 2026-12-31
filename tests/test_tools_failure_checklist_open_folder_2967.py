"""TASK-2967 (CLI review C6, C7, C8): a failed flash says what to try, the capture offers to open the upload folder, and both
flash tools name the WiFi erase in the mode line.

The real flash_otgw.sh and flash_otgw.bat run from a temporary copy with a fake esptool that fails at one chosen step
(no download, no device). The capture tests call the real offer function with the console and the process start replaced:
no window is opened.
Old-vs-fix: OTGW_TOOLS_ROOT=<tree with the old tools> python tests/test_tools_failure_checklist_open_folder_2967.py
"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("OTGW_TOOLS_ROOT", REPO))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import otgw_capture as oc  # noqa: E402
from flash_tool_fakes import CMD, fake_esptool_exe, run_cmd  # noqa: E402
from gitbash import find_bash  # noqa: E402
from test_flash_otgw_sh_update import partition_table  # noqa: E402

BASH = find_bash()
NAME = "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234"
FAILING_ESPTOOL = r"""#!/usr/bin/env bash
out=""
for a in "$@"; do out="$a"; done
case " $* " in *" $FAIL_ON "*) echo "A fatal error occurred: fake"; exit 2 ;; esac
case " $* " in *" read_mac "*) echo "Serial port FAKE"; echo "MAC: 10:20:BA:00:00:01" ;; esac   # TASK-3708: factory names the board
case " $* " in *" read_flash "*) cp "$FAKE_TABLE" "$out" ;; esac
exit 0
"""


def make_images(folder):
    (folder / f"{NAME}.ino.bin").write_bytes(b"\xe9app")
    (folder / f"{NAME}.littlefs.bin").write_bytes(b"fs")
    (folder / f"{NAME}-merged-full.bin").write_bytes(b"\xe9merged")


def checklist_problem(out, port_example):
    """None when the four steps are there once and in order, else what is wrong."""
    steps = [r"1\. Close .*OTmonitor.*Arduino.*serial monitor", r"2\. .*USB data cable",
             r"3\. .*--port " + re.escape(port_example), r"4\. .*--baud 115200"]
    at = -1
    for s in steps:
        found = [m.start() for m in re.finditer(s, out)]
        if len(found) != 1:
            return f"{s!r} found {len(found)} times"
        if found[0] < at:
            return f"{s!r} out of order"
        at = found[0]
    return None


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="t2967-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)


@unittest.skipUnless(BASH, "bash not found")
class FlashSh(TmpCase):
    def run_sh(self, fail_on, *args):
        shutil.copy(ROOT / "flash_otgw.sh", self.tmp / "flash_otgw.sh")
        tools = self.tmp / "tools" / "esptool"
        tools.mkdir(parents=True)
        (tools / "esptool").write_text(FAILING_ESPTOOL, encoding="utf-8", newline="\n")
        (tools / "esptool").chmod(0o755)
        (self.tmp / "table.bin").write_bytes(partition_table("safeboot3"))
        make_images(self.tmp)
        env = dict(os.environ, FAIL_ON=fail_on, FAKE_TABLE=str(self.tmp / "table.bin"))
        r = subprocess.run([BASH, "flash_otgw.sh", "--board", "esp32", "--port", "FAKE", *args], cwd=self.tmp, env=env,
                           capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr

    def test_a_failed_factory_write_prints_the_checklist_and_keeps_the_exit_code(self):
        rc, out = self.run_sh("write_flash", "--factory", "--yes")
        self.assertEqual(rc, 2, out)
        self.assertIsNone(checklist_problem(out, "/dev/ttyACM0"), out)
        self.assertNotIn("Factory reset done", out)

    def test_a_failed_update_write_prints_the_checklist(self):
        rc, out = self.run_sh("write_flash", "--update")
        self.assertEqual(rc, 2, out)
        self.assertIsNone(checklist_problem(out, "/dev/ttyACM0"), out)
        self.assertNotIn("Update done", out)

    def test_a_busy_port_at_the_first_read_of_an_update_prints_it_too(self):
        rc, out = self.run_sh("read_flash", "--update")
        self.assertEqual(rc, 1, out)
        self.assertIsNone(checklist_problem(out, "/dev/ttyACM0"), out)

    def test_a_good_flash_prints_no_checklist(self):
        for args in (["--update"], ["--factory", "--yes"]):
            shutil.rmtree(self.tmp / "tools", ignore_errors=True)
            rc, out = self.run_sh("nothing", *args)
            self.assertEqual(rc, 0, out)
            self.assertNotIn("USB data cable", out)

    def test_the_mode_line_names_the_wifi_erase_like_the_bat(self):
        rc, out = self.run_sh("nothing", "--factory", "--yes")
        mode = re.search(r"^ Mode: (factory.*)$", out, re.M).group(1)
        self.assertIn("WiFi credentials", mode)
        self.assertIn(f"MODE_NAME={mode}\"", (ROOT / "flash_otgw.bat").read_text(encoding="utf-8"))


@unittest.skipUnless(os.name == "nt" and os.path.exists(CMD), "Windows only")
class FlashBat(TmpCase):
    def run_bat(self, args, rc):
        shutil.copy(ROOT / "flash_otgw.bat", self.tmp / "flash_otgw.bat")
        if not (self.tmp / "tools").exists() and not fake_esptool_exe(self.tmp / "tools" / "esptool" / "esptool.exe"):
            self.skipTest("csc.exe not found")
        make_images(self.tmp)
        return run_cmd(f'"{CMD}" /d /c .\\flash_otgw.bat --board esp32 --port COM99 {args}', self.tmp, None, {"FAKE_RC": str(rc)})

    def test_a_failed_factory_write_prints_the_checklist_and_exits_1(self):
        rc, out = self.run_bat("--factory --yes", 2)
        self.assertEqual(rc, 1, out)
        self.assertIn("write_flash failed", out)
        self.assertIsNone(checklist_problem(out, "COM"), out)

    def test_a_busy_port_at_the_first_read_of_an_update_prints_it_too(self):
        rc, out = self.run_bat("--update", 2)
        self.assertEqual(rc, 1, out)
        self.assertIn("Could not read the partition table", out)
        self.assertIsNone(checklist_problem(out, "COM"), out)

    def test_a_good_flash_prints_no_checklist(self):
        rc, out = self.run_bat("--factory --yes", 0)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("USB data cable", out)


class OpenUploadFolder(TmpCase):
    def setUp(self):
        super().setUp()
        self.zip = self.tmp / "run, one-upload.zip"
        self.zip.write_bytes(b"zip")

    def offer(self, answer, platform="win32", tty=True, no_prompt=False, env=None, which="/usr/bin/xdg-open", start=None, console=True):
        """Returns (questions asked, commands started, output)."""
        asked = []

        def fake_input(prompt=""):
            asked.append(prompt)
            if isinstance(answer, type):
                raise answer()
            return answer

        out = io.StringIO()
        out.isatty = lambda: console
        with mock.patch.object(oc, "interactive", return_value=tty), mock.patch.object(oc.sys, "platform", platform), \
                mock.patch.object(oc.shutil, "which", return_value=which), mock.patch("builtins.input", fake_input), \
                mock.patch.object(oc.subprocess, "Popen", side_effect=start) as popen, \
                mock.patch.dict(os.environ, env or {}), contextlib.redirect_stdout(out):
            if env is None:
                os.environ.pop("DISPLAY", None)
                os.environ.pop("WAYLAND_DISPLAY", None)
            oc.offer_upload_folder(self.zip, no_prompt)
        return asked, [c.args[0] for c in popen.call_args_list], out.getvalue()

    def test_windows_selects_the_file(self):
        asked, started, _ = self.offer("")
        self.assertEqual(len(asked), 1)
        # The full path: a bare name lets Windows start an explorer.exe that lies in the current folder.
        self.assertEqual(len(started), 1)
        program, _, rest = started[0].partition(" /select,")
        self.assertRegex(program, r'(?i)^"[a-z]:\\[^"]*\\explorer\.exe"$')
        self.assertEqual(rest, f'"{self.zip.resolve()}"')

    def test_macos_selects_the_file(self):
        self.assertEqual(self.offer("y", "darwin")[1], [["/usr/bin/open", "-R", str(self.zip.resolve())]])

    def test_linux_opens_the_folder(self):
        self.assertEqual(self.offer("Yes", "linux", env={"DISPLAY": ":0"})[1], [["/usr/bin/xdg-open", str(self.zip.resolve().parent)]])

    def test_linux_without_a_desktop_is_not_asked(self):
        self.assertEqual(self.offer("y", "linux")[:2], ([], []))
        self.assertEqual(self.offer("y", "linux", env={"DISPLAY": ":0"}, which=None)[:2], ([], []))

    def test_no_or_a_stray_key_or_closed_input_opens_nothing(self):
        for answer in ("n", "q", EOFError, KeyboardInterrupt):
            asked, started, _ = self.offer(answer)
            self.assertEqual((len(asked), started), (1, []), answer)

    def test_no_prompt_and_no_console_ask_nothing_and_print_nothing(self):
        self.assertEqual(self.offer("y", no_prompt=True), ([], [], ""))
        self.assertEqual(self.offer("y", tty=False), ([], [], ""))

    def test_output_read_by_a_script_keeps_the_upload_path_as_its_last_line(self):
        self.assertEqual(self.offer("y", console=False), ([], [], ""))   # stdin NUL counts as a terminal on Windows

    def test_a_file_manager_that_does_not_start_is_no_error(self):
        _, _, out = self.offer("y", start=OSError("no such program"))
        self.assertIn("Could not open", out)


if __name__ == "__main__":
    unittest.main()
