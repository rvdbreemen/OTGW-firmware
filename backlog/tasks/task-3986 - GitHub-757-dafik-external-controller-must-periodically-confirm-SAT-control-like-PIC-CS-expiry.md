---
id: TASK-3986
title: >-
  GitHub #757 (dafik): external controller must periodically confirm SAT control
  (like PIC CS-expiry)
status: In Review
assignee:
  - '@claude-architect'
created_date: '2026-12-30T21:59:00Z'
updated_date: '2027-01-02T21:54:38Z'
field_updated_at:
  status: '2027-01-02T21:04:36.097Z'
  assignee: '2026-12-31T06:48:38.343Z'
  content: '2027-01-02T21:54:38.766Z'
labels:
  - sat
dependencies: []
workflow_history:
  - at: '2026-12-31T06:48:38Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T23:10:09Z'
    checked: {ac: [19, 20]}
  - at: '2027-01-02T21:04:16Z'
    checked: {ac: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18]}
  - at: '2027-01-02T21:04:36Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From GitHub issue #757 (dafik), via OMP-Coordinator 2026-12-30. Request: an external controller (e.g. Home Assistant) that drives SAT must confirm periodically that it is still in control, like the PIC CS-expiry. Timeout configurable, default off. If the confirmation stops, SAT gives control back to the thermostat and reports why; after that SAT needs an explicit re-enable. Only fresh confirmations count. Code references: SATcontrol.ino:769-790 and MQTT:9126-9159. No implementation now. SAT behaviour needs Sergeant D and a new ADR if Robert takes this up.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Setting: SATconfirmtimeout is 0 by default, a value of 1 is stored as 2, above 240 as 240, a negative value as 0, a settings file without the key gives 0, and the value survives a restart (point 1).
- [x] #2 Setting 0 changes nothing else: the commands on the bus and the existing MQTT topics are the same as in the baseline of step 0, with and without confirmations, a retained enabled included. The only difference is the two new topics of criterion 15: sat/confirm_state is off and sat/stop_reason is none.
- [x] #3 Confirmation over REST: POST /api/v2/sat/confirm without a body starts a new period; 401 without the password when one is set, 405 on GET; with SAT on and the setting 0 it is accepted and the answer says that the timeout is off (points 3, 6, 8).
- [x] #4 Confirmation over MQTT: {TopTopic}/set/{UniqueId}/sat/confirm with payload 1, not retained, starts a new period; no other message does, such as a target, a repeated enabled or a room temperature (points 3, 4).
- [x] #5 A retained confirmation is refused and logged, and does not start a new period (point 5).
- [x] #6 With SAT off a confirmation never switches SAT on: REST answers 409 with the reason, MQTT logs one line; during a SATmqttfallback takeover REST answers 409 too (points 8, 10).
- [x] #7 Stop: with a timeout of 2 minutes and a confirmation every 30 s SAT stays on; when they stop, SAT hands back exactly once (CS=0, CH=1, MM=T) at the first pass after the period, SATenabled is stored as off and the reason as confirmation_missing (points 9, 12).
- [x] #8 Stop during another state: no second hand-back when SAT had already handed back for OpenTherm, the outside temperature, the flow temperature or the wait; a stop during a boiler fault equals a switch-off by the user, with no CS=10 after it (point 12).
- [x] #9 SAT stays off after a stop, also after a restart, an MQTT reconnect, a retained enabled = 1 and with SATmqttfallback on; a live enabled = 1, the web page or REST switches it on, clears the reason and starts a full period (points 14, 15).
- [x] #10 After a stop a retained sat/climate_target is refused and logged, a live one goes to the thermostat as TT= as today, and a target on sat/target sends nothing to the bus (point 13).
- [x] #11 Restart with SAT on: 60 silent seconds, then one hand-back and no CS= or TC= from SAT until the first confirmation; a confirmation within the 60 seconds prevents the hand-back; without one the stop comes one full period after the start of the gateway (points 9, 11).
- [x] #12 During the wait the frost guard works, a boiler fault gets its fault stop and one new hand-back afterwards, and the flow temperature is still read (point 11).
- [x] #13 SAT that was off at the start and is switched on later gets a full period and no wait (points 9, 11).
- [x] #14 The timeout cannot be set over MQTT: there is no such command and no Home Assistant entity that sets it (point 15).
- [x] #15 Status: REST gives confirm_timeout_min, confirm_state, confirm_remaining_s and stop_reason; after a stop by this rule confirm_state is expired and stays so after a restart until SAT is switched on, and after another switch-off it is inactive; MQTT publishes sat/confirm_state and sat/stop_reason retained; Home Assistant shows a problem sensor for expired; openapi.yaml and MQTT.md describe them (points 16, 17).
- [x] #16 Web page: the setting, the reason of the stop, a button to switch SAT on and the warning without a thermostat are there, in all language packs, with screenshots (points 18, 20).
- [x] #17 Manual: minimum 2 and advised 15 minutes, and that a restart of the broker, controller or network longer than the timeout switches SAT off; the payload is 1 and not retained; the controller must not repeat enabled = 1 by itself; targets go to sat/target and not to sat/climate_target (points 2, 13, 15).
- [x] #18 Image size and static RAM of the whole change are measured against the baseline and stay within the limits that apply then: the app is 3008 B larger and the static RAM 72 B more. The steps 4, 6 and 7 are not measured apart.
- [x] #19 Bench on both boards in SAT simulation (.63 with the PIC, .76 with OT-Direct): at the stop after 2 minutes the telnet trace shows CS=0, CH=1 and MM=T once and no SAT command after it, REST and MQTT show the right state and reason, and SAT stays off after a late confirmation and after a restart. When Robert allows GW=L on .76, the same stop is also done there in loopback without simulation, and the log shows the one real hand-back. The ledger names the build with its sha256.
- [x] #20 Bench on both boards: the time from a restart of the gateway to the first accepted MQTT confirmation is measured in at least 5 restarts per board, with a confirmation every 30 s and a timeout of 2 minutes; SAT is never switched off, and the longest time is recorded.
- [ ] #21 A named public beta carries the code, and a tester with a wired thermostat stops the controller on purpose: the report or recording shows the stop in time, the reason, the thermostat in control, and SAT still off after the controller is back. The frame log of the tester shows the hand-back and after it the thermostat's own values reaching the boiler.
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

