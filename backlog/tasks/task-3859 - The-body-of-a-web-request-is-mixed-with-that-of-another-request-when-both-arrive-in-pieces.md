---
id: TASK-3859
title: >-
  The body of a web request is mixed with that of another request when both
  arrive in pieces
status: Done
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-25T14:18:50Z'
updated_date: '2026-12-30T23:57:46Z'
field_updated_at:
  status: '2026-12-30T23:57:46.500Z'
  assignee: '2026-12-26T00:23:11.653Z'
  content: '2026-12-30T23:57:46.500Z'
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
  - at: '2026-12-26T00:23:11Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 3, 4, 5, 6, 7, 8]}
  - at: '2026-12-27T04:27:23Z'
    from: In Progress
    status: In Review
  - at: '2026-12-27T08:00:35Z'
    checked: {ac: [2]}
  - at: '2026-12-30T23:57:46Z'
    from: In Review
    status: Done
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
- [x] #1 A handler never sees a piece of the body of another request, whatever the order in which the pieces arrive.
- [x] #2 A request whose body could not be kept gets no answer: its connection is broken off, and nothing of it is stored.
- [x] #3 One body in pieces, and two bodies one after the other, work as before.
- [x] #4 A request that is broken off halfway leaves nothing behind that blocks or enters a later request.
- [x] #5 A test on the real code, with the pieces of two bodies in turns, is red on the old code and green on the fix.
- [x] #6 The comment above the buffer says what really happens.
- [x] #7 evaluate.py --quick shows no new FAIL, and the static RAM stays within the limit.
- [x] #8 Bench on a test unit: two POSTs in pieces at the same time give each its own stored value or an error, and a normal save of the settings still works.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, from the bench (build ledger 2.0.0-beta.803-benchonly3740+b68a1c9, note of 14:53): on an OTGW32 a save of the settings got "400 Bad Request" at 14:38 while other requests were half sent. The bench-tester names the shared buffer as the cause; that was not proven. When it is right, one slow or broken client is enough to let the save of another one fail. Result: OTGW-field-data/bench-unit2/3690/ac5b_try1_invalid.out. The script next to it (ac5b.py) was changed after that run.

Text of #2 changed. Robert, interactive in the coordinator session, 2026-12-25, after 15:29, exact minute not recorded: "Ja, tekst aanpassen (Recommended)". The text in that question: "Krijgt een foutantwoord, of de verbinding wordt verbroken als er geen geheugen voor een antwoord is, en er wordt niets opgeslagen." Old text: "A request whose body could not be kept gets an error answer and nothing of it is stored; it is not handled as a request without a body."

For the design: otgw-architect writes ADR-406 for a body per request; it is not on dev yet.

For #8: OTGW-field-data/_bench_tools/two_bodies.py sends two saves of the settings in two pieces each, in turns, and reads back what was stored. It must be red on the firmware of now and green on build 918. Bench request: _comms/bench-request-918-body.md. No result of a run is known here yet.

2026-12-26 otgw-docs, evidence opened and read. On dev in 4ce819a90 (beta.918). #1, #3, #4 and #5: test/host/test_rest_body_stale.py on the real code: the two cases with mixed bodies (P1, P2) fail on the old code, all cases pass on the new code. Run again on dev ecde73f20: green (OTGW-field-data/_evidence/docs-landing-ecde73f20/). Evidence: OTGW-field-data/_evidence/task-918-body/. #6: the comment above webCaptureBody() in webServerCompat.h. #7: evaluate.py --quick on ecde73f20 by otgw-dev-2: 114 pass, 0 warn, 0 fail; static RAM 221768 B, baseline 224248 B.

#8, bench on an OTGW32: beta.895 showed the fault in 5 of 5 rounds; beta.923 stored both values in 10 of 10 rounds. A save on the web page works, and so does a normal save after 5 broken-off ones. Evidence: OTGW-field-data/_builds/2.0.0-beta.923+6454054.md, line of 00:01.

#2 stays open until the coordinator has decided.

