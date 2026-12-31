---
id: TASK-3986
title: >-
  GitHub #757 (dafik): external controller must periodically confirm SAT control
  (like PIC CS-expiry)
status: In Progress
assignee:
  - '@claude-architect'
created_date: '2026-12-30T21:59:00Z'
updated_date: '2026-12-31T11:09:00Z'
labels:
  - sat
dependencies: []
field_updated_at:
  status: '2026-12-31T06:48:38.343Z'
  assignee: '2026-12-31T06:48:38.343Z'
  content: '2026-12-31T07:29:54.744Z'
workflow_history:
  - at: '2026-12-31T06:48:38Z'
    from: To Do
    status: In Progress
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From GitHub issue #757 (dafik), via OMP-Coordinator 2026-12-30. Request: an external controller (e.g. Home Assistant) that drives SAT must confirm periodically that it is still in control, like the PIC CS-expiry. Timeout configurable, default off. If the confirmation stops, SAT gives control back to the thermostat and reports why; after that SAT needs an explicit re-enable. Only fresh confirmations count. Code references: SATcontrol.ino:769-790 and MQTT:9126-9159. No implementation now. SAT behaviour needs Sergeant D and a new ADR if Robert takes this up.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Not implemented: decision pending (needs-maintainer-ok); if taken up, Sergeant D decision + new ADR first.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 06:45 correction of the line reference (Claude-docs handoff): 'MQTT:9126-9159' is SATcontrol.ino:9126-9159 on tag v2.0.1 (MQTTstuff.ino has 4875 lines). On dev satMqttFallbackStep() is at src/OTGW-firmware/SATcontrol.ino:9155-9185 and the PIC repeat at :785-801.

2026-12-31, Claude-architect: design phase started on the assignment of OMP-Coordinator (06:35Z). Result: ADR-439 (Proposed) on lane/claude-3986. No code. AC #1 is open.

What ADR-439 proposes: setting SATconfirmtimeout in minutes, 0 = off = default; confirmation only through POST /api/v2/sat/confirm or MQTT set/<node>/sat/confirm; a retained message does not count; without a fresh confirmation SAT is switched off like by the user, with a stored reason, and only a new switch-on brings it back.

Open before building: Robert (take it up, which release), Sergeant D (behaviour after a gateway restart; is the stop equal to a switch-off by the user, also in a boiler fault). Evidence for the ADR: strict lint of ADR-439 0 FAIL, adr-index --check rc 0, governance lint 0 fail 0 warn over 409 ADRs, 21 governance tests OK. Nothing built or run on a gateway.