2026-12-31 13:12 Claude-dev-2 SHAs on lane/claude-3986-code (local, nothing to land before 2.0.3 is out): step 1 23ceb58f5, step 2 a0c20c0ca, step 3 32157bc01, steps 4+5 863eb7347. No build/unit done.

2026-12-31 13:22 first working slice (steps 1-5) on lane/claude-3986-code @ 863eb7347: MQTT/REST confirm + timeout stop with hand-back; tests 14+16+9 green, 11 wrong rules red, 139 existing green, evaluate 0; step 6 (wait after restart) follows; not yet for dafik; nothing to land before 2.0.3. Build slot after 2.0.3: 3986 image size + TASK-3023 two builds planned.

2026-12-31 13:47 architect review steps 2-5: AGREED with 1 repair point (timer period after long SAT on; dev-2 fixes); ACs 2,4,8,9,10 still open until tests; lane/claude-3986-code and lane/claude-3023 conflict on merge (restAPI.ino, MQTTstuff.ino) -> resolve later, nothing to land before 2.0.3.

2026-12-31 15:09 Claude-dev-2: step 6 + architect repair on lane/claude-3986-code (local): 8eafd5d85 repair 49.7 days (beta.8), f23ff846f step 6 (beta.9). Host tests: confirm 14, wait 15, stop 16, receive 16, settings 9; AC2: setting 0 gives the same commands/MQTT as before step 1 (4 runs). AC 4/8/9/10 now have a test; AC9 is a continuous run. 13 existing test files green; evaluate 127 checks 0 failed; adr-judge 0. Still running 17 existing test files; no build/unit yet. Question to architect: read step 6 diff; satRestartStep() boiler fault during the wait goes to the fault stop then a new hand-back. Step 7 choice: sat/stop_reason on MQTT gets 'none' when no reason (empty retained clears the topic); REST stays empty. Step 7 (status/MQTT/HA sensor) and step 8 (web page/manual/21 packs) next. Nothing to land before 2.0.3.

2026-12-31 15:24 noted: 'none' on MQTT stop_reason and REST stays empty agreed; architect reviews step 6; 17 existing test files still running; AC evidence (tests only) for 2,4,8,9,10; nothing to land before 2.0.3.

2026-12-31 16:41 Claude-dev-2: step 7 (1e50e042c, beta.10) and step 8 (d34bfb45f, beta.11) + 57fe48f65 (3 extra tests for step 6) on lane/claude-3986-code. Step 7 red then green (confirm_status 6, health_discovery 6, ha_sat_sim_availability 6, climate_sat_follow 29, sat_mqtt_state 33, ble_discovery 5, entity_counts 4); setting 0 equals 838061462 (8 comparisons) plus only two new topics (off and none); PM=25 wait>360 s in (wait 17); bConfirmWait goes along. Step 8: web test 3/4 red on old, 4 green; screenshots in _evidence/task-3986. Self-found test_ha_binary_device_class fixed in d34bfb45f. 4/17 existing tests green so far; 5/25 web tests done (2 Chrome start failures rerun); translations machine (second agent read, not native). No build/unit. Bench request draft _comms/bench-request-3986/REQUEST.md. Nothing to land before 2.0.3.

