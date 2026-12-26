---
id: TASK-3893
title: >-
  Remote telemetry: a record goes off the list only when it is shown to be
  stored
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T10:55:34Z'
updated_date: '2026-12-26T12:58:33Z'
field_updated_at:
  status: '2026-12-26T12:58:32.196Z'
  content: '2026-12-26T12:58:33.745Z'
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
  - at: '2026-12-26T12:58:32Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Two things let a gateway take a record off the list too early.

1. After the third HTTP 400 for the same record remoteTelemetryOutcomeKeeps() (RemoteTelemetryDevice.h) gives it up and counts it as lost (ADR-315 decision 4, which Robert confirmed on 2026-12-11). Nothing makes sure that those three refusals are far enough apart, so a short failure of the server can cost a record.
2. An HTTP 200 without the id of the stored record counts as stored.

What it becomes: after a refusal the gateway waits, and longer after each next refusal. Then it goes on with the same record. Only a record that is refused three times is skipped and counted as lost.

Decisions of Robert, typed in the coordinator session, 2026-12-26:
- 11:53, on the question whether this goes before RC3: "Ja, ik wil het tweede deel ook in RC3." and "Onder voorwaarde dat die weigeringen voldoende in de tijd uit elkaar liggen."
- 12:11, on the question whether newer records may go first: "Bij weigering moet je simpelweg pauzeren/backoff doen en dat mag oplopen. En dan doorgaan waar je was. Alleen als het drie keer geweigerd wordt skip je het probleem record." This replaces the plan of 11:42 to keep a refused record.

- 12:14, on the question whether a skipped record is kept for later: "Nee met skippen bedoel ik dat je het record laat vervallen en doorgaat met het volgende. Maximale wachttijd is 10min. Anders kan het teveel oplopen."

The waiting times are 5 minutes after the first refusal and 10 minutes after the second. The 5 minutes are the choice of the coordinator, the limit of 10 minutes is Robert's. So newer records wait about 15 minutes for one record that is refused every time.

This part was in TASK-3882 for a short time; the rest of that task stays in 2.0.1. Build number: beta.985.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An ADR that amends ADR-315 decision 4 is accepted by Robert. It names the waiting time after each refusal and says that the third refusal skips the record and counts it as lost
- [ ] #2 A record that is refused three times, at least 5 and 10 minutes apart, is skipped and counted once as lost; the next record follows. Host test on the real code, first red on the old code
- [ ] #3 No waiting time after a refusal is longer than 10 minutes. Host test
- [ ] #4 Refusals close together do not mark a record as refused; only refusals with at least the time of the ADR between them count. Host test with a server that answers HTTP 400 for a short time: afterwards every record is stored
- [ ] #5 Newer records wait in the ring during the waiting time and are sent in order afterwards. Host test
- [ ] #6 Host test, first red on the old code: an HTTP 200 without the id of the stored record does not release the record
- [ ] #7 A resend of a record that the server already has is still released and does not count as a loss. Host test
- [ ] #8 Bench: a server that refuses one record and takes the others; the numbers of the records at the collection point and in the gateway agree
- [ ] #9 python evaluate.py --quick shows no new FAIL; the image size and the static RAM are in the notes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. ADR-418. 2. Release a record only on HTTP 200 with an id or on the answer that it was stored before. 3. A refused record waits 5 to 6 and then 9 to 10 minutes; the third refusal drops it and counts the loss. 4. Host test, red on the old code. 5. Bench with a stand-in collection point that refuses one record.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Decision: ADR-418, accepted by Robert on 2026-12-26. His words of 12:11 and 12:14 are in the ADR.
<!-- SECTION:NOTES:END -->
