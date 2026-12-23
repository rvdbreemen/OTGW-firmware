"""TASK-3401: the waiver line the Done gate accepts is the form Robert really types.

Retro 2026-12-11 finding 4: Robert answers option DMs with one letter, so the waiver lines of TASK-3381
('"A"' as the quote) and TASK-3384 (AC number 5b) did not match the old WAIVER_RE, and a bare letter says
nothing without the option it chose. The form is now

    Waiver AC<N> (Robert, DM <15 to 25 digits> | interactive HH:MM): "<his words, 1+ characters>" for "<AC or option text, 10+ characters>"

N is a plain integer (a split AC has its own number), the quotes are straight or curly. The fixtures are the
real lines of TASK-3381, TASK-3384 and TASK-3255 as they stand on origin/dev, with the for-text added.

Run: python tests/test_done_gate_waiver_form.py
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("check_done_gate", ROOT / "scripts" / "check_done_gate.py")
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

# The three real lines as they stand today (old form).
OLD_3381 = 'Waiver AC3 (Robert, interactive 22:32): "A"'
OLD_3384 = 'Waiver AC5b (Robert, DM 1580814347352154134): "A"'
OLD_3255 = 'Waiver AC7 (Robert, interactive 23:08): "Push taak TASK-3255 naar done, zodra het kan."'

# The same lines in the new form.
NEW_3381 = OLD_3381 + ' for "Local lane branches whose content all landed on dev are deleted, with a ref backup to restore them"'
NEW_3384 = ('Waiver AC5 (Robert, DM 1580814347352154134): "A" for "the in-app GitHub button half of AC5: the same check '
            'through the in-app button, provable only on the first release pair N to N+1"')
NEW_3255 = OLD_3255 + ' for "Bench run by otgw-bench-tester: narration shows PWM paused at a cold cutoff"'


def waived(*lines):
    return gate.waived_acs("\n".join(lines))


class WaiverForm(unittest.TestCase):
    def test_the_three_real_lines_in_the_new_form_are_accepted(self):
        self.assertEqual(waived(NEW_3381), {3})
        self.assertEqual(waived(NEW_3384), {5})
        self.assertEqual(waived(NEW_3255), {7})

    def test_the_old_form_without_a_for_text_is_not_accepted(self):
        self.assertEqual(waived(OLD_3381, OLD_3384, OLD_3255), set())

    def test_a_one_character_quote_is_accepted(self):
        self.assertEqual(waived('Waiver AC2 (Robert, interactive 07:21): "A" for "the option that keeps the AC text as it is"'), {2})

    def test_curly_quotes_are_accepted(self):
        self.assertEqual(waived('Waiver AC2 (Robert, DM 1580814347352154134): “A” for “the option that keeps the AC text”'), {2})

    def test_a_for_text_under_ten_characters_is_refused(self):
        self.assertEqual(waived('Waiver AC2 (Robert, interactive 07:21): "A" for "too short"'), set())      # 9
        self.assertEqual(waived('Waiver AC2 (Robert, interactive 07:21): "A" for "ten chars!"'), {2})        # 10

    def test_a_letter_suffix_on_the_ac_number_is_refused(self):
        self.assertEqual(waived(NEW_3384.replace("AC5 ", "AC5b ")), set())

    def test_the_dm_id_must_have_15_to_25_digits(self):
        base = 'Waiver AC1 (Robert, DM {id}): "A" for "the option that keeps the AC text"'
        self.assertEqual(waived(base.format(id="1" * 14)), set())
        self.assertEqual(waived(base.format(id="1" * 15)), {1})
        self.assertEqual(waived(base.format(id="1" * 25)), {1})
        self.assertEqual(waived(base.format(id="1" * 26)), set())

    def test_the_author_must_be_robert_and_the_time_well_formed(self):
        self.assertEqual(waived('Waiver AC1 (Sergeant D, interactive 07:21): "A" for "the option that keeps the AC text"'), set())
        self.assertEqual(waived('Waiver AC1 (Robert, interactive 7:5): "A" for "the option that keeps the AC text"'), set())

    def test_a_period_is_accepted_when_the_minute_was_not_recorded(self):
        line = 'Waiver AC1 (Robert, interactive, %s): "A" for "the option that keeps the AC text"'
        self.assertEqual(waived(line % "between 16:36 and 16:56, exact minute not recorded"), {1})
        for bad in ("exact minute not recorded", "between 16:36 and 16:56", "between 16:36 and later, exact minute not recorded"):
            self.assertEqual(waived(line % bad), set(), bad)

    def test_a_missing_quote_is_refused(self):
        self.assertEqual(waived('Waiver AC1 (Robert, interactive 07:21): "" for "the option that keeps the AC text"'), set())

    def test_a_line_that_waives_one_half_of_an_ac_names_the_ac_and_puts_the_half_in_the_for_text(self):
        line = ('Waiver AC5 (Robert, DM 1580814347352154134): "A" for "the in-app GitHub button half of AC5; the file '
                'chooser half is met, see the Final Summary"')
        self.assertEqual(waived(line), {5})
        self.assertIn("the in-app GitHub button half", line)


if __name__ == "__main__":
    unittest.main()
