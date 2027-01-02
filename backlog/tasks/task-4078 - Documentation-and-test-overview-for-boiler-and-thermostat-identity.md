---
id: TASK-4078
title: Documentation and test overview for boiler and thermostat identity
status: To Do
assignee:
  - '@claude-docs'
created_date: '2027-01-02T18:54:06Z'
updated_date: '2027-01-02T19:21:14Z'
field_updated_at:
  content: '2027-01-02T19:21:14.630Z'
labels:
  - docs
  - privacy
milestone: 2.2.0
dependencies:
  - TASK-4071
  - TASK-4075
  - TASK-4076
  - TASK-4077
priority: medium
ordinal: 3923000
workflow_history:
  - at: '2027-01-02T18:54:31Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part of the plan for reading boiler and thermostat identity that Robert approved on 2 January 2027 (message IDs 2, 3, 93, 94, 95, 126 and 127). TASK-4071 is the first part. This part collects the documentation across the other parts. Each code task keeps its own tests and the API text that belongs to its change. Here the texts are made complete and checked against the code that landed. The serial number of ID 95 identifies a boiler, so the privacy text has to say where it is shown and sent.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/api/MQTT.md, docs/api/openapi.yaml and the Home Assistant text describe the topics, routes, statuses and sensors as they are in the landed code
- [ ] #2 The privacy text for remote telemetry says that brand, version and serial number of the boiler are recorded, and where they are visible
- [ ] #3 The manual (English and Dutch) explains the recognition, "Unknown, not seen", the 15 minutes of listening, and the limits of the original OTGW per PIC version
- [ ] #4 The C4 documents name the new parts, and the CHANGELOG has the lines for users
- [ ] #5 A table in the notes names, per decision of the plan, the test that covers it, and says which decisions have no test
- [ ] #6 evaluate.py --quick shows no new failure and the link check finds no broken links
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone 2.2.0 by OMP-Coordinator, 2027-01-02 19:58.

Robert, Discord DM 1588999759085965457, 2027-01-02 20:17: "A." His answer to the question whether a thermostat without ID 2 gets an estimate (DM 1588996864227807374): A is not to build it now, and to keep it as a separate task for later. Criterion 3 is changed for that; the estimate is TASK-4080.
<!-- SECTION:NOTES:END -->
