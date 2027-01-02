---
id: TASK-4070
title: >-
  SAT: Early Stop skips the final heating cycle before a scheduled room setpoint
  drop (Sergeant D proposal, 2.2.0)
status: To Do
assignee: []
created_date: '2027-01-02T14:22:02Z'
updated_date: '2027-01-02T15:52:48Z'
field_updated_at:
  content: '2027-01-02T15:52:48.380Z'
labels:
  - sat
  - feature
milestone: 2.2.0
dependencies: []
type: feature
ordinal: 3916000
workflow_history:
  - at: '2027-01-02T14:22:54Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposed by Sergeant D for the 2.2.0 release in #dev-sat-mqtt on 2027-01-02 15:15 local (message 1588923683416703028, https://discord.com/channels/812969634638725140/1105556725714649128/1588923683416703028; register entry 735; verbatim in OTGW-field-data/_comms/sd_early_stop_1588923683416703028_verbatim.txt). Early Stop checkbox: when the next scheduled room setpoint is lower than the current room setpoint, SAT checks whether the last heating duty cycle occurred within the configured Early Stop period; if so, SAT skips the final heating cycle instead of firing it. Purpose: avoid unnecessary heat input before a scheduled temperature reduction, reducing thermal overshoot and improving efficiency. Design: docs/sat/weekly-schedule-design-2027-01-01.md section 4.6 (PR #759). Open points: what sets the period (Q-ES1 asked), which timestamp counts as occurred within, what skipping does (one firing or hold until the switch point), PWM and continuous mode, hot water and frost guard stay unaffected (ADR-380, ADR-381), self-tune counting, defaults and interaction with manual override, window pause and preheat (TASK-2002).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Design rules agreed with Sergeant D and recorded in the register (entry 735 proposal; entries 736 to 741 Q-ES1..Q-ES6 answers, all Early Stop questions answered) and in the weekly schedule design PR #759 section 4.6 (final rule set), with Robert's go recorded
- [ ] #2 Early Stop implemented as recorded: with the checkbox on, only in PWM mode (state.sat.eControlMode == SAT_MODE_PWM; in continuous mode Early Stop does nothing: no cycle to skip, entry 740); inside the Early Stop window (the last one duty cycle before the next scheduled switch point: 15 min at 4x, 20 min at 3x for a gas boiler; in PWM a heat pump or hybrid uses its iHpCycleSeconds period, satGetPwmPeriodSec()) SAT starts no new PWM ON phase when the next scheduled room setpoint is lower than the current room setpoint and the heating flame is off, holding until the switch point; a running PWM ON phase is not cut short; the heating flame is the live CH flame, satIsFlameOn() && !state.sat.bDhwActive (entry 738): a DHW burn does not block the skip, a very short CH ignition counts as flame on while it burns, the cycle statistics do not decide it; the next change that starts the window is the next scheduled switch point as planned, also during an open-window pause or a keep-until manual override, and with the schedule off or held or no point following within the week there is no Early Stop window (entry 739); an override period end before the next switch point is not a change; a skipped cycle counts as a no-heat cycle and starts the self-tune settle wait like after a stop (existing TASK-3575 / ADR-412 rule, SAT_CT_SETTLE_* SATcurveTune.h:89-95 and satTuneSettling() SATcontrol.ino:7974-7990: no tuning hours until the room is within 0.3 C of the target and at least 2 tuner hours passed, at most 4; entry 741), and the scheduled target change at the switch point still applies its normal 0.5 C rule; because a heating run starts continuous and PWM begins only on a sustained overshoot or an OVERSHOOT end-of-cycle (ADR-305), Early Stop can only act once PWM is active
- [ ] #3 Host tests red on the old code and green on the change for: PWM mode only (continuous mode does nothing: a phase fires normally inside the window and the self-tune is unchanged), no new PWM ON phase inside the window when next setpoint is lower and the heating flame is off, a running ON phase is not cut short, no next ON phase until the switch point, window boundaries (opens at switch minus 15/20 min, before it a phase starts normally), next setpoint lower vs not lower, heating flame on vs off, CH flame off with DHW active skips the phase, a short CH ignition counts as flame on, the 3x and 4x periods and the heat pump/hybrid PWM period, the window counted back from the next scheduled switch point during an open-window pause and a keep-until override, no window when the schedule is off, held or no point follows within the week, no window after an override period end, a skipped cycle starts the self-tune settle wait (red on old code where tuning hours keep counting), no tuning hours while settling, counting resumes when the room is within 0.3 C of the target and 2 tuner hours passed or at 4 tuner hours at the latest, a switch-point target change restarts the settle wait per the existing rule, the guards (ADR-380 hot water free, ADR-381 frost guard, window pause, SAT off) and interruptions (DHW, pause, override)
- [ ] #4 Bench run by the bench-tester with the evidence per criterion
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02: Sergeant D answered Q-ES6 in 1588947675384905824 (15:50:47.032 UTC = 16:50 local, reply op 1588947078095052934) with B (verbatim, one character; BlueFlame-ack 1588947925382205621, 'With that, all Early Stop questions are answered.'): count the skipped cycle as a no-heat cycle; after a skipped cycle the self-tune waits until the room is settled before tuning hours count, as after a stop. Register entry 741 (concept in _comms/register_entry_741_early_stop_q_es6_draft_20270102.md); design PR 759 section 4.6 final. Reading: reuse the existing TASK-3575/ADR-412 settle wait (SATcurveTune.h:89-95: SAT_CT_SETTLE_STEP_C 0.495f, SAT_CT_SETTLE_ERR_C 0.3f, MIN 2 h, MAX 4 h; satTuneSettling() SATcontrol.ino:7974-7990), triggered by the skip; no new constants; target change at switch point still normal 0.5 C rule. ALL ES ANSWERS: ES1 fixed duty cycle 20 min 3x / 15 min 4x (736); ES2 A window before switch point, holds until it (737); ES3 A live CH flame only, DHW not counted (738); ES4 A next scheduled switch point as planned, no window with schedule off/Hold/no next point (739); ES5 C PWM only, continuous does nothing (740); ES6 B skipped cycle = no-heat cycle with self-tune settle wait (741). Remaining policy readings for Robert: checkbox default off (advice off); next setpoint equal to current = not lower, no window; presets and own temperatures compare the same (one target); measured room already below the new setpoint does not change the target comparison; no next point = no window (decided ES4 A).
<!-- SECTION:NOTES:END -->
