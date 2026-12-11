---
id: TASK-3414
title: >-
  Web UI: satmaxsetpoint row hint '0 or 20 to 80' and refresh the settings model
  after the slider POST
status: To Do
assignee: []
created_date: '2026-12-11T13:46:09Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1348000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 14:25 on 2026-12-11 (question 16 of 23, answer batch relayed by the coordinator), picked 'A: beide houden': the max flow setpoint (satmaxsetpoint) keeps both editors, the slider on the SAT page and the row in SAT Settings > System > Boiler data. Found by otgw-ux-designer (line numbers are theirs, to be re-read by the implementer): after a slider POST only the status page refreshes (v2.js:8802), not the settings model behind the row (setData, v2.js:5175), so the row shows an old value, and typing that old value counts as unchanged and does nothing (v2.js:5762). The firmware accepts 0 or 20 to 80 (SATtypes.h:540); a value of 1 to 19 is ignored by the device (settingStuff.ino:925-934) while the UI says saved (v2.js:5819-5827). The hint on the row is the answer to that. No firmware change. 0 sends no SH= any more, the boiler keeps its last value (SATcontrol.ino:394-398, register entry 148), so no button or text may call 0 a reset.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The row 'max flow setpoint' (satmaxsetpoint) in SAT Settings > System > Boiler data shows the hint '0 or 20 to 80' in en, nl, de and el; the slider on the SAT page is unchanged; i18n packs green
- [ ] #2 After the slider POST the settings model behind the row is refreshed, so the row shows the value just set; typing a value equal to it counts as unchanged; webui test red on the old code (stale row) and green on the fix, one test file per node --test call
- [ ] #3 No text says that 0 resets the boiler value: the hint only states the accepted values
<!-- AC:END -->
