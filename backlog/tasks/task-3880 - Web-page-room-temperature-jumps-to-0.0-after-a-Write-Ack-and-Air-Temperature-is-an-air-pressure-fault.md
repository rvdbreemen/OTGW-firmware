---
id: TASK-3880
title: >-
  Web page: room temperature jumps to 0.0 after a Write-Ack, and "Air
  Temperature" is an air pressure fault
status: To Do
assignee: []
created_date: '2026-12-25T23:01:46Z'
updated_date: '2026-12-26T07:33:52Z'
field_updated_at:
  content: '2026-12-26T07:33:52.238Z'
labels:
  - webui
  - opentherm
  - bug
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_comms/audit_opentherm_2026-12-25.md
  - OTGW-field-data/_comms/opentherm-rc3-indeling_2026-12-25.md
priority: high
ordinal: 3836000
workflow_history:
  - at: '2026-12-25T23:01:49Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The page takes the room temperature from every frame with MsgID 24, also from the boiler's Write-Ack, whose value has no meaning. A frame 50180000 shows 0.0 degrees. The fault flag of MsgID 5 bit 4 is called "Air Temperature"; the specification calls it "Air pressure fault" (v4.2 section 6.3).

Robert, interactive in the coordinator session, 2026-12-25 23:48, on the question which findings of the OpenTherm audit go into RC3: "Hele voorstel". This task holds B8 and B9 of the audit. The text is by otgw-architect, who read the code on origin/dev 3da46a86e. Nothing has been run yet: the defects are found by reading, so criterion #1 is the proof that the defect exists.

Definition of done, next to the project default:
- The new or changed tests fail on the code before the fix and pass on the fix; both results are in the notes with the commit hash.
- All test files that cut code from the changed files are green, `python evaluate.py --quick` shows no new FAIL.
- Image size and static RAM before and after are in the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A web test on the real function, first red on the old code: after 10181480 (20.5) a frame 50180000 leaves the room temperature and its time unchanged.
- [ ] #2 A gateway frame that replaces the value (R, Write-Data) is still shown.
- [ ] #3 The label is "Air Pressure Fault" in both places in v2.js, and in every language pack that has a text for it. The REST key stays `airtemp`; docs/api says what it means.
- [ ] #4 Screenshots before and after with replayed frames, synthetic data only.
- [ ] #5 The page does not take the outside temperature (MsgID 27) from a Write-Ack. Web test on the real function, first red on the old code: after an outside temperature of 4.5, a Write-Ack for MsgID 27 with 0.0 leaves the value unchanged. A Read-Ack is still shown, Write-Data from the thermostat or the gateway is shown, and a valid value of the weather service still goes first.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
#5 added. Robert, interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator: "Buitentemp MsgID 27 (Aanbevolen)", for RC3. Text by otgw-webui and otgw-docs. Showing Write-Data is an addition by otgw-webui that was not in the question to Robert: the old page showed a written value only because it read it from the Write-Ack, so without this the value would disappear. otgw-webui reports this to the coordinator at the landing.
<!-- SECTION:NOTES:END -->
