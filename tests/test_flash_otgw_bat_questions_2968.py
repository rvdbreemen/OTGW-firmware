"""TASK-2968: flash_otgw.bat asks before it erases, with the same text and exit codes as flash_otgw.sh.

The real flash_otgw.bat runs from a temporary copy under cmd.exe with a fake esptool.exe (a tiny compiled program that logs its
arguments; for read_flash it writes the partition table in FAKE_TABLE), so nothing is downloaded and no unit is touched.
Answers arrive on stdin (a file) with OTGW_FLASH_STDIN=1 (without it a redirected stdin counts as "no terminal", the fail-safe rule). An empty
esptool log means nothing was flashed. Windows only; skipped without a C++ compiler.
Not covered here: Enter alone choosing 1 (needs a real console, a redirected empty line is indistinguishable from end of input).
Old-vs-fix: OTGW_FLASH_BAT=<old flash_otgw.bat> python tests/test_flash_otgw_bat_questions_2968.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_flash_otgw_sh_update import partition_table  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

SCRIPT = Path(os.environ.get("OTGW_FLASH_BAT", REPO / "flash_otgw.bat"))
CMD = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "cmd.exe")
MENU_TEXT = "Update and keep my settings"   # TASK-3394: 1 keep, 2 firmware only, 3 web pages too (reset), 4 factory, Q quit

FAKE_CPP = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
int main(int argc, char** argv) {
  std::string all;
  for (int i = 1; i < argc; i++) { all += argv[i]; all += " "; }
  const char* log = getenv("FAKE_LOG");
  if (log) { FILE* f = fopen(log, "ab"); if (f) { fprintf(f, "%s\n", all.c_str()); fclose(f); } }
  if (all.find("read_mac") != std::string::npos) puts("Serial port COM990\nMAC: 10:20:BA:00:00:01");   // TASK-3708
  if (all.find("read_flash") != std::string::npos) {
    const char* tbl = getenv("FAKE_TABLE");
    FILE* in = tbl ? fopen(tbl, "rb") : nullptr;
    FILE* out = fopen(argv[argc - 1], "wb");
    if (in && out) { char b[4096]; size_t n; while ((n = fread(b, 1, sizeof b, in)) > 0) fwrite(b, 1, n, out); }
    if (in) fclose(in);
    if (out) fclose(out);
  }
  return 0;
}
"""

_fake = None
_dir = None


def setUpModule():
    global _fake, _dir
    if os.name != "nt":
        raise unittest.SkipTest("cmd.exe only")
    _dir = Path(tempfile.mkdtemp(prefix="fakeesptool-"))
    cpp = _dir / "esptool.cpp"
    cpp.write_text(FAKE_CPP, encoding="utf-8")
    _fake = compile_cpp(cpp, _dir / "esptool.exe")
    if _fake is None:
        raise unittest.SkipTest("no C++ compiler for the fake esptool")


def tearDownModule():
    if _dir:
        shutil.rmtree(_dir, ignore_errors=True)


