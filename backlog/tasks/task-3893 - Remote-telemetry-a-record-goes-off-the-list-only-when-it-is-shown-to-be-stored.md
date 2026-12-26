---
id: TASK-3893
title: >-
  Remote telemetry: a record goes off the list only when it is shown to be
  stored
status: To Do
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T10:55:34Z'
labels:
  - firmware
  - bug
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3849000
workflow_history:
  - at: '2026-12-26T10:55:37Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today a gateway lets a record go that the collection point has not stored. After the third HTTP 400 for the same record remoteTelemetryOutcomeKeeps() (RemoteTelemetryDevice.h) gives it up and counts it as lost. That is decision 4 of ADR-315, which Robert confirmed on 2026-12-11. An HTTP 200 without the id of the stored record also counts as stored.

What it becomes: a record that the server refuses is kept and counted. It is set aside, so that newer records go on.

Decisions of Robert, typed in the coordinator session, 2026-12-26 
- 11:42: "2. Ja. Volg advies." The advice, as passed on by the coordinator: a record that the server refuses is kept and counted, and is not given up after three times.
- 11:53, on the question whether this goes before RC3: "Ja, ik wil het tweede deel ook in RC3." and "Onder voorwaarde dat die weigeringen voldoende in de tijd uit elkaar liggen."

How the condition is read (coordinator, 11:53): a record counts as refused only after refusals that are well apart in time, so that a short failure of the server marks nothing. The coordinator proposed three refusals with at least 15 minutes between them and told Robert so. That number is a proposal, not his word.

This part was in TASK-3882 for a short time; the rest of that task stays in 2.0.1. Build number: beta.985.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An ADR that amends ADR-315 decision 4 is accepted by Robert. It names the time between two refusals, and says how long a refused record is kept and what happens when the buffer is full
- [ ] #2 Host test on the real code, first red on the old code: a record that is refused three times is still there and is counted as refused
- [ ] #3 Refusals close together do not mark a record as refused; only refusals with at least the time of the ADR between them count. Host test with a server that answers HTTP 400 for a short time: afterwards every record is stored
- [ ] #4 A refused record does not hold up newer records: they are still sent, oldest first. Host test, first red on the old code when the refused record is only kept
- [ ] #5 Host test, first red on the old code: an HTTP 200 without the id of the stored record does not release the record
- [ ] #6 A resend of a record that the server already has is still released and does not count as a loss. Host test
- [ ] #7 The health data show how many refused records are kept
- [ ] #8 Bench: a server that refuses one record and takes the others; the numbers of the records at the collection point and in the gateway agree
- [ ] #9 python evaluate.py --quick shows no new FAIL; the image size and the static RAM are in the notes
<!-- AC:END -->
