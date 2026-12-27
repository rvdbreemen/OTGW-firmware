---
id: TASK-3779
title: >-
  SAT with a thermostat that never asks the flow temperature (MsgID 25): the
  gateway reads it itself, no hand-back after 60 s
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T18:25:14Z'
updated_date: '2026-12-27T13:00:26Z'
field_updated_at:
  status: '2026-12-24T00:01:43.114Z'
  assignee: '2026-12-24T00:01:43.115Z'
  content: '2026-12-27T13:00:26.756Z'
labels:
  - firmware
  - sat
  - ot-direct
milestone: 2.0.0
dependencies: []
priority: high
type: bug
ordinal: 3738000
workflow_history:
  - at: '2026-12-23T18:27:09Z'
    status: To Do
  - at: '2026-12-24T00:01:43Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T13:29:52Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, in 2.0.0". SAT hands control back when MsgID 25 is older than 60 s (ADR-333). With a thermostat that never asks MsgID 25 that happens for good. TASK-1653 made SAT ask for it on the PIC (its bench part is still open); find out by reading what is left on the PIC and on OT-Direct in gateway mode, before the design.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The present behaviour on both boards is written down with file:line, and what TASK-1653 already covers
- [ ] #2 On an OTGW32 in gateway mode, with SAT on and a thermostat that never asks MsgID 25 but repeats another supported read, MsgID 25 reaches the boiler often enough for SAT to keep control (never 60 s without it); red on the old code, green on the fix. On a PIC board the web page says why SAT cannot regulate there.
- [ ] #3 While the thermostat has asked MsgID 25 itself in the last 45 seconds, no read is replaced for it. Otherwise at most two reads per 30 seconds are answered with the boiler's last value for that same question, never 30 seconds old or older. While the boiler does not answer our reads, that can be at most four per 30 seconds. MsgID 0, 9, 70, 100 and 101, writes, questions with an index, and values with an SR= or UI= rule are never replaced, and no read waits longer than before. Shown by a host test.
- [ ] #4 Bench on an OTGW32 and on a Classic with an S3 module, on the test broker
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Code is written in lane/flow-slot, not committed, not tested, not built (2026-12-24 00:58). The slot of ADR-224 also reads MsgID 25, before 28, each with its own 30 s; for 25 the condition is SAT enabled and no simulation, so it goes on during a hand-back. Follows from the rule that 25 goes first: when the replaced read of the thermostat repeats only every 15 s, 25 takes every slot and 28 gets none; SAT has a fallback for 28. The text on the web page for a PIC board is not written yet.

2026-12-24: AC2 has a new text because of ADR-383. Robert, interactive in the coordinator session, read back 01:04: "Ja, nieuwe tekst (Recommended)". Old text: With SAT on and a thermostat that never asks MsgID 25, SAT keeps control on both boards; red on the old code, green on the fix

2026-12-24 11:22 otgw-dev-2, where it happens (read in the code at 6c75e7383, not seen on a gateway and not tested): on both boards, the OTGW Classic and the OTGW32 in gateway mode, when the thermostat never asks MsgID 25 and asks only values that the boiler supports, so the gateway gets no free slot to ask itself (OTDirect.ino:3002; SATcontrol.ino:2111-2113). In master mode the OTGW32 asks MsgID 25 itself. The 60 s of the description counts only when a value came before; without any flow temperature since the start SAT waits 360 s (SATcontrol.ino:3333 and 4892-4896). The repair for the OTGW32 is written, not tested, and is not in RC2.

2026-12-25 otgw-docs, #1: the present behaviour, read on 0bfa6821c (src of 2.0.0-beta.883), not run on a unit.

When: SAT is on, the thermostat never asks MsgID 25 and asks only values that the boiler supports.

What SAT does without a flow temperature, on both boards: a valid value counts for 60 s (SATcontrol.ino, SAT_FLOW_VALID_MS). After that SAT hands the boiler back once and sends nothing until the flow is there again (satRestartStep(), SATcontrol.ino:4940 to 4980). When no value came since the start it waits 360 s first (SAT_FLOW_NEVER_GRACE_MS, line 3381).

