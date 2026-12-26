---
id: TASK-3895
title: 'Remote telemetry: no waiting time of the upload is longer than 10 minutes'
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-26T11:24:54Z'
updated_date: '2026-12-26T13:15:01Z'
field_updated_at:
  status: '2026-12-26T13:14:58.529Z'
  assignee: '2026-12-26T11:41:16.758Z'
  content: '2026-12-26T13:15:01.527Z'
labels:
  - firmware
  - telemetry
milestone: 2.0.0
dependencies:
  - TASK-3893
priority: medium
ordinal: 3851000
workflow_history:
  - at: '2026-12-26T11:25:03Z'
    status: To Do
  - at: '2026-12-26T13:14:58Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
When the collection point does not answer, a gateway waits longer after every failed attempt. ADR-353 rule 1 lets that wait grow to half the time that fits in the buffer, between 15 minutes and 4 hours. After a long failure it can take that long before the data flows again.

What it becomes: at most 10 minutes, also when the server gives no answer at all.

Decision of Robert, typed in the coordinator session, 2026-12-26:
- 12:14, about a refused record: "Maximale wachttijd is 10min. Anders kan het teveel oplopen."
- 12:22, on the question whether that maximum also holds when the server does not answer: "Ja Max 10min." The coordinator had told him that this turns back his own decision of 2026-12-17 (up to 4 hours), and advised to do it after RC3.
- 12:39, on the question whether this task goes to 2.0.1: "Taak 3895 MOET mee met RC3."

The question was about a server that does not answer. The coordinator reads the answer as: every waiting time of the upload. That also covers the cases that now wait up to 15 minutes: 401, 403, 409 and a gateway that is blocked or paused on the server (RemoteTelemetryPolicy.h, BACKOFF_MAX_MS and BACKOFF_PAUSE_MAX_MS). The ADR has to name these cases, so that Robert sees them when he accepts it.

The waits after a refused record (HTTP 400) are in TASK-3893, before RC3.

What it costs, as the coordinator told Robert: in a long failure every gateway tries 6 to 12 times an hour.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An ADR that amends ADR-353 rules 1, 2 and 9 is accepted by Robert. It lists every waiting time of the upload with its new maximum, the cases that wait 15 minutes today included, and says what happens with a longer Retry-After of the server
- [ ] #2 Host test on the real functions, first red on the old code: after any number of failed attempts, and for every outcome, the wait is never longer than 10 minutes
- [ ] #3 The spread between gateways stays: the wait still differs per gateway. The simulation of ADR-353 with 100 gateways that recover at the same moment is run again with the new maximum, and the figures are in the notes
- [ ] #4 No unsent record is given up because of the shorter wait. Host test
- [ ] #5 Bench: a failure of the collection point that is longer than the old first waits; the time between the return of the server and the first stored record is at most 10 minutes and is in the notes
- [ ] #6 python evaluate.py --quick shows no new FAIL; the image size and the static RAM are in the notes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. ADR-419. 2. One maximum of 10 minutes for every reason, and the regular check every 10 minutes; the measurement of how fast the buffer fills goes away. 3. Host test on the real functions, red on the code before. 4. Simulation of 100 gateways with the old and the new maximum. 5. Bench with a stand-in collection point.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs, for #1: Robert typed in the coordinator session at 12:47: "Accept ADR 419. En taak 3895 klopt met 10min." ADR-419 is the ADR of this task. #1 is ticked when ADR-419 is on dev with status Accepted.

Decision: ADR-419, accepted by Robert, typed on 2026-12-26 at 12:47: "Accept ADR 419. En taak 3895 klopt met 10min." The regular check goes from 15 to 10 minutes too.

Limit of criterion 4: the host test makes records in the first twelve minutes of a silence of four hours. It shows that waiting shorter costs no record. Records that a full buffer pushes out are not part of it.
<!-- SECTION:NOTES:END -->
