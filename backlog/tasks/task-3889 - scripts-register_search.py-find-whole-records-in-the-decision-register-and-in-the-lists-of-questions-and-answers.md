---
id: TASK-3889
title: >-
  scripts/register_search.py: find whole records in the decision register and in
  the lists of questions and answers
status: To Do
assignee: []
created_date: '2026-12-26T10:32:06Z'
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
- [ ] #1 The script prints whole records instead of single lines, from the SAT register, open-questions.md and the local lists with questions and answers
- [ ] #2 For a record that a later record replaces or amends, the output names that later record
- [ ] #3 The same search on the same files gives exactly the same output. A test runs it twice
- [ ] #4 The tests use synthetic data only; no text, name or link from the private files is in the repository
- [ ] #5 The notes give the size of the registers and compare the output of the script with grep on the same questions, so that it is clear whether it saves work
- [ ] #6 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->
