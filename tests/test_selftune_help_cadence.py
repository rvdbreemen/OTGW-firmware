"""TASK-1792: the self-tune help text and the SATtypes.h comment state the real cadence.

TASK-1889 (ADR-260): the tuner decides after every counted hour on the last 12 counted hours, and a change
empties the window (satTuneCloseDay in SATcontrol.ino), so two steps are at least 12 counted hours apart.
"At most once a day" is no longer true at all. The test reads the real settingsHelp.h and SATtypes.h and the real constants in
SATcurveTune.h, so a changed window length or clean-hour minimum also turns it red.
"""
import json
import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"


def help_json():
    text = (SRC / "settingsHelp.h").read_text(encoding="utf-8")
    body = re.search(r'R"json\((.*?)\)json"', text, re.S).group(1)
    return json.loads(body)


def const(name):
    text = (SRC / "SATcurveTune.h").read_text(encoding="utf-8")
    return int(re.search(rf"#define\s+{name}\s+(\d+)", text).group(1))


class SelfTuneHelpCadence(unittest.TestCase):
    def test_help_states_the_window_and_the_restart(self):
        t = help_json()["satcurveselftune"]
        hours = const("SAT_CT_WINDOW_DAYS") * const("SAT_CT_HOURS_PER_DAY")   # ADR-260: one-hour decision blocks
        self.assertEqual(const("SAT_CT_HOURS_PER_DAY"), 1)
        # ADR-320 (TASK-3237), option B (Robert, DM 1578289785905352789): 12 counted hours, at least 2 day-parts with a clock, step 0.05 to 0.20,
        # only an offset above 1.0 C moves the curve, the window is emptied after a step
        self.assertEqual((const("SAT_CT_MIN_HOURS"), const("SAT_CT_MIN_PARTS"), const("SAT_CT_PENDING_HOURS"), const("SAT_CT_AFTER_SHIFT")), (12, 2, 0, 0))
        self.assertIn("12 counted hours from at least 2 parts of the day", t)
        self.assertIn("more than 1.0 °C", t)
        self.assertIn("0.05 to 0.20", t)
        self.assertIn("After a step the count starts again", t)   # window emptied after a step (SAT_CT_AFTER_SHIFT 0); the no-clock 0.05 fallback lives in ADR-260 and ADR-320 P12, not in the popover
        self.assertNotIn("at most once a day", t)

    def test_code_empties_the_window_on_a_change(self):
        code = (SRC / "SATcontrol.ino").read_text(encoding="utf-8")
        body = re.search(r"static void satTuneCloseDay\(.*?\n}\n", code, re.S).group(0)
        # ADR-320 P12: without a clock the step is the ADR-260 rule and still empties the window (satTuneDecideLegacy)
        legacy = re.search(r"static void satTuneDecideLegacy\(.*?\n}\n", code, re.S).group(0)
        self.assertRegex(legacy, r"out\.reason = SAT_CT_LEGACY_REASON;[^\n]*satTuneEmptyWindow\(t\)")
        self.assertIn("satTuneDecideLegacy(t, coeff, tickMs, out)", body)

    def test_types_comment_matches(self):
        line = next(l for l in (SRC / "SATtypes.h").read_text(encoding="utf-8").splitlines()
                    if "bCurveSelfTune" in l and "=" in l)
        self.assertIn("at least 12 counted hours apart", line)   # TASK-1889 (ADR-260) holds under option B
        self.assertNotIn("at most once a day", line)


if __name__ == "__main__":
    unittest.main()
