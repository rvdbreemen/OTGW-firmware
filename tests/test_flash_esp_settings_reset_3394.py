"""TASK-3394: flash_esp.py never resets the settings silently.

flash_esp.py cannot keep the settings itself: ADR-309 keeps it from reading the unit's layout, so it never writes a firmware-only
image, and build.py makes only the merged-full image, which carries the filesystem. Its default path (menu choice 1, the existing
build artifacts) therefore replaces the filesystem and clears the WiFi login (TASK-3866). Since TASK-3394 the tool
names that loss, points to flash_otgw --update --host <ip> and asks for the word RESET (--yes skips the question).

The end-to-end cases run the real main() with the menu answers typed on a fake terminal and flash_device replaced by a recorder, so
no esptool and no unit is touched. OTGW_FLASH_ESP=<old flash_esp.py> runs the same cases against another copy (old-vs-fix: red on the
file from before, where Enter at the menu flashed at once).
Run: python tests/test_flash_esp_settings_reset_3394.py
"""
import contextlib
import importlib.util
import io
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
TOOL = Path(os.environ.get("OTGW_FLASH_ESP", REPO / "flash_esp.py"))
ARTIFACT = Path(__file__)   # any existing file: the size lookups need one


def load():
    spec = importlib.util.spec_from_file_location("flash_esp_under_test", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["flash_esp_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


class Terminal(io.StringIO):
    def isatty(self):
        return True


class Pipe(io.StringIO):
    def isatty(self):
        return False


class Main(unittest.TestCase):
    """The real main(), the menu answers typed on a fake terminal."""

    def run_main(self, typed, *argv, artifacts=None, tty=True):
        fe = load()
        calls = []
        answers = iter(typed)
        out = io.StringIO()
        arts = {"merged_full": ARTIFACT} if artifacts is None else artifacts
        stdin = (Terminal if tty else Pipe)("")
        patches = [
            mock.patch.object(sys, "argv", ["flash_esp.py", "--board", "esp32", "--port", "COM1", *argv]),
            mock.patch.object(sys, "stdin", stdin),
            mock.patch.object(fe, "check_esptool", return_value=True),
            mock.patch.object(fe, "check_build_artifacts", return_value=arts),
            mock.patch.object(fe, "flash_device", side_effect=lambda **kw: calls.append(kw) or True),
            mock.patch("builtins.input", side_effect=lambda *_: next(answers)),
        ]
        code = None
        with contextlib.ExitStack() as stack:
            for p in patches:
                stack.enter_context(p)
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(out))
            try:
                fe.main()
            except SystemExit as e:
                code = e.code
            except StopIteration:
                code = "asked a question the test did not answer"
        return code, calls, out.getvalue()

    def test_enter_at_the_reset_question_flashes_nothing(self):
        # menu choice 1, then Enter at the RESET question; the old tool went on to "Proceed? [Y/n]" and flashed
        code, calls, out = self.run_main(["1", ""])
        self.assertEqual(calls, [], out)
        self.assertEqual(code, 1, out)
        self.assertIn("The WiFi login and all settings of the gateway will be lost.", out)
        self.assertIn("flash_otgw", out)

    def test_the_word_reset_goes_on_and_flashes_the_full_image(self):
        code, calls, out = self.run_main(["1", "RESET", ""])
        self.assertEqual(code, 0, out)
        self.assertEqual(len(calls), 1, out)
        self.assertIn("merged_full", calls[0]["artifacts"])

    def test_a_wrong_word_flashes_nothing(self):
        for word in ("reset", "yes", "RESET now", "y"):
            with self.subTest(word=word):
                code, calls, out = self.run_main(["1", word])
                self.assertEqual(calls, [], out)
                self.assertEqual(code, 1, out)

    def test_yes_names_the_loss_and_skips_the_question(self):
        code, calls, out = self.run_main([], "--yes", "-f", str(ARTIFACT), "-s", str(ARTIFACT))
        self.assertEqual(code, 0, out)
        self.assertEqual(len(calls), 1, out)
        self.assertIn("The settings of the gateway will be lost; the WiFi login stays.", out)

    def test_without_a_terminal_and_without_yes_it_refuses(self):
        code, calls, out = self.run_main(["1"], tty=False)
        self.assertEqual(calls, [], out)
        self.assertNotEqual(code, 0, out)
        self.assertIn("No terminal and no --yes", out)

    def test_the_menu_label_says_what_choice_1_does(self):
        code, calls, out = self.run_main(["4"])
        self.assertRegex(out, r"1\. Flash existing artifacts \(resets settings and hostname, clears the WiFi login\)")

    def test_artifacts_without_a_filesystem_ask_nothing(self):
        code, calls, out = self.run_main(["1", ""], artifacts={"merged": ARTIFACT})
        self.assertEqual(len(calls), 1, out)
        self.assertNotIn("all settings", out)
        self.assertIn("The WiFi login of the gateway will be lost; the settings stay.", out)


class Helper(unittest.TestCase):
    def test_which_flashes_replace_the_filesystem(self):
        fe = load()
        w = getattr(fe, "writes_filesystem_image", None)
        self.assertIsNotNone(w, "flash_esp.py has no writes_filesystem_image()")
        self.assertTrue(w("esp32", {"merged_full": ARTIFACT}))
        self.assertTrue(w("esp32", {"merged_full": ARTIFACT, "merged": ARTIFACT}), "flash_device prefers merged_full")
        self.assertTrue(w("esp32", {"firmware": ARTIFACT, "filesystem": ARTIFACT, "partitions": ARTIFACT}))
        self.assertFalse(w("esp32", {"merged": ARTIFACT}))
        self.assertFalse(w("esp32", {"firmware": ARTIFACT, "partitions": ARTIFACT}))
        self.assertFalse(w("esp8266", {"merged_full": ARTIFACT}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
