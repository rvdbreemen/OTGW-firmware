---
id: TASK-3979
title: >-
  SAT: frost guard edge sends the asked CS after an option A pause (follow-up
  TASK-3945)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-30T19:09:00Z'
updated_date: '2027-01-02T17:23:03Z'
field_updated_at:
  status: '2026-12-31T00:49:57.108Z'
  assignee: '2026-12-31T00:49:57.108Z'
  content: '2027-01-02T17:23:03.885Z'
labels:
  - sat
milestone: none
dependencies: []
priority: low
workflow_history:
  - at: '2026-12-31T00:49:57Z'
    from: To Do
    status: In Progress
  - at: '2027-01-02T10:04:44Z'
    checked: {ac: [1]}
  - at: '2027-01-02T10:25:01Z'
    checked: {ac: [2, 3, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up on TASK-3945 (Claude-dev, after the OMP-reviewer APPROVE on f30a40938, 2026-12-30). satFrostSatEdge() (SATcontrol.ino:3405) sends CS=10 when the frost guard ends in a band pause on a gateway where the setpoint did not arrive earlier; the next control tick restores it. Small risk: if the thermostat stops MsgID 1 exactly then, the boiler can stay at 10 degrees. After 2.0.2, no blocker.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 When the frost guard goes off during an option A pause, the edge sends CH=0 and then the calculated setpoint. When it goes on, and in a cold cutoff, the values stay as they are now. With a test that is red on f30a40938.
- [x] #2 Tests for clearing the mark on a safety trip and for the rule 'SATCSND ... seen=1' every 60 s.
- [x] #3 Comment by satAskedCS() that fFinalSetpoint > 0 means 'not returned'.
- [x] #4 firmware-sat-spec.md says that cs= in SATTICK is SAT's own value.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 19:09 OMP-Coordinator: follow-up for the minor from the OMP-reviewer's TASK-3945 review: satFrostSatEdge uses fFinalSetpoint instead of satAskedCS() in bNoHeatAsked (SATcontrol.ino:3405-3411), plus the small doc/test nits: SATTICK cs= explanation in firmware-sat-spec; test gaps: safety-trip mark clearing, negative OT-Direct/PS=1/simulation, band pause + PWM OFF, 60 s seen=1; comment at satAskedCS. Not blocking for 2.0.2.

2026-12-31 01:49 picked up by Claude-dev-2 on the word of OMP-Coordinator (2026-12-31 01:46), lane/claude-3979. No SAT decision is open: ADR-433 (entry 708) already says what a pause sends on a marked gateway.

2026-12-31 01:53 AC1 changed on the word of OMP-Coordinator (2026-12-31 01:51), proposed by Claude-dev. The old text said that the edge uses satAskedCS(). That function gives the last CS= that went out: the 30 of the guard itself when it goes off, also in a cold cutoff, where the 10 must stay (ADR-433), and the calculated setpoint with CH=1 when the guard goes on, where 30 belongs (ADR-381). The calculated setpoint goes out only when the guard goes off and the control tick would now make an option A pause; CH=0 goes first. In all other cases the edge sends fFinalSetpoint, as now.

2027-01-01 08:58 NOT in the 2.0.5 stack: 13 test files not run, 14 cases missing, lane far behind.

2027-01-01 09:00 milestone removed from 2.0.5 (not in stack; tests/cases missing; stays for later).

2027-01-02 11:05 Claude-dev-2: on the dev of today (4e479bcbd) as lane/claude-3979b, 2.1.0-beta.8; not landed. The change is the one of bd2e582d3. Dev got the wait for the outside controller (ADR-439) in the same code since then; read in the code: during that wait the guard does not count SAT as in control, and satDisable() clears bActive and bNoHeatAsked, so satFrostSatEdge() sends nothing. AC1: tests/test_sat_pwm_pause_cs_3945.py, 17 OK; with SATcontrol.ino of 4e479bcbd 1 of the 17 fails (['CS=10.0', 'CH=0'] != ['CH=0', 'CS=35.4']) and the mutants are skipped. evaluate.py --quick: 120 passed, 1 warning, 0 failed. The 14 cases named on 1 January are not missing: test_sat_cold_cut_min_burn.py has them, the run of 31 December stopped at a time limit after 37 of 51. Lessons: bug-8744 in .wolf/buglog.json.

2027-01-02 11:27 Claude-dev-2, on f36a94c42 (lane/claude-3979b): the files of the affected area ran one by one, 19 files, 461 tests, 0 failed, 1 skipped (test_replay_local_timeline in test_sat_cs_delivery.py needs a recording). That includes the 13 files that were open and all 51 tests of test_sat_cold_cut_min_burn.py. AC2: the safety stop that clears the mark is in test_sat_pwm_pause_cs_3945.py (17 OK), the seen=1 line every 60 s in test_sat_cs_delivery.py (18 tests, OK). AC3 and AC4: read in SATcontrol.ino and docs/sat/firmware-sat-spec.md of this commit. Raw output: OTGW-field-data/_evidence/task-3979/f36a94c42/. Still to do before landing: the review by OMP-reviewer, the wide test run and a build. Not run on a unit: agreed with OMP-Coordinator on 31 December, 02:29.

2027-01-02 14:25, Claude-dev-2: put on dev e6a06807d as 78e42ee9b, 2.1.0-beta.12 (beta.8 was used by a measuring image). The added and removed lines are those of f36a94c42. Run again on this source: test_sat_pwm_pause_cs_3945 17 OK, test_sat_cs_delivery 18 (1 skipped, needs a recording), test_sat_cmd_cache 31 OK, test_sat_cold_cut_min_burn 51 OK; evaluate.py --quick 120 passed, 1 warning, 0 failed. Raw output: OTGW-field-data/_evidence/task-3979/beta12/.

Review of f36a94c42 by OMP-architect, 2027-01-02 11:27, in place of OMP-reviewer: approved, two remarks that do not block. (1) The new branch of satFrostSatEdge() sends the setpoint without satCapRepeatCS(); the control tick does the same in this pause. (2) When the flow temperature reads 0 between two ticks, the edge takes the old branch and sends 10; the next tick would decide the same. Still to do: the wide test run and a build, both with the next candidate. Not run on a unit, as agreed on 31 December.

2 January 2027, 18:20, found by the wide test run on 248e3a05e (the source of 2.1.0-beta.12): tests/test_sat_ceiling_paths.py was red, 1 of 9 tests, test_inventory_of_cs_senders_is_the_audited_list. That test holds the audited list of every place that sends a CS value to the boiler, and 2e7a6375d added one in satFrostSatEdge() (SATcontrol.ino:3431) without an entry. This file was not in the set of SAT tests that ran before the landing. Audit of the sender: it sends fminf(fmaxf(request, SAT_MIN_SETPOINT), satEffectiveMaxSetpoint()), so never more than the ceiling, and it is the same ceiling as in the control tick (SATcontrol.ino:9977 and 10180). So the behaviour of 2.1.0-beta.12 does not change and only the list in the test was behind; this is read from the code, not measured on a unit. The entry is added with its reason. Proof: red without the entry, 9 of 9 green with it, red again when the ceiling is taken out of the new sender (OTGW-field-data/_evidence/task-3979/ceiling-list). A search for the changed functions in tests/ found 14 more SAT test files that did not run for this task before the landing; they run directly after the wide run and their result follows here.
<!-- SECTION:NOTES:END -->
