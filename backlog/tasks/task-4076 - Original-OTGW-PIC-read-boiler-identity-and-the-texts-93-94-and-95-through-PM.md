---
id: TASK-4076
title: >-
  Original OTGW (PIC): read boiler identity and the texts 93, 94 and 95 through
  PM=
status: To Do
assignee:
  - '@claude-dev'
created_date: '2027-01-02T18:53:22Z'
updated_date: '2027-01-02T19:48:45Z'
field_updated_at:
  assignee: '2027-01-02T19:07:38.374Z'
  content: '2027-01-02T19:48:45.412Z'
labels:
  - firmware
  - pic
milestone: 2.2.0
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
- [ ] #1 After a reboot everything starts at "Unknown, not seen". PM=3 is sent directly after the start; for the rest of the first 15 minutes the firmware only listens and sends no other PM= for this read
- [ ] #2 After the 15 minutes ID 127 is asked with PM=127 when it was not seen yet. IDs 3 and 127 follow the rules of criterion 8 of TASK-4071: ask until two answers are equal, with growing waits, and again once a day. IDs 2 and 126 are never asked
- [ ] #3 Then PM=93, PM=94 and PM=95 go one at a time through addCommandToQueue(), once per boot, without a periodic repeat
- [ ] #4 The firmware follows the version of the PIC: with 5.8 no text is asked and the status is not_available; what each version can do is checked against its source or on a unit and noted here with the source
- [ ] #5 A text that comes in through the PIC is shown without the end check; the documentation names the limit that a boiler that only counts can give a wrong text
- [ ] #6 Passive reading of 2, 3, 126, 127, 93, 94 and 95 and a manual PM= keep working in gateway and monitor mode
- [ ] #7 The outputs (REST, MQTT, Home Assistant, remote telemetry) are the same as in TASK-4071
- [ ] #8 Host tests are red on the old code and green on the change; a bench run on an original OTGW shows the sequence in the log
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone 2.2.0 and owner set by OMP-Coordinator, 2027-01-02 19:58.

Robert, typed in the coordinator session on 2027-01-02 at 20:07: "De werkwijze van hoe 3 en 127 uitgelezen worden in de OTGW32 modus is overgenomen van een ander. Dat patroon mag je alleen handhaven als het zinvol is, het lijkt mij overbodig om statische gegevens elke 10minuten opnieuw uit te lezen overigens." Criterion 2 now says so for the original OTGW too.

Robert, Discord DMs of 2027-01-02, 20:44 and 20:45, on the question about ID 3 and the weekly repeat (DM 1589006052047720619). 1589006474678509770: "het mag vaker dan 1x per week, 1x per dag is just fine." 1589006565078339840: "en ja, de gatway mag ID 3 direct naar de start gelijk opvragen." 1589006649530646720: "zodat je zo snel mogelijk de ketel kan herkennen." The criteria of this task are not changed: criterion 1 still asks nothing in the first 15 minutes and criterion 2 has no repeat. Open, with OMP-Coordinator: does this answer also hold for the original OTGW, where SAT uses ID 3 in the same way?

The open point above is closed: criteria 1 and 2 changed on 2027-01-02 at 20:48 on the word of OMP-Coordinator. Robert wrote "de gatway" in his answer, on a question that came from the OTGW32. OMP-Coordinator and Claude-docs read it as both boards, because SAT uses ID 3 in the same way on the original OTGW. Robert has not confirmed this reading himself and can correct it.
<!-- SECTION:NOTES:END -->
