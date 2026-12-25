---
id: TASK-3859
title: >-
  The body of a web request is mixed with that of another request when both
  arrive in pieces
status: To Do
assignee: []
created_date: '2026-12-25T14:18:50Z'
updated_date: '2026-12-25T14:33:07Z'
field_updated_at:
  content: '2026-12-25T14:33:07.617Z'
labels:
  - bug
  - webserver
  - rest-api
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3815000
workflow_history:
  - at: '2026-12-25T14:18:53Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-25, asked at 14:55 and answered by 15:17, exact minute not recorded: "Taak, vóór RC3".

The gateway keeps the body of a POST or PUT in one shared buffer (webServerCompat.h, webCaptureBody()). The first piece of a body empties the buffer and makes that request its owner. A later piece is added to the buffer without a check on the owner. When two bodies arrive in pieces at the same time, the pieces of one request end up in the body of the other. A handler can then read, and store, text that nobody sent. The first request finds no body of its own any more.

The comment above the buffer says that this is safe because a body is always complete before a handler runs and handlers do not overlap. That is wrong: the pieces of two bodies can arrive in turns.

Found by reading the code on 342db73a6. Not seen in the field and not reproduced yet. Build number 918, otgw-dev-2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A handler never sees a piece of the body of another request, whatever the order in which the pieces arrive.
- [ ] #2 A request whose body could not be kept gets an error answer, or its connection is broken off when there is no memory for an answer, and nothing of it is stored.
- [ ] #3 One body in pieces, and two bodies one after the other, work as before.
- [ ] #4 A request that is broken off halfway leaves nothing behind that blocks or enters a later request.
- [ ] #5 A test on the real code, with the pieces of two bodies in turns, is red on the old code and green on the fix.
- [ ] #6 The comment above the buffer says what really happens.
- [ ] #7 evaluate.py --quick shows no new FAIL, and the static RAM stays within the limit.
- [ ] #8 Bench on a test unit: two POSTs in pieces at the same time give each its own stored value or an error, and a normal save of the settings still works.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, from the bench (build ledger 2.0.0-beta.803-benchonly3740+b68a1c9, note of 14:53): on an OTGW32 a save of the settings got "400 Bad Request" at 14:38 while other requests were half sent. The bench-tester names the shared buffer as the cause; that was not proven. When it is right, one slow or broken client is enough to let the save of another one fail. Result: OTGW-field-data/bench-unit2/3690/ac5b_try1_invalid.out. The script next to it (ac5b.py) was changed after that run.

Text of #2 changed. Robert, interactive in the coordinator session, 2026-12-25, after 15:29, exact minute not recorded: "Ja, tekst aanpassen (Recommended)". The text in that question: "Krijgt een foutantwoord, of de verbinding wordt verbroken als er geen geheugen voor een antwoord is, en er wordt niets opgeslagen." Old text: "A request whose body could not be kept gets an error answer and nothing of it is stored; it is not handled as a request without a body."

For the design: otgw-architect writes ADR-406 for a body per request; it is not on dev yet.

For #8: OTGW-field-data/_bench_tools/two_bodies.py sends two saves of the settings in two pieces each, in turns, and reads back what was stored. It must be red on the firmware of now and green on build 918. Bench request: _comms/bench-request-918-body.md. No result of a run is known here yet.
<!-- SECTION:NOTES:END -->
