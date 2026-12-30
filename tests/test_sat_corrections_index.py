"""TASK-1630: docs/sat/decisions/sergeant-d-corrections.index.json covers the register and is current.

The register (docs/sat/decisions/sergeant-d-corrections.md) is immutable; its provenance metadata lives in
the generated JSON index next to it. This test fails when an entry has no index record, when the
ids differ, when a field holds a value outside the schema, or when the index is stale.
Refresh with: python scripts/sat_corrections_index.py --update

Run: python tests/test_sat_corrections_index.py
"""
import json
import os
import re
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "scripts"))
import sat_corrections_index as idx  # noqa: E402

SOURCES = {"sergeant-d", "maintainer", "port-team", "unknown"}
KINDS = {"correction", "answer", "decision", "interpretation", "unclassified"}


class CorrectionsIndex(unittest.TestCase):
    def setUp(self):
        if not idx.REGISTER.exists():
            self.skipTest("docs/sat/decisions submodule not checked out (private repo)")
        self.assertTrue(idx.INDEX.exists(), "index missing: run python scripts/sat_corrections_index.py --update")
        with open(idx.INDEX, encoding="utf-8") as f:
            self.index = json.load(f)
        self.records = self.index["entries"]
        text = idx.REGISTER.read_text(encoding="utf-8")
        self.register_ids = [int(n) for n in re.findall(r"^## (\d+)\.", text, re.M)]

    def test_every_entry_has_one_record(self):
        self.assertEqual([r["id"] for r in self.records], self.register_ids)

    def test_fields_follow_the_schema(self):
        ids = {r["id"] for r in self.records}
        for r in self.records:
            self.assertIn(r["source"], SOURCES, r["id"])
            self.assertIn(r["kind"], KINDS, r["id"])
            self.assertLessEqual(set(r["supersedes_in_part"]), set(r["supersedes"]), r["id"])
            if r["confirmed_by_entry"] is not None:
                self.assertIn(r["confirmed_by_entry"], ids, r["id"])
                self.assertGreater(r["confirmed_by_entry"], r["id"], "confirmation must come later")
            for s in r["supersedes"]:
                self.assertIn(s, ids, r["id"])

    def test_index_is_current(self):
        self.assertEqual(idx.INDEX.read_text(encoding="utf-8").replace("\r\n", "\n"),
                         idx.render(idx.build()),
                         "index is stale: run python scripts/sat_corrections_index.py --update")

    def test_open_questions_answers_point_at_index_entries(self):
        # TASK-1630 AC3: every "answered" checkmark in docs/sat/decisions/open-questions.md names an entry
        # that exists in the index, so the queue and the register cannot drift apart silently.
        ids = {r["id"] for r in self.records}
        text = open(os.path.join(REPO, "docs", "sat", "decisions", "open-questions.md"), encoding="utf-8").read()
        missing = []
        for line in text.splitlines():
            m = re.match(r"^\| *((?:Q|Conf|QD)[\w.-]*)[^|]*\| *✓\s*(\d+)", line)
            if m and int(m.group(2)) not in ids:
                missing.append(f"{m.group(1)} -> entry {m.group(2)}")
        self.assertEqual(missing, [], "answered questions name entries the register does not have")

    def test_known_provenance(self):
        # Spot checks against the register text (2026-11-05): 257-264 are maintainer decisions
        # that Sergeant D confirmed in entry 265; entry 108 is our reading, confirmed by 131.
        by_id = {r["id"]: r for r in self.records}
        for n in range(257, 265):
            self.assertEqual(by_id[n]["source"], "maintainer", n)
            self.assertEqual(by_id[n]["confirmed_by_entry"], 265, n)
        self.assertEqual(by_id[265]["source"], "sergeant-d")
        self.assertEqual(by_id[108]["source"], "port-team")
        self.assertEqual(by_id[108]["confirmed_by_entry"], 131)


def index_of(*entries):
    """Records of a synthetic register: (number, heading, body) tuples, no private text needed."""
    text = "".join(f"## {n}. {title}\n\n{body}\n\n" for n, title, body in entries)
    return {r["id"]: r for r in idx.build(text)}


