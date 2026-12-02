#!/usr/bin/env python3
"""TASK-3040: evaluate.py reports a missing or wrong-commit local copy of Alex Wijn's SAT.

The SAT ground-truth rule (.claude/rules/sat-ground-truth.md) names the release commit of the reference copy
other-projects/SAT-develop/. sat_reference_findings() in evaluate.py is the REAL function the evaluator calls; these
tests feed it the real rule file and real/mutated UPSTREAM_COMMIT text.

Old-vs-fix: on the code before TASK-3040 evaluate has no sat_reference_findings (the first test errors on import).
Run: python tests/test_sat_reference_snapshot_3040.py
"""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import evaluate  # noqa: E402

RULE = (REPO / ".claude" / "rules" / "sat-ground-truth.md").read_text(encoding="utf-8")
UPSTREAM = REPO / "other-projects" / "SAT-develop" / "UPSTREAM_COMMIT"


def named_commit():
    import re
    return re.search(r"release\s+\d+\.\d+\.\d+\s*=\s*([0-9a-f]{7,40})", RULE).group(1)


class SatReferenceSnapshot(unittest.TestCase):
    def test_the_rule_names_a_release_commit(self):
        self.assertRegex(named_commit(), r"^[0-9a-f]{7,40}$")

    def test_a_copy_at_the_named_commit_passes(self):
        text = named_commit() + "0" * (40 - len(named_commit())) + "  5.1.0 (tag)\n"
        self.assertEqual(evaluate.sat_reference_findings(text, RULE)[0], "PASS")

    def test_a_copy_at_another_commit_fails_and_names_both(self):
        status, msg = evaluate.sat_reference_findings("b" * 40 + "  develop\n", RULE)
        self.assertEqual(status, "FAIL")
        self.assertIn("bbbbbbb", msg)
        self.assertIn(named_commit(), msg)

    def test_a_copy_at_another_commit_is_only_a_warning_in_quick(self):
        # --quick is the push gate: a stale submodule must not block a push that has nothing to do with SAT
        status, msg = evaluate.sat_reference_findings("b" * 40 + "  develop\n", RULE, quick=True)
        self.assertEqual(status, "WARN")
        self.assertIn("git submodule update --init other-projects", msg)

    def test_the_full_run_still_fails_a_wrong_commit(self):
        self.assertEqual(evaluate.sat_reference_findings("b" * 40 + "  develop\n", RULE, quick=False)[0], "FAIL")

    def test_a_rule_without_a_release_commit_fails_in_quick_too(self):
        self.assertEqual(evaluate.sat_reference_findings("a" * 40, "no release named here", quick=True)[0], "FAIL")

    def test_the_evaluator_passes_quick_to_the_check(self):
        import inspect
        cls = next(c for c in vars(evaluate).values() if isinstance(c, type) and hasattr(c, "check_sat_reference_snapshot"))
        self.assertIn("quick=", inspect.getsource(cls.check_sat_reference_snapshot))
        self.assertIn("self.quick = quick", inspect.getsource(cls.evaluate_all))

    def test_a_missing_copy_warns_with_the_one_line_recipe(self):
        status, msg = evaluate.sat_reference_findings(None, RULE)
        self.assertEqual(status, "WARN")
        self.assertIn("git submodule update --init other-projects", msg)

    def test_a_file_without_a_commit_fails(self):
        self.assertEqual(evaluate.sat_reference_findings("not a commit\n", RULE)[0], "FAIL")

    def test_a_rule_without_a_release_commit_fails(self):
        self.assertEqual(evaluate.sat_reference_findings("a" * 40, "no release named here")[0], "FAIL")

    def test_this_checkout_passes_when_the_submodule_is_present(self):
        if not UPSTREAM.exists():
            self.skipTest("other-projects submodule not initialised in this checkout")
        text = UPSTREAM.read_text(encoding="utf-8", errors="ignore")
        self.assertEqual(evaluate.sat_reference_findings(text, RULE)[0], "PASS")


if __name__ == "__main__":
    unittest.main(verbosity=2)
