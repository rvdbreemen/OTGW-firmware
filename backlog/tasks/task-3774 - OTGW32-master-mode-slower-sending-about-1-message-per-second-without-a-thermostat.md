---
id: TASK-3774
title: >-
  OTGW32 master mode: slower sending, about 1 message per second without a
  thermostat
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-23T17:49:15Z'
updated_date: '2026-12-27T08:27:08Z'
field_updated_at:
  status: '2026-12-27T08:27:08.178Z'
  assignee: '2026-12-24T01:28:44.803Z'
  content: '2026-12-27T08:27:08.178Z'
labels:
  - ot-direct
  - firmware
  - sat
milestone: 2.0.0
dependencies: []
priority: high
type: enhancement
ordinal: 3733000
workflow_history:
  - at: '2026-12-23T17:49:57Z'
    status: To Do
  - at: '2026-12-24T01:28:44Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T01:28:45Z'
    checked: {ac: [6]}
  - at: '2026-12-24T01:33:25Z'
    checked: {ac: [1]}
  - at: '2026-12-26T22:57:58Z'
    checked: {ac: [4]}
  - at: '2026-12-26T23:07:25Z'
    checked: {ac: [3, 5]}
  - at: '2026-12-27T08:22:17Z'
    checked: {ac: [2]}
  - at: '2026-12-27T08:27:08Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, public message 1585345408840761396, 2026-12-23: "No it’s not needed. So let’s slow down the sending." and interactive 18:48: "ja, maak de twee taken voor het zendplan aan". Step 2 of OTGW-field-data/_comms/plan-slow-sending_2026-12-23.md; section 3 with its table is the version that counts. No milestone on purpose: Robert chooses the release after the bench measurement. Depends on the task for fair turns. Design: ADR-378 (Accepted, amends ADR-068). Today the gateway sends about 2 messages per second (calculated), up to 4.4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Sergeant D has been told about the slower flame status (every 2 s), flow and return temperature; the message id is in the notes. No answer is needed before it goes to dev.
- [x] #2 Host test on the real scheduler shows the intervals of section 3 and never more than 1150 ms between two frames, or 1155 ms when the loop is delayed; a change of the CH, DHW or cooling bit is sent within 2 seconds, also with a full command queue
- [x] #3 Robert has decided whether the update replaces a stored MI=100 on existing units, and the code follows that
- [x] #4 Bench comparison before and after on an OTGW32: messages per second and age per MsgID
- [x] #5 Settings help, manual and release notes describe the new pace
- [x] #6 Robert has accepted ADR-378
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive, 2026-12-23 19:00: "taak 3774 gelijk in 2.0.0". 19:01: "We gaan niet meten, we gaan gelijk van 100ms, naar 1000ms." So AC1 (measure first, 900 ms as the other choice) is removed and the release is 2.0.0. The gap is 1000 ms. Risk that stays: a gap above 1150 ms between two frames is not ruled out beforehand; the normal bench comparison after the build reports the longest gap.

Robert, interactive in the session of otgw-dev-2, 02:20 on 2026-12-24: 'Ik heb dat rustiger zenden goedgekeurd, Sergeant D gaat niet over de techniek, maar over SAT. Dus hoezo vraag je dat uberhaubt aan hem?' and 'Dus ik kies ervoor om Sergeant D niet te vragen, implementeer het. En meld het bij hem, en als hij dan nog opmerkingen heeft, dan kunnen we dat alsnog verwerken.' So this task no longer waits for an answer from Sergeant D or for 24 hours. Option A of the posted question is built: the calm speed at every start, 500 ms only during SAT's CS / PM=25 flood. BlueFlame posts a notice. Remarks are worked in later. It still lands in one build with TASK-3773, after green tests and the bench. AC1 changed for that reason; ADR-378 has the same change.

Old text of AC1: Sergeant D has answered the question about a slower flame status (every 2 s), flow and return temperature, or the 24 hour rule has been applied

AC6: Robert, interactive 19:10 on 2026-12-23: "Ja, accepteren (Recommended)"; the ADR is Accepted on dev.

AC1: the notice to Sergeant D is message 1585467636454785136 (2026-12-24, 02:22), read back by the coordinator.

2026-12-25 otgw-dev-2: Tests missed at the first commit (0ea746e8d): test_otd_write_once.py, test/host/test_override_reply.cpp, test_otd_pm_chain_tsp.py, test_sat_no_return_startup.py and test_sat_lowload_contract.py also use the OT-Direct code. Found on 2026-12-25 in the round for TASK-3775. The repairs go into the commit of TASK-3774 at the rebase.

From now on the round for a change in OTDirect.ino holds every test file that uses its code: `git grep -lE "OTDirect\.ino|OTD_INO|test_otd_" -- "tests/*.py" "test/host/*.py"` (only names that begin with test_), plus tests/test_sat_max_tset.py and tests/test_hostcc.py. The list of today is OTGW-field-data/_evidence/task-3775-3776/otd_round_files.txt.

