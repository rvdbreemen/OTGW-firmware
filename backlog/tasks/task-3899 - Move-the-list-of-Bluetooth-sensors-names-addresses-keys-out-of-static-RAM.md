---
id: TASK-3899
title: Move the list of Bluetooth sensors (names, addresses, keys) out of static RAM
status: To Do
assignee: []
created_date: '2026-12-26T18:36:12Z'
updated_date: '2026-12-29T19:45:06Z'
field_updated_at:
  content: '2026-12-29T19:45:06.913Z'
labels:
  - ble
  - memory
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3855000
workflow_history:
  - at: '2026-12-26T18:36:17Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The list of Bluetooth sensors, with the name, the address and the key of each, has a fixed place in internal memory on every board, also on a board that has no Bluetooth. This is the part of TASK-3769 that did not go into RC3, on the advice of otgw-architect: it touches the loading and the saving of the settings, with a risk of losing names and keys.

Known trap: updateSetting() compares a fingerprint over the settings struct (settingStuff.ino, settingsFingerprint). A list behind a pointer would never be saved without its own mark.

An ADR comes first; it is not written yet.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An ADR about the new place of the list, and about how a change in it is noticed and saved, is accepted before the code
- [ ] #2 Every name, address and key of an existing settings.ini is there after the update, and after a second restart. Host test on the real load and save code, and a run on a gateway
- [ ] #3 A changed name or key is saved also when nothing else in the settings changed. Host test, red on a version without its own mark
- [ ] #4 When there is no memory for the list, the stored names and keys are not overwritten. Host test
- [ ] #5 The static RAM before and after is in the notes, measured on the image
- [ ] #6 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the session of otgw-docs, 2026-12-26, between 18:10 and 19:30: "Ja, maar voor 2.0.0", to the question whether this task may be made; the advice was 2.0.1. The question named the risk for names and keys, and that a change in the firmware restarts the count of three working days after RC3. For otgw-heap, after TASK-3879 and TASK-3575 (The Boss, 19:33). The criteria are a proposal of otgw-docs.

Robert, interactive in the coordinator session, 2026-12-26, asked between about 19:47 and 20:04, passed on by the coordinator: "In 2.0.1 (Recommended)". This replaces "Ja, maar voor 2.0.0" of earlier that evening; milestone 2.0.0 becomes 2.0.1.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
