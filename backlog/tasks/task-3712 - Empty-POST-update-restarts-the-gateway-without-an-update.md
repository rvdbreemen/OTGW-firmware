---
id: TASK-3712
title: Empty POST /update restarts the gateway without an update
status: To Do
assignee: []
created_date: '2026-12-22T12:33:58Z'
labels:
  - bug
  - needs-maintainer-ok
dependencies: []
priority: low
type: bug
ordinal: 3683000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A POST to /update without a file restarts every board, although nothing was written. The final handler in `OTGW-ModUpdateServer-esp32.h` (lines 527-552 at f3b0cc6f7) runs when the request ends, finds no update error and goes on to the success path with the restart.

Found by otgw-dev by reading the code for TASK-3709; not yet reproduced on a unit. otgw-architect read the same lines and agrees.

The route has the normal login, so without a password set anyone on the network can do this, but they can also call /ReBoot. The harm is an unexpected restart, not a broken flash. DIYLESS boards are covered by TASK-3709: they answer 409.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A POST to /update without a file, or with an empty file, answers with an error and does not restart the unit. Host test on the real handler, red on the old code and green on the fix
- [ ] #2 A normal firmware upload and a normal filesystem upload still end with the restart. Same test
- [ ] #3 Checked on a bench unit: an empty POST leaves bootcount unchanged, and a normal web update works
<!-- AC:END -->
