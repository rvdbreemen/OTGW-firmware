---
id: TASK-3610
title: 'hourly_facts.py: the factual skeleton of the hourly update, no prose'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T11:26:50Z'
updated_date: '2026-12-23T07:54:49Z'
labels:
  - tooling
  - tests
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3604000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Prints to stdout the facts the coordinator needs for the hourly update, with no prose: new commits on origin/dev since the last post with their TASK ids, the current beta number and last published tag, builds and benches of the day from the build ledgers, and the open slots from the limits tool. The only clock stamp is the one given as an argument. The coordinator writes the text.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 hourly_facts.py prints the commits since a given sha or time with TASK ids, the current prerelease and last published beta tag, the day's builds and benches from the ledgers, and the open slots
- [x] #2 The output is facts only and carries no clock stamp except the one passed as an argument
- [x] #3 A test with a fixture repository and fixture ledgers shows the expected lines, red against an empty stub and green on the script
- [x] #4 It prints one line also when a source is missing or empty, never silence
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-20 otgw-docs: scripts/hourly_facts.py plus tests/test_hourly_facts.py (10 cases on a fixture repository and fixture ledgers). RED against a stub that prints nothing: 10 failed. GREEN on the script: 10 passed. Real run on the repo: commits since a sha with TASK ids and area flags, prerelease beta.674, last published beta tag v2.0.0-beta.642, ledger rows of the stamp day, slots line from the limits tool. Every section prints one line when its source is missing. The script never reads the clock (a test greps for it). Not verified: the line format is mine; the coordinator may want other wording.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 to AC4: scripts/hourly_facts.py prints the facts for the hourly update, one line per source also when a source is missing. tests/test_hourly_facts.py rerun 2026-12-23: 10 tests OK.
Not verified: the line format was not judged by the coordinator.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
