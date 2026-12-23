---
id: TASK-3793
title: 'Remote telemetry: also remove sensor serial numbers that have only digits'
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-23T23:50:53Z'
labels:
  - remote-telemetry
  - privacy
milestone: 2.0.0
dependencies: []
references:
  - TASK-3280
priority: medium
ordinal: 3749000
workflow_history:
  - at: '2026-12-23T23:50:55Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The consent text says that the serial numbers of connected sensors are removed from the diagnostic text (dlg_masked, data/v2.js:241). The filter removes a number of 12 or 16 hexadecimal characters only when it holds at least one letter a to f (diagScrubBareHex, localRecording.h:265). A number with only digits stays readable. Seen on 2026-12-24 with an invented line through the real filter on the computer, not on a gateway.

Robert, interactive 2026-12-24 (2026-12-23 23:26 UTC, otgw-architect session): "Ja, in 2.0.0 (Recommended)".

The letter was required on purpose, so that a counter or a time stamp of that length stays readable. Choose the smallest solution that keeps those: for example mask the known sensor addresses, instead of every number of 12 or 16 digits.

The consent text does not change, so its version stays 1 and nobody is asked again. ADR-385 names this gap.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real filter code: a sensor address of 12 and of 16 characters with only digits is removed from a diagnostic line, an MQTT topic and an MQTT value. Red on the old code, green on the fix.
- [ ] #2 Host test: a counter and a time stamp with 12, 13 and 16 digits that are not a sensor address stay readable.
- [ ] #3 The existing tests of the filter and the consent text pass, and CONSENT_VER_CURRENT stays 1.
- [ ] #4 docs/telemetry/field-list.md says what the filter does after the change.
- [ ] #5 scripts/check_static_ram.py passes: static internal RAM is at most 241843 B and not above the baseline in force at that moment.
- [ ] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass.
<!-- AC:END -->
