---
id: TASK-3948
title: >-
  SAT curve self-tune: no-demand setback ticks must not count as too warm
  (Sergeant D option A)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-30T12:12:00Z'
updated_date: '2026-12-31T02:38:46Z'
field_updated_at:
  status: '2026-12-30T19:15:36.297Z'
  assignee: '2026-12-30T19:15:36.297Z'
  content: '2026-12-31T02:38:46.512Z'
labels:
  - sat
  - sat-tune
milestone: m-4
dependencies: []
priority: high
workflow_history:
  - at: '2026-12-30T19:23:18Z'
    checked: {ac: [1, 2, 3, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D chose A on question Q-SELFTUNESETBACK1 (answer 2026-12-30 09:28:57 UTC, register entry 714): do not count ticks as too warm when there is no heat demand at that moment while the room is far above the target (night setback). Field case: the room target drops at night, the room cools little and stays more than 1.0 C above target for hours; the tuner counts those hours as clean, reads too warm in both phases and steps the heating curve slope down 0.05 to 0.20 per decision to the 0.1 floor. Proposed condition (entry 714): room more than 1.0 C above target and no heat demand (PWM pause / boiler off / CH=0 as the code path allows). Release 2.0.2 (Robert, passed on by the coordinator 2026-12-30). The exact condition and code location are for otgw-dev; this task describes the behaviour.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The tuner tick exclusion in satTuneTickReason (or the tuner signal input) excludes ticks when the room is more than 0.3 C above roomtarget AND there is no heat demand (chOn false; PWM pause / boiler off / CH=0 as the code path allows), with its own reason counter no_demand (not flameOn); other exclusions are unchanged.
- [x] #2 Host test red on the old code and green on the fix (tests/test_sat_curve_selftune.py or a new test: night setback hours do not lead to a downward step).
- [x] #3 Cites Sergeant D's entries 714 and 718 with question ids Q-SELFTUNESETBACK1 and Q-SELFTUNESETBACK4 (limit 0.3 C).
- [x] #4 Tests and evaluate.py --quick are green.
- [x] #5 Bench on an Original OTGW (.63) with the new rule (short bench).
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Rule (register entries 714 and 717 and the answer to Q-SELFTUNESETBACK4, ADR-434): satTuneTickReason() returns a new reason SATT_NO_DEMAND as its last check when the room is more than 0.3 C above the target and SAT itself asks for no heat (in.chOn false: PWM pause, cold cutoff, band pause). Not on flameOn: a PWM pulse that waits for ignition is heat demand. No new input field. The 0.3 C is an own constant, SAT_CT_NO_DEMAND_C, not SAT_CT_BAND_C (that one is a band on setpoint minus curve). Criterion 1 still says 1.0 C: Sergeant D changed it to 0.3 C on 2026-12-30 (message 1587832439437525014), after the measurement in OTGW-field-data/_comms/design-3948-no-demand_2026-12-30/report.md: with 1.0 C the coefficient still fell from 0.8 to 0.2 to 0.6 in 3 of the 4 setback cases, with 0.3 C in none. A NaN error keeps the tick as it was.
2. The enum value goes just before SATT_COUNT, so the numbers of the other reasons stay. The counter, the REST object excluded_hours and the MQTT topics follow by themselves, they loop over SATT_COUNT.
3. Tests, red on the old code first: a gas boiler in PWM with a setback longer than the 4 hours of ADR-412 (outside PWM the old code is green because of min_mod, that would prove nothing); a PWM pulse without a flame still counts; a room 0.3 C too warm still counts, 0.31 C does not; another reason keeps its own counter. Adapted: REASONS and the header check in test_sat_curve_selftune.py, the filter in test_sat_tune_step_history_3508.py, sat-tune-progress.test.mjs.
4. Docs: openapi.yaml, docs/api/README.md, docs/api/MQTT.md, docs/sat/firmware-sat-spec.md.
5. UI label tools.sat_tune_r_no_demand and the packs: text by the ux-designer, landed by the web UI lane together with this branch.
6. Stacked on lane/task-3945, which repairs the test harness of the control loop.

Field table (no settings key):
| name | where | type | default | meaning |
| no_demand | REST sat status, curve_tune.excluded_hours | integer | 0 | hours that did not count because the room was more than 0.3 C too warm while SAT asked for no heat |
| sat/curve_tune/excluded_hours/no_demand | MQTT, not retained | integer | 0 | the same counter |
| sat_tune_r_no_demand | web UI label and packs | text | - | by the web UI lane |
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Sergeant D answered A on Q-SELFTUNESETBACK1: message 1587764423370735710 (2026-12-30 09:28:57 UTC) https://discord.com/channels/812969634638725140/1105556725714649128/1587764423370735710, a reply to question 1587763615673614407 (BlueFlame Bot, 09:25:45 UTC). Register entry 714 (privé-repo OTGW-sat-decisions main 4ed9eb5).

Premise corrected 2026-12-30: the tuner does not measure the room error. Its signal is clamp(pidRaw) minus the curve value, in degrees of flow water (SATcontrol.ino ~10058-10065); the room error only splits the warm-up and floating phases and drives one exclusion. During a night setback the PID request drops to its minimum (10 C) while the curve stays at the base offset (about 27 C), so the signal is strongly negative; in PWM mode on a gas boiler the pause ticks count too, so those hours pull the average below -1.0 C and the tuner steps the slope down until 0.1. Sergeant D got the corrected question (Q-SELFTUNESETBACK2, BlueFlame message 1587811229458768045, 2026-12-30 12:34:57 UTC, 24h due 2026-12-31 13:34 local; register row added). Implementation waits for his answer; entry 714 is answered on the old (incorrect) wording and a new entry will name 714.

2026-12-30 condition settled by Sergeant D: Q-SELFTUNESETBACK3 answered B (message 1587823567964344442, 13:23:58 UTC; register entry 717). The tick exclusion applies when the room is more than 1.0 C above the room target AND there is no heat demand (chOn false; last exclusion; reason no_demand; not flameOn). The block on implementation is lifted. Entries 316 and 322 keep their effect for PCM ticks with heat demand.

2026-12-30 threshold updated: Q-SELFTUNESETBACK4 answered A (message 1587832439437525014, 13:59:14 UTC; register entry 718). The limit for excluding a no-demand tick is the room more than 0.3 C above the room target (instead of 1.0 C), with chOn false (reason no_demand; not flameOn). Note: his answer came before our correction 1587832575433510993; measurement 1 (over steep curve without night setback) with 0.3 C is sent and his confirmation of A is asked.

2026-12-30: threshold is 0.3 C (Sergeant D Q-SELFTUNESETBACK4 A, entry 718; his answer came 32 s before our correction 1587832575433510993). Measurement 1 with 0.3 C ran (Claude-dev: 18 runs per rule, start 0.5/1.0/2.0, inertia 40/100 h, 3 series, 24 days): identical to current code, 0 hours excluded, room at most 0.12 C too warm; free-heat drawback remains (start 2.0, 40 h keeps 0.3 C at 2.0; current code 0.19/0.46). Confirmation question 'Does your A stand?' sent (1587833342685089956). The fix applies the condition room >0.3 C above target AND chOn false (reason no_demand; not flameOn).

2026-12-30 18:51 Robert chose Q14 = B: ADR-434 is accepted now with 0.3 C, knowing that a later Sergeant D correction asks for a new change. Claude-architect accepts ADR-434. Q13 (ADR-433) stays open.

2026-12-30 20:23, implementation and tests (Claude-dev). A tick of the self-tune no longer counts when the room is more than 0.3 C above the target and SAT's own CH is off (SAT_CT_NO_DEMAND_C, satTuneTickReason() in SATcontrol.ino). The rule has its own reason, no_demand, checked last, so its counter shows only what this rule costs. It looks at CH and not at the flame: a PWM pulse that waits for its ignition is heat demand. The other reasons did not change.
Decisions: Sergeant D, register entries 714 (Q-SELFTUNESETBACK1) and 718 (Q-SELFTUNESETBACK4, limit 0.3 C). Robert accepted ADR-434 with 0.3 C on 2026-12-30 (Q14 = B), as reported by OMP-Coordinator. Sergeant D had not yet confirmed the limit after our correction (entry 719); a later correction needs a new change.
Fields: REST curve_tune.excluded_hours.no_demand, MQTT sat/curve_tune/excluded_hours/no_demand, telnet SATTUNEH reason=no_demand. No settings key. The label of the page, tools.sat_tune_r_no_demand, comes in a separate commit by Claude-webui.
Evidence: round of 20:12 to 20:22, 22 of 22 parts as intended. With the fix 20 parts green, 444 tests, 1 skipped; on the old source the two parts that must be red are red. TASK-3945 and TASK-3948 together: 63 of 212 selected SAT, OpenTherm and settings test files ran and are green, 149 did not run; they follow during the soak of 2.0.2.
Red on the old source (f30a40938): 4 of the 8 tests of NoDemandAboveTarget fail on their assertions, the 4 tests of unchanged behaviour pass. In the closed loop with one model house all six runs with a night setback fail: a coefficient of 0.8 that was right ends at 0.2 to 0.6. With the fix it stays at 0.7 or higher. The run with a curve that is too steep passes on both.
evaluate.py --quick: exit 0, 125 checks, 0 failed, 1 warning.
Open: AC5, the bench on an Original OTGW. Not measured: a real house. Known price, in ADR-434: with free heat a curve that starts far too steep can stay too steep. The task stays In Progress.

2026-12-30 Claude-webui (note only, the task stays with Claude-dev): the page shows the reason no_demand as "room above target, no heat demand" (tools.sat_tune_r_no_demand), in English and the 21 language packs, with the texts of Claude-ux-designer. sat-tune-progress.test.mjs has no_demand in its list; it fails on the v2.js without the label and passes with it. Light page and language tests pass. Not verified: on a unit. The packs come from GitHub Pages, so the label must be in the packs that go there.

2026-12-31 00:30 AC5 PASS on .63 (2.0.2+0e8b78d, simulation; OMP-bench-tester): tune_hour 120, satpwmswitchmargin temporarily 0.5, target room+0.5 -> SATMODE 1->2 at 01:15:51, then target 10.0 -> SATTICK room=24.57 target=10.0 cs=10 ch=0 mode=2 pwm=0; 11 tuner hours: target_change x4, dhw x1 invalid, min_mod x2 before PWM, none x1, flame_off x1, no_demand x2; PASS hours 01:27:21 hour=9 counted=0 reason=no_demand and 01:29:21 hour=10 counted=0 reason=no_demand; REST curve_tune.excluded_hours.no_demand=2 during the run; no counted=1 at no_demand. Settings restored (diff 0). Evidence: OTGW-field-data/bench-3945-3948-0e8b78d/ac5c-telnet.log + ac5c-summary.json; ledger note under 2.0.2+0e8b78d. Boundary: this proves the counting on the board, not the behaviour in a real house.

2026-12-31 03:38, addition by Claude-dev after the raw log was read. The bench proves that the hours do not count, not that the curve stays: the signal was +1.10 in this run, because a target of 10.0 also lowers the curve value (8.9) under the lowest request (10.0). In a normal night setback the signal is far below zero, and that is what lowered the curve. That the coefficient no longer falls is proven by the closed-loop host test only (red on f30a40938, green with the fix). no_demand is the last check in satTuneTickReason(), so without the rule both hours would have counted; hour=2 (01:13:20, before the setback, ch=1) did count, as it should.
The broad tests promised in the note of 2026-12-30 20:23 are done: the series of 193 files, with the 149 that had not run in it, is green. 127 files on 2026-12-30 on 6f3481092 (with this change, without TASK-3984), 2 after a repaired expectation (TASK-3982), and the last 64 on 2026-12-31 from 02:29 to 03:37 on 927eb750f (1062 tests, 3 skipped).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Curve self-tune no longer counts no-demand ticks as too warm when the room is more than 0.3 C above the target (Sergeant D entries 714 and 718, ADR-434/ADR-231). Host tests red on old code and green; evaluate.py --quick 0 failed; bench AC5 PASS on .63 (2.0.2+0e8b78d, simulation): no_demand hours counted=0, REST excluded_hours.no_demand=2, no counted=1 at no_demand. Not proven: behaviour in a real house. Shipped in v2.0.2 (0e8b78d0b).
<!-- SECTION:FINAL_SUMMARY:END -->
