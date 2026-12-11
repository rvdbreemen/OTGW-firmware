---
id: TASK-3036
title: >-
  SAT: hand control back to the thermostat when the boiler answers ID25 (flow)
  Data-Invalid
status: In Progress
assignee:
  - otgw-dev
created_date: '2026-11-22T16:43:00Z'
updated_date: '2026-12-11T06:37:29Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1144000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: entry 471 in the private SAT register (Sergeant D, Q-470a answer 1: an ID25 Data-Invalid stops SAT and hands back to the thermostat; 'a flow-sensor fault stops the boiler anyway'; #dev-sat-mqtt message 1574102255043477646); amends entry 470. Cite the entry by number. No code until the token budget hold ends (Wed 25 Nov).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real code: red with a Data-Invalid ID25 reply on the old code, green on the fix
- [ ] #2 Bench on .63 with the SAT simulator
- [x] #3 Blocked until Sergeant D answers Q-471a: entry 471 replaces entries 218/241 (today flow Data-Invalid / 60 s stale = flow missing: PWM idle, continuous setpoint, SAT keeps control; SATcontrol.ino:3045-3052, :3105-3109) and the 60 s timeout is confirmed; the answer is recorded as an entry before coding
- [ ] #4 An ID25 (flow) Data-Invalid answer, or a flow stale for more than 60 s (entry 241's limit), stops SAT and hands control back to the thermostat (entry 472), with a narrate line and an MQTT status; this replaces the keep-control flow-missing behaviour of entries 218/241 (SATcontrol.ino:3045-3052, :3105-3109)
- [ ] #5 When a valid flow returns, SAT re-enters through its normal start path (our interpretation, marked as such in the code comment and the ADR; Sergeant D did not decide it)
- [ ] #6 Entries 471 and 472 are cited in the code comment, the task and the commit; an ADR via adr-kit that supersedes the flow-missing part tied to entries 218/241
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-22 (coordinator): BLOCKED on Q-471a. Entry 471 conflicts with entries 218/241: today a flow Data-Invalid or a flow stale for 60 s counts as 'flow missing': PWM idle, continuous setpoint, SAT keeps control (SATcontrol.ino:3045-3052, satGetFlowTemp :3105-3109). So this task changes the flow-missing behaviour; it is not a new rule. Sergeant D must confirm that 471 replaces 218/241, and the 60 s timeout, before any code.

