---
id: TASK-3796
title: 'Web UI: the wizards and dialogs say so when a save fails or gets no answer'
status: To Do
assignee:
  - '@claude-webui'
created_date: '2026-12-24T01:23:07Z'
updated_date: '2026-12-31T07:39:00Z'
labels:
  - webui
milestone: 2.1.0
dependencies:
  - TASK-3795
references:
  - >-
    OTGW-field-data/_builds/artifacts-b2b/tests-3795/TASK_TEXT_other_save_places.md
priority: medium
ordinal: 3752000
workflow_history:
  - at: '2026-12-24T01:23:08Z'
    status: To Do
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3795 repairs the settings pages. The other places in src/OTGW-firmware/data/v2.js that save were read in the code on 2026-12-24, not tested. None of them loses an edit in the way of TASK-3795. Two faults were found:
1. The first setup wizard can show its normal "done" screen after a failed save. This happens when the wizard asks neither about telemetry nor about SAT: that route ignores the result of the save.
2. Several places have no time limit. When the gateway does not answer, the user waits without a message: the Finish button of the first setup wizard and of the SAT setup, the MQTT connection test in the first setup wizard, and the location dialog and location step. The MQTT test also stays on "testing" when the connection closes. The telemetry question, the update question and the SAT buttons have no time limit either; what the user sees there was not checked.

TASK-3795 adds postSetting(), a settings write with a time limit of 12 s. The telemetry switch in Settings already has a limit of 15 s.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The first setup wizard shows "Save failed" on every route when one of its writes fails, also when it asks neither about telemetry nor about SAT. A test is red on the old page and green after.
- [ ] #2 The first setup wizard and the SAT setup end a Finish without an answer with a message, and the user can press Finish again. Tests are red on the old page and green after.
- [ ] #3 The MQTT test in the first setup wizard ends with its "failed" state when a write gets no answer or the connection closes. A test is red on the old page and green after.
- [ ] #4 The location dialog and the location step end a save without an answer with a message, and still say that the result is not certain. A test is red on the old page and green after.
- [ ] #5 For the telemetry question, the update question and the SAT buttons the notes say what the user sees without an answer. A place that gives no message is repaired in the same way.
- [ ] #6 python evaluate.py --quick shows no new FAIL, and the existing tests of the wizards, the location dialog and telemetry are green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:38 assigned to Claude-webui (after TASK-3914); milestone 2.1.0.
<!-- SECTION:NOTES:END -->
