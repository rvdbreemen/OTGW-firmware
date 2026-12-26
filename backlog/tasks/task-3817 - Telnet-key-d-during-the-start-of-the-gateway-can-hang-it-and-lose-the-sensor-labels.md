---
id: TASK-3817
title: >-
  Telnet key d during the start of the gateway can hang it and lose the sensor
  labels
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-24T11:55:04Z'
updated_date: '2026-12-26T02:32:29Z'
field_updated_at:
  status: '2026-12-25T08:53:46.673Z'
  assignee: '2026-12-25T08:53:46.673Z'
  content: '2026-12-26T02:32:29.665Z'
labels:
  - bug
  - firmware
  - sensors
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3773000
workflow_history:
  - at: '2026-12-24T11:55:05Z'
    status: To Do
  - at: '2026-12-25T08:53:46Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
setup() calls initSensors(), and ensureSensorDefaultLabels() then holds the lock of the sensor labels while it writes two log lines (sensors_ext.ino:271 and :278 at e18e43d5a). A log line takes the telnet lock. Telnet key d takes the same two locks in the other order: the telnet lock is held while the key is handled, and the key calls initSensors() too (handleDebug.ino:299 and 464 to 467). The key also works before the start is complete.
When it happens: a sensor has no label yet, and key d arrives while setup() holds the lock. Both tasks then wait for ever and the watchdog restarts the gateway after 30 s. At that moment /dallas_labels.ini can be open for writing without a temp file, so the labels can be lost.
Also in this task, small and old: (1) a labels or markers file that is uploaded while the loop writes the old copy can be overwritten by that copy; (2) the default labels are written straight into /dallas_labels.ini, not through a temp file.
New in TASK-3742 and harmless: the loop write does not check under the lock that the copy is still changed, while the comments in loopDallasLabels() and loopSatMarkers() say so.

From otgw-heap. Robert, interactive in the coordinator session, 12:52 on 2026-12-24: "Ja, in 2.0.0 (Recommended)". Start after RC2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 No log line is written while the lock of the sensor labels is held, in any task; a host test on the real code is red on the old code and green on the fix
- [ ] #2 The default labels reach flash through the temp file and fsCommitTempFile(); a failed write keeps the old labels (host test, red on the old code)
- [ ] #3 A labels or markers file that is uploaded while the loop writes the old copy is kept (host test, red on the old code)
- [ ] #4 The comments in loopDallasLabels() and loopSatMarkers() match the code
- [ ] #5 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Take the labels lock out of every path that logs; write the default labels through the temp file; keep a file that was uploaded while the loop writes the old copy.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25: picked up by otgw-heap on base 240132f1c, worktree wt-3817, branch lane/task-3817. The code of the description is still there. Found while reading: after an upload of the labels or markers file the loop task can read the file before it is closed; it then sees an empty file, and the names in memory are empty until the next restart. That belongs to AC3 and is repaired in this task.

Landed as beta.935. Red on the old code 10 of 10, green 10 of 10 on the new code, mutations red as expected; evidence OTGW-field-data/_evidence/task-3817/ (red-green.txt, mutations.txt, older-*.txt).
<!-- SECTION:NOTES:END -->
