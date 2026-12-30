---
id: TASK-3948
title: >-
  SAT curve self-tune: no-demand setback ticks must not count as too warm
  (Sergeant D option A)
status: To Do
assignee: []
created_date: '2026-12-30 12:12'
updated_date: '2026-12-30T18:51:00Z'
labels:
  - sat
  - sat-tune
milestone: m-4
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D chose A on question Q-SELFTUNESETBACK1 (answer 2026-12-30 09:28:57 UTC, register entry 714): do not count ticks as too warm when there is no heat demand at that moment while the room is far above the target (night setback). Field case: the room target drops at night, the room cools little and stays more than 1.0 C above target for hours; the tuner counts those hours as clean, reads too warm in both phases and steps the heating curve slope down 0.05 to 0.20 per decision to the 0.1 floor. Proposed condition (entry 714): room more than 1.0 C above target and no heat demand (PWM pause / boiler off / CH=0 as the code path allows). Release 2.0.2 (Robert, passed on by the coordinator 2026-12-30). The exact condition and code location are for otgw-dev; this task describes the behaviour.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The tuner tick exclusion in satTuneTickReason (or the tuner signal input) excludes ticks when the room is more than 0.3 C above roomtarget AND there is no heat demand (chOn false; PWM pause / boiler off / CH=0 as the code path allows), with its own reason counter no_demand (not flameOn); other exclusions are unchanged.
- [ ] #2 Host test red on the old code and green on the fix (tests/test_sat_curve_selftune.py or a new test: night setback hours do not lead to a downward step).
- [ ] #3 Cites Sergeant D's entries 714 and 718 with question ids Q-SELFTUNESETBACK1 and Q-SELFTUNESETBACK4 (limit 0.3 C).
- [ ] #4 Tests and evaluate.py --quick are green.
- [ ] #5 Bench on an Original OTGW (.63) with the new rule (short bench).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Sergeant D answered A on Q-SELFTUNESETBACK1: message 1587764423370735710 (2026-12-30 09:28:57 UTC) https://discord.com/channels/812969634638725140/1105556725714649128/1587764423370735710, a reply to question 1587763615673614407 (BlueFlame Bot, 09:25:45 UTC). Register entry 714 (privé-repo OTGW-sat-decisions main 4ed9eb5).

Premise corrected 2026-12-30: the tuner does not measure the room error. Its signal is clamp(pidRaw) minus the curve value, in degrees of flow water (SATcontrol.ino ~10058-10065); the room error only splits the warm-up and floating phases and drives one exclusion. During a night setback the PID request drops to its minimum (10 C) while the curve stays at the base offset (about 27 C), so the signal is strongly negative; in PWM mode on a gas boiler the pause ticks count too, so those hours pull the average below -1.0 C and the tuner steps the slope down until 0.1. Sergeant D got the corrected question (Q-SELFTUNESETBACK2, BlueFlame message 1587811229458768045, 2026-12-30 12:34:57 UTC, 24h due 2026-12-31 13:34 local; register row added). Implementation waits for his answer; entry 714 is answered on the old (incorrect) wording and a new entry will name 714.

2026-12-30 condition settled by Sergeant D: Q-SELFTUNESETBACK3 answered B (message 1587823567964344442, 13:23:58 UTC; register entry 717). The tick exclusion applies when the room is more than 1.0 C above the room target AND there is no heat demand (chOn false; last exclusion; reason no_demand; not flameOn). The block on implementation is lifted. Entries 316 and 322 keep their effect for PCM ticks with heat demand.

2026-12-30 threshold updated: Q-SELFTUNESETBACK4 answered A (message 1587832439437525014, 13:59:14 UTC; register entry 718). The limit for excluding a no-demand tick is the room more than 0.3 C above the room target (instead of 1.0 C), with chOn false (reason no_demand; not flameOn). Note: his answer came before our correction 1587832575433510993; measurement 1 (over steep curve without night setback) with 0.3 C is sent and his confirmation of A is asked.

2026-12-30: threshold is 0.3 C (Sergeant D Q-SELFTUNESETBACK4 A, entry 718; his answer came 32 s before our correction 1587832575433510993). Measurement 1 with 0.3 C ran (Claude-dev: 18 runs per rule, start 0.5/1.0/2.0, inertia 40/100 h, 3 series, 24 days): identical to current code, 0 hours excluded, room at most 0.12 C too warm; free-heat drawback remains (start 2.0, 40 h keeps 0.3 C at 2.0; current code 0.19/0.46). Confirmation question 'Does your A stand?' sent (1587833342685089956). The fix applies the condition room >0.3 C above target AND chOn false (reason no_demand; not flameOn).

2026-12-30 18:51 Robert chose Q14 = B: ADR-434 is accepted now with 0.3 C, knowing that a later Sergeant D correction asks for a new change. Claude-architect accepts ADR-434. Q13 (ADR-433) stays open.
<!-- SECTION:NOTES:END -->
