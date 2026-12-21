---
id: TASK-3640
title: test_capture_discovery PasswordCase reads stdin under pytest
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T12:51:50Z'
updated_date: '2026-12-21T12:52:35Z'
labels:
  - tooling
  - tests
dependencies: []
priority: low
ordinal: 3632000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Under pytest the 4 PasswordCase tests failed with 'reading from stdin while output is captured'; run as a script the file passed. With tty=True resolve_inputs() reaches ask_duration(), which calls input() (scripts/otgw_capture.py:4438, :4098); a script run gets EOF from stdin and the default, pytest raises. Found by otgw-dev-2 on origin/dev 0499982fd, 2026-12-21.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Under pytest tests/test_capture_discovery.py passes, red on the old helper first
- [x] #2 Run as a script the file still passes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Fixed 2026-12-21 by otgw-docs: the PasswordCase.resolve() helper also patches oc.ask (return '' = take the default), so no test reads stdin; resolve_inputs() looks ask up at call time, so the patch reaches ask_duration(). One-line, test-only change. Evidence: python -m pytest tests/test_capture_discovery.py -q before '4 failed, 30 passed', after '34 passed'; python tests/test_capture_discovery.py 'OK' before and after. Not the TASK-2912 flakiness (load-dependent); this failed every time under pytest.
<!-- SECTION:NOTES:END -->