PM=25 on OT-Direct (The Boss, 2026-12-25 06:50): a status (MsgID 0) of 3 s old goes before PM=, by the rule Robert chose. The old test limit of 1150 ms for PM=25 was our own reading of the 1.15 s in the OpenTherm specification, which is the time between any two frames. The test now checks the order: PM=25 has the very next turn, or exactly one status goes before it. Written, not run yet.

Known exception, accepted by Robert (2026-12-25, interactive, relayed by The Boss at 07:40): "Accepteren (Recommended)". The case: the gateway is the master, its command queue is never empty, the boiler knows every ID, and one answer of MsgID 25 (boiler water temperature) is lost. The time between two valid values of MsgID 25 is then 88 s, above SAT's limit of 60 s. Without the priority for a status older than 3 s it would be 66 s. Without a queue that is always full it is 41 s at the longest. These figures come from the host test, not from a gateway. ADR-378 names the case under Consequences.

Robert, interactive in the coordinator session, 2026-12-25 00:54, on the boiler status (message 0) and ADR-378: "A: voorrang na 3 seconden (Recommended)". The status is sent at most every 3 s, or 4 s when commands are waiting.

2026-12-25 11:30, otgw-dev-2: Rebased on dev b9da4d2f2 (beta.883), local on lane/otd-land-3773-3776, not on dev, not built and not run on a gateway: TASK-3773 023018c82 (beta.896), TASK-3774 34e799b94 (beta.897), TASK-3775 ab0f59674 (beta.898), TASK-3776 05d0aac49 (beta.899). Approved by otgw-architect by reading, 2026-12-25 10:05. Host tests on 05d0aac49: 210 files, 209 green, 1 red: tests/test_sat_min_start_setpoint_3269.py, 2 of its 41 tests. The same two are red on dev; that test is behind the firmware (notes of TASK-3269, 11:29). Evidence: OTGW-field-data/_evidence/task-3775-3776/wide/result_05d0aac49.txt.

2026-12-26 otgw-docs, evidence opened and read. On dev in d7d928d20, no tick. Pace on an OTGW32, beta.923: master mode without a boiler, 600 s, 577 messages, longest time between two 1063 ms, none above 1150 ms; loopback with SIMULATED answers 1.00 message per second. The old pace was measured on another unit: 3.88 per second. In the host simulation of 10 minutes the number of sends goes from 60000 to 600. The task stays open until a field signal of a public beta. Evidence: OTGW-field-data/_builds/2.0.0-beta.923+6454054.md, line of 00:46.

Consequence of the slower pace: a queue of twelve commands takes up to 24 s to go out, it was about 3 s. Until beta.932 and beta.933 land, a refused TT=, TC=, BS= or TP= is still answered as done.

The push hook warned that tests still use the removed name otMinIntervalMs. Those are stand-in variables, so that the same test can run on old code; the four files named passed in the landing round of otgw-dev-2.

Bench by otgw-bench-unit2, 2026-12-26 22:57 to 23:23, on an OTGW32 without PSRAM with RC3 (2.0.0-beta.999+e3f3b88, app sha256 4855f2996424bd0c4e3da9ab569819577101e5f3ee5cf171a91ab0450400db1c; app only, the web files were of beta.803), SAT off, no boiler, no thermostat, one run. For criterion 4, the side after the change: the stored interval of 100 became 1000 at the update. Master mode without a boiler, 4 minutes: 0.97 messages per second, median 1041 ms, longest 1055 ms, 0 of 229 above 1150 ms (beta.895: 0.89 per second, longest 1151 ms). Loopback, 8 minutes: 1.00 per second, longest 1042 ms (beta.895: 3.88 per second); longest wait MsgID 0 3.0 s, 25 15.1 s, 17 and 28 23.1 s, 18 44.2 s, within the table of ADR-378 plus 15 percent. The times are those of the log lines. Evidence: ledger of 2.0.0-beta.999+e3f3b88 (23:24 and 23:25), OTGW-field-data/bench-unit2/rc3. Output read by otgw-docs, no tick.

