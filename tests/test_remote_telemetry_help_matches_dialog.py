#!/usr/bin/env python3
"""TASK-3192 (consent text drift, coordinator 2026-12-02 14:08): the settings help for `remotetelemetry` must say what the
consent dialog says, because a help text that contradicts the consent text is a consent problem.

Checked on the real files, no re-implementation:
  * the help text in settingsHelp.h (the source of the gzipped asset) and its English copies in i18n/nl|de|el.json
    (ADR-302 decision 9) are one and the same string;
  * where the data goes: the dialog says "a NAS at the maker's home"; the help may not say "in the Netherlands";
  * how long: the retention (30 days) and the deletion on request (7 days) are the numbers of the dialog;
  * what is sent: every category the dialog lists (room temperature, SAT decisions, firmware lines, MQTT and REST
    traffic, commands sent to the boiler, weather and sensor readings, the settings with text values only as set or
    empty, the location rounded to about 11 km) is named in the help;
  * the residual risk of the pattern-matching scrub (ADR-312) is named, and so is Cloudflare seeing the data in transit;
  * the help points to the full text under Settings > System > Remote telemetry.
Old-vs-fix: OTGW_HELP_SRC / OTGW_I18N_DIR point at an older copy (git show <rev>:...); every check fails on the text
from before this change.
Run: python tests/test_remote_telemetry_help_matches_dialog.py
"""
import json
import os
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FW = REPO / "src" / "OTGW-firmware"
HELP = Path(os.environ.get("OTGW_HELP_SRC", str(FW / "settingsHelp.h")))
I18N = Path(os.environ.get("OTGW_I18N_DIR", str(REPO / "i18n")))
V2JS = FW / "data" / "v2.js"


def help_text(src):
    text = src.read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index('R"json(') + len('R"json(')
    return json.loads(text[start:text.index(')json"', start)])["remotetelemetry"]


def dialog(key):
    m = re.search(r'"%s":\s*"((?:[^"\\]|\\.)*)"' % key, V2JS.read_text(encoding="utf-8"))
    assert m, key
    return json.loads('"%s"' % m.group(1))


class HelpMatchesDialog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.help = help_text(HELP)
        cls.low = cls.help.lower()

    def test_where_the_data_goes_is_the_dialog_wording(self):
        self.assertIn("a NAS at the maker's home", dialog("dlg_where"))
        self.assertNotIn("Netherlands", self.help)
        self.assertIn("NAS at the maker's home", self.help)
        self.assertIn("Cloudflare", self.help)
        self.assertIn("in transit", self.help)

    def test_retention_and_deletion_are_the_dialog_numbers(self):
        self.assertIn("30 days", dialog("dlg_where"))
        self.assertIn("within 7 days", dialog("dlg_choice"))
        self.assertIn("30 days", self.help)
        self.assertIn("within 7 days", self.help)

    def test_every_category_of_the_dialog_is_named(self):
        sent = dialog("dlg_sent")
        for in_dialog, in_help in [
            ("room temperature", "room temperature"),
            ("decisions of the SAT control", "SAT decisions"),
            ("firmware error and debug lines", "firmware"),
            ("MQTT and REST traffic", "MQTT and REST traffic"),
            ("commands sent to the boiler", "commands sent to the boiler"),
            ("weather and sensor readings", "weather and sensor readings"),
            ("about 11 km", "about 11 km"),
            ('only as \\"set\\" or \\"empty\\"'.replace("\\", ""), "set or empty"),
        ]:
            self.assertIn(in_dialog, sent, in_dialog)
            self.assertIn(in_help, self.help, in_help)
        self.assertIn("when someone is home", self.help)

    def test_the_residual_risk_of_the_scrub_is_named(self):
        self.assertIn("host name with an unusual ending", dialog("dlg_kept"))
        self.assertIn("unusual ending", self.help)
        self.assertIn("MQTT user name", self.help)

    def test_it_points_to_the_full_text(self):
        self.assertIn("Settings > System > Remote telemetry", dialog("dlg_choice"))
        self.assertIn("Settings > System > Remote telemetry", self.help)

    def test_it_still_says_off_by_default_and_needs_psram(self):
        self.assertTrue(self.help.startswith("Off by default."))
        self.assertIn("PSRAM", self.help)

    def test_the_i18n_copies_are_the_same_string(self):
        for lang in ("nl", "de", "el"):
            pack = json.loads((I18N / f"{lang}.json").read_text(encoding="utf-8"))
            found = []

            def walk(node):
                if isinstance(node, dict):
                    for k, v in node.items():
                        if k == "remotetelemetry" and isinstance(v, str) and v.startswith("Off by default"):
                            found.append(v)
                        else:
                            walk(v)
            walk(pack)
            self.assertEqual(found, [self.help], lang)


if __name__ == "__main__":
    unittest.main(verbosity=2)
