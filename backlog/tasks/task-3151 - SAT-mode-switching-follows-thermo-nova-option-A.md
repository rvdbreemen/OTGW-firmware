---
id: TASK-3151
title: SAT mode switching follows thermo-nova (option A)
status: Done
assignee: []
created_date: '2026-11-28T07:35:00Z'
updated_date: '2026-12-17T09:44:11Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1192000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Parent of the SAT mode-switching simplification. Sergeant D chose option A (plain thermo-nova mode switching), entry 517; Robert (maintainer) set priority and scope 3a to 3d in one beta, entries 518 and 519. Plan: OTGW-field-data/_comms/plan_sat_mode_switching_simplify_for_robert_2026-11-28.md and _comms/plan_a_rule_table_2026-11-28.md. Steps: 3a no fail-safe and no one-entry-per-flame, 3b start in continuous with plain restore, 3c thermo-nova margins and drop SATpwmswitchmargin, 3d cleanup of dead code and rules 4a 5 6 7 8. Every step quotes thermo-nova with file:line (also climate.py, Sergeant D entry 520), names the replaced entries, host tests red on old code and green on the fix, bench and soak before the beta. Replay of the two recorded runs on the finished code as evidence.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Steps 3a, 3b, 3c and 3d are Done with evidence each
- [ ] #2 Replay of the recorded runs (gruijter 30.8 h, indigo_light 25 h) on the finished code reports the number of continuous/PWM switches
- [x] #3 Beta notes block (HOLD in the next-draft) filled from the shipped build
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for Done status and ticked ACs on the four step tasks at origin/dev. All four files (task-3151.1 to task-3151.4) read status: To Do, and every AC in them is unticked (task-3151.1 lines 27-28, task-3151.2 lines 25-27, task-3151.3 lines 26-28, task-3151.4 lines 27-29). The step notes do record host-test packets and bench runs on beta.496+313c4ba, for example commit d6beb8153 ('no AC ticked, what is not verified named') and commit 0c1ac3257 (satsim window bench, 'no AC ticked'). But no step task is Done, so the AC as written is not met. Risk that stays: Some step ACs have no ticked evidence and stay open for field units. Examples: 3151.4 #2 (rules 13 to 16 re-tested against the new PWM state handling) and the red-on-old/green-on-new proof for each step, which is recorded only as packet notes. A regression in the tolerance band, the MM rules or the heating-failure warning under the new PWM state could ship unnoticed. Proposed follow-up: TASK-3151.1, TASK-3151.2, TASK-3151.3, TASK-3151.4 (all status To Do on origin/dev) || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for a replay on the shipped code (313c4ba92) that reports switch counts. Found three things, none of which settle the AC. (1) OTGW-field-data/_replay_tools/poc_dev_step1/out/TABLE_current_vs_new.md. It ran on the step-1 tip 7f0840d42, not 313c4ba92. Its indigo runs are 29.2 h and 12.7 h, not the 25 h run the AC names. It counts open-loop rule triggers (gruijter total fires 15 current, 13 new), and it says itself: 'How many mode switches a UNIT would make cannot be read from this table'. (2) OTGW-field-data/_comms/post_beta496.py line 25 and _comms/beta_496_announcement_DRAFT.txt line 30 give 'rule triggers on the recorded flows went from 32 to 15 (gruijter), 30 to 0 (indigo_light) and Risk that stays: No measured switch count exists for the shipped code. The claim that switching between continuous and PWM drops from about one every half hour is not quantified for beta.496 behaviour on a real boiler. Open-loop trigger counts cannot show closed-loop flapping, because room and flow do not react to the code's decisions. Proposed follow-up: none || AC3 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): origin/dev docs/releases/RELEASE_NOTES_2.0.0-beta.496.md holds the filled section. Line 14 names beta.496. Line 29 is '### SAT: switching between continuous and PWM'. Lines 31-34 cover start in continuous, the 3.0 C margin with the one-time move from 1.5 or 2.0, the hot-water PWM clock, and the ignored sat/control_mode. Line 61 gives the simulation results. Those results trace to bench notes on the shipped image. Commit d6beb8153 records 'Bench beta.496+313c4ba (githash 313c4ba) ... .76 OTA from beta.482 with stored 2.0 reads satpwmswitchmargin 3.0 ... satovershootmargin absent'. Commit 0c1ac3257 records 'image 2.0.0-beta.496+313c4ba ... Start in continuous on every heating start (.76 and .63), 0 fail-safe ... first PWM entry only through the overshoot rule'. CHANGELOG.md lines 133-136 carry the same items with TASK-3151.

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: two ACs unticked; evidence for them is stale or missing (see the review report, TASK-3151 sub-tasks .2 and .3 need bench evidence for the PWM flag restore and the margin setting) (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).

Waiver AC2 (Robert, interactive 13:56): "A: laten vervallen" for "Replay of the recorded runs (gruijter 30.8 h, indigo_light 25 h) on the finished code reports the number of continuous/PWM switches"

2026-12-11 otgw-docs, context of the waiver line above, on the coordinator's order. Robert answered question 4 of 23 (TASK-3151 AC2) interactive 13:56 (the time the answer batch of questions 2 to 9 reached the coordinator; the harness gives no per-answer minute), by picking the option labelled 'A: laten vervallen' (label as relayed by the coordinator). Waived AC text: quoted in the line. Reading (ours, not his words): AC2 lapses; the field count of switches on released code is the answer. Field counts as put to him in the question (analysis drafts, not re-run by otgw-docs): the first recorded run 21 'Control mode' lines in 24 h on builds 496 and 504, earlier about 55 in 30.8 h (entry 517); the second recorded run (indigo_light) 177 switches in 73 h on build 504, 52 and 62 on the two full days, earlier about 55 in 25 h, so no drop. Risk that stays: those runs are builds 496 and 504, not the current code; the second unit (oversized boiler, TASK-1998) can keep switching 50 to 60 times a day. Follow-up: TASK-3412 (plan option C to Sergeant D after the stable, milestone 2.1.0). Status of TASK-3151 is not changed here.

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): All four step tasks Done, code in beta.496, real-code tests green here with red on pre-ADR-305 source recorded; AC2 carries Robert's waiver.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code 313c4ba92, first published beta v2.0.0-beta.496. Host tests run this session by the otgw-architect analysis: tests/test_sat_mode_guards_3151.py: Ran 12 tests in 116.355s / OK (red on old: recorded: audit 2026-12-07 (cannot compile on old source)); tests/test_sat_overshoot_margin_removed_3151.py: Ran 5 tests in 10.931s / OK (red on old: not shown/not recorded for this file); tests/test_sat_pwm_exit_resets_3151.py: Ran 6 tests in 0.043s / OK (red on old: recorded: audit 2026-12-07 'Ran 6 FAILED (failures=1, errors=1)' on 3c7314011 (source-level check on real SATcontrol.ino)); tests/test_sat_dhw_schedule_3151.py: Ran 4 tests in 0.022s / OK (red on old: recorded: audit 2026-12-07 Ran 4 FAILED on old (source-level)); tests/test_sat_rule15_hf_pwm_state_3151.py: Ran 8 tests in 49.886s / OK (red on old: recorded: notes 2026-12-11 mutants red). Open ACs: AC1 ticked (host/doc, evidence below); AC2 already carries Robert's waiver line. NOT shown: Tick/waive-mark AC1 and AC2 via coordinator (AC2 waiver 'A: laten vervallen'); mode-switch counts stay a field row (TASK-3412 / TASK-3482). Note several tests are source-level text checks of real SATcontrol.ino, not execution; no SD answer pending. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
