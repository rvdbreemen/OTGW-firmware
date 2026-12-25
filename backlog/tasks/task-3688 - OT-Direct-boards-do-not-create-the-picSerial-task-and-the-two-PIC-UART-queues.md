---
id: TASK-3688
title: 'OT-Direct boards: do not create the picSerial task and the two PIC UART queues'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T01:23:12Z'
updated_date: '2026-12-25T15:45:29Z'
field_updated_at:
  content: '2026-12-25T15:45:29.850Z'
  status: '2026-12-25T15:45:29.850Z'
labels:
  - firmware
  - heap
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3675000
workflow_history:
  - at: '2026-12-23T18:35:37Z'
    checked: {ac: [4]}
  - at: '2026-12-24T14:20:30Z'
    checked: {ac: [5]}
  - at: '2026-12-25T15:45:28Z'
    checked: {ac: [1, 2, 3, 6]}
  - at: '2026-12-25T15:45:29Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a unit that runs OT-Direct the firmware still creates the picSerial task (4096 B stack), otTxQueue (32 x 134 B) and otRawQueue (16 x 65 B); the task parks at once and the queues stay empty. That is about 10.0 kB of internal heap on the board class without PSRAM (calculated, not measured). Gate on isOTDirectEnabled() only, never on isPICEnabled(): a degraded Classic needs the task and the TX queue for the per-minute PR=A recovery probe. The amendment of ADR-130 decision item 3 is part of this task. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With OT-Direct active the task and both queues are not created; in PIC, DEGRADED and UNKNOWN mode they are created as today (test on the real source, red on the old code)
- [x] #2 Every producer and consumer of the queues and the task handle is listed in the notes with its null path
- [x] #3 The queues exist before the first producer runs on a Classic
- [x] #4 ADR-130 is amended through adr-kit and put to Robert for acceptance
- [x] #5 Bench OTGW32, same base and settings, 3 boots per arm: free internal heap at the same uptime at least 9000 B higher; bench Classic: PIC found, and recovery after a missed boot probe still works
- [x] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass
- [ ] #7 Bench on .76 (no PSRAM), at least 10 boots on the old image and 10 on the first build of the heap lane, MQTT debug on, same settings and same clients: the telnet lines 'packet not queued' and 'Subscribe ... FAILED' and the largest free block are counted per boot for both images. The verdict quotes those counts next to hd_mqtt_drops, which does not count refusals by the client. The build carries TASK-3687 as well, so the result is reported for both changes together
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: ADR-366 accepted. Robert, interactive, 19:29, in the coordinator session, passed on by the coordinator: "Ja, accepteren (Recommended)". Recorded with adr-kit on lane/adr-365-366; the ADR text lost its Proposed state there, the code stays on lane/heap-pressure. Tests, build and bench follow after TASK-3741, TASK-3742 and TASK-3743.

2026-12-24, TASK-3688 put on eab86695c (beta.835) as beta.838. The code of cecda7d01 and the test of 8f6775f0f applied without conflicts. Between 59f94d16d and eab86695c nothing changed in the PIC queues, their task or their users; the boot order block is the same. No test and no build has run on this base yet: both wait until RC2 is out.

AC2, who uses the queues and the task, read in the source of this commit, and what happens when they do not exist: enqueuePICTx() returns false (its callers: the PIC command queue logs an error, the port 25238 bridge returns first in OT-Direct mode, the diagnose menu needs isPICEnabled(), the PR=A probe is behind !isOTDirectEnabled()). drainOTRawQueue() returns at once. The raw chunk sender and the TX drain run only in the task. waitForPICTaskParked() returns at once without a task. detectPIC() at run time (telnet key p) is behind isOTDirectEnabled(), resetOTGW() behind isPICEnabled().

Waiver AC7 (Robert, 2026-12-24, interactive, 12:49, passed on by the coordinator): "Ja, laten vervallen (Recommended)". Waived text: "Bench on .76 (no PSRAM), at least 10 boots on the old image and 10 on the first build of the heap lane, MQTT debug on, same settings and same clients: the telnet lines packet not queued and Subscribe ... FAILED and the largest free block are counted per boot for both images." Reason: beta.829 changed how MQTT refuses, so the counts no longer say anything about this task. Risk that stays: a rare MQTT problem shows less quickly in three starts. The three starts at rest and the largest free block are still measured (AC5). Follow-up task: none.

Addition to the waiver of AC7: the quote above leaves out the last sentences. The full waived text also says: "The verdict quotes those counts next to hd_mqtt_drops, which does not count refusals by the client. The build carries TASK-3687 as well, so the result is reported for both changes together".