class HeadingReplacements(unittest.TestCase):
    """TASK-3891: a replacement that only the heading names is in the index, and one for a part is marked as such.
    The entries are invented, so this class also runs without the private register."""

    OLD = [(n, f"Invented rule {n}", "Body.") for n in (3, 4, 5, 6, 7, 11, 12, 20, 30)]

    def marks(self, title, body="Body."):
        r = index_of(*self.OLD, (40, title, body))[40]
        return r["supersedes"], r["supersedes_in_part"]

    def test_replacement_only_in_the_heading(self):
        for title in ("New rule (Tester, 2026-01-02; replaces entry 5)",
                      "New rule (2026-01-02, reverses entry 5)",
                      "New rule; supersedes entry 5",
                      "New rule (Tester, 2026-01-02; overrules maintainer entry 5)",
                      "New rule (replaces entry 5 and the rule of ADR-9)"):
            self.assertEqual(self.marks(title), ([5], []), title)

    def test_lists_and_ranges_in_the_heading(self):
        self.assertEqual(self.marks("New rule (replaces entries 3-5, 7 and 12)"), ([3, 4, 5, 7, 12], []))
        self.assertEqual(self.marks("New rule (overrules parts of entries 3 to 5, 11 and 12)"),
                         ([3, 4, 5, 11, 12], [3, 4, 5, 11, 12]))

    def test_replacement_in_part(self):
        for title in ("New rule (Tester); supersedes entry 5 for this case only",
                      "New rule (changes entry 5 for A and B, settles entry 6)",
                      "New rule (changes the C part of entry 5)",
                      "New rule (Tester; changes entry 5)",
                      "New rule (Tester; corrects entry 5)",
                      "Entry 5 corrected: the reason",
                      "New default (replaces entry 5's default)",
                      "New rule (supersedes the 2.0 C / 60 s rule of entry 5)",
                      "Tester corrects entry 5 point b: other value",
                      "Correction of our own record in entry 5: another time",
                      "Time correction for entry 5: one hour late",
                      "Correction of our entry 5: rewrite, not replace (our correction; changes entry 5)",
                      "Clarification: the second part of entry 5 is replaced by entry 30 for one path"):
            self.assertEqual(self.marks(title), ([5], [5]), title)

    def test_full_and_partial_in_one_heading(self):
        self.assertEqual(self.marks("New rule (replaces entry 5; changes entry 6 for this case only)"), ([5, 6], [6]))

    def test_heading_decides_when_the_body_repeats_it_shorter(self):
        self.assertEqual(self.marks("New rule (supersedes entry 5 for this case only)", "This supersedes entry 5."),
                         ([5], [5]))

    def test_partial_in_the_body(self):
        self.assertEqual(self.marks("New rule", "This changes entry 5 for this case only."), ([5], [5]))
        self.assertEqual(self.marks("New rule", "This changes entry 5."), ([5], [5]))
        self.assertEqual(self.marks("New rule", "This replaces entry 5."), ([5], []))
        for text in ("It does not decide whether it replaces entry 5.", "No later entry changes entry 5."):
            self.assertEqual(self.marks("New rule", text), ([], []), text)

    def test_entry_that_is_replaced_by_another(self):
        # the passive form names the old entry first; the entry after "by" is the new rule and gets no mark
        self.assertEqual(self.marks("Question dropped: superseded by entry 30"), ([], []))
        self.assertEqual(self.marks("Note: entries 5 and 6 (the old gate) were replaced by entries 20 and 30"), ([5, 6], []))

    def test_other_relations_are_no_replacement(self):
        for title in ("New rule (refines entry 5)", "New rule (confirms entry 5)", "New rule (may change entry 5)",
                      "New rule (follows entries 5 and 6 unchanged)", "New rule (narrows entry 5)",
                      "New rule: sends on every change, follows entry 5",
                      "Tester changes his mind, answers entry 5"):
            self.assertEqual(self.marks(title), ([], []), title)

    def test_date_is_never_an_entry_number(self):
        # "2026-11-04" gave entry 4 and "2026-12-07 ... 11" gave 7 or 11
        for title in ("New rule (replaces entry 5, 2026-11-04)", "New rule (2026-11-04, replaces entry 5, 2026-12-07)",
                      'New answer; SUPERSEDES the "A" of 2026-12-07 (entry 5)'):
            self.assertEqual(self.marks(title)[0], [5], title)
        self.assertEqual(self.marks("New rule", "This replaces entry 5, 2026-11-04 and 2026-12-07.")[0], [5])
        r = index_of((4, "Old", "Body."), (5, "Older", "Body."), (6, "It confirms entry 5, 2026-11-04", "Body."))
        self.assertEqual(r[5]["confirmed_by_entry"], 6)
        self.assertIsNone(r[4]["confirmed_by_entry"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