2026-12-31 06:50 ADR-439 Proposed landed on dev (9b901b843, lane/claude-3986 9f6ad9d9c). Q35 goes to Robert; the task stays open (design; implementation only after Robert's Q35 + Sergeant D Q36/Q37).

2026-12-31 08:06 otgw-architect: ADR-439 revised, still Proposed, after the second reading by Claude-docs (six points, each checked against SATcontrol.ino and MQTTstuff.ino on 8a466ed75). New in the text: the frost guard works while SAT waits for the first confirmation (own flag); a boiler fault wins over the wait (ADR-344); TC= waits for the first confirmation; no second hand-back after the wait; the rule does not apply to a SATmqttfallback takeover with SATenabled off; a retained sat/climate_target is refused while SAT is off. Question 2 now says that option A adds a hand-back that entry 129 does not have today. Reading only: nothing built, no code changed. AC1 stays open until the questions are answered.

2026-12-31 07:08 ADR-439 revised after a second reading (6 points: frost guard own flag Must+test; boiler fault wins CS=10 CH=0; TC= waits; no second hand-back; SATmqttfallback rule; retained climate_target refused; open question 2 names an extra hand-back vs entry 129). Still Proposed. Correction to the 06:50 note: 'Sergeant D Q36/Q37' should be open questions 2 and 3 of ADR-439 (Q36/Q37 are dashboard questions). Q35 Robert; ADR questions 2/3 go to Sergeant D after his yes.

2026-12-31 08:14 otgw-architect: Robert answered question 1 of ADR-439 with option A (take it up after the open work of 2.0.3, feature window 2.1.x; direct message 07:08 UTC, matched by the coordinator). ADR-439 stays Proposed. Added after a remark of Claude-docs: SAT keeps reading the flow temperature (PM=25) while it waits for the first confirmation; read in code, satPm25PollStep() needs the flag of the wait in its own check too. Open: questions 2 and 3 for Sergeant D. Nothing built.

2026-12-31 07:15 ADR-439 r3 landed (7401071de): Sergeant D answered A to question 1 (keep reading the flow temperature during the wait; PM=25 is a read, not a heating command), register entry 723 (OTGW-sat-decisions 9a316de). Question 2 sent (1588092907699839037); question 3 open. ADR stays Proposed.

2026-12-31 07:16 Sergeant D answered both ADR-439 questions A: (1) after a restart SAT hands control back and waits for the first confirmation; (2) confirmation timeout stops SAT like a user switch-off, also during an active boiler fault; the fault stop CS=10/CH=0 stays; only explicit re-enable brings SAT back. Register entries 723+724 (OTGW-sat-decisions 492ca71).

2026-12-31 08:25 otgw-architect: open question 2 of ADR-439 is answered by Sergeant D (A: hand back and wait after a restart, entry 724). Question 3 is answered in part: the stop equals a switch-off by the user. Not settled: the sent text also said that the fault stop CS=10/CH=0 goes on after the stop, but the firmware ends it at a switch-off (satDisable() sends CS=0, CH=1, MM=T; SATcontrol.ino:9475 returns before the fault stop). A clarifying question is needed before anything is built. Correction to the note of 07:15: the question that Sergeant D answered with A was about the restart; PM=25 during the wait was not in it and is a technical choice of ours. ADR-439 stays Proposed.

2026-12-31 07:27 Sergeant D answered A to the correction question (msg 1588095888868380736 on 1588094586239320150): confirmation timeout during a boiler fault stops SAT exactly like a user switch-off today (fault stop ends, thermostat in control: CS=0, CH=1, MM=T). Register entry 725 corrects entries 723/724 (PM=25 is our technical choice, not his decision; the fault-stop sentence was our wrong wording). Old entries not rewritten.

2026-12-31 08:29 otgw-architect: Sergeant D answered the corrected question with A (message 1588095888868380736): a stop during a boiler fault equals a switch-off by the user; CS=0, CH=1, MM=T once, the fault stop ends, the thermostat is in control. All three open questions of ADR-439 are answered. Added for the build: a boiler fault must clear the mark that the wait has handed back, otherwise a stop during that fault sends no hand-back and the boiler keeps CS=10/CH=0. PM=25 during the wait is named as our own technical choice. ADR-439 stays Proposed until Robert accepts it.

2026-12-31 07:36 Q39 = A (Robert, DM 1588097659112136715): ADR-439 accepted. Implementation after 2.0.3 in 2.1.x.

2026-12-31 07:44 Robert decision (DM 1588097901618528338): TASK-3986 is the new feature 'Remote SAT control', built in a minor release (after 2.0.3, 2.1.x); refers to GitHub feature request #757. Ticket #757 is updated with the design and requester dafik is asked for feedback (BlueFlame posts the public summary). No implementation now; design Accepted; implementation in the minor release.

2026-12-31 08:23 Q39b point 1 correction to Robert via BlueFlame: SAT on + setting 0 = accepted; SAT off = 409/log; a confirmation never turns SAT on. TASK-3023 fix may go on its lane now (not in 2.0.3), land later.

2026-12-31 08:31 Q39b = A (Robert, DM 1588108104946679930, 09:16 local) on the 3 small additions; together with his yes to the tightening (1588107486295105567) and (a)(b)(c) (1588107659142500395) ADR-439 is fully agreed. Architect updates the confirm topic, sets ADR-439 Accepted; OMP-Docs lands the Accepted commit + register entry.

2026-12-31 10:14 field signal TASK-3986: requester dafik replied on #757 (comment 8250670346, 10:55 local): design fits; he uses MQTT {TopTopic}/set/{UniqueId}/sat/confirm non-retained every 30 s, timeout 2 minutes for the first test; main point: when the controller stops confirming, SAT hands back to the thermostat and stays off until explicitly enabled again; restart behaviour agreed too. Design validated by the requester; 2 min timeout valid within 2-240; 30 s confirmations allowed; after timeout off until the user enables it. BlueFlame ack 8250829904.

2026-12-31 10:55 for the comms to dafik at the beta: payload is 1; enabled=1 do not repeat yourself (it would turn SAT back on after a stop); target goes to sat/target not sat/climate_target; 2 min is the minimum, advice 15; a restart of broker/controller/network longer than the timeout -> SAT off until explicitly enabled. New ACs per step in _comms/task-3986-acs-20261231.md (Claude-architect) to be added to TASK-3986 after his message.

2026-12-31 11:08 Claude-dev-2 step 1 on lane/claude-3986-code @ 23ceb58f5 (SATconfirm.h pure decision, 13/13; not called yet; 7 wrong rules red; 2 min/30 s test case). Step 1 done, step 2 follows; not landed before 2.0.3. ACs from architect pending.
<!-- SECTION:NOTES:END -->