Original OTGW (PIC): satPm25PollStep() (SATcontrol.ino:2128) asks with PM=25, only on a PIC board in gateway mode and also during a hand-back. It asks when the thermostat did not read MsgID 25 for 300 s, the last value is 20 s old and a free slot was seen in the last 120 s (SATpm25Poll.h:29 to 32). A slot is a question of the thermostat that the boiler does not support. Without a slot it sends nothing and sets sat/pm25_no_slot in MQTT and REST. In this case there is never a slot, so SAT stays handed back.

OTGW32 in gateway mode: MsgID 25 is in the schedule (OTDirect.ino:683), but the schedule is sent only in a slot (otdAltSlotTaken()), so never in this case. There is a way around that for MsgID 28: every 30 s it takes the place of one supported question and answers the thermostat from the cache (ADR-224, OTDirect.ino:3065 to 3110). For MsgID 25 that does not exist, so SAT stays handed back too. In master mode the OTGW32 asks MsgID 25 itself.

What TASK-1653 already covers: PM=25 on a PIC board when the thermostat does ask something that the boiler does not support, tested with tests/test_sat_pm25_poll.py. It does not cover a thermostat without such a question, and not the OTGW32.

The line numbers in the note of 2026-12-24 11:22 are of an older commit.

2026-12-26 otgw-docs: criterion 3 has a new text because of ADR-383, which uses the place of a supported read of the thermostat. Robert, DM 1586312643113918465 (10:20): "A", on the question in DM 1586311301460664323. Old text: The reads of the thermostat are not delayed or replaced where it asks supported IDs, shown by a test

Robert, interactive in the coordinator session, 2026-12-26, asked between about 19:47 and 20:04, passed on by the coordinator: "Wat 27 dec klaar is (Recommended)", to the question what happens with TASK-3705, TASK-3777, TASK-3779 and TASK-3881 in 2.0.0. The option said: what is done and tested on 27 December goes into 2.0.0; the rest goes to 2.0.1, with his waiver and as a known issue. So this task stays on 2.0.0 until the end of 27 December.

Criterion 3 has a new text. Robert, 2026-12-26 21:29, interactive with the coordinator: "Nieuwe tekst (Recommended)". The option said: with lost answers of the boiler the thermostat gets up to four values from memory per 30 s instead of two; in return SAT keeps control when one or two answers are lost. The old text and ADR-383 contradicted each other for a thermostat that asks MsgID 25 itself with pauses above 30 s. ADR-422 (concept by the architect) amends ADR-383 and ADR-224 and needs its own yes from Robert. To be built after TASK-3777, TASK-3881 and TASK-3900; not ready and tested on 27 December means 2.0.1. Old text: A thermostat that asks MsgID 25 itself gets no read replaced for it. With one that never asks it, at most two reads per 30 seconds are answered with the boiler's last value for that same question, never older than 30 seconds. MsgID 0, 9 and 100, writes, and values with an SR= or UI= rule are never replaced, and no read waits longer than before. Shown by a host test.

Draft for the known limitations, NOT approved for a release text: "On the OTGW32, SAT needs the flow temperature (MsgID 25). The gateway can ask it itself only in the place of a question that the boiler does not support. When a thermostat never asks MsgID 25 and also leaves no such place, SAT gives control back to the thermostat after about a minute without a flow temperature (six minutes after a start), and it cannot take over again as long as that is so. The Original OTGW has the same limit in its PIC; there it shows as `pm25_no_slot` on MQTT and in the SAT status of the REST API."
Checked in the code of beta.1014: SATcontrol.ino:3606 (60 s), :3610 (360 s), :2245 and :6075 (`pm25_no_slot`, PIC only). The SAT page does not show it yet; that line comes with this task.

