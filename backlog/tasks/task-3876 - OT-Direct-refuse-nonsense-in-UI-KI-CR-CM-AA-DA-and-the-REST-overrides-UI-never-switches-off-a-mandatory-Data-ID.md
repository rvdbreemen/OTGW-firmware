---
id: TASK-3876
title: >-
  OT-Direct: refuse nonsense in UI=, KI=, CR=, CM=, AA=, DA= and the REST
  overrides; UI= never switches off a mandatory Data-ID
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-25T23:01:25Z'
updated_date: '2026-12-26T22:26:44Z'
field_updated_at:
  status: '2026-12-26T16:32:20.819Z'
  assignee: '2026-12-26T09:39:46.412Z'
  content: '2026-12-26T22:26:44.880Z'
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
ordinal: 3832000
workflow_history:
  - at: '2026-12-25T23:01:29Z'
    status: To Do
  - at: '2026-12-26T09:39:46Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T16:32:20Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Several OT-Direct commands read their number with atoi(). `UI=abc` and `UI=256` become 0 and switch off the status request (MsgID 0). `UI=1` stops the refresh of MsgID 1. A stored UI= mark does this again after every start. The REST call for overrides has two faults of the same kind: `msgid=abc` becomes 0, and a hexadecimal value without letters, such as 0100, is read as decimal.
The PIC (gateway.asm 6.6): UnknownDataID :4848 takes 1 to 127 (0 or above 127 is BV, no number SE, above 255 OR, text after the number SE); MandatoryID :3383 lifts the mark of 0, 1, 3, 14, 17 and 25 again at the next request.

Robert, interactive in the coordinator session, 2026-12-25 23:48, on the question which findings of the OpenTherm audit go into RC3: "Hele voorstel". This task holds A1 and A3 of the audit. The text is by otgw-architect, who read the code on origin/dev 3da46a86e. Nothing has been run yet: the defects are found by reading, so criterion #1 is the proof that the defect exists.

Notes:
- Use the existing `otdPicDecimalArg()`; no second parser. For #5 the REST code sends the byte form `SR=18:1,0`; the text command SR= itself does not change (TASK-441).
- Not in this task: PM= (already strict), RR= (New 3), and DA= with a mandatory ID: a user who sends DA=1 asks for it, and it lasts until the next start.

Definition of done, next to the project default:
- The new or changed tests fail on the code before the fix and pass on the fix; both results are in the notes with the commit hash.
- All test files that cut code from the changed files are green, `python evaluate.py --quick` shows no new FAIL.
- Image size and static RAM before and after are in the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real command code, first red on the old code: `UI=0`, `UI=abc`, `UI=256` and `UI=5x` are refused with the code the PIC gives (SE, OR or BV); no mark is stored and every schedule entry keeps its state.
- [x] #2 `UI=` with 1, 3, 14, 17 or 25 answers as the PIC (`UI: 1`), but stores no mark and leaves the schedule entry on. `UI=` with another ID works as before.
- [x] #3 A stored list that already holds a mandatory ID, for example "0,1,27", restores only 27 at start.
- [x] #4 KI=, CR=, CM=, AA= and DA= refuse text, a number above 127 and text after the number, and then change nothing. Valid values, including 0 for KI=, CR= and CM=, give the same answer as before.
- [x] #5 REST overrides: `msgid` other than 1 to 3 digits up to 127 gives 400 and queues nothing. `action=sr&msgid=18&value=0100` gives the thermostat 0x0100, and 0014 gives 0x0014, followed in the test up to the answer frame. `action=rm` keeps its hexadecimal value.
- [x] #6 TP= refuses text, a missing number and text after a number with SE, and then sends nothing to the boiler. Host test on the real command code, first red on the old code. Well-formed TP= commands, such as those of SAT, work as before.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
#6 added. Robert, interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator: "TP= weigeren (Aanbevolen)". Text by otgw-dev. Without this check `TP=11:5=abc` writes 0 to a boiler parameter (read in the code, not run).

What it does. The numbers in UI=, KI=, CR=, CM=, AA= and DA= now go through otdPicDecimalArg(), in the order of the PIC (gateway.asm 6.8: number, range, text after it) and with its codes SE, OR and BV. TP= follows SlaveParameter of the PIC. UI= never marks Data-ID 0, 1, 3, 14, 17 or 25: 0 is refused with BV, the others answer like the PIC and mark nothing. A stored list from an older version loses such an ID at the start. POST /api/v2/otdirect/overrides refuses a msgid that is not a number of 1 to 3 digits from 0 to 127 with 400, and sends an SR= value as two decimal bytes.

Changed answers. TP=12 gives BV (was SE), TP=300:1 gives OR (was BV), TP=13:5=300 gives SE (was OR). action=ui with msgid 0 still answers 200 and is then refused with BV on telnet and port 25238. The text command SR= is not changed (TASK-441), and VR= still reads its number with atoi(): it reaches no bus.

On the old code, seen in the host test: TP=11:5=abc sent the frame 100B0500, a write of 0 into parameter 5 of the boiler, and msgid=0005 was cut to 000, so Data-ID 0.

Callers, from the code graph. otdPicDataIdArg() is called by handleOTDirectCommand() and handleOTDirect() (REST). handleOTDirectCommand() runs for commands from port 25238, MQTT and REST through the queue, for the commands at the start (otdRestorePersistedCommands()), and for SAT, which sends TP=11:12= with a number (SATcontrol.ino:787).

