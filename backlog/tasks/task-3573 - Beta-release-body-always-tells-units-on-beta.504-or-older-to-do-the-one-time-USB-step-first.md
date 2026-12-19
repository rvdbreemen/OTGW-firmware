---
id: TASK-3573
title: >-
  Beta release body always tells units on beta.504 or older to do the one-time
  USB step first
status: Done
assignee:
  - '@claude'
created_date: '2026-12-18T12:43:26Z'
updated_date: '2026-12-18T13:13:11Z'
labels:
  - release
  - docs
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1466000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Since beta.558 the release notes dropped the USB migration hint; a tester on beta.504 or older who reads them finds no warning and may bypass the update page (curl, safeboot page) and end stuck in safeboot (app image above 2240K since beta.629). Facts: architect report to the coordinator 2026-12-18 (update.html:419-421 refuses, OTGW-ModUpdateServer-esp32.h:564-572 checks nothing, safeboot/src/main.cpp:143). Coordinator decision 2026-12-18 13:43: add one fixed line to every beta body through scripts/beta_publish.py and to the next draft notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 scripts/beta_publish.py make_body adds the fixed layout line to every beta body that lacks it, before the How to report footer, also in the shortened body
- [x] #2 The line has no dash and passes the SAT and em dash checks; test_beta_publish.py has a test that fails without the change and passes with it
- [x] #3 docs/releases/RELEASE_NOTES_2.0.0-beta.next-draft.md carries the same line
- [x] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-18 (otgw-architect, wt-arch-350): tests/test_beta_publish.py ran 65 tests OK (452 s), including the new test_every_body_tells_old_layout_units_to_do_the_usb_step (full and shortened body, once, before the footer) and test_the_layout_line_is_not_added_twice; test_short_notes_go_out_whole adjusted to expect the line. test_beta_publish_capture 12 OK, _pages 6 OK, _pages_default 16 OK. python evaluate.py --quick: Failed 0, exit 0, health 100.0 percent. Red proof is weak: on the old script bp.LAYOUT_LINE does not exist, so the new tests fail by AttributeError, not by a body check.

Red proof 2026-12-18 14:2x: with LAYOUT_LINE defined and the two lines in make_body removed, python tests/test_beta_publish.py AppendBody.test_every_body_tells_old_layout_units_to_do_the_usb_step FAILS with 'AssertionError: 0 != 1' (the line is missing), restored with git checkout and green again. test_the_layout_line_is_not_added_twice stays green without the change: it only guards against duplicates, it does not prove the addition. Pushed as 7787a4559 on 407f03081 (origin/dev read back, cherry 0).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Every beta body now carries the fixed old-layout USB line: make_body (scripts/beta_publish.py) adds LAYOUT_LINE once before the footer when the notes lack it, full and shortened body; the next-draft notes carry it. Evidence: test_beta_publish.py 65 OK, capture 12, pages 6, pages_default 16 OK, evaluate.py --quick Failed 0 exit 0, red proof as in the notes. Pushed 407f03081, read back. Not shown: a real beta publish run.
<!-- SECTION:FINAL_SUMMARY:END -->