2026-12-31 17:13 follow-up (not blocking): a native speaker should read the 9 new texts in the 21 language packs (translations machine, second agent read). 2.0.3+76fbdcc elf stays in wt-docs-rel202/build (for the handleSAT() stack frame baseline); 2.0.3+76fbdcc used as baseline (app 2307200 B, static RAM 196116 B).

2026-12-31 17:35 repair 54885d7c3 (beta.12) on lane/claude-3986-code: manual EN/NL 'one may get lost'; satRenderHistEmpty() expired -> 'No control data: SAT is off.' (web test red on d34bfb45f, green now); screenshots after-setting-1200/-390 regenerated; evaluate 0 failed; adr-judge 0. Whole web test (4 cases) on 54885d7c3 still running; nothing to land.

2026-12-31 18:04 Claude-dev-2 interstand: architect agreed steps 1-8 (54885d7c3). Two existing tests red on d34bfb45f from step 6, both in test not firmware (SatState missing bConfirmWait; anchor text twice in SATcontrol.ino) - test repair uncommitted, running with compiler now. Green: sat_loop_integration 31, sat_max_tset 40, outside_fault_handback_3402 6, dhw_fault_quiet_handback_3807 15, flow_resume_3036 11. Web tests 25 run once, all reds Chrome DevTools endpoint never came up, rerunning. Still queued: enabled_once_3340, loop_branches, fault_characterisation_3386. No build.

2026-12-31 18:13 Robert (DM 18:53 local, 1588255586552909988): as soon as TASK-3986 is finished (code, tests, build, bench), the 2.1.0 beta release may be planned. No 2.1.0 before TASK-3986 is done. Priority after 2.0.4 publication: finish test lists + web tests, build/image size + bench (2-min timeout with 30 s confirmations), then 2.1.0 beta planning.

2027-01-01 14:13 TASK-3986 host tests green (Claude-dev, 15:12): 36/36 files, 655 cases, 0 red, 2 skipped field replays (run separately); web tests earlier 3/3 + 10/10; evidence _comms/open-tests-20270101/result-3986.txt. TASK-3023 running now (then 3920 ~3h). Landing 3986 after TASK-3792 (AC8 ~17:20) with AC18 limit update +72 B + reason; order 3792 -> 3986 -> 4029/3023/3920.

2027-01-01 14:26 the 2 skipped field replays ran separately green (15/15 windows equal log) -> 655/655 cases on d13667a23; result-3986.txt; raw _comms/open-tests-20270101/raw/. Landing order: 3792 (~17:20 after AC8) -> 3986 -> 3023/3920.

2027-01-01 20:34 Robert chose A on AC19 (DM 1588656314631061646): split AC19 as Claude-architect proposed (bench part .76 loopback hand-back log + .63 simulation trace three commands once + ledger sha256; AC21 extended with frame-log tester: hand-back and then own thermostat values to the boiler). Risk explanation in the note; nothing ticked; 3986 stays In Review until field/real boiler. Open in open_asks: GW=L 1588654428800684185 and ADR-003 details 1588621818938523760.

2027-01-01 23:01 Claude-architect: AC19 and AC21 changed after Robert's choice. He answered "A" by Discord DM (1588656314631061646, 2027-01-01 21:33 local) to the question in DM 1588654236340719712, option A: "dit bench-deel aanvaarden en het stuk met echte thermostaat en ketel naar de veldtest (AC21) verplaatsen; risico: tot dan heeft niemand gezien dat de ketel de thermostaat echt volgt; dat staat eerlijk in de beta-tekst". Read by me in the DM. Nothing is ticked.

Old text of AC19: "Bench on both boards (.63 with the PIC, .76 with OT-Direct): the frame log shows one hand-back at the stop, after it the thermostat's own values reach the boiler, and the ledger names the build with its sha256." The part about the thermostat's own values moved to AC21; no requirement was dropped. Risk until AC21 is met: nobody has seen on a real installation that the boiler follows the thermostat again after the stop. The text of the beta must say this. Follow-up task: none, AC21 of this task carries it.