Checked by otgw-dev-2 with git grep on src: no other code of ours uses _tempObject, uploads included; only webServerCompat.h does.

Price on that OTGW32: about 5 kB less free heap while two large saves are open. One limit of the bench request is NOT met: free heap 1244 B lower at the end, 1000 B allowed. Read as noise, not as a leak: the idle build moved 1860 B in 36 s, and three readings at rest later, without a restart in between, gave 101972 to 102508 B against 100480 B at the start. otgw-dev-2 set the limit too tight and did not change it.

Criterion 2, what covers each part (test/host/test_rest_body_stale.py on the real code; full round on f07e5796e: 21 of 21 cases pass). Connection broken off: cases M2 and M3, red on the code before ADR-411 and green after it; P5 for an allocation that fails. Nothing stored: M2 and M3 also check that no body is kept, and the test checks in the source text that processAPI() stops first for such a request; without that line the test is red (2026-12-27). That stop is not executed in a test. Error answer: NOT met. The code never gives one here (ADR-411); it always breaks the connection off, also when there was still memory for an answer. The criterion stays open until Robert has decided on its text. The breaking off is not proven on a gateway.

ADR-411 is on dev in cb46d74c6. Bench on beta.1014+f07e579: two saves in pieces at the same time gave each its own value in 10 of 10 rounds, on the Original OTGW with an S3 module (with PSRAM) and on the OTGW32 without PSRAM, and a normal save on the page works.

2026-12-27, landed on origin/dev in cb46d74c6 (RC4, beta.1017). The bench ran on beta.1014+f07e579. The firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9). Full test round: OTGW-field-data/_evidence/rc4-full/result.txt and _evidence/rc4-1017/PROOF_RC4.md; five test files were stopped by Windows Defender and count as not run there (rc4-full/DEFENDER_BLOCKED.md).

Robert, interactive in the coordinator session, 2026-12-27, 08:57, asked which criterion texts may follow what the code does: "3859: verbinding verbroken". The option said: connection broken off, nothing stored. Old text of #2: "A request whose body could not be kept gets an error answer, or its connection is broken off when there is no memory for an answer, and nothing of it is stored." Ticked with the new text: the cases M2, M3 and P5 of test/host/test_rest_body_stale.py on the real code show the breaking off, and M2 and M3 that no body is kept (21 of 21 cases on f07e5796e). Limits: the stop at the start of processAPI() is checked in the source text only by that test, and the breaking off is not shown on a gateway.

Correction, 2026-12-27 otgw-docs: the note above says that the stop at the start of processAPI() is checked in the source text only. That is out of date. Since 92aa1ec22, on dev, the test runs the real start of that function: a request that was broken off goes no further (M5), and a request with its whole body or without a body goes on (M6). Without the stop M5 is red; with a stop for every request M6 is red (OTGW-field-data/_evidence/task-3859-room/stop.out). The limit that stays: the breaking off is not shown on a gateway.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Every web request keeps its own body, so two saves at the same time no longer mix. A request whose body cannot be kept is broken off and nothing of it is stored. In v2.0.2; the body per request is first public in 2.0.0-beta.934, the memory limit of ADR-411 in 2.0.0-beta.1017.

#1, #3, #4, #5: test/host/test_rest_body_stale.py on the real code; the two cases with mixed bodies are red on the old code, all cases are green now.
#2 (text approved by Robert, interactive 2026-12-27 08:57): cases M2, M3 and P5 show the breaking off, M5 and M6 that such a request goes no further and that a whole one does.
#6: the comment above webCaptureBody() in webServerCompat.h.
#7: evaluate.py --quick 114 pass, 0 fail on ecde73f20; static RAM 221768 B against a baseline of 224248 B.
#8: beta.895 mixed the values in 5 of 5 rounds on an OTGW32. On beta.1014+f07e579 each save got its own value in 10 of 10 rounds, on the Original OTGW with an S3 module and on the OTGW32, and a normal save on the page works.

Not shown on a gateway: the breaking off itself (host test only).
<!-- SECTION:FINAL_SUMMARY:END -->
