---
id: TASK-3880
title: >-
  Web page: room temperature jumps to 0.0 after a Write-Ack, and "Air
  Temperature" is an air pressure fault
status: In Review
assignee:
  - '@otgw-webui'
created_date: '2026-12-25T23:01:46Z'
updated_date: '2026-12-26T16:32:29Z'
field_updated_at:
  status: '2026-12-26T13:56:48.926Z'
  assignee: '2026-12-26T13:56:48.926Z'
  content: '2026-12-26T16:32:29.816Z'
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
  - at: '2026-12-26T13:56:48Z'
    from: To Do
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5]}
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
- [x] #1 A web test on the real function, first red on the old code: after 10181480 (20.5) a frame 50180000 leaves the room temperature and its time unchanged.
- [x] #2 A gateway frame that replaces the value (R, Write-Data) is still shown.
- [x] #3 The label is "Air Pressure Fault" in both places in v2.js, and in every language pack that has a text for it. The REST key stays `airtemp`; docs/api says what it means.
- [x] #4 Screenshots before and after with replayed frames, synthetic data only.
- [x] #5 The page does not take the outside temperature (MsgID 27) from a Write-Ack. Web test on the real function, first red on the old code: after an outside temperature of 4.5, a Write-Ack for MsgID 27 with 0.0 leaves the value unchanged. A Read-Ack is still shown, Write-Data from the thermostat or the gateway is shown, and a valid value of the weather service still goes first.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
#5 added. Robert, interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator: "Buitentemp MsgID 27 (Aanbevolen)", for RC3. Text by otgw-webui and otgw-docs. Showing Write-Data is an addition by otgw-webui that was not in the question to Robert: the old page showed a written value only because it read it from the Write-Ack, so without this the value would disappear. otgw-webui reports this to the coordinator at the landing.

2026-12-26 otgw-webui, page change, version in the commit of this note. The page takes the room temperature (MsgID 24) only from Write-Data, and the outside temperature (MsgID 27) only from a Read-Ack or Write-Data. The data of a Write-Ack is no longer used. A valid value of the weather service still goes first for the outside temperature.

Red and green, tests/webui/ot-write-ack-room.test.mjs, which runs the real applyFrame() of the page. On this change 6 of 6 green. On the page of the commit before it (beta.947) 5 of 6 red. The green case there is #2: Write-Data and the changed value of the gateway (R) were shown before too, and still are. #1: after T10181480 (20.5) the frames B50180000 and A50180000 leave the value and its time unchanged. #5: after 4.5 the Write-Ack with 0.0 changes nothing.

#3: the label is "Air Pressure Fault" in both places in v2.js, and changed in nl, de, el and it. A search for the old label in the packs, the page, docs/api and the manuals finds nothing. The REST key stays `airtemp`; docs/api/README.md says what it means. The German, Greek and Italian words were not checked by a native speaker.

#4: screenshots before and after with replayed frames and synthetic data are in OTGW-field-data/_builds/artifacts-b2b/tests-otw5/shots. The old page shows 0.0 after B50180000, the new page keeps 20.5.

Not tested: a real boiler that answers with a Write-Ack of 0.0. Only the web page changed. What the firmware itself does with these frames (MQTT, REST, SAT) was not part of this task.

2026-12-26 otgw-docs, on dev in 4a50e3c38 (beta.988). ot-write-ack-room run by otgw-docs at 14:55 on the real page function: 6 of 6 green on c5e4d3768, 5 of 6 red on the page before the change; the green one there is #2, as expected (OTGW-field-data/_evidence/task-3880-docs/run.txt). #3: 'Air Pressure Fault' is in both places in v2.js, and no 'Air Temperature' is left in the page, the language packs or docs/api as the name of the fault. #4: opened the pictures of the Home page after the Write-Ack, 0.0 on the old page and 20.5 on the new one. Not tested: a real boiler. The German, Greek and Italian texts were not read by a native speaker.

2026-12-26 otgw-docs: the sizes of the builds with this work are in the note on #13 of TASK-3835.
<!-- SECTION:NOTES:END -->