Criterion 4, ticked on the word of the coordinator (2026-12-26, 23:57). otgw-docs ran the pace tool (_bench_tools/ot_pace.py) again on the two raw logs. Same OTGW32, no boiler, no thermostat, SAT off; before = beta.895 with MI=100 (2026-12-25), after = RC3, beta.999 with 1000 (2026-12-26).
Messages per second: loopback with simulated answers 3.88 before, 1.00 after; master mode without a boiler 0.89 before, 0.97 after.
Longest time between two messages: master mode 1151 ms before (1 of 534 above 1150 ms), 1055 ms after (0 of 229); loopback 861 ms before, 1042 ms after (0 of 476 above 1150 ms).
Longest wait per MsgID in loopback, before and after: MsgID 0 0.9 and 3.0 s; 25 10.2 and 15.1 s; 17 and 28 10.2 and 23.1 s; 18 10.2 and 44.2 s; the 60 s group 10.2 and 84.5 to 87.5 s. These agree with the calculated longest times in ADR-378 for the first 20 minutes (3, 15, 22 to 23, 44 and 85 s). The 30 s of MsgID 18 in that ADR is the interval, not the longest wait.
Limits: 10 minutes before, 4 and 8 minutes after, one run each; the slow group (600 s) was seen only once, so its age is not shown; the times are those of the log lines, not of the wire; no real boiler, and no load of web pages or file writes.
Evidence: OTGW-field-data/bench-unit2/3773 (telnet_895.local.log, eval.out) and bench-unit2/rc3 (telnet_rc3.local.log, windows.json).

Criteria 3 and 5, ticked on the word of the coordinator (2026-12-27, 00:00), checked by otgw-docs on dev 91294c052.
Criterion 3: Robert, 2026-12-23, interactive, 18:56: "1. Ja, je moet default naar 1000. Een gebruiker die zelf MI=100 had gedaan, moet dat opnieuw instellen." The code follows it (settingStuff.ino, block otd-msginterval-migrate): a stored 100 becomes 1000 once, every other value stays, and a 100 that is set afterwards stays. tests/test_otd_msginterval_migration_3774.py: 4 tests OK; on the code from before the change 3 of the 4 fail (_evidence/task-3773-3774/redgreen_0010/result.txt). On an OTGW32 the stored 100 became 1000 at the update to RC3 (ledger of beta.999, line of 23:25).
Criterion 5: the pace and the new default are in the settings help (settingsHelp.h, and the four translations in i18n), the manual (chapter 11, en and nl), docs/BREAKING_CHANGES.md and docs/api/MQTT.md. The release notes of beta.934 and beta.999 describe the pace.

Criterion 2 stays open. What is shown on dev 91294c052: tests/test_otd_slow_sending_3774.py, 14 tests OK, with the scheduler of the firmware and the intervals of ADR-378; on the code from before the change it fails. Without a delay in the loop the longest time between two messages is 1000 ms (1010 ms when every check comes 3 ms late). A changed status bit goes out within 2.0 s with ten commands waiting; the test itself changes the hot water bit, and otgw-docs ran it also with the heating and the cooling bit, with the same result.
What does not fit the words "never more than 1150 ms": with a made-up loop delay of 140 ms the same test prints 1155 ms, and there it has no limit on it. And with a full queue a changed bit waits for one command first, so "at once" is the next turn of the table. On an OTGW32 the longest time was 1055 ms (criterion 4). Whether that is enough, or the text changes, is a decision of Robert.

Robert, interactive in the coordinator session, 2026-12-27, 08:57, asked which criterion texts may follow what the code does: "3774: 1155 ms". The option said: at most 1150 ms between messages becomes 1155 ms with a delayed loop. Old text of #2: "Host test on the real scheduler shows the intervals of section 3 and never more than 1150 ms between two frames; a change of the CH, DHW or cooling bit is sent at once" Not ticked yet, for two reasons. The test prints the 1155 ms (loop delay of 140 ms) but has no limit on it. And the choice was only about the time between two messages: with a full queue a changed bit waits for one command first and went out within 2.0 s, while the text still says "at once".

Robert, interactive in the coordinator session, 2026-12-27, 09:03, to the question whether the text "at once" may change, because with a full queue one command goes first (measured within 2.0 s): "Ja, binnen 2 s (Recommended)". Old text of #2: "Host test on the real scheduler shows the intervals of section 3 and never more than 1150 ms between two frames, or 1155 ms when the loop is delayed; a change of the CH, DHW or cooling bit is sent at once" Still not ticked: the test has no limit yet on the 1155 ms with a delayed loop.

2026-12-27 otgw-docs: #2 ticked with the text approved by Robert. The limits are in the test on dev, fe8f5585c (tests/test_otd_slow_sending_3774.py, the real scheduler of OTDirect.ino, 14 tests OK): at most 1150 ms between two messages, 1155 ms with a loop delay of at most 140 ms (measured 1155), and a changed CH, DHW or cooling bit within 2000 ms with a full queue (measured 2000 for all three). Red on three wrong versions: 10 ms longer between messages (1160 ms), a changed bit that waits its turn, and only the cooling bit that waits. Output read: OTGW-field-data/_evidence/task-3774-limit/red.out. A computer test with a made-up boiler and a made-up delay; the bench is under criterion 4.

2026-12-27 otgw-docs: In Review on the word of the coordinator (09:25). All criteria are ticked and the change is public since beta.934. Missing for Done: a signal from the field that is read back.
<!-- SECTION:NOTES:END -->
