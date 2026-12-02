"""TASK-2968 (architect SHOULD): the USB zip README tells a user of a NEW board to choose 2 (factory reset) in the flash tool menu.

A bare run of flash_otgw now shows a menu where Enter = 1 = update (app + filesystem, no bootloader or partition table). On a new
or blank board that does not boot, so the Quick Start in both README languages must say which choice a new board needs.
Calls the real README builders of build.py. Run: python tests/test_usb_zip_readme_menu_2968.py
"""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import build  # noqa: E402


class ReadmeMenu(unittest.TestCase):
    def texts(self):
        tcfg = build.TARGETS["esp32-combo"]
        args = ("esp32-combo", tcfg, "OTGW-firmware-esp32-combo-2.0.0-merged-full.bin", "OTGW-firmware-esp32-combo-2.0.0.ino.bin", "2.0.0")
        return build._build_readme_en(*args), build._build_readme_nl(*args)

    def test_english_readme_names_choice_2_for_a_new_board(self):
        en, _ = self.texts()
        self.assertIn("Choose 2 (factory reset) for a NEW or", en)
        self.assertIn("choose 1 (update) only for a unit that already", en)
        self.assertIn("type ERASE", en)

    def test_dutch_readme_names_choice_2_for_a_new_board(self):
        _, nl = self.texts()
        self.assertIn("Kies 2 (fabrieksreset) voor een", nl)
        self.assertIn("kies 1 (update) alleen voor een unit die al", nl)
        self.assertIn("ERASE", nl)


if __name__ == "__main__":
    unittest.main(verbosity=2)