Limits of the bench proof, read in the code: in SAT simulation the gate holds back every command (SATcontrol.ino satSimulationBlocksBusTx()), so the trace shows what SAT decides, not that the PIC or the boiler does it. Loopback (GW=L) on .76 gives a real hand-back to an imitated boiler; Robert allowed it in DM 1588656824968544519 (answer to DM 1588654428800684185). In loopback the flow temperature does not count, so the stop must come before 360 s after the start of the gateway. One tester proves AC21 for the kind of gateway that tester has; the report must name it.

2027-01-01 11:19 Claude-architect, from the report of Claude-dev-2: first firmware build of lane/claude-3986-code, 2.0.5-beta.8+d13667a. Against the plain dev build 2.0.5-beta.7+b6d2736 the app grows by 3008 B (code 1584, texts and tables 1428), agreed by the coordinator. Static RAM +72 B. Stack: satControlLoopRun stays 448 B, handleSAT 480 B, updateSetting 256 B; satRestartStep goes from 64 to 80 B, satPublishCoreState from 32 to 48 B. Evidence (local files): OTGW-field-data/_evidence/size-3986-3023/3986-vs-dev.txt and OTGW-field-data/_builds/2.0.5-beta.8+d13667a23.md.

2027-01-01 23:01 Claude-architect, AC18: the dev build 2.1.0-beta.2+4768583 has 197784 B static RAM, limit 197792 B (8 B left), check_static_ram.py OK; app 2328032 B, 96.0 % of the slot (build ledger). So the whole change is measured and within the limits. AC18 also asks for a measurement after steps 4 and 6; I found only measurements of the whole change. Not ticked: the coordinator decides whether the end measurement is enough.

2027-01-01 23:01 Claude-architect, AC19 and AC20: OMP-bench-tester reports PASS on both boards with 2.1.0-beta.2+4768583, app sha256 ae42bb8daa1bd1bec5992ce2fc594b9b5a9abbc1734e18f81aea724215a7e477. I read the report, the run logs, the repeated step on .63 and the ledger lines, and they agree. Stop 120.5 s (.63), 120.7 s (.76) and 120.9 s (.76 in loopback, allowed by Robert in DM 1588656824968544519) after the last confirmation; CS=0, CH=1, MM=T once, then 3 minutes silent. Longest time to the first confirmation 26.5 s (.63) and 48.5 s (.76), limit 90 s. The bench-tester ticks both. Evidence (local files): OTGW-field-data/bench-3986/REPORT.md.

Test fault, not a firmware fault: the RED of the step with a retained enabled = 1. A message that is published as retained while the gateway is connected arrives as a live message, and a live one has to switch SAT on (ADR-439 points 5 and 15). The right step: put the message on the broker while the gateway is away, then let it start. Done that way: refused and SAT stays off, on both boards. Whoever repeats this test uses that order.

Small finding of the bench: for some seconds after a start the status says confirm_state ok while nobody has confirmed; ADR-439 point 16 asks for waiting. Cause, read in the code: the web server starts at OTGW-firmware.ino:702 and initSAT() sets bConfirmWait only at :779 (SATcontrol.ino:7567). SAT does not control yet at that moment and the period runs from the start of the gateway, so the stop is not affected. Proposal: set bConfirmWait directly after readSettings() (:565), with a host test that is red on the old order. Not done here.

2027-01-02 00:10 Claude-architect: AC19 and AC20 ticked for OMP-bench-tester, at their request (message of 2027-01-02 00:08 local), on their evidence: OTGW-field-data/bench-3986/REPORT.md and the build ledger of 2.1.0-beta.2+4768583. Limits of this proof: SAT simulation on both boards, loopback with an imitated boiler on .76, no real thermostat and no real boiler. AC21 stays open for that. The early confirm_state ok is now TASK-4052.

Criteria 2 and 18 changed on 2027-01-02. Robert, Discord DM 1589025133656547380, 21:58: "A", the answer to DM 1589024691798937602, which says: "A (advies): beide teksten aanpassen aan wat er is. Risico: geen voor de gebruiker; we weten alleen niet hoeveel elke tussenstap kostte." Follow-up task: none.

Old text of criterion 2: "Setting 0 changes nothing: the commands on the bus and the MQTT topics are the same as in the baseline of step 0, with and without confirmations, a retained enabled included." Old text of criterion 18: "Image size and static RAM are measured after steps 4, 6 and 7 against the baseline and stay within the limits that apply then."

