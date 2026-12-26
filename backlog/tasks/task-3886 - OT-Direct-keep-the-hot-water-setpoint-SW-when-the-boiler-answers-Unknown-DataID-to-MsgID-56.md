---
id: TASK-3886
title: >-
  OT-Direct: keep the hot water setpoint (SW=) when the boiler answers
  Unknown-DataID to MsgID 56
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-26T10:30:00Z'
updated_date: '2026-12-26T10:52:24Z'
field_updated_at:
  status: '2026-12-26T10:33:26.211Z'
  content: '2026-12-26T10:52:24.668Z'
labels:
  - firmware
  - bug
  - ot-direct
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_comms/audit_opentherm_2026-12-25.md
priority: high
ordinal: 3842000
workflow_history:
  - at: '2026-12-26T10:30:07Z'
    status: To Do
  - at: '2026-12-26T10:33:26Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On an OTGW32 the gateway drops the hot water setpoint (SW=), also the stored one, when the boiler answers Data-Invalid or Unknown-DataID to MsgID 56 (otdZapInvalid() in OTDirect.ino). The comment there says that the PIC does the same. That is not right.

What the PIC does (gateway.asm 6.6 :3129-3147, the same block in 6.8 :3150-3168):
- Data-Invalid: it clears the value and the stored value.
- Unknown-DataID: it keeps the value. It acknowledges the request of the thermostat with the kept value, or with the upper bound when no value is set.

For MsgID 1 (CS=) the PIC clears on both answers. That part of our code is right and stays.

The second half of the change: otdPicAnswer() always gives the thermostat the upper bound after Unknown-DataID on MsgID 56. That was right as long as the value was cleared. With a kept value the answer has to be the kept value.

The same wrong claim about the PIC is in the comment above otdZapInvalid(), in the comment above otdPicAnswer() and in tests/test_otd_zap_invalid.py. An Original OTGW does not change: there the PIC does this itself.

Decision: Robert, typed in the coordinator session, 2026-12-26 11:18: "5.ja", 11:22: "Punten 4 en 5 moeten in RC3 mee.", and 11:25: "Dus dat is mijn besluit. Voer het onmiddellijk door." Register entry 711; it replaces entry 370 for MsgID 56 with Unknown-DataID only.

Source: the OpenTherm audit of 2026-12-25; the PIC source and our code were read again on 2026-12-26. Nothing was run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real code, first red on the old code: after SW= and an Unknown-DataID answer to MsgID 56 the setpoint and the stored setpoint are still there
- [ ] #2 A Data-Invalid answer to MsgID 56 still clears both, and MsgID 1 still drops CS= on both answers. SH= (MsgID 57) does not change. Host test
- [ ] #3 Host test, first red on the old code: after Unknown-DataID on MsgID 56 the thermostat gets an acknowledgement with the kept setpoint, or with the upper bound when no setpoint is set
- [ ] #4 The comments in OTDirect.ino and the text of tests/test_otd_zap_invalid.py describe the PIC as its source does
- [ ] #5 The CHANGELOG has a line about it
- [ ] #6 python evaluate.py --quick shows no new FAIL; the image size and the static RAM are in the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs, found by otgw-dev-2 during the work: after a restart a Data-Invalid answer did not clear the stored setpoint, because the gateway sent it again but did not remember it. otgw-dev-2 repairs this in the same change. Test: test_data_invalid_clears_both_also_after_a_restart. Not run by otgw-docs.
<!-- SECTION:NOTES:END -->
