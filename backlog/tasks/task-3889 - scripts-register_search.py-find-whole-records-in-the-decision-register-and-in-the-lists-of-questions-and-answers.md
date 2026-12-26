---
id: TASK-3889
title: >-
  scripts/register_search.py: find whole records in the decision register and in
  the lists of questions and answers
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-26T10:32:06Z'
updated_date: '2026-12-26T10:58:15Z'
field_updated_at:
  status: '2026-12-26T10:58:15.632Z'
  assignee: '2026-12-26T10:55:45.684Z'
  content: '2026-12-26T10:58:15.632Z'
labels:
  - tooling
  - docs
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3845000
workflow_history:
  - at: '2026-12-26T10:32:14Z'
    status: To Do
  - at: '2026-12-26T10:55:45Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 3, 4, 5, 6]}
  - at: '2026-12-26T10:58:15Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The register of SAT decisions has 711 entries by now, and next to it there are lists with questions and answers. A search with grep gives single lines, so it is easy to miss that a later entry replaces the one that was found.

A small script searches these files and prints whole records: the SAT register, open-questions.md and the local lists with questions and answers of the coordinator. It is a plain text search without a language model, so the same question on the same files always gives the same answer.

The register and the local lists are private and this repository is public. The script therefore gets the places of the files as options or finds them on the computer, and no text from them goes into the repository.

Decision: Robert, typed in the coordinator session, 2026-12-26 11:26: "En kan je eens kijken hoe groot het registry ondertussen is en of het efficiënt is om daar een deterministisch zoekscript voor te maken. En als dat het geval is, doe dat dan. Geldt ook voor andere registers die je hebt, zoals registers van vragen en antwoorden."

Not on the list for RC3. No firmware change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The script prints whole records instead of single lines, from the SAT register, open-questions.md and the local lists with questions and answers
- [x] #2 For a record that a later record replaces or amends, the output names that later record
- [x] #3 The same search on the same files gives exactly the same output. A test runs it twice
- [x] #4 The tests use synthetic data only; no text, name or link from the private files is in the repository
- [x] #5 The notes give the size of the registers and compare the output of the script with grep on the same questions, so that it is clear whether it saves work
- [x] #6 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 11:53 otgw-docs, evidence per criterion. The script was built by a subagent of the coordinator; otgw-docs read all of it and ran it again.
- #1 and #3: tests/test_register_search.py, 19 tests OK (whole records, the same search twice). On the real registers the same search gave the same sha256 twice.
- #2: on a copy that ignores headings test_heading_statement_marks_the_older_entry is red (1 failure). On the real register entry 370 names entry 711.
- #4: the test texts are invented (teapots, spoons, dates in 2031 to 2033). otgw-docs read the whole change; there is no text from a private file in it. It does name the file names of the private lists.
- #5: the register of SAT decisions is 1.77 MB with 711 entries, open-questions.md is 0.37 MB with 428 records, and the local lists add 896 records. One search takes about 2 s. Four searches, grep on the lines against the first 10 records of the script: 4112 against 3438 bytes, 29083 against 3339, 1880 against 1790, 10968 against 3385. This does not compare the same number of hits: the script shows 10 of 124, 33, 7 and 31 records. The gain is mainly in the common words, and in the mark that a later entry replaces the one that was found.
- #6: evaluate.py --quick 123 checks, 113 passed, 0 failed, 2 warnings (the header guard of w5500.h and the SAT reference that is not checked out; neither is about these files).
Limits: the mark is a text match. Some marks are conditional, and no mark does not prove that an entry still holds. The index script itself misses 19 replacements that are only in a heading (counted by the builder): TASK-3891.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
scripts/register_search.py finds whole records in the SAT decision register, the question list and the local lists with answers. It uses the standard library only. On dev in 20c8f1080.

- #1 whole records: tests/test_register_search.py, 19 tests OK, run by otgw-docs on 2026-12-26.
- #2 a later record that replaces an earlier one is named: red on a copy that ignores headings, green on the script. On the real register entry 370 names entry 711.
- #3 the same output twice: a test, and the same sha256 twice on the real registers.
- #4 synthetic data only: the whole change was read; the test texts are invented.
- #5 size and comparison with grep: in the notes.
- #6 evaluate.py --quick: 123 checks, 0 failed.

Limits: the mark for a replaced entry is a text match. No mark does not prove that an entry still holds, and some marks are for one case only. The comparison with grep is four searches, and the script shows the first 10 records.
Not tested: Linux and macOS. The index script itself still misses replacements that are only in a heading: TASK-3891.
Usage: docs/guides/discord-mcp-server.md and --help.
<!-- SECTION:FINAL_SUMMARY:END -->
