#!/usr/bin/env python3
"""Unit tests for scripts/adr_governance.py (stdlib unittest, no pytest).

Run: python tests/test_adr_governance.py

Proves the governance checks FIRE on drift and PASS on a consistent set, and
that the live docs/adr tree is lint-clean and fully indexed.
"""
import os
import re
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "scripts"))
import adr_governance as gov  # noqa: E402


def adr(num, status="Accepted", supersedes=None, superseded_by=None,
        named_gates=None, is_binding=False):
    return {
        "num": num, "path": f"ADR-{num}.md", "title": f"ADR-{num}",
        "status_raw": status, "status": gov.status_category(status),
        "supersedes": supersedes or [], "superseded_by": superseded_by or [],
        "named_gates": named_gates or [], "is_binding": is_binding,
        "has_frontmatter": True,
    }


class SupersededByParseTests(unittest.TestCase):
    """parse_adr: the frontmatter is the source of truth (TASK-1183, TASK-1638)."""

    def _parse(self, frontmatter, status_prose):
        body = f"---\n{frontmatter}---\n# ADR-62 Example\n\n## Status\n\n{status_prose}\n"
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "ADR-062-example.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(body)
            return gov.parse_adr(path)

    def test_explicit_null_superseded_by_beats_status_prose(self):
        # ADR-062: only its automatic part is replaced by ADR-170, so the frontmatter says
        # superseded_by: null while the status prose mentions "superseded by ADR-170".
        a = self._parse('status: "Accepted"\nsuperseded_by: null\n',
                        "Accepted. **Automatic mechanism superseded by ADR-170 (Proposed).**")
        self.assertEqual(a["superseded_by"], [])

    def test_prose_is_still_used_when_the_key_is_absent(self):
        a = self._parse('status: "Superseded"\n', "Superseded by ADR-170")
        self.assertEqual(a["superseded_by"], [170])


class LintTests(unittest.TestCase):
    def test_clean_set_passes(self):
        adrs = {1: adr(1), 2: adr(2, "Superseded by ADR-3", superseded_by=[3]), 3: adr(3, supersedes=[2], superseded_by=[])}
        fails, warns = gov.cmd_lint(adrs, gates=set())
        self.assertEqual(fails, [])

    def test_superseded_by_dangling_fails(self):
        adrs = {1: adr(1, "Superseded by ADR-99", superseded_by=[99])}
        fails, _ = gov.cmd_lint(adrs, gates=set())
        self.assertTrue(any("does not exist" in f for f in fails))

    def test_status_link_mismatch_warns(self):
        # superseded_by populated but status still Accepted
        adrs = {1: adr(1, "Accepted", superseded_by=[2]), 2: adr(2)}
        _, warns = gov.cmd_lint(adrs, gates=set())
        self.assertTrue(any("expected Superseded" in w for w in warns))

    def test_supersedes_missing_backlink_warns(self):
        # A supersedes B, but B has an EMPTY superseded_by (no backlink at all)
        adrs = {1: adr(1, supersedes=[2]), 2: adr(2, superseded_by=[])}
        _, warns = gov.cmd_lint(adrs, gates=set())
        self.assertTrue(any("does not list 1" in w for w in warns))

    def test_binding_adr_missing_gate_fails(self):
        adrs = {1: adr(1, "Accepted", named_gates=["check_missing"], is_binding=True)}
        fails, _ = gov.cmd_lint(adrs, gates={"check_present"})
        self.assertTrue(any("check_missing" in f for f in fails))

    def test_binding_adr_present_gate_ok(self):
        adrs = {1: adr(1, "Accepted", named_gates=["check_present"], is_binding=True)}
        fails, _ = gov.cmd_lint(adrs, gates={"check_present"})
        self.assertEqual(fails, [])


class ParseTests(unittest.TestCase):
    """'binding' comes from the frontmatter only (TASK-1183, maintainer decision)."""
    def parse(self, text):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "ADR-900-test.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return gov.parse_adr(path)

    def test_frontmatter_binding_true_is_binding(self):
        a = self.parse("---\nstatus: \"Accepted\"\nbinding: true\ngate: \"check_x\"\n---\n# ADR-900\n\nNo such word here.\n")
        self.assertTrue(a["is_binding"])

    def test_the_word_binding_alone_is_not_binding(self):
        # ADR-167's case: 'Binding' only in the title of ADR-080 under Related.
        a = self.parse("---\nstatus: \"Accepted\"\nbinding: false\ngate: null\n---\n# ADR-900\n\n"
                       "## Related\n- ADR-080: Binding ADR rules must have a CI gate\n")
        self.assertFalse(a["is_binding"])

    def test_no_frontmatter_is_not_binding(self):
        a = self.parse("# ADR-900\n\n**Status:** Accepted\n\nBinding rule text.\n")
        self.assertFalse(a["is_binding"])