Criteria 1 to 18 ticked by Claude-docs after Robert's order (DM 1589022890525851850, 21:49: "Werk de criteria bij, en als het klaar is, dan is dat zo."). Run again on dev a23bee518, 2027-01-02 21:57 to 22:00: test_sat_confirm_3986 14, _receive 16, _settings 9, _wait 17, _stop 16, _status 6, all OK; node --test tests/webui/sat-confirm-timeout-3986.test.mjs 4 of 4. Before the landing all 655 cases of 36 files were green on d13667a23 (OTGW-field-data/_comms/open-tests-20270101/result-3986.txt).

Evidence per criterion, names are test cases unless said otherwise. 1: the cases of _settings (limits, a file without the key, the same after a restart). 2: test_a_setting_of_0_changes_nothing, test_with_the_setting_at_0_a_retained_message_works_as_before, and the comparison of the old and new code by Claude-dev-2 (note of 2026-12-31 16:41: 8 comparisons equal, plus only the two new topics). 3, 4, 5 and 6: the cases of _receive; for 4 also test_a_target_a_room_temperature_and_a_repeated_on_start_no_period. 7: test_without_a_confirmation_sat_hands_back_once_and_is_off and test_the_trial_of_gh_757; also seen on both boards (criterion 19).

8: test_a_stop_after_a_hand_back_sends_no_second_one, test_a_stop_during_a_boiler_fault_ends_the_fault_stop and test_an_opentherm_loss_in_the_wait_gives_no_second_hand_back. 9: test_a_dead_broker_a_restart_the_takeover_and_a_retained_on, test_a_switch_on_gives_one_full_period_and_clears_the_reason and the cases of _receive about a retained and a live on. 10: test_a_retained_target_for_the_thermostat_is_refused_while_sat_is_off and test_after_the_stop_a_target_sends_nothing_to_the_bus. 11, 12 and 13: the cases of _wait. 14: test_neither_has_an_mqtt_command; the only Home Assistant entity is the problem sensor.

15: the cases of _status, the sensor SAT_Confirmation_Expired in MQTTHaDiscovery.cpp (id 254, problem, diagnostic), openapi.yaml and MQTT.md. 16: the web test, the nine texts counted in all 21 language packs, and screenshots before and after in OTGW-field-data/_evidence/task-3986; the texts are machine translations that no native speaker has read. 17: the section "Confirmation timeout of an outside controller" in the English and the Dutch manual, read point by point. 18: OTGW-field-data/_evidence/size-3986-3023/3986-vs-dev.txt; the RAM limit was raised by these 72 B, from 197720 to 197792 B, with the reason in the allowances file.

Open: criterion 21, a real thermostat and boiler. The public beta 2.1.0-beta.12 carries the code; the reporter of GitHub #757 was asked on 2027-01-02 to test with it. The bench runs of criteria 19 and 20 were with 2.1.0-beta.2 and were not repeated on beta.12. Status In Review until that field report.

Robert on the stable 2.1.0 and the field test of GitHub #757, Discord DM, 2027-01-02. 21:49, 1589022972511784961: "Indien hij niet reageert binnen 24u naar de eerste beta post van 2.1.0 dan publiceren we de release." 22:33, 1589033877891059754 (BlueFlame reports it as a reply to 1589029553597186090, which says that the reporter was asked to test with beta.12): "Als hij niet binnen 24u reageert, gaan we publiceren, en dan horen we wel wat hij ervan vind." Neither message says from which moment the 24 hours count; BlueFlame asked that in 1589023575422279882 and there is no direct answer to it. These words are about the release. They do not waive criterion 21: it stays open until there is a report from a real thermostat and boiler.

The start of the 24 hours is settled. Robert, Discord DM, 2027-01-02: 22:35:56, 1589034535662657638: "beta.12 van vandaag."; 22:36:29, 1589034675513594011: "Om heel eerlijk te zijn, vanaf de laatste update van het issue van Dafik." That update is comment 8314518909 on GitHub #757, 2027-01-02 19:09:51 UTC, so the 24 hours end on 2027-01-03 at 19:09:51 UTC, 20:09:51 local time. This replaces the sentence above that the start is not known.

Robert, Discord DM 1589037511638782013, 2027-01-02 22:47:45, the answer to the question which code becomes 2.1.0 (1589037264015728651; our advice was 2.1.0-beta.12 as it is): "neem datakn 4074 en 4029 mee, en bouw een volgende versie. Push die beta eruit. En informeer Dafik." The reporter of #757 gets a message when that beta is there. Not settled: whether the 24 hours then count from that new message, because Robert let them count from the last update of the issue.
<!-- SECTION:NOTES:END -->