State on 2026-12-27 01:25: the code is ready on its own branch (lane/rc4-3779), not committed, not pushed, not run on a gateway. The targeted tests are green, except tests/test_sat_cs_delivery.py: 8 of its 17 tests did not run because Windows Defender stops the compiled program. The text that this test compiles is the same with and without this change. It gets the first free beta number after 1017 when it lands. Then it needs a merge with the new tip and a new run of its own tests and of the web tests.

Robert, interactive in the coordinator session, 2026-12-27, 08:49, to the question which version: "2.0.1 (Recommended)". The option said: with a line at the known limitations in the release notes. Milestone 2.0.0 to 2.0.1. So 2.0.0 goes out with this high priority fault open; risk that stays: SAT gives the boiler back to the thermostat when that never asks MsgID 25 and leaves no place for our own read. The release notes of beta.1017 have this line under the known issues; it stays in the notes of 2.0.0.

Robert, interactive in the coordinator session, 2026-12-27, 09:03: "Ja, in RC5 (Recommended)". The question said that his choice of 08:49 (2.0.1) was made without knowing that RC5 brings a new build and test round anyway, and that the code is ready. This replaces the choice of 08:49. Milestone back to 2.0.0. It goes into RC5 with TASK-3738, with an extra bench run on an OTGW32 and an Original OTGW; that static RAM stays about the same is an estimate, to be confirmed. The known issue in the notes of beta.1017 is left out of the notes of RC5, when the fix is in that build.

Criterion 4, Robert, interactive in the otgw-bench-unit2 session, 2026-12-27, 09:16: "Nabootsing plus veld (Recommended)". The option said: the imitation runs the new code on the board; the criterion turns green only when a tester with a real thermostat and boiler confirms it too; until then the task stays In Review, and RC5 need not wait for it. There is no thermostat or boiler simulator at his home ("Nee, niets"). The test build for the imitation is never published.

Correction on the known issue: only the part on the OTGW32 leaves the notes of RC5, when the fix is in that build. On the Original OTGW the limit stays: the PIC decides which questions go to the boiler, and the page only says why SAT cannot regulate. So the line stays there for the Original OTGW.

Robert, interactive in the coordinator session, 2026-12-27, 09:19: "Ja, meenemen (Recommended)". The question: when the thermostat sends a change for ventilation (MsgID 70) or the solar boiler (MsgID 101), it now sometimes arrives only with the next question; one line of code in RC5 solves that, and ADR-422 gets these two numbers. No complaints are known; it was found in the code. So MsgID 70 and 101 join 0, 9 and 100 as questions that are never replaced. The text of #3 does not name them yet.

Robert, interactive in the coordinator session, 2026-12-27, 09:26, on the text of #3: "Ja, toevoegen (Recommended)". MsgID 70 and 101 are added to the questions that are never replaced; the old text named "MsgID 0, 9 and 100".

beta.1020 (note of otgw-dev, 2026-12-27). What it does (ADR-383, amended by ADR-422). In gateway mode OT-Direct may use the place of a thermostat read for a read of its own. That slot was for MsgID 28 only; it now takes MsgID 25 first, then 28, each at most once per 30 s. The thermostat gets the boiler's last value for the read that was replaced, less than 30 s old. MsgID 25 also while SAT has handed the boiler back.

The thermostat goes first. While it asked MsgID 25 in the last 45 s, and in the first 45 s after a start of the gateway, the gateway does not ask it. When the read gives no valid value (no answer, or Data-Invalid), MsgID 25 is asked again after 10 s as long as SAT has a usable value, so one or two lost answers do not make SAT hand back; after that every 30 s. Three Unknown-DataID answers in a row stop it, for 25 and for 28; another answer or a restart starts it again. The stored "not supported" mark does not stop it.

