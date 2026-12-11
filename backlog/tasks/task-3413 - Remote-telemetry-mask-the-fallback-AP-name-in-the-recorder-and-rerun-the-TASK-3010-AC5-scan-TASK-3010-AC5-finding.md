---
id: TASK-3413
title: >-
  Remote telemetry: mask the fallback AP name in the recorder and rerun the
  TASK-3010 AC5 scan (TASK-3010 AC5 finding)
status: To Do
assignee: []
created_date: '2026-12-11T13:40:17Z'
labels:
  - remote-telemetry
  - privacy
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1347000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Finding of the TASK-3010 AC5 scan (otgw-poc-dev, build 2.0.0-beta.574+46af8c8: 4 raw 'WiFi AP: fallback started' lines on 1 of 4 units; counts as in the TASK-3010 notes, not re-run by otgw-docs): the remote telemetry recorder logs the name of the fallback WiFi AP unmasked. The name is OTGW- plus the last three MAC bytes (built at networkStuff.ino:510 and logged at networkStuff.ino:521; lines opened on origin/dev 3973d0c24). The word list the recorder masks (remoteTelemetryScrubWords, RemoteTelemetryDevice.h:421) holds the AP password (REMOTE_TELEMETRY_AP_PASS) and the joined SSID, not the AP name. Robert, interactive 13:56 on 2026-12-11 (question 8 of 23, answer batch relayed by the coordinator), picked the option 'A: bevinding': this counts as a finding. Fix: add the AP name to the words the recorder masks, then rerun TASK-3010 AC5 on a new build. The name carries three MAC bytes, and the fix is one more masked word. Milestone 2.0.0, before the stable gate.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real remote telemetry scrub: a debug line 'WiFi AP: fallback started SSID=[OTGW-<6 hex digits>] ...' has the AP name masked; red on the code before the change and green on the fix, both runs quoted
- [ ] #2 The firmware commit carries its own prerelease bump; python evaluate.py --quick shows no new FAIL; python scripts/run_tests.py is green
- [ ] #3 Bench check by otgw-bench-tester on the new esp32-combo build: the recorder download of a unit that started the fallback AP holds no raw AP name; evidence line in the build ledger
- [ ] #4 TASK-3010 AC5 is rerun on a download from the new build (field scan with its scanner and the spec TASK-3010-AC5): 0 raw fallback AP names besides the other patterns; the result is quoted in TASK-3010 and AC5 is ticked there on it
<!-- AC:END -->
