"""TASK-3374: the menu of the flash tool and the texts around it must say the same about what option 1 does.

Menu option 1 (Enter) runs a bare --update. That writes the firmware AND the filesystem image, and a filesystem image resets settings.ini
(the hostname too). The WiFi login lives in NVS and survives. The menu used to say "keep my WiFi and settings", and a tester lost the
hostname. This gate reads the menu label in flash_otgw.bat and flash_otgw.sh and the sentences in the zip README.txt (both languages),
README.md and docs/MANUAL.md, and fails when one of them says something else: a "keeps ... settings" claim, a missing reset warning, or
a missing way to keep the settings (save settings.ini first, or --migrate --host <ip>).

Only reads files and calls the README builders of build.py; no script is run and no unit is touched.
Run: python tests/test_flash_menu_label_matches_docs_3374.py
"""
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import build  # noqa: E402

# The sentence the docs carry, word for word (wrapping, backticks and indentation do not count as a difference).
SENTENCE_EN = ("Option 1 keeps your WiFi login but resets your settings (hostname too). "
               "Save settings.ini first, or use --migrate --host <ip> to keep them.")
SENTENCE_NL = ("Optie 1 behoudt je WiFi-login, maar zet je instellingen terug naar de standaardwaarden (de hostnaam ook). "
               "Bewaar eerst settings.ini, of gebruik --migrate --host <ip> om ze te houden.")
# The Dutch manual addresses the reader formally ("u"), the zip README informally ("je").
SENTENCE_NL_MANUAL = ("Optie 1 behoudt uw WiFi-login, maar zet uw instellingen terug naar de standaardwaarden (de hostnaam ook). "
                      "Bewaar eerst settings.ini, of gebruik --migrate --host <ip> om ze te houden.")

# What each English text has to say about option 1, in the words the label uses as well.
KEEPS_WIFI = re.compile(r"keeps? (?:my |your )?WiFi login", re.I)
RESETS_SETTINGS = re.compile(r"resets? (?:my |your )?settings", re.I)
KEEPS_WIFI_NL = re.compile(r"behoudt (?:je |mijn |uw )?WiFi-login", re.I)
RESETS_SETTINGS_NL = re.compile(r"zet (?:je |mijn |uw )?instellingen terug", re.I)

# The claim that was wrong: option 1 keeps the settings.
OLD_CLAIM = re.compile(r"keeps? (?:my |your )?WiFi and (?:my |your )?settings", re.I)
OLD_CLAIM_NL = re.compile(r"behoudt? (?:je |mijn |uw )?WiFi en (?:je |mijn |uw )?instellingen", re.I)


def squash(text):
    return re.sub(r"\s+", " ", text.replace("`", "")).strip()


def read(rel):
    return (REPO / rel).read_text(encoding="utf-8")


def printed_lines(rel, bat):
    """The lines the script echoes for menu option 1: from the '1) Update' line up to (not including) the '2) Factory reset' line."""
    lines = read(rel).splitlines()
    start = next(i for i, ln in enumerate(lines) if "1) Update the firmware" in ln)
    stop = next(i for i, ln in enumerate(lines) if i > start and "2) Factory reset" in ln)
    out = []
    for ln in lines[start:stop]:
        s = ln.strip()
        if bat:
            s = re.sub(r"^echo", "", s, count=1)
            s = s.replace("^<", "<").replace("^>", ">")
        else:
            s = re.sub(r'^echo "', "", s, count=1)
            s = re.sub(r'"$', "", s)
        out.append(s.rstrip())
    return out


def readmes():
    tcfg = build.TARGETS["esp32-combo"]
    args = ("esp32-combo", tcfg, "OTGW-firmware-esp32-combo-2.0.0-merged-full.bin", "OTGW-firmware-esp32-combo-2.0.0.ino.bin", "2.0.0")
    return build._build_readme_en(*args), build._build_readme_nl(*args)