Also changed for MsgID 28. Nine MsgIDs with an index in the question (11, 13, 89, 91, 93, 94, 95, 106, 108) always go to the boiler. Before, a thermostat that walks through such a list could get the value of another entry from memory. MsgID 70 (ventilation) and 101 (solar storage) always go to the boiler too: as in MsgID 0 the thermostat sends flags of its own in the question, and the boiler would get a changed flag one question later. Robert chose this on 2026-12-27, interactive in the coordinator session: "Ja, meenemen (Recommended)" (passed on by the coordinator, 09:21).

The page. When no read of MsgID 25 reaches the boiler for two minutes while SAT is on, SAT shows it as pm25_no_slot and the SAT page says why SAT cannot regulate, in five languages. On a PIC board the field existed; the line on the page is new, and it stays away when there was a slot but SAT's last question got no answer (new REST field pm25_last_unanswered). The page line is by otgw-webui.

Evidence. Old code = beta.1014, whose C++ is the same as that of beta.1017 (RC4) apart from the version stamp. tests/test_otd_flow_temp_slot_3779.py runs the real loop of OT-Direct with a model of a thermostat and a boiler: On the old code 13 of its 21 tests fail, without a compile error; 6 pass, because they guard what must stay the same, and 2 are skipped, because they compare with the new code. On this code all 21 are green. The seven test files that name the changed functions: 91 tests green, among them a comparison that in the standalone mode the frames are the same as on the old code. The three web tests of this change and of TASK-3738: 9 checks green. evaluate.py --quick: 114 passed, 1 warning, 0 failed.

Limits. 1) A thermostat that asks MsgID 25 with pauses above 45 s gets at most one other read answered from memory per pause and 30 s; such pauses are rare. 2) The slot answers MsgID 6, 20 and 125 with the boiler's value; the gateway's own answer for these three is not used there. That was so for MsgID 28 already. 3) On a PIC board the line on the page can name the wrong cause in one rare case: no thermostat on the bus and a boiler that answers MsgID 25 with Data-Invalid for more than a minute. Without a thermostat the PIC asks MsgID 25 itself (gateway.asm 6.6, StandAloneMsg), so with a normal answer the line stays away. Read in the source, not seen on a board.

Criterion 3 says "while the boiler does not answer our reads, at most four per 30 seconds". The same limit of four holds when the boiler answers Data-Invalid; the test has a scene for each.

Static RAM: 5 bytes (otdFlowLastSlotMs, otdFlowUnknownRow); two error codes (otdTimingHookErr, otdPadErr) go from four bytes to one and give back about 6. Not measured yet.

Not proven. Criterion 4: a gateway with a thermostat and a boiler. None of the three bench boards sees a thermostat or a boiler on 2026-12-27 (read by their testers), and the new read works only with both and with the SAT simulation off. The German, Italian and Greek lines were not read by a native speaker.

2026-12-27, bench on an OTGW32 in gateway mode, bench-only image 2.0.0-beta.1029+6782b45, 10:44 to 11:09. Thermostat and boiler were imitated inside the firmware; the OpenTherm line itself was not used. SAT ran for real.

Scene 1, a thermostat that never asks MsgID 25 but repeats another supported read: SAT took control after 7 s and kept it for 15 minutes; 26 own reads of MsgID 25, longest time between two 36,130 ms; 910 questions of the thermostat, 910 answers, 0 wrong at the end of the scene, after 912 s (the ledger names the state at 900 s: 897 and 897, and 25 own reads).

Scene 2, the same thermostat with the gateway's own read kept off: SAT handed back after 59 s. This is the counter-proof.

Scene 3, a thermostat that leaves no room: pm25_no_slot is true and the SAT page says why SAT cannot regulate.

Still open for criterion 4 ("Bench on an OTGW32 ..."): the field proof, a tester with a real thermostat and boiler (Robert, 2026-12-27 09:16: "Nabootsing plus veld (Recommended)").

Evidence: OTGW-field-data/bench-unit2/1029/chain.out and A3_line.png, and the ledger of beta.1029+6782b45 (13:23).
<!-- SECTION:NOTES:END -->