2026-11-22 UNBLOCKED: Sergeant D answered Q-471a 'A' (#dev-sat-mqtt 1574105562562429060), entry 472 (private register): an ID25 Data-Invalid answer or a flow stale for more than 60 s stops SAT and the thermostat takes over; the 60 s limit of entry 241 stays; this replaces the keep-control part of entries 218/241. Release 2.0.0. OPEN, our interpretation (not decided by Sergeant D): when a valid flow returns, SAT re-enters through its normal start path.

2026-11-22 BRANCH RULE (Robert, #dev-sat-mqtt 1574113439813603421: 'this is a separate branch for now'): all code for the ID25/flame principle (TASK-3036, the TASK-3037 per-rule host tests and doc follow-ups, and the Q-466a change once Sergeant D decides) goes on ONE branch off origin/dev, sat/id25-principle, not on dev. Keep it rebased on origin/dev, bumps per the usual rule. Merging it into dev needs Robert's explicit yes (hard stop). Docs-only task notes and docs/sat/sat-msgid-inventory.md stay on dev. Code after Wednesday's reset.

2026-11-25 ID COLLISION WARNING: the id TASK-3038 names two different task files. One is 'docs MQTT.md republish section wrongly says SAT topics are not...' (Done on origin/dev); the other is the id25 solar-gain task 'SAT entry 473 on sat/id25-principle: solar gain on the flame duty instead of ID17 and the no-return path' (referenced by commit 5247c37fc on branch sat/id25-principle and by the uncommitted task-3038 file in wt-d3-id25, with the bench-tester's AC4 note). Check the file title before editing either; renumbering is routed to otgw-docs with the 29 duplicate-id groups. Same lane also carries the ADR-296 number clash (renumber on next touch). Lane backed up as OTGW-worktree-leftovers/d3-bundles/id25.bundle (+ id25.uncommitted-unstaged.patch).

2026-11-25 Robert decided for the id25 lane (sat/id25-principle), option B, relayed by the coordinator: merge into dev only after a real-boiler check (an indigo field run, or a redo of test A2 with the flame off); the lane stays as bundled (OTGW-worktree-leftovers/d3-bundles/id25.bundle) until then. Before that lane's files are ever committed to dev: (1) the lane's task file TASK-3038 (solar gain) gets a new number, because the duplicate-id pre-commit check (scripts/check_backlog_task_ids.py) blocks a commit that stages a file of a duplicate-id group; (2) its ADR-296 (SAT boiler feedback, ID0) is renumbered to ADR-298 (file name, id, heading, README entry; bin/adr-index regenerates the index) because ADR-296 is the PWM ON clock on dev and ADR-297 is taken; its Enforcement block still has the template placeholder: fix it in the same renumber commit. Owner: otgw-dev, at the lane's next touch.

2026-12-07 00:15 otgw-architect: Robert, interactive 2026-12-06 23:58 (option label picked in the question dialog, relayed verbatim by the coordinator at 00:03 from its log; no DM id), verbatim: 'A: echte-ketelcheck eerst (Aanbevolen)'. A check on a real boiler comes first, before the change goes further.

2026-12-07 20:5x (otgw-dev), register check (register c6f19e2, read now): entry 471 point 2 and entry 472 (Q-471a = A, Sergeant D 2026-11-22 16:53 UTC, https://discord.com/channels/812969634638725140/1105556725714649128/1574105562562429060): ID25 invalid or older than 60 s (limit of entry 241) -> SAT stops its control and the thermostat takes over; replaces the 'keep control' consequence of entries 218 and 241. Return after a valid flow = OUR INTERPRETATION (normal start path; entry 472 'to confirm when built'). Entry 473 is derived by the coordinator for branch sat/id25-principle only, not a Sergeant D answer. No ADR on dev covers the hand-back (grep docs/adr for ID25: only ADR-199/203/207/208/235 mention it for other rules): AC6 stays open; a Proposed ADR via adr-kit can be written, acceptance is Robert's. PLAN (no src change before the coordinator OK): model on the existing hand-backs: satOtLinkStep() (SATcontrol.ino:4357-4430, 30 s no boiler reply -> satDisable(persistPid) = CS=0, CH=1, MM=T, narration 'OpenTherm lost: boiler handed back', state.sat.bOtLinkLost, resume on the first fresh frame) and the outside-missing step (TASK-1390, state.sat.bOutsideTempMissing, :4437ff). New step satFlowMissingStep() next to them: counts continuous time with satFlowFeedClass() not fresh (SATcontrol.ino:3062-3068, SAT_FLOW_VALID_MS 60 s); at 60 s one satDisable(persistPid) + narrate line + MQTT status flag (state.sat.bFlowMissing); while set SAT sends nothing; the first fresh flow resumes through the normal start path (AC5, marked as our interpretation in the comment and the ADR). Not in simulation (satGetFlowTemp() uses fSimFlowTemp). Replaces the keep-control readers of satGetFlowTemp()<=0 (SATcontrol.ino:1702, :1752: PWM idle / no send); check every reader of the 0.0 'missing' value (1042, 1272, 1285, 1483, 1691, 1809, 1903, 2520, 2573) for dead branches. Host test (real code, red old / green fix): Data-Invalid ID25 reply held 60 s -> hand-back sent once, nothing sent after, valid flow resumes; a single lost reply (<60 s) does not hand back; simulation never hands back. Coordinator hold: no src until OK.
2026-12-07 otgw-architect: ADR-333 written as Proposed via adr-kit (AC6 ADR part). No ADR recorded the entry-218/241 keep-control rule (it lived in code SATcontrol.ino:3055-3070, :1702-1703, :1752 at b33b8f5a4, the spec and the register), so ADR-333 replaces that rule rather than superseding an ADR. Decision: flow not fresh per satFlowFeedClass() (Data-Invalid, Unknown-DataID, >60 s) -> hand-back once via the outside-temperature pause mechanism (satDisable() with SAT still enabled, quiet, flag flow_temp_missing, MQTT sat/flow_temp_missing, narrate on entry and resume); resume through the ADR-305 start = OUR INTERPRETATION (entry 472 open), marked in the ADR. Open: OQ1 resume (Sergeant D), OQ2 board without a thermostat on the bus (ADR-294 frost guard covers only SAT off), OQ3 Robert's acceptance. Related both ways to ADR-305 and ADR-294. AC6 not ticked: code comment and commit citation still with the implementer.

2026-12-07 21:5x otgw-architect: ADR-333 gets OQ4 (never-received ID25 at boot) and OQ5 (PM=25 during a flow hand-back). Finding on the built gate at wt-sat 9e4607ab5: the flow gate returns inside satRestartStep() (SATcontrol.ino:4571, function :4495-4596) and satPm25PollStep() runs only after it (:8479, :8483) and only with bActive (:2020); boot grace is 120 s (:4559-4560) while PM=25 can fire from 300 s (SATpm25Poll.h:29). A PIC board whose thermostat never reads ID25 (entry 276) is therefore handed back and never resumes. Not ready to accept; do not bench or push the gate until OQ4/OQ5 are settled.

2026-12-07 22:2x otgw-architect: second read of dev's fix 93f0a4080: correct (PM=25 is a read only, no CS/CH/MM, bActive only read; PIC uses an alternative slot, no added frame; OT-Direct reads ID25 from its own schedule, SAT-independent). Risk added to ADR-333: hand-back flapping on a PIC board with a sparse ID25 source; advice: count or narrate each hand-back. ADR-333 OQ4 advice now (d) 360 s; Q-HANDBACK1 (OQ5) and Q-HANDBACK2 (OQ4) FINAL at BlueFlame after otgw-docs' second read (docs reproduced: 12 OK on 93f0a4080, 5 red on 9e4607ab5). Note: dev's commit message labels the 360 s grace as OQ5; it is OQ4.

2026-12-09 06:1x otgw-architect: ADR-333 gets OQ6 (fault vs flow hand-back priority, pending register entry 606 and Q-FAULTSTOP3, TASK-3328); OQ3 now waits on OQ6 too. ADR stays Proposed.

2026-12-09 06:2x otgw-architect: ADR-333 OQ2 decided by Robert 'B' (DM 1580089705993605211, 05:12:22 UTC); worked out as ADR-334 (Proposed, amends ADR-294): frost guard owner = SAT enabled and not handed back (bOutsideTempMissing / bFlowTempMissing). Host test plan in ADR-334 Verification. Register entry for Robert's B still to be written (docs).

2026-12-09 06:2x otgw-architect: ADR-334 OQ4 (release 2.0.0 or 2.1.0, advice 2.0.0) added; Robert's B = register entry 608. No implementation task for ADR-334 exists yet (TASK-3021 is Done).

2026-12-10 otgw-architect: correction. Q-HANDBACK1, Q-HANDBACK2 and Q-FAULTSTOP3 (ADR-333 OQ4, OQ5, OQ6) were drafted but never posted to Sergeant D (BlueFlame's REST scan of #dev-sat-mqtt back to 2026-11-28, relayed by the coordinator 08:00). ADR-333 is corrected; its four Sergeant D questions (OQ1, OQ4, OQ5, OQ6) are still to be asked, and ADR-333 stays Proposed until they are answered.

2026-12-10 otgw-architect: ADR-333 Q-START1 wording corrected. Q-START1 was posted 2026-12-07 (Discord 1579570026107641867, question 2 of 3); his 'my answer is C' (1579608903195431033) and 'my answer is A' (1579609158498525185) carry no question id (entry 605), so the answer is not unambiguous. BlueFlame re-asks it as Q-START1b. ADR-333 stays Proposed.

2026-12-10 10:3x otgw-architect: ADR-333 (still Proposed) updated with register entries 620 (360 s boot grace), 621 (PM=25 during the hand-back), 623 (no flow hand-back while the boiler fault bit is set; release open) and 624 (resume in the mode SAT had). Its title now says 'resumes in the mode it had before' (file renamed). New ADR-338 (Proposed, amends ADR-305): an outside-temperature or flow hand-back from PWM pauses PWM as a heating-off does (ADR-323) and resumes after the off time. Gap against lane/sat-close f8427bcb0: the flow resume sets _sat_bootTakeover (normal start, :4585) after satDisable() set mode OFF and reset PWM (opposite of entry 624); the flow hand-back in satRestartStep() (:8488, branch :4566-4580) runs before the fault check (:8662) (opposite of entry 623). 360 s grace (:3078) and the PM=25 gate (:2022, :4579) already match entries 620 and 621. Not pushed: waits for the register entries on origin.

2026-12-10 10:2x otgw-architect: follow-up on the ADR drafts. ADR-333 OQ8 now lists all six fault-stop gaps of entry 623 (a-f, incl. the CS keepalive and the frost guard of entry 608/ADR-334 in a fault). ADR-338 OQ6: a resume into a paused PWM OFF phase cuts a flame the thermostat still burns; entry 426 may say otherwise; open for Sergeant D. Sequencing: do not ship the 'no flow hand-back while the fault bit is set' check before the TASK-3328 fault stop exists: on origin/dev the fault block sends nothing (SATcontrol.ino:8618-8624), so fault plus stale flow would leave the boiler on SAT's last CS and CH with no hand-back and no stop.

2026-12-10 10:3x otgw-architect: ADR-338 now holds two question drafts for BlueFlame (coordinator 10:25): OQ6 (a resume into a paused PWM OFF phase cuts a flame the thermostat lit; entry 426) and OQ4 (a gateway restart during a hand-back from PWM). Each has A/B, a consequence per option and our recommendation (A for both). The coordinator decides the order after the release answers.

2026-12-10 10:3x otgw-architect: ADR-338 Context on SAT 5.1.0 (9c2fad9) rewritten after the second read by otgw-poc-dev (confirmed): release only after a 600 s hold (const.py:33, fail_safe.py:54-57) for boiler, outside, rooms or inside temperature; suspend() only on the first release call (heating_control.py:257-259) and PWM stays enabled (pwm.py:132-144); what the release sends depends on the coordinator (serial CS=0 MM=-, MQTT OpenTherm CS=0 MM=T, base class heating off); resume follows the off time and cycles-per-hour limit (pwm.py:215-236). A missing flow has no hold or release in 5.1.0 (pwm.py:193-199 sets IDLE): no counterpart to entry 624, no match claimed.

2026-12-10 12:3x otgw-architect: ADR-338 OQ1 (scope) resolved by entry 626 (Q-HANDBACK4 = A, both hand-backs; question 1580521524883099792, answer 1580545727308890244 reply-linked, read back over Discord REST). OQ3 (release of 622/624/626) asked as Q-REL1 (1580545799241207882); a reply followed without a reply link (1580545901640810570), not in the register, OQ3 stays open. OQ5 now waits on OQ3 and OQ6. Entry number 626 as announced by the coordinator; check it in the register before the push. ADR-338 stays Proposed.

2026-12-10 12:3x otgw-architect: ADR-338 and ADR-333 Consequences get an Ordering block: a boiler fault is evaluated before the flow hand-back; TASK-3328 (fault stop) lands first or in the same build with an explicit fault-first check (coordinator sequencing 12:32). Lines opened: loop satRestartStep() :8444 / fault check :8618 on origin/dev 034f45d48 (SATcontrol.ino identical to 19ca0c318); :8488 / :8662 on lane/sat-close f8427bcb0; no hand-back branch reads the fault bit (outside :4529-4535, flow :4566-4580). Scoped to the flow hand-back: entry 623 gap (a) leaves the order against the outside-temperature and OT-loss hand-backs open, so 'before any hand-back' is not written.

lane otgw-dev started 2026-12-11, worktree wt-otgw-dev

2026-12-11 otgw-architect: ADR-333 and ADR-338 refreshed before Robert's acceptance, meaning unchanged (the fault stop is built, entries 627 and 628 recorded, OQ8 and Q-FAULTORDER2 deferred to TASK-3386). For this task: AC5 ('normal start path') is stale against entry 624 and ADR-338 (resume in the mode SAT had, PWM if it was in PWM); lane/sat-close f8427bcb0 also lacks the fault test in the flow gate that dev's outside-temperature gate has (SATcontrol.ino:4561, entries 623 and 629). AC edit to be done by the task owner or otgw-docs.

2026-12-11 otgw-docs, on the coordinator's order. Robert's DM answers, all verbatim 'A' in DM channel 1570160296146899116, relayed by the coordinator: (1) ADR-333, DM reply 1580815844823531613: accept now after the architect's text update; TASK-3036 builds against the fixed text. (2) ADR-338, DM reply 1580814774982156431: ask the open question OQ6 first (register id Q-HANDBACK5, through BlueFlame), then update the text, accept, and create an implementation task for the 2.0.0 outside-temperature part beside TASK-3036. What each gates: ADR-333 is still Proposed in docs/adr on origin/dev; the architect does the four gates with signer Robert, nothing is Accepted by otgw-docs. ADR-338 acceptance waits for Robert's OQ6 answer by way of Sergeant D (Q-HANDBACK5, queued until BlueFlame posts it). No code claim in this note; no AC ticked.

Correction of the note just above (otgw-docs, same day): the OQ6 answer that ADR-338 acceptance waits for is Sergeant D's (the question goes to him through BlueFlame as Q-HANDBACK5), not Robert's; Robert's part is the DM answer A that chose this order.
<!-- SECTION:NOTES:END -->