Evidence. Old code = beta.944 (10f66d44c). tests/test_otd_command_numbers_3876.py runs the real commands, the real restore and the real REST route. On the code of beta.944 it has 166 failing subtests and no errors, on this commit all 19 tests are green, and seven wrong variants are each refused. The tests that cut code from the changed files: 132 test files green, none red or skipped as a file. evaluate.py --quick: 115 passed, 0 failed, 1 warning (header guard of w5500.h, not from this task).

Still open. Image size and static RAM follow with the build. Criterion 5 on a gateway: a unit on beta.895 stored 0100 as 0x0064 (measured 2026-12-26 by the bench-tester); the same check on this version is asked for. TP= is not tried on a real boiler.

Second commit, after an independent review of 37dc3ab2e. Two repairs. (1) A line end behind a command from MQTT or from a REST body comes off before the command is queued (otgwCommandDropLineEnd()): since 37dc3ab2e "34" with a line feed was refused, where atoi() had read 34. The PIC ignores a line feed (gateway.asm 6.8 SerialReceive). (2) UI=, KI=, CR=, CM=, AA=, DA= and TP= without a number are answered with SE; the entry of the command stopped them without an answer, also before 37dc3ab2e. This belongs to criterion 6 ("a missing number"), so criterion 6 is complete only with this commit.

Corrections to the first note. handleOTDirectCommand() does not run at the start: otdRestorePersistedCommands() sets the state itself. It skips a mandatory ID of the stored list; the text in settings.ini stays as it is until a UI= or KI= changes the list. Three more answers of TP= changed to the code of the PIC: TP=abc:5 gives SE (was BV), TP=11:5=-1 gives SE (was OR), TP=300 gives OR (was SE).

Evidence. Old code = beta.981 (764fb2c11). tests/test_otd_command_line_end_3876.py and the new scene in tests/test_otd_command_numbers_3876.py are red there and green on this commit. On beta.981 with both repairs of this row: 39 test files green, the 3 for these repairs (35 tests) and 36 older ones that cut out a changed function, test_sat_lowload_contract among them. On beta.985 with this row, 6 of them again, the 3 new ones included: green. Between beta.985 and beta.991 no line changed in the sources they read, except version lines. evaluate.py --quick: 115 passed, 1 warning, 0 failed, on the two commits of this row together.

Bench of the first commit on beta.949+37dc3ab, 2026-12-26: all 17 steps right on the OTGW32, 12 of them wrong on beta.944 just before. TP=11 and msgid=128 were already refused on beta.944, so they prove nothing about the repair. Image 2365968 B (beta.944: 2365728 B), static RAM 221012 B (beta.944: 221020 B). Measured on the same unit with beta.949 before this commit: 34 with a line feed does nothing over MQTT (unknownid, knownid, command) and over REST ({"command":"UI=34\n"} answers 202 and does nothing), and the seven commands without a number get no answer (six of them tried, not CM=). The two repairs of this commit were not on a gateway yet.

Not in this task, older: the web page shows nothing when the overrides call answers 400 (v2.js), and SR=0: is accepted where the PIC answers BV.

2026-12-26 otgw-docs, logs opened and read, and the tests run again on dev 7324b39e0 (17:26 to 17:30, OTGW-field-data/_evidence/task-3876-3884-docs/): #1 to #6: test_otd_command_numbers_3876.py 21 green; the first version of the test on the code before 37dc3ab2e gives 166 failing subtests. #4 and #6, a command without a number: test_otd_command_line_end_3876.py 5 green, 12 failures on the code before 52dddb9c4. Bench on an OTGW32: beta.949, UI=, KI=, TP= and the REST overrides as expected (bench-76/2026-12-26/949/table.out); beta.994, empty commands and line ends (bench-76/2026-12-26/994/lineend.out). Not tried on a gateway: the restore of a stored list (#3), text or a number above 127 for KI=, CR=, CM=, AA= and DA= (#4), and a good TP= on a real boiler (#6).

The second commit, 52dddb9c4, repairs a fault of the first. From beta.949 on, a value with a line end behind it, as `echo 34 | mosquitto_pub -s` sends it, did nothing over MQTT and in the REST command body. Bench: on beta.949 it did nothing (REST said queued), on beta.994 it works (bench-76/2026-12-26/949b/second/lineend.out and 994/lineend.out). In Review: no field signal of a public beta yet.

Bench by otgw-bench-unit2, 2026-12-26 22:57 to 23:23, on an OTGW32 without PSRAM with RC3 (2.0.0-beta.999+e3f3b88, app sha256 4855f2996424bd0c4e3da9ab569819577101e5f3ee5cf171a91ab0450400db1c; app only, the web files were of beta.803), SAT off, no boiler, no thermostat, one run. UI=0 answers BV, UI=abc SE and UI=256 OR; REST ui with msgid abc gives HTTP 400 and with msgid 0 the answer BV. The status message goes on each time (11 or 12 in 12 s). UI=1 answers UI: 1 and is not stored, and CS=20 still goes out after it. The control UI=60 is stored and KI=60 clears it. REST action=sr stores 0100 as 0x0100 and 0014 as 0x0014. Evidence: ledger of 2.0.0-beta.999+e3f3b88 (23:24 and 23:25), OTGW-field-data/bench-unit2/rc3. Output read by otgw-docs, no tick.
<!-- SECTION:NOTES:END -->