class MenuLabel(unittest.TestCase):
    def test_both_scripts_print_the_same_option_1(self):
        bat = [ln.strip() for ln in printed_lines("flash_otgw.bat", True)]
        sh = [ln.strip() for ln in printed_lines("flash_otgw.sh", False)]
        self.assertEqual(bat, sh)

    def test_the_label_says_wifi_is_kept_and_settings_are_reset(self):
        label = squash(" ".join(printed_lines("flash_otgw.sh", False)))
        self.assertRegex(label, KEEPS_WIFI)
        self.assertRegex(label, RESETS_SETTINGS)

    def test_the_label_names_both_ways_to_keep_the_settings(self):
        label = squash(" ".join(printed_lines("flash_otgw.sh", False)))
        self.assertIn("settings.ini", label)
        self.assertIn("--migrate --host", label)

    def test_every_printed_line_fits_a_80_column_window(self):
        for rel, bat in (("flash_otgw.bat", True), ("flash_otgw.sh", False)):
            for ln in printed_lines(rel, bat):
                self.assertLessEqual(len(ln), 80, f"{rel}: {ln!r}")


class HelpLines(unittest.TestCase):
    def test_the_help_of_the_menu_does_not_promise_kept_settings(self):
        sh = read("flash_otgw.sh")
        bat = read("flash_otgw.bat")
        sh_line = squash(re.search(r"No mode flag\s+Shows a menu:.*?Q quit", sh, re.S).group(0))
        bat_line = next(ln for ln in bat.splitlines() if "Menu: 1 update" in ln)
        for text in (sh_line, bat_line):
            self.assertRegex(text, re.compile(r"reset", re.I), text)
            self.assertNotRegex(text, OLD_CLAIM, text)


class DocsAgreeWithTheMenu(unittest.TestCase):
    def test_the_zip_readme_says_it_in_english(self):
        en, _ = readmes()
        self.assertIn(SENTENCE_EN, squash(en))

    def test_the_zip_readme_says_it_in_dutch(self):
        _, nl = readmes()
        self.assertIn(SENTENCE_NL, squash(nl))

    def test_readme_md_says_it(self):
        self.assertIn(SENTENCE_EN, squash(read("README.md")))

    def test_the_manual_says_it(self):
        self.assertIn(SENTENCE_EN, squash(read("docs/MANUAL.md")))

    def test_label_and_english_texts_make_the_same_three_statements(self):
        en, _ = readmes()
        texts = {"menu label": squash(" ".join(printed_lines("flash_otgw.sh", False))), "zip README.txt": squash(en),
                 "README.md": squash(read("README.md")), "docs/MANUAL.md": squash(read("docs/MANUAL.md"))}
        for name, text in texts.items():
            with self.subTest(name):
                self.assertRegex(text, KEEPS_WIFI)
                self.assertRegex(text, RESETS_SETTINGS)
                self.assertIn("--migrate --host", text)

    def test_the_dutch_manual_says_it(self):
        self.assertIn(SENTENCE_NL_MANUAL, squash(read("docs/manuals/nl/h02-hardware-installatie.md")))

    def test_the_dutch_readme_makes_the_same_statements(self):
        _, nl = readmes()
        text = squash(nl)
        self.assertRegex(text, KEEPS_WIFI_NL)
        self.assertRegex(text, RESETS_SETTINGS_NL)
        self.assertIn("--migrate --host", text)


class NoClaimThatOption1KeepsSettings(unittest.TestCase):
    def test_nothing_says_option_1_keeps_wifi_and_settings(self):
        en, nl = readmes()
        english = {"flash_otgw.bat": read("flash_otgw.bat"), "flash_otgw.sh": read("flash_otgw.sh"), "zip README.txt": en,
                   "README.md": read("README.md"), "docs/MANUAL.md": read("docs/MANUAL.md")}
        for name, text in english.items():
            with self.subTest(name):
                self.assertNotRegex(squash(text), OLD_CLAIM)
                self.assertNotIn("keep my WiFi and settings", text)
        with self.subTest("zip README_NL.txt"):
            self.assertNotRegex(squash(nl), OLD_CLAIM_NL)


if __name__ == "__main__":
    unittest.main(verbosity=2)
