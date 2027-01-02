#!/usr/bin/env python3
"""TASK-4065: the manuals hold no task numbers.

Robert's rule: a reader of the manual has no use for the number of a backlog task. Say what changed, or
name the version. ADR numbers are allowed, and so are task numbers in the release notes and the CHANGELOG.

Checked: every chapter in docs/manuals, in every language, and the generated docs/MANUAL.md. Code blocks
are checked too: a task number is of no use there either.

Old-vs-fix: on the chapters from before TASK-4065 test_no_task_numbers fails.
Run: python tests/test_manual_no_task_numbers.py
"""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TASK = re.compile(r"\btasks?(?:[-#]| #?)\d{2,}(?:\.\d+)*", re.I)


def manual_files():
    return sorted((REPO / "docs" / "manuals").rglob("*.md")) + [REPO / "docs" / "MANUAL.md"]


def task_numbers(text):
    return [(n, m.group(0)) for n, line in enumerate(text.splitlines(), 1) for m in TASK.finditer(line)]


class ManualNoTaskNumbers(unittest.TestCase):
    def test_no_task_numbers(self):
        files = manual_files()
        self.assertGreater(len(files), 2, "no manual chapters found: did docs/manuals move?")
        bad = ["%s:%d: %s" % (p.relative_to(REPO).as_posix(), n, hit)
               for p in files for n, hit in task_numbers(p.read_text(encoding="utf-8"))]
        self.assertEqual(bad, [], "%d task number(s) in the manual; leave them out (edit the chapters, then "
                                  "run python scripts/build_manual.py):\n%s" % (len(bad), "\n".join(bad[:40])))

    def test_the_checker_finds_every_form(self):
        for text in ("(TASK-1234)", "TASK-1223.12", "(Task-81 / x)", "task 4065", "TASK #508", "see task-3921.1"):
            self.assertEqual(len(task_numbers(text)), 1, text)

    def test_the_checker_leaves_other_text_alone(self):
        for text in ("ADR-257", "the loop task takes 7168 bytes", "FreeRTOS tasks: 12", "2 tasks", "entry 505", "multitask-32"):
            self.assertEqual(task_numbers(text), [], text)


if __name__ == "__main__":
    unittest.main()
