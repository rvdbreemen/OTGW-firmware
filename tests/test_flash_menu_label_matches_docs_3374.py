"""TASK-3374, TASK-3394: the menu of the flash tool and the texts around it must say the same about what each option does.

Menu (TASK-3394): 1 update and keep my settings (Enter), 2 firmware only, 3 firmware and web pages with a settings reset, 4 factory
reset, Q quit. Option 1 saves the settings from the unit first and puts them back, 2 leaves the web pages old (the web UI then shows
"The web files do not match the firmware"), 3 resets the settings (the word RESET), 4 erases (the word ERASE). Before TASK-3394 option 1
reset the settings, and a tester lost the hostname (TASK-3374).

This gate reads the menu in flash_otgw.bat and flash_otgw.sh and the sentences in the zip README.txt and README_NL.txt (the builders of
build.py), README.md, docs/MANUAL.md, the English chapter and the Dutch manual, and fails when one of them says something else: a
"keeps ... settings" claim for the wrong option, a missing reset warning, a missing banner warning, or an old menu number. The real
behaviour (save before the write, restore after it, nothing written without an address) is in test_flash_default_keeps_settings_3394.py,
which runs the real scripts against a fake unit.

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

# The sentences the docs carry, word for word (wrapping, backticks and indentation do not count as a difference).
S1 = "Option 1 keeps your WiFi login and your settings: it saves them from the unit first (it asks for the unit's IP address) and puts them back."
S2 = ('Option 2 updates the firmware only: your settings stay, but the web pages stay old and the web UI shows '
      '"The web files do not match the firmware" until you repair them on its update page.')
S3 = "Option 3 also writes the web pages and resets your settings (hostname too); it asks you to type RESET."
S4 = "Option 4 is the factory reset."
# The zip README addresses the reader informally ("je"), the Dutch manual formally ("u").
N1_JE = ("Optie 1 behoudt je WiFi-login en je instellingen: ze worden eerst uit de unit opgeslagen "
         "(het menu vraagt het IP-adres van de unit) en daarna teruggezet.")
N2_JE = ("Optie 2 werkt alleen de firmware bij: je instellingen blijven, maar de webpagina's blijven oud en de web-UI toont "
         '"The web files do not match the firmware" tot je ze repareert op de updatepagina.')
N3_JE = ("Optie 3 schrijft ook de webpagina's en zet je instellingen terug naar de standaardwaarden (de hostnaam ook); "
         "het menu vraagt je RESET te typen.")
N1_U = N1_JE.replace("je WiFi-login en je instellingen", "uw WiFi-login en uw instellingen")
N2_U = N2_JE.replace("je instellingen", "uw instellingen").replace("tot je ze repareert", "tot u ze repareert")
N3_U = N3_JE.replace("je instellingen", "uw instellingen").replace("vraagt je RESET", "vraagt u RESET")
N4 = "Optie 4 is de fabrieksreset."
# TASK-3789: an update that stopped half way.
RECOVER_EN = ("If an update that keeps your settings stops half way, remove the USB cable and all other power for 10 seconds, "
              "connect the unit again and run the tool again from the same folder with the same choices: it finds the "
              "settings it saved in the backup folder and finishes the update. If the unit has other settings by then, it "
              "asks which ones to keep; if they cannot be read, it asks before it uses the saved ones. --settings-from saved "
              "or --settings-from unit answers this beforehand.")
RECOVER_JE = ("Stopt een update die je instellingen behoudt halverwege, haal dan de USB-kabel en alle andere voeding 10 "
              "seconden los, sluit de unit weer aan en start het programma opnieuw vanuit dezelfde map met dezelfde keuzes: "
              "het vindt de bewaarde instellingen in de map backup en maakt de update af. Heeft de unit dan andere "
              "instellingen, dan vraagt het welke je wilt houden; zijn ze niet te lezen, dan vraagt het eerst of het de "
              "bewaarde mag gebruiken. --settings-from saved of --settings-from unit geeft dat antwoord vooraf.")
RECOVER_U = RECOVER_JE.replace("die je instellingen", "die uw instellingen").replace("welke je wilt", "welke u wilt")

# Claims that were true for the old menu and are wrong now.
OLD_EN = [re.compile(p, re.I) for p in (r"Option 1 keeps your WiFi login but resets", r"Choose 2 \(factory reset\)",
                                        r"keeps WiFi login, resets settings", r"keep my WiFi and settings")]
OLD_NL = [re.compile(p, re.I) for p in (r"Optie 1 behoudt (?:je|uw) WiFi-login, maar zet", r"Kies 2 \(fabrieksreset\)",
                                        r"behoudt? (?:je |mijn |uw )?WiFi en (?:je |mijn |uw )?instellingen")]


def squash(text):
    return re.sub(r"\s+", " ", text.replace("`", "")).strip()


def read(rel):
    return (REPO / rel).read_text(encoding="utf-8")


def menu_lines(rel, bat):
    """The lines choose_mode prints: from 'What do you want to do?' up to and including 'Q) Quit'."""
    lines = read(rel).splitlines()
    start = next(i for i, ln in enumerate(lines) if "What do you want to do?" in ln)
    stop = next(i for i, ln in enumerate(lines) if i > start and "Q) Quit" in ln)
    out = []
    for ln in lines[start:stop + 1]:
        s = ln.strip()
        if bat:
            s = re.sub(r"^echo\.?", "", s, count=1)
            s = re.sub(r"\^([<>()])", r"\1", s)
        else:
            s = re.sub(r'^echo "', "", s, count=1)
            s = "" if s == "echo" else s
            s = re.sub(r'"$', "", s)
        out.append(s.strip())
    return out


def readmes():
    tcfg = build.TARGETS["esp32-combo"]
    args = ("esp32-combo", tcfg, "OTGW-firmware-esp32-combo-2.0.0-merged-full.bin", "OTGW-firmware-esp32-combo-2.0.0.ino.bin", "2.0.0")
    return build._build_readme_en(*args), build._build_readme_nl(*args)


class Menu(unittest.TestCase):
    def test_both_scripts_print_the_same_menu(self):
        self.assertEqual(menu_lines("flash_otgw.bat", True), menu_lines("flash_otgw.sh", False))

    def test_the_menu_says_what_each_option_does(self):
        text = squash(" ".join(menu_lines("flash_otgw.sh", False)))
        for needle in ("1) Update and keep my settings (recommended)",
                       "Saves your settings from the unit first and puts them back",
                       "Needs the unit's IP address",
                       "2) Update the firmware only",
                       "Your settings stay. The web pages stay old",
                       "'web files do not match' banner",
                       "3) Update the firmware and the web pages, reset my settings",
                       "WiFi login stays",
                       "4) Factory reset: erase everything and install from scratch",
                       "Q) Quit"):
            self.assertIn(needle, text)

    def test_every_menu_line_fits_a_80_column_window(self):
        for rel, bat in (("flash_otgw.bat", True), ("flash_otgw.sh", False)):
            for ln in menu_lines(rel, bat):
                self.assertLessEqual(len(ln) + 3, 80, f"{rel}: {ln!r}")   # the printed line keeps up to three leading spaces

    def test_enter_is_option_1_in_both_scripts(self):
        sh = read("flash_otgw.sh")
        self.assertRegex(sh, r"''\|1\)\s*\n\s*printf ' Address of the unit")
        bat = read("flash_otgw.bat")
        self.assertIn('set "CM_ANS=1"', bat)
        self.assertIn('if "!CM_ANS!"=="1" goto :choose_keep', bat)

    def test_the_menu_names_what_stays_after_a_choice_without_an_address(self):
        for rel in ("flash_otgw.sh", "flash_otgw.bat"):
            text = squash(read(rel))
            self.assertIn("No address given. Nothing was written.", text, rel)
            self.assertRegex(text, r"Choose 2 to update the firmware only.*or 3 to update the firmware and the web pages", rel)


class HelpLines(unittest.TestCase):
    def test_the_help_of_the_menu_names_the_four_choices(self):
        sh = squash(re.search(r"No mode flag\s+Shows a menu:.*?Q quit", read("flash_otgw.sh"), re.S).group(0))
        bat = " ".join(squash(ln) for ln in read("flash_otgw.bat").splitlines() if "Menu: 1 update" in ln or "3 firmware + web pages" in ln)
        for text in (sh, bat):
            self.assertIn("keep my settings", text)
            self.assertRegex(text, r"firmware only")
            self.assertRegex(text, r"(?i)reset")
            self.assertRegex(text, r"4 factory reset")
            self.assertNotRegex(text, r"2 factory reset|2\s+factory reset")


class DocsAgreeWithTheMenu(unittest.TestCase):
    def assertSays(self, name, text, *sentences):
        s = squash(text)
        for sentence in sentences:
            self.assertIn(sentence, s, f"{name} does not carry: {sentence[:60]}...")

    def test_the_zip_readme_says_it_in_english(self):
        en, _ = readmes()
        self.assertSays("zip README.txt", en, S1, S2, S3)
        self.assertIn("Choose 4 (factory reset) for a NEW or blank board", squash(en))

    def test_the_zip_readme_says_it_in_dutch(self):
        _, nl = readmes()
        self.assertSays("zip README_NL.txt", nl, N1_JE, N2_JE, N3_JE)
        self.assertIn("Kies 4 (fabrieksreset) voor een NIEUW of leeg bord", squash(nl))

    def test_readme_md_says_it(self):
        self.assertSays("README.md", read("README.md"), S1, S2)

    def test_the_manual_and_its_english_chapter_say_it(self):
        for rel in ("docs/MANUAL.md", "docs/manuals/en/ch02-hardware-setup.md"):
            with self.subTest(rel):
                self.assertSays(rel, read(rel), S1, S2, S3, S4)

    def test_the_dutch_manual_says_it(self):
        self.assertSays("docs/manuals/nl/h02-hardware-installatie.md", read("docs/manuals/nl/h02-hardware-installatie.md"),
                        N1_U, N2_U, N3_U, N4)

    def test_the_recovery_of_an_update_that_stopped_half_way(self):
        en, nl = readmes()
        self.assertSays("zip README.txt", en, RECOVER_EN)
        self.assertSays("zip README_NL.txt", nl, RECOVER_JE)
        for rel in ("docs/MANUAL.md", "docs/manuals/en/ch02-hardware-setup.md"):
            self.assertSays(rel, read(rel), RECOVER_EN)
        self.assertSays("Dutch manual", read("docs/manuals/nl/h02-hardware-installatie.md"), RECOVER_U)
        for rel in ("flash_otgw.sh", "flash_otgw.bat"):
            self.assertRegex(read(rel), r"--settings-from saved\^?\|unit", rel + " --help")

    def test_the_help_does_not_call_the_factory_reset_the_default(self):
        """TASK-3394: without a mode flag both scripts show the menu and Enter keeps the settings; a factory reset needs --factory."""
        sh = read("flash_otgw.sh")
        usage = sh[sh.index("show_help() {"):sh.index("# ---- Parse arguments")]
        default = usage[usage.index("Default:"):usage.index("Targeting:")]
        self.assertRegex(squash(default), r"menu.*Enter.*keep.*settings")
        self.assertNotRegex(default, r"(?i)factory|erase")
        self.assertRegex(usage, r"(?m)^  --factory ", "flash_otgw.sh --help")
        for line in read("flash_otgw.bat").splitlines():
            if re.match(r"(REM|echo)\s+flash_otgw\.bat\s{2,}", line):
                self.assertRegex(line, r"(?i)menu", "flash_otgw.bat without a flag")

    def test_the_banner_the_docs_quote_is_the_text_of_the_web_ui(self):
        self.assertIn("The web files do not match the firmware", read("src/OTGW-firmware/data/v2.js"))


class NoOldMenuClaims(unittest.TestCase):
    def test_nothing_says_the_old_things(self):
        en, nl = readmes()
        english = {"flash_otgw.bat": read("flash_otgw.bat"), "flash_otgw.sh": read("flash_otgw.sh"), "zip README.txt": en,
                   "README.md": read("README.md"), "docs/MANUAL.md": read("docs/MANUAL.md"),
                   "docs/manuals/en/ch02-hardware-setup.md": read("docs/manuals/en/ch02-hardware-setup.md")}
        for name, text in english.items():
            with self.subTest(name):
                for pat in OLD_EN:
                    self.assertNotRegex(squash(text), pat)
        dutch = {"zip README_NL.txt": nl, "docs/manuals/nl/h02-hardware-installatie.md": read("docs/manuals/nl/h02-hardware-installatie.md")}
        for name, text in dutch.items():
            with self.subTest(name):
                for pat in OLD_NL:
                    self.assertNotRegex(squash(text), pat)


if __name__ == "__main__":
    unittest.main(verbosity=2)
