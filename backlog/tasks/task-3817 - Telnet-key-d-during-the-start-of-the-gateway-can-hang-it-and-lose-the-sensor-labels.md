---
id: TASK-3817
title: >-
  Telnet key d during the start of the gateway can hang it and lose the sensor
  labels
status: To Do
assignee: []
created_date: '2026-12-24T11:55:04Z'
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
