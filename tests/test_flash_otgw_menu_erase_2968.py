"""TASK-2968: flash_otgw.sh asks before it erases (CLI review C1, C3; spec docs/reviews/2026-11-25_flash-tool-interaction-spec).

The real script runs from a temporary copy with a fake esptool at tools/esptool/esptool (no download). Answers come from a file
through OTGW_FLASH_TTY (the script reads the terminal, like its firmware picker, so a pipe on stdin is not an answer); a path that
cannot be opened stands for "no terminal". The fake esptool logs its arguments: an empty log means nothing was flashed.
TASK-3394 renumbered the menu: 1 update and keep my settings, 2 firmware only, 3 web pages too (reset), 4 factory reset, Q quit.
Checks: bare run shows the menu, Enter = 1 (asks the unit's address; the save and restore are in test_flash_default_keeps_settings_3394.py); Q quits 0; closed input exits 2; factory asks for the case-sensitive word
ERASE (right word flashes with -e, wrong word / empty / EOF: 'Cancelled: nothing was flashed.' exit 1); --yes skips only that
question; --update and --migrate-less explicit modes ask nothing; the closing text names OTGW2-<MAC> and never OTGW-AP.
Old-vs-fix: OTGW_FLASH_SH=<old flash_otgw.sh> python tests/test_flash_otgw_menu_erase_2968.py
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
from gitbash import find_bash  # noqa: E402
from test_flash_otgw_sh_update import FAKE_ESPTOOL, partition_table  # noqa: E402

SCRIPT = Path(os.environ.get("OTGW_FLASH_SH", REPO / "flash_otgw.sh"))
BASH = find_bash()
MENU_TEXT = "Update and keep my settings"


@unittest.skipUnless(BASH, "bash not found")
class FlashShQuestions(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="flashq-"))
        shutil.copy(SCRIPT, self.tmp / "flash_otgw.sh")
        tools = self.tmp / "tools" / "esptool"
        tools.mkdir(parents=True)
        (tools / "esptool").write_text(FAKE_ESPTOOL, encoding="utf-8", newline="\n")
        (tools / "esptool").chmod(0o755)
        self.log = self.tmp / "esptool.log"
        self.table = self.tmp / "table.bin"
        self.table.write_bytes(partition_table("safeboot3"))
        (self.tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234.ino.bin").write_bytes(b"\xe9app")
        (self.tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234.littlefs.bin").write_bytes(b"fs")
        (self.tmp / "OTGW-firmware-esp32-combo-2.0.0-beta.1+abc1234-merged-full.bin").write_bytes(b"\xe9merged")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_sh(self, answers, *args):
        """answers: text typed on the terminal, or None for 'no terminal at all'."""
        env = dict(os.environ, FAKE_LOG=str(self.log), FAKE_TABLE=str(self.table))
        if answers is None:
            env["OTGW_FLASH_TTY"] = str(self.tmp / "no-such-terminal")
        else:
            (self.tmp / "answers.txt").write_text(answers, encoding="utf-8", newline="\n")
            env["OTGW_FLASH_TTY"] = str(self.tmp / "answers.txt")
        r = subprocess.run([BASH, "flash_otgw.sh", "--board", "esp32", "--port", "FAKE", *args], cwd=self.tmp, env=env,
                           capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr

    def flashed(self):
        return self.log.read_text(encoding="utf-8") if self.log.exists() else ""

    def writes(self):
        return [l for l in self.flashed().splitlines() if "write_flash" in l]

    # ---- menu
    def test_bare_run_shows_the_menu_and_quit_flashes_nothing(self):
        rc, out = self.run_sh("q\n")
        self.assertEqual(rc, 0, out)
        self.assertIn(MENU_TEXT, out)
        self.assertIn("Factory reset: erase everything", out)
        self.assertIn("Quit. Nothing was flashed.", out)
        self.assertEqual(self.writes(), [])

    def test_enter_alone_chooses_update_and_without_an_address_writes_nothing(self):
        rc, out = self.run_sh("\n")
        self.assertEqual(rc, 2, out)
        self.assertIn("Address of the unit", out)
        self.assertIn("Nothing was written", out)
        self.assertEqual(self.writes(), [], out)

    def test_bare_run_without_input_exits_2_and_flashes_nothing(self):
        rc, out = self.run_sh("")
        self.assertEqual(rc, 2, out)
        self.assertIn("Nothing was flashed", out)
        self.assertEqual(self.writes(), [])

    def test_bare_run_without_a_terminal_exits_2_and_flashes_nothing(self):
        rc, out = self.run_sh(None)
        self.assertEqual(rc, 2, out)
        self.assertIn("No terminal", out)
        self.assertEqual(self.writes(), [])

    def test_two_invalid_answers_exit_2(self):
        rc, out = self.run_sh("x\ny\n")
        self.assertEqual(rc, 2, out)
        self.assertEqual(self.writes(), [])

    # ---- ERASE question
    def test_factory_from_the_menu_with_the_right_word_erases(self):
        rc, out = self.run_sh("4\nERASE\n")
        self.assertEqual(rc, 0, out)
        self.assertIn("Type ERASE to continue", out)
        w = self.writes()
        self.assertEqual(len(w), 1)
        self.assertIn(" -e ", w[0] + " ")

    def test_wrong_word_cancels_and_flashes_nothing(self):
        for word in ("erase", "yes", "ERASE now", ""):
            with self.subTest(word=word):
                if self.log.exists():
                    self.log.unlink()
                rc, out = self.run_sh(f"4\n{word}\n")
                self.assertEqual(rc, 1, out)
                self.assertIn("Cancelled: nothing was flashed.", out)
                self.assertEqual(self.writes(), [])

    def test_closed_input_at_the_erase_question_cancels(self):
        rc, out = self.run_sh("4\n")
        self.assertEqual(rc, 1, out)
        self.assertIn("Cancelled: nothing was flashed.", out)
        self.assertEqual(self.writes(), [])

    def test_factory_without_a_terminal_and_without_yes_refuses(self):
        rc, out = self.run_sh(None, "--factory")
        self.assertEqual(rc, 2, out)
        self.assertIn("No terminal and no --yes: refusing to erase. Add --yes to confirm a factory flash.", out)
        self.assertEqual(self.writes(), [])

    def test_yes_skips_only_the_erase_question(self):
        rc, out = self.run_sh(None, "--factory", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Type ERASE", out)
        w = self.writes()
        self.assertEqual(len(w), 1)
        self.assertIn(" -e ", w[0] + " ")
        self.assertIn("Ready to flash", out, "the summary is still printed so a log shows what was about to happen")

    def test_short_yes_works_too(self):
        rc, out = self.run_sh(None, "--factory", "-y")
        self.assertEqual(rc, 0, out)

    def test_yes_does_not_choose_a_mode(self):
        rc, out = self.run_sh("q\n", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn(MENU_TEXT, out)
        self.assertEqual(self.writes(), [])

    # ---- nothing new for the explicit update path (the bench recipes)
    def test_update_asks_nothing(self):
        rc, out = self.run_sh(None, "--update")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Type ERASE", out)
        self.assertNotIn(MENU_TEXT, out)
        self.assertEqual(len(self.writes()), 1)

    # ---- --app / --fs imply --update (architect nit): they never fall into factory mode
    def test_app_alone_implies_update_and_asks_nothing(self):
        app = next(self.tmp.glob("*.ino.bin"))
        rc, out = self.run_sh(None, "--app", str(app))
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Type ERASE", out)
        w = self.writes()
        self.assertEqual(len(w), 1, out)
        self.assertNotIn(" -e ", w[0] + " ")
        self.assertNotIn("merged-full", w[0])

    def test_fs_alone_implies_update_and_asks_nothing(self):
        fs = next(self.tmp.glob("*.littlefs.bin"))
        rc, out = self.run_sh(None, "--fs", str(fs))
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Type ERASE", out)
        self.assertNotIn(" -e ", " ".join(self.writes()) + " ")

    # ---- C3: the setup network
    def test_closing_text_names_the_setup_network(self):
        rc, out = self.run_sh(None, "--factory", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("OTGW2-<MAC address>", out)
        self.assertIn("OTGW2-A4:CF:12:21:B4:F8", out)
        self.assertNotIn("OTGW-AP", out)

    def test_the_script_never_names_the_old_setup_networks(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("OTGW-AP", text)
        self.assertNotIn('"OTGW-<MAC>"', text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