def adr_list_block(path):
    """The ADR-list block of an instructions file: from the '**Binding ADRs**' line up to
    'Accepted ADRs are binding'. CLAUDE.md and AGENTS.md carry it word for word."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().replace("\r\n", "\n").split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("**Binding ADRs**"))
    end = next(i for i in range(start, len(lines)) if lines[i].startswith("Accepted ADRs are binding"))
    return lines[start:end]


def listed_binding(block):
    """ADR numbers listed under '**Binding ADRs**', up to the structural list."""
    nums = set()
    for line in block[1:]:
        if line.startswith("**Structural"):
            break
        m = re.match(r"^- \*\*ADR-(\d+)\*\*", line)
        if m:
            nums.add(int(m.group(1)))
    return nums


class IndexCheckTests(unittest.TestCase):
    def test_all_indexed_passes(self):
        adrs = {1: adr(1), 2: adr(2)}
        fails = gov.cmd_index_check(adrs, counts={1: 1, 2: 1})
        self.assertEqual(fails, [])

    def test_missing_entry_fails(self):
        adrs = {1: adr(1), 2: adr(2)}
        fails = gov.cmd_index_check(adrs, counts={1: 1})
        self.assertTrue(any("ADR-2" in f and "MISSING" in f for f in fails))

    def test_duplicate_entry_fails(self):
        adrs = {1: adr(1)}
        fails = gov.cmd_index_check(adrs, counts={1: 2})
        self.assertTrue(any("ADR-1" in f and "duplicate" in f for f in fails))


class IndexStatusTests(unittest.TestCase):
    """TASK-3676: the generated index said 276 Accepted while the files said 273, and index-check was green."""
    TEXT = """<!-- adr-kit-index:begin -->
| Total ADRs | 2 |
| Accepted | 1 |
| Superseded by adr-2 | 1 |
| Duplicate IDs | 0 |
### Decisions
| ADR-1 | One | Superseded | - | - | f |
| ADR-2 | Two | Accepted | - | - | f |
"""

    def test_equal_index_passes(self):
        adrs = {1: adr(1, "Superseded", superseded_by=[2]), 2: adr(2)}
        self.assertEqual(gov.readme_status_problems(adrs, self.TEXT), [])

    def test_changed_status_count_and_total_are_found(self):
        out = "\n".join(gov.readme_status_problems({1: adr(1), 2: adr(2), 3: adr(3, "Proposed")}, self.TEXT))
        for part in ("says 2 ADRs, there are 3", "says 1 Accepted, the ADR files say 2", "says 0 Proposed", "ADR-1: the index says Superseded"):
            self.assertIn(part, out)

    def test_a_readme_without_the_index_is_found(self):
        self.assertEqual(len(gov.readme_status_problems({1: adr(1)}, "text")), 1)

    def test_the_live_index_equals_the_files(self):
        with open(gov.README, encoding="utf-8") as f:
            self.assertEqual(gov.readme_status_problems(gov.load_all(), f.read()), [])


class LiveTreeTests(unittest.TestCase):
    """Guards the real docs/adr tree so drift is caught in CI."""
    def setUp(self):
        self.adrs = gov.load_all()

    def test_live_lint_clean(self):
        fails, _ = gov.cmd_lint(self.adrs, gov.evaluate_gate_names())
        self.assertEqual(fails, [], "docs/adr lint failures:\n" + "\n".join(fails))

    def test_live_index_complete(self):
        fails = gov.cmd_index_check(self.adrs, gov.readme_entries())
        self.assertEqual(fails, [], "docs/adr index failures:\n" + "\n".join(fails))

    def test_instruction_blocks_point_at_frontmatter(self):
        # CLAUDE.md and AGENTS.md no longer list the binding ADRs: they say that the frontmatter
        # field binding: true is the source of truth and carry the same pointer block word for word
        # (maintainer, 2026-12-11). The frontmatter itself is what the lint and index checks read.
        claude = adr_list_block(os.path.join(REPO, "CLAUDE.md"))
        agents = adr_list_block(os.path.join(REPO, "AGENTS.md"))
        text = "\n".join(claude)
        self.assertIn("binding: true", text, "the block no longer names the frontmatter field")
        self.assertIn("scripts/adr_governance.py", text, "the block no longer names the governance script")
        self.assertEqual(listed_binding(claude), set(), "the block lists ADR numbers again: the frontmatter is the one list")
        self.assertEqual(agents, claude, "the ADR block differs between AGENTS.md and CLAUDE.md")
        self.assertTrue(any(a["is_binding"] and a["status"] == "Accepted" for a in self.adrs.values()),
                        "no Accepted ADR carries binding: true any more")


if __name__ == "__main__":
    unittest.main(verbosity=2)
