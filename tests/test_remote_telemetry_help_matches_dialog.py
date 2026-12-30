#!/usr/bin/env python3
"""TASK-3192 (consent text drift, coordinator 2026-12-02 14:08): the settings help for `remotetelemetry` must say what the
consent dialog says, because a help text that contradicts the consent text is a consent problem.

Checked on the real files, no re-implementation:
  * the English help text is in settingsHelp.h (the source of the gzipped asset); every i18n/<lang>.json has a
    translation of it that keeps the numbers, the NAS, Cloudflare and the path (approved by Robert, Q27, TASK-3985);
  * where the data goes: the dialog says "a NAS at the maker's home"; the help may not say "in the Netherlands";
  * how long: the retention (30 days) and the deletion on request (7 days) are the numbers of the dialog;
  * what is sent: the help is a short popover (20..300 characters per key, settings-help tests), so it points to the
    dialog for the list instead of repeating it, and it promises nothing the dialog denies (text settings only as set
    or empty, encrypted);
  * Cloudflare is named as the route (the dialog says it relays the data);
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
        self.assertIn("Cloudflare", dialog("dlg_where"))

    def test_retention_and_deletion_are_the_dialog_numbers(self):
        self.assertIn("30 days", dialog("dlg_where"))
        self.assertIn("within 7 days", dialog("dlg_choice"))
        self.assertIn("30 days", self.help)
        self.assertIn("within 7 days", self.help)

    def test_the_help_promises_nothing_the_dialog_denies(self):
        # The help is a short popover (20..300 characters, settings-help tests); the dialog carries the full list.
        # So the help need not name every category, but every promise it makes must be one the dialog makes too.
        self.assertLessEqual(len(self.help), 300)
        self.assertIn("encrypted", self.low)
        self.assertIn("encrypted", dialog("dlg_where").lower() + dialog("dlg_choice").lower() + dialog("dlg_sent").lower() + dialog("dlg_kept").lower() + dialog("dlg_masked").lower())
        self.assertIn("set or empty", self.help)
        self.assertIn("only as set or empty", dialog("dlg_sent").replace('"', ""))
        for denied in ("never stored", "nothing is sent", "no data", "anonymous", "no personal", "completely removed", "guaranteed"):
            self.assertNotIn(denied, self.low, denied)

    def test_it_points_to_the_full_text(self):
        self.assertIn("Settings > System > Remote telemetry", dialog("dlg_choice"))
        self.assertIn("Settings > System > Remote telemetry", self.help)

    def test_it_still_says_off_by_default_and_that_the_user_chooses(self):
        self.assertTrue(self.help.startswith("Off by default"))
        self.assertIn("you choose in a dialog", self.help)

    def test_every_pack_has_a_translation_that_keeps_the_facts(self):
        # Robert approved translations of this help text (Q27 = B, DM 1587979785085395189, 2026-12-30, TASK-3985).
        # The consent dialog itself (rtel.dlg_*) stays English: ADR-302 decision 9, ADR-309, guarded by
        # tests/webui/i18n-telemetry-consent-sync.test.mjs. No machine can check the meaning; these are the facts it can.
        langs = sorted(p.stem for p in I18N.glob("*.json") if p.name != "packs.json")
        self.assertLessEqual({"nl", "de", "el", "it"}, set(langs))
        wrong = []
        for lang in langs:
            pack = json.loads((I18N / f"{lang}.json").read_text(encoding="utf-8"))
            text = pack["settings"]["help"].get("remotetelemetry", "")
            numbers = re.findall(r"\d+", text)
            checks = {
                "translated": text not in ("", self.help),
                "20..300 characters": 20 <= len(text) <= 300,
                "numbers 30 and 7": numbers == ["30", "7"],
                "NAS and Cloudflare": "NAS" in text and "Cloudflare" in text,
                "path to the full text": text.endswith(" / " + pack["settings"]["label"]["remotetelemetry"] + "."),
                "no character that v2.js refuses": not re.search(r'[<>"&]', text),
            }
            wrong += [f"{lang}: {name}" for name, ok in checks.items() if not ok]
        self.assertEqual(wrong, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
