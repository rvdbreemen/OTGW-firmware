---
id: TASK-4076
title: >-
  Original OTGW (PIC): read boiler identity and the texts 93, 94 and 95 through
  PM=
status: To Do
assignee: []
created_date: '2027-01-02T18:53:22Z'
labels:
  - firmware
  - pic
dependencies:
  - TASK-4071
priority: medium
ordinal: 3921000
workflow_history:
  - at: '2027-01-02T18:53:43Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part of the plan for reading boiler and thermostat identity that Robert approved on 2 January 2027 (message IDs 2, 3, 93, 94, 95, 126 and 127). TASK-4071 is the first part. This part is the original OTGW with a PIC. The PIC cannot take over the bus, so the questions go through the PM= command of the gateway. What is possible depends on the PIC firmware: according to the plan 6.6 and 6.8 read the letters of a text, and 5.8 reads single values only. The PIC reads no positions past the length, so the end check of TASK-4071 is not possible here.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a reboot everything starts at "Unknown, not seen"; the first 15 minutes the firmware only listens and sends no PM= for this read
- [ ] #2 After that, IDs 3 and 127 are asked with PM=3 and PM=127 only when they were not seen yet; IDs 2 and 126 are never asked
- [ ] #3 Then PM=93, PM=94 and PM=95 go one at a time through addCommandToQueue(), once per boot, without a periodic repeat
- [ ] #4 The firmware follows the version of the PIC: with 5.8 no text is asked and the status is not_available; what each version can do is checked against its source or on a unit and noted here with the source
- [ ] #5 A text that comes in through the PIC is shown without the end check; the documentation names the limit that a boiler that only counts can give a wrong text
- [ ] #6 Passive reading of 2, 3, 126, 127, 93, 94 and 95 and a manual PM= keep working in gateway and monitor mode
- [ ] #7 The outputs (REST, MQTT, Home Assistant, remote telemetry) are the same as in TASK-4071
- [ ] #8 Host tests are red on the old code and green on the change; a bench run on an original OTGW shows the sequence in the log
<!-- AC:END -->
