---
id: TASK-3196
title: >-
  settings.ini upload: one mutex around both commit paths (writeSettings
  re-check + rename, settingsUploadCommit guard + rename)
status: To Do
assignee: []
created_date: '2026-12-02T13:17:00Z'
updated_date: '2026-12-05T08:10:00Z'
labels:
  - process
  - bug
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1222000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3195 (architect second read 2026-12-02, not blocking). Today the guard is checked right before writeSettings' own rename and set right before the upload's rename; one rename of window remains where a writeSettings past its check can rename over the just-uploaded file. Fix: one mutex (not a spinlock: rename is flash I/O) held over check+rename in both paths. Test: host test with two threads or a forced interleaving, red on the current code.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test forces the interleaving (writer past its re-check, then upload commit) and shows settings.ini = uploaded file, red on 3310ae093, green on the fix
- [ ] #2 evaluate.py --quick no new FAIL; esp32-combo build
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.
<!-- SECTION:NOTES:END -->
