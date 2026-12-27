#!/usr/bin/env python3
"""Flip review S3: every Yes path shows the current consent text first.

The Settings > System switch used to POST remotetelemetry=true with consentVersion straight from the checkbox, so the stored consent said "text
v1 seen" for a user who never saw the text. Wiring test on the real v2.js: Off to On opens showRtelConsent() (the same telInfoNodes() text and the
same No / Yes buttons as the question chip) and only its Yes posts; turning Off stays direct; No and Esc post nothing.
TASK-3913 (ADR-429): a Yes also registers the gateway, and that goes out before the POST. telOnFirst() does both, so yes_faults() keeps every Yes
inside it and telOnFirst() behind the text.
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

FIRST = "telOnFirst(function () { return "
WIZARD_NO = "if (p[0] !== 'remotetelemetry' || !p[1]) return post(p[0], p[1]);"   # everything that is not a Yes to telemetry


def yes_faults(js):
    """What a Yes may send, and from where. An empty list is good."""
    js = re.sub(r"(?m)(^|\s)//.*$", "", js)                                  # comments name these functions too
    out = []
    # rtelPost and telPost: only the literal true or false, and true only as the second half of telOnFirst()
    for name, wanted in (("rtelPost", ["false", "true"]), ("telPost", ["false", "true"])):
        calls = [m for m in re.finditer(r"(?<!function )\b%s\(\s*(\w+)" % name, js)]
        if sorted(m.group(1) for m in calls) != wanted:
            out.append("%s is called with %s" % (name, [m.group(1) for m in calls]))
        out += ["%s(true) outside telOnFirst()" % name for m in calls if m.group(1) != "false" and not js[:m.start()].endswith(FIRST)]
    if re.search(r"telBody\('remotetelemetry', true", js):
        out.append("a Yes posted without rtelPost() or telPost()")
    # telOnFirst: the wizard, the question at the top and the switch in Settings, nowhere else
    if len(re.findall(r"(?<!function )\btelOnFirst\(", js)) != 3:
        out.append("telOnFirst() is not called at exactly three places")
    wizard = fn(js, "  function startOnboarding(")
    for where, body, count in (("the wizard", wizard, 1), ("the question", fn(js, "  function telAsk("), 1), ("rtelSwitch", switch_fn(js), 1)):
        if body.count("telOnFirst(") != count:
            out.append("telOnFirst() is not called once in " + where)
    if WIZARD_NO not in wizard or wizard.index(WIZARD_NO) > wizard.index("telOnFirst("):
        out.append("the wizard can post a Yes without telOnFirst()")
    # the switch in Settings turns on only behind the text
    if js.count("rtelSwitch(true)") != 1 or "showRtelConsent(function () { rtelSwitch(true); })" not in js:
        out.append("rtelSwitch(true) is not behind showRtelConsent()")
    # telGoing makes the page register as if telemetry is on
    if len(re.findall(r"\btelGoing = (?!false)", js)) != 1 or "telGoing = regResend = regTold = true" not in fn(js, "  function telOnFirst("):
        out.append("telGoing is set outside telOnFirst()")
    return out


def switch_fn(js):
    card = fn(js, "  function rtelCard() {")
    sw = card[card.index("function rtelSwitch(value)"):]
    return sw[:sw.index("cb.addEventListener")]


class SettingsSwitchShowsTheText(unittest.TestCase):
    def test_off_to_on_opens_the_consent_dialog_and_does_not_post(self):
        card = fn(JS, "  function rtelCard() {")
        handler = card[card.index("cb.addEventListener('change'"):]
        handler = handler[:handler.index("\n    });")]
        self.assertIn("showRtelConsent(", handler)
        self.assertNotIn("rtelPost(", handler)                              # no direct POST from the checkbox
        self.assertLess(handler.index("showRtelConsent("), handler.index("rtelSwitch(false)"))   # Off stays direct, after the On branch
        self.assertNotIn("telOnFirst(", handler)                            # and no registration
        self.assertIn("value ? " + FIRST + "rtelPost(true, 'settings'); }) : rtelPost(false, 'settings')", switch_fn(JS))

    def test_the_dialog_shows_the_same_text_and_only_yes_continues(self):
        dlg = fn(JS, "  function showRtelConsent(onYes) {")
        self.assertIn("telInfoNodes()", dlg)                                  # the text of the question and the wizard
        self.assertIn("t('rtel.no')", dlg)
        self.assertIn("t('rtel.yes')", dlg)
        self.assertEqual(dlg.count("onYes()"), 1)                             # only the Yes click continues
        self.assertIn("no.addEventListener('click', closeDlg)", dlg)          # No closes and posts nothing
        self.assertIn("e.key === 'Escape') closeDlg()", dlg)
        self.assertNotIn("rtelPost(", dlg)
        self.assertNotIn("telOnFirst(", dlg)
        self.assertNotIn("fetch(", dlg)

    def test_every_yes_path_shows_the_text(self):
        # the question chip and the wizard show it (telInfoNodes / TEL_PARAS); the card does now. Any other place that posts true must go through them.
        self.assertEqual(yes_faults(JS), [])

    def test_every_way_around_the_text_or_the_order_is_caught(self):
        wrong = {
            "the checkbox registers and posts at once": (CHANGE_NEW, "locGate(function () { " + FIRST + "rtelPost(true, 'settings'); }); }, "),
            "the checkbox turns on without the text": (CHANGE_NEW, CHANGE_OLD),
            "the switch posts before the registration": (FIRST + "rtelPost(true, 'settings'); })", "rtelPost(true, 'settings')"),
            "the question posts before the registration": (FIRST + "telPost(true); })", "telPost(true)"),
            "the wizard posts a Yes by itself": (WIZARD_NO, "if (p[0] !== 'remotetelemetry' || p[1]) return post(p[0], p[1]);"),
            "opening the card registers": ("  function rtelCard() {", "  function rtelCard() { telGoing = true;"),
        }
        for name, (a, b) in wrong.items():
            with self.subTest(name):
                self.assertEqual(JS.count(a), 1, "the mutation point moved")
                self.assertNotEqual(yes_faults(JS.replace(a, b)), [])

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
