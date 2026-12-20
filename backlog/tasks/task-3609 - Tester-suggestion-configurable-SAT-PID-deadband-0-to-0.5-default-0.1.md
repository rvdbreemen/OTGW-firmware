---
id: TASK-3609
title: 'Tester suggestion: configurable SAT PID deadband (0 to 0.5, default 0.1)'
status: To Do
assignee: []
created_date: '2026-12-20T10:13:20Z'
updated_date: '2026-12-20T12:03:58Z'
labels:
  - sat
  - needs-maintainer-ok
dependencies: []
priority: low
ordinal: 3600000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester will_85903 suggested in #beta-testing (message 1584150977089503232) a user setting for the SAT PID deadband, range 0 to 0.5, default 0.1. Register entry 76 (Sergeant D, Q26) made the deadband a fixed 0.1 and removed the earlier user setting (0.05 to 2.0), and entry 277 says the integral behaviour stays as thermo-nova. This is a suggestion only: no implementation until Sergeant D and Robert decide.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Sergeant D decides, through the question rules of sat-ground-truth.md, whether the deadband becomes a user setting; the answer is recorded in the register before any code
- [ ] #2 If yes: a plan with range, default, the 2 x deadband curve threshold (SATcontrol.ino:6605) and the zone PIDs named, and its own task; if no: this task is closed with his words quoted
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Source: #beta-testing thread under will_85903's post 1584128402867224637. Sergeant D: setpoint change resets integral and derivative; the integral works only inside the deadband, a fixed value of 0.1. will_85903 (1584150977089503232) proposes a setting of 0 to 0.5, default 0.1. Relayed by the coordinator; the messages were not re-read by the architect.

Code, read at origin/dev 2ecd7c83c: the deadband is the constant SAT_PID_DEADBAND = 0.1 (SATtypes.h:496), used by the integral (SATpid.ino:281-300), the derivative (SATpid.ino:_pidUpdateDerivative), the zone PIDs (SATcontrol.ino:3931) and, doubled, the curve recommendation threshold (SATcontrol.ino:6605). A target that changes by 0.0495 C or more (SAT_TARGET_CHANGE_MIN_C, SATtypes.h:503) calls satResetControlState() (settingStuff.ino:1377; SATcontrol.ino:2295), applied by satApplyControlStateReset() (SATcontrol.ino:3819) which zeroes the integral and the raw derivative (satPidResetTerms, SATpid.ino:182) and the zone integrals. So both of his statements match the firmware.

Register: reset on target change is entries 73 (Q23, follow thermo-nova) and 157; the fixed deadband is entry 76 (Q26, fixed 0.1, the 0.05-2.0 user setting removed) and entry 28; entry 277 says the integral behaviour stays as thermo-nova. Nuance: outside the band the integral is not 0 but halved once and held (entries 329 and 333, ADR-259, SATpid.ino:293-296), so a held half integral still adds to the output. A user setting for the deadband would reverse entry 76: Sergeant D decides, never decided by agents.

Tester context (will_85903, #beta-testing message 1584157188430102569, relayed by the coordinator, not re-read): his shown 22 is really 21, because his thermostat reads about 1 degree off and has no calibration option. Setpoints below 22 are his night setting; his wife turns it up to 23 (shown 22) in the day. He would like to try the deadband to see whether it removes the undershoot. Our 24 h numbers (undershoot only at a set of 22 or more) therefore describe day periods after the night setback, not a different regime. Fact only, no decision.

Sergeant D reply (#beta-testing, message 1584179090183819315, 2026-12-20 13:02 local, to will_85903 1584150977089503232), verbatim as relayed: "I am a bit skeptical about increasing the deadband, because the influence of the integral will create a disturbance rather than helping to reach and keep the room temperature around the setpoint." Our reading, an interpretation and not a decision: he leans against a larger or configurable deadband (entries 76 and 277). No question was put to him. Status: Sergeant D skeptical, no decision yet; entry 76 stands.
<!-- SECTION:NOTES:END -->