class FlashBatQuestions(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="flashbat-"))
        shutil.copy(SCRIPT, self.tmp / "flash_otgw.bat")
        tools = self.tmp / "tools" / "esptool"
        tools.mkdir(parents=True)
        shutil.copy(_fake, tools / "esptool.exe")
        self.log = self.tmp / "esptool.log"
        self.table = self.tmp / "table.bin"
        self.table.write_bytes(partition_table("safeboot3"))
        for name, data in (("ino.bin", b"\xe9app"), ("littlefs.bin", b"fs"), ("merged-full.bin", b"\xe9merged")):
            suffix = name if name != "merged-full.bin" else "-merged-full.bin"
            (self.tmp / f"OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234.{name}" if name != "merged-full.bin"
             else self.tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234-merged-full.bin").write_bytes(data)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_bat(self, answers, *args, path=None):
        """answers: text typed on stdin, or None for 'stdin is not usable' (no OTGW_FLASH_STDIN, empty stdin)."""
        env = dict(os.environ, FAKE_LOG=str(self.log), FAKE_TABLE=str(self.table))
        env.pop("OTGW_PAUSE_CHILD", None)
        if path is not None:
            env["PATH"] = path
        if answers is not None:
            env["OTGW_FLASH_STDIN"] = "1"
        else:
            env.pop("OTGW_FLASH_STDIN", None)
        cmdline = f'"{CMD}" /d /c ""{self.tmp / "flash_otgw.bat"}" --board esp32 --port FAKE {" ".join(args)}"'
        # a file, not a pipe: cmd's set /p reads a pipe in one chunk, so a second question would find nothing left
        (self.tmp / "answers.txt").write_bytes((answers or "").encode("utf-8"))
        with open(self.tmp / "answers.txt", "rb") as fh:
            r = subprocess.run(cmdline, cwd=self.tmp, env=env, stdin=fh, capture_output=True, timeout=180)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")

    def writes(self):
        if not self.log.exists():
            return []
        return [l for l in self.log.read_text(encoding="utf-8", errors="replace").splitlines() if "write_flash" in l]

    def test_bare_run_shows_the_menu_and_quit_flashes_nothing(self):
        rc, out = self.run_bat("q\r\n")
        self.assertEqual(rc, 0, out)
        self.assertIn(MENU_TEXT, out)
        self.assertIn("Factory reset: erase everything", out)
        self.assertIn("Quit. Nothing was flashed.", out)
        self.assertEqual(self.writes(), [])

    def test_choice_1_asks_the_unit_address_and_without_one_writes_nothing(self):
        rc, out = self.run_bat("1\r\n\r\n")
        self.assertEqual(rc, 2, out)
        self.assertIn("Address of the unit", out)
        self.assertIn("Nothing was written", out)
        self.assertEqual(self.writes(), [], out)

    def test_bare_run_without_input_exits_2(self):
        rc, out = self.run_bat("")
        self.assertEqual(rc, 2, out)
        self.assertIn("Nothing was flashed", out)
        self.assertEqual(self.writes(), [])

    def test_bare_run_without_a_usable_terminal_exits_2(self):
        rc, out = self.run_bat(None)
        self.assertEqual(rc, 2, out)
        self.assertIn("No terminal", out)
        self.assertEqual(self.writes(), [])

    def test_two_invalid_answers_exit_2(self):
        rc, out = self.run_bat("x\r\ny\r\n")
        self.assertEqual(rc, 2, out)
        self.assertEqual(self.writes(), [])

    def test_factory_from_the_menu_with_the_right_word_erases(self):
        rc, out = self.run_bat("4\r\nERASE\r\n")
        self.assertEqual(rc, 0, out)
        self.assertIn("Type ERASE to continue", out)
        w = self.writes()
        self.assertEqual(len(w), 1, out)
        self.assertIn(" -e ", w[0] + " ")

    def test_wrong_word_cancels_and_flashes_nothing(self):
        for word in ("erase", "yes", "ERASE now"):
            with self.subTest(word=word):
                if self.log.exists():
                    self.log.unlink()
                rc, out = self.run_bat(f"4\r\n{word}\r\n")
                self.assertEqual(rc, 1, out)
                self.assertIn("Cancelled: nothing was flashed.", out)
                self.assertEqual(self.writes(), [])

    def test_closed_input_at_the_erase_question_cancels(self):
        rc, out = self.run_bat("4\r\n")
        self.assertEqual(rc, 1, out)
        self.assertIn("Cancelled: nothing was flashed.", out)
        self.assertEqual(self.writes(), [])

    def test_factory_without_a_terminal_and_without_yes_refuses(self):
        rc, out = self.run_bat(None, "--factory")
        self.assertEqual(rc, 2, out)
        self.assertIn("No terminal and no --yes: refusing to erase. Add --yes to confirm a factory flash.", out)
        self.assertEqual(self.writes(), [])

    def test_yes_skips_only_the_erase_question(self):
        rc, out = self.run_bat(None, "--factory", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Type ERASE", out)
        w = self.writes()
        self.assertEqual(len(w), 1, out)
        self.assertIn(" -e ", w[0] + " ")
        self.assertIn("Ready to flash", out)

    def test_short_yes_works_too(self):
        rc, out = self.run_bat(None, "--factory", "-y")
        self.assertEqual(rc, 0, out)

    def test_update_asks_nothing(self):
        rc, out = self.run_bat(None, "--update")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Type ERASE", out)
        self.assertNotIn(MENU_TEXT, out)
        self.assertEqual(len(self.writes()), 1)

    def test_app_alone_implies_update_and_asks_nothing(self):
        app = next(self.tmp.glob("*.ino.bin"))
        rc, out = self.run_bat(None, "--app", f'"{app}"')
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Type ERASE", out)
        w = self.writes()
        self.assertEqual(len(w), 1, out)
        self.assertNotIn(" -e ", w[0] + " ")
        self.assertNotIn("merged-full", w[0])

    def test_fs_alone_implies_update_and_asks_nothing(self):
        fs = next(self.tmp.glob("*.littlefs.bin"))
        rc, out = self.run_bat(None, "--fs", f'"{fs}"')
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Type ERASE", out)
        self.assertNotIn(" -e ", " ".join(self.writes()) + " ")

    def test_when_powershell_cannot_answer_a_bare_run_with_redirected_stdin_exits_2(self):
        # PATH without WindowsPowerShell: the console check fails; stdin is an empty file, so the old default (False = console) would pick 1
        sysdir = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
        rc, out = self.run_bat(None, path=sysdir)
        self.assertEqual(rc, 2, out)
        self.assertIn("No terminal", out)
        self.assertEqual(self.writes(), [])

    def test_closing_text_names_the_setup_network(self):
        rc, out = self.run_bat(None, "--factory", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("OTGW2-<MAC address>", out)
        self.assertIn("OTGW2-A4:CF:12:21:B4:F8", out)
        self.assertNotIn("OTGW-AP", out)

    def test_the_script_never_names_the_old_setup_network(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("OTGW-AP", text)
        self.assertNotIn('"OTGW-^<MAC^>"', text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