Waiver AC7 (Robert, interactive 12:49): "Ja, laten vervallen (Recommended)" for "Bench on .76 (no PSRAM), at least 10 boots on the old image and 10 on the first build of the heap lane, with counts per boot; full text and reason in the two notes above"

Part of AC5 waived (Robert, 2026-12-24, interactive 12:52, passed on by the coordinator): "Ja, dit is genoeg (Recommended)". It covers only the bench half "recovery after a missed boot probe still works". He accepted the host test on the real source (tests/test_pic_tasks_not_in_otdirect.py, class LatePic) plus "PIC found" on .63. Risk that stays: a fault that only shows with a real PIC that answers late. Follow-up task: none. Still to be measured for AC5: three starts on .76 with at least 9000 B more, and PIC found on .63. The host test has not run yet. This is on purpose not a waiver line in the form of the done gate, because that would let the whole of AC5 pass.

AC5, OTGW32 half, measured on .76 on 2026-12-24 (trial build 2.0.0-beta.840+0a6d7da with TASK-3688 and TASK-3691; ledger line of 14:43): free internal heap at rest without a web page 107396, 107396 and 107404 B over three starts, against 96976, 96976 and 96944 B on beta.835. That is 10420 B or more above 835, over the limit of 9000 B, without overlap. TASK-3691 does nothing on this board, because bleActive() needs PSRAM; that is read in the code, not measured apart.

Unexplained: the measured gain is about 1000 B more than the calculated 9400 B. Not shown on .76: that the log line 'PIC serial task started' is gone, because telnet opens 20 s after a restart and the line is missing on 835 too; the host test on the real source covers it. AC5 stays open until 'PIC found' on .63 is in the ledger.

AC5, Classic half, .63 on 2026-12-24 with 2.0.0-beta.840+0a6d7da: PIC 6.8 found in all six starts, PR=A through the queue answered in the three starts with BLE on, crash log empty, 161 settings equal. The missed PIC at the start is not tested on a unit; the host test on the real source covers it, and Robert accepted that for this criterion (interactive, 12:52, see the note above).

2026-12-24, otgw-bench-tester, OTGW32 half of AC5: Free heap at rest, 3 starts each: 96976, 96976, 96944 B on beta.835; 107396, 107396, 107404 B on beta.840. At least 10420 B more, limit 9000 B, no overlap. Ledger 840, 14:43.

2026-12-25 otgw-docs, evidence opened and read back. Files in OTGW-field-data/_evidence/triage-1413/, run on dev at 99fdedf5e, and the full test run of beta.883 in _evidence/cand-883/.
#1: tests/test_pic_tasks_not_in_otdirect.py, 9 of 9 on beta.883: no task and no queues with OT-Direct; task and both queues with a PIC, without an answer of the PIC, and with an unknown mode. On the source from before the change the test is red. Four of its nine cases fail there on what that code does or lacks: it makes both queues in the early setup on every board, and a late PIC banner switches a board in OT-Direct mode to PIC mode. The other five stop on an error, because functions of the new code do not exist there. On the new code the variant without the check on the task is red too.
#2: the list in the note of 2026-12-24 was compared with every use of the two queues and the task handle in the source of dev; nothing is missing.
#3: the same test runs the real start order: the queues exist before WiFi on an Original OTGW with a fixed board mode, and before the web server, MQTT and the task on all of them.
#6: evaluate.py --quick 0 failed, 1 warning (a reference copy of SAT that is not checked out in this clone). The test is green in the full run.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
On a board that runs OT-Direct the PIC serial task and its two queues are no longer created. In dev since 2.0.0-beta.838.

Evidence per criterion:
- #1, #2, #3 and #6: the note of 2026-12-25 above, with the test green on beta.883 and red on the source from before the change.
- #4: ADR-366, accepted by Robert, interactive, 19:29 on 2026-12-23.
- #5: OTGW32 on the bench, 3 starts per build: at least 10420 B more free memory (9000 B asked). Original OTGW: PIC found in all six starts. For a PIC that is missed at the start Robert accepted the host test (interactive 12:52 on 2026-12-24).
- #7: waived, see the line below.

Waiver AC7 (Robert, interactive 12:49): "Ja, laten vervallen (Recommended)" for "Bench on .76 (no PSRAM), at least 10 boots on the old image and 10 on the first build of the heap lane, with counts per boot; full text and reason in the notes above"

Not tested: a real PIC that answers late on a unit. Risk that stays: a rare MQTT problem shows less quickly in three starts than in ten. Follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->
