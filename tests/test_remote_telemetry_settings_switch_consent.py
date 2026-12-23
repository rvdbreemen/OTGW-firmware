#!/usr/bin/env python3
"""Flip review S3: every Yes path shows the current consent text first.

The Settings > System switch used to POST remotetelemetry=true with consentVersion straight from the checkbox, so the stored consent said "text
v1 seen" for a user who never saw the text. Wiring test on the real v2.js: Off to On opens showRtelConsent() (the same telInfoNodes() text and the
same No / Yes buttons as the question chip) and only its Yes posts; turning Off stays direct; No and Esc post nothing.
Red on the old source (mutants below put the direct POST back). Not rendered in a browser: the dialog itself is checked by reading, not by a click.
Run: python tests/test_remote_telemetry_settings_switch_consent.py
"""
import re
import unittest
from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "data" / "v2.js").read_text(encoding="utf-8")


def fn(src, sig):
    i = src.index(sig)
    return src[i:src.index("\n  }\n", i)]


CHANGE_NEW = "locGate(function () { showRtelConsent(function () { rtelSwitch(true); }); }, "   # TASK-3342: the location comes first
CHANGE_OLD = "locGate(function () { rtelSwitch(true); }, "


class SettingsSwitchShowsTheText(unittest.TestCase):
    def test_off_to_on_opens_the_consent_dialog_and_does_not_post(self):
        card = fn(JS, "  function rtelCard() {")
        handler = card[card.index("cb.addEventListener('change'"):]
        handler = handler[:handler.index("\n    });")]
        self.assertIn("showRtelConsent(", handler)
        self.assertNotIn("rtelPost(", handler)                              # no direct POST from the checkbox
        self.assertLess(handler.index("showRtelConsent("), handler.index("rtelSwitch(false)"))   # Off stays direct, after the On branch
        sw = card[card.index("function rtelSwitch(value)"):]
        self.assertIn("rtelPost(value, 'settings')", sw[:sw.index("cb.addEventListener")])

    def test_the_dialog_shows_the_same_text_and_only_yes_continues(self):
        dlg = fn(JS, "  function showRtelConsent(onYes) {")
        self.assertIn("telInfoNodes()", dlg)                                  # the text of the question and the wizard
        self.assertIn("t('rtel.no')", dlg)
        self.assertIn("t('rtel.yes')", dlg)
        self.assertEqual(dlg.count("onYes()"), 1)                             # only the Yes click continues
        self.assertIn("no.addEventListener('click', closeDlg)", dlg)          # No closes and posts nothing
        self.assertIn("e.key === 'Escape') closeDlg()", dlg)
        self.assertNotIn("rtelPost(", dlg)
        self.assertNotIn("fetch(", dlg)

    def test_every_yes_path_shows_the_text(self):
        # the question chip and the wizard show it (telInfoNodes / TEL_PARAS); the card does now. Any other place that posts true must go through them.
        posts = [m.start() for m in re.finditer(r"rtelPost\(|telPost\(|telBody\('remotetelemetry', true", JS)]
        self.assertTrue(posts)
        self.assertEqual(len(re.findall(r"rtelPost\(", JS)), 2)               # the definition and the one call in rtelSwitch
        self.assertEqual(len(re.findall(r"\btelPost\(", JS)), 2)              # the definition and the one call in the question chip (answer)

    def test_the_old_direct_post_is_caught(self):
        old = JS.replace(CHANGE_NEW, CHANGE_OLD)
        self.assertNotEqual(old, JS, "the mutation point moved")
        card = fn(old, "  function rtelCard() {")
        handler = card[card.index("cb.addEventListener('change'"):]
        handler = handler[:handler.index("\n    });")]
        self.assertNotIn("showRtelConsent(", handler)                         # a switch-on would now go straight to rtelSwitch(true)

    def test_a_yes_that_skips_the_dialog_is_caught(self):
        old = JS.replace("yes.addEventListener('click', function () { closeDlg(); onYes(); });", "yes.addEventListener('click', closeDlg);")
        self.assertNotEqual(old, JS, "the mutation point moved")
        self.assertEqual(fn(old, "  function showRtelConsent(onYes) {").count("onYes()"), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
