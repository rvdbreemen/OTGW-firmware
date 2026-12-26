---
id: TASK-3878
title: >-
  OT-Direct: OT= also replaces a written outside temperature; RR= refuses
  nonsense and is repeated until the boiler answers
status: In Review
assignee: []
created_date: '2026-12-25T23:01:35Z'
updated_date: '2026-12-26T22:26:48Z'
field_updated_at:
  status: '2026-12-26T16:32:25.322Z'
  content: '2026-12-26T22:26:48.255Z'
labels:
  - opentherm
  - otdirect
  - bug
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_comms/audit_opentherm_2026-12-25.md
  - OTGW-field-data/_comms/opentherm-rc3-indeling_2026-12-25.md
priority: high
ordinal: 3834000
workflow_history:
  - at: '2026-12-25T23:01:39Z'
    status: To Do
  - at: '2026-12-26T15:12:35Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T16:32:25Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
With `OT=8.5` in force the gateway replaces the outside temperature (MsgID 27) only when the thermostat reads it. When the thermostat writes it, its own value goes to the boiler. The PIC replaces both (UserOutsideTemp, gateway.asm 6.6 :3057-3066).
`RR=` reads its number with atoi(): `RR=257` sends code 1 (boiler lock-out reset), `RR=abc` sends 0 and `RR=-1` sends 255. The PIC refuses these (RemoteRequest :5245, 0 to 255).
It also sends its request once. When the frame or the answer is lost, nothing happens and nobody is told. The PIC repeats until there is an answer (MessageID4 :2858-2864).

Robert, interactive in the coordinator session, 2026-12-25 23:48, on the question which findings of the OpenTherm audit go into RC3: "Hele voorstel". This task holds A2 and A6 of the audit. The text is by otgw-architect, who read the code on origin/dev 3da46a86e. Nothing has been run yet: the defects are found by reading, so criterion #1 is the proof that the defect exists.

Notes:
- The PIC repeats without a limit. Three is a deliberate difference: a boiler that is away must not get a lock-out reset much later.
- The answer code (accepted or refused) is B6 of the audit, after RC3.
- Never send RR=1 to a boiler of a household as a test.

Definition of done, next to the project default:
- The new or changed tests fail on the code before the fix and pass on the fix; both results are in the notes with the commit hash.
- All test files that cut code from the changed files are green, `python evaluate.py --quick` shows no new FAIL.
- Image size and static RAM before and after are in the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real relay code, first red on the old code: with `OT=8.5` a thermostat write of 15.0 goes to the boiler as 8.5, and the thermostat gets a Write-Ack with 8.5.
- [x] #2 Without OT= the write passes unchanged. A thermostat that already writes 8.5 is not marked as changed. The read keeps working as before.
- [x] #3 Host test, first red on the old code: `RR=abc`, `RR=-1` and `RR=257` are refused with SE, SE and OR, and no frame is queued. `RR=0` to `RR=255` are sent as before.
- [x] #4 Host test, first red on the old code: after `RR=1` with a lost answer the same request goes out again, at most 3 times in total, and then a line in the log says that the boiler did not answer.
- [x] #5 The repeating stops at a Write-Ack with the same request code, at Data-Invalid and at Unknown-DataID. A new RR= replaces a waiting one, and a mode change clears it.
- [x] #6 While a request is repeated, the status frame (MsgID 0) keeps going out on time.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, typed in the coordinator session, 2026-12-26 15:18: "Pak 3868,3869,3741 en 3742 plus 3767, 3754 en 3769. 1. Ja, de echte fouten moeten er opgelost worden, dus pak ze. En het geheugen ook. Zorg dan dat ze in RC3 meekomen." "1." answers the coordinator's question about TASK-3877 and TASK-3878, as passed on by the coordinator (15:21): both go into RC3.

2026-12-26, otgw-dev-2: on dev as beta.996. otgw-architect found a rare fault in the first version: a PM=4 read during the repeat counted as a try and took the place of the request. Repaired before the push, with a test that is red on the first version. A Write-Ack with another request code does not end the repeat; the PIC does the same (gateway.asm 6.8, from line 2866), but it repeats without a limit and we stop after three. Size of TASK-3877 and TASK-3878 together: image +992 B (2368368 B), static RAM 16 B less than beta.994 (220988 B). Not tested on a real boiler.

2026-12-26 otgw-docs, logs opened and read, and the tests run again on dev 7324b39e0 (17:26 to 17:30, OTGW-field-data/_evidence/task-3876-3884-docs/): #1 and #2: test_otd_relay_rw.py 4 green, 1 red on the code of beta.994. #3 to #6: test_otd_remote_request_3878.py 10 green, red on the code of beta.994; the 12 wrong variants are red (task-3878/).

2026-12-26, bench-tester, on an OTGW32 with beta.999+0cbe961 (the RC3 binary): RR=abc answers SE and RR=257 answers OR, without a MsgID 4 frame. RR=10 without a boiler goes out three times, then one log line, and MsgID 0 keeps going out. Not on the bench, only in the host tests: the repeat that stops at an answer, and OT= against a thermostat that writes MsgID 27. In Review: no field signal of a public beta yet.

Bench by otgw-bench-unit2, 2026-12-26 22:57 to 23:23, on an OTGW32 without PSRAM with RC3 (2.0.0-beta.999+e3f3b88, app sha256 4855f2996424bd0c4e3da9ab569819577101e5f3ee5cf171a91ab0450400db1c; app only, the web files were of beta.803), SAT off, no boiler, no thermostat, one run. Master mode: RR=257 answers OR, RR=abc and RR=-1 answer SE, and no MsgID 4 goes out in 8 s after each. The repeat until the boiler answers was not tried. Evidence: ledger of 2.0.0-beta.999+e3f3b88 (23:24 and 23:25), OTGW-field-data/bench-unit2/rc3. Output read by otgw-docs, no tick.
<!-- SECTION:NOTES:END -->
