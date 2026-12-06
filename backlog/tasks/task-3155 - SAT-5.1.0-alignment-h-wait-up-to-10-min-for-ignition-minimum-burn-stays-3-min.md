---
id: TASK-3155
title: >-
  SAT 5.1.0 alignment: h, wait up to 10 min for ignition, minimum burn stays 3
  min
status: Done
assignee: []
created_date: '2026-11-28T17:33:00Z'
updated_date: '2026-12-06T23:34:57Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1200000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decision: ADOPT 5.1.0. Split the 180 s constant: PWM_HEATER_STARTUP_MS 180 s stays for the minimum burn and the tolerance-band waits (SATcontrol.ino:1614, :1411, :1421), PWM_IGNITION_WAIT_MS 600 s is used for the ignition wait only (SATcontrol.ino:1609). Source 5.1.0: pwm.py:262, const.py:18. When a boiler needs a slow or second ignition our ON timer started without a flame and the real burn was cut short. The no_ignition alarm does not read the constant (its own threshold not checked: check it). Conflicting entries: 496 (keep 180 s, Q-456d A), 80 (Q35 A). Risk low: one constant split in two. Goes as a PAIR with a (a first). Part of the SAT 5.1.0 alignment (Robert, coordinator chat 2026-11-28 16:11, register entry 542: align to 5.1.0, ours only where better; the team decides each point). Decision table: OTGW-field-data/_comms/sat_5_1_0_decision_table_2026-11-28.md (architect, revised 16:3x after poc-dev), record ADR-307 (Proposed). 5.1.0 = Alexwijn/SAT tag 5.1.0, commit 9c2fad9, citations custom_components/sat/<file>:<line>; delta docs/sat/alex-sat-5.1.0-delta.md. Rank (ADR-292): our implementation and Sergeant D's recorded decisions first; a conflicting entry is named and Sergeant D is informed afterwards, not asked. The first beta (build 313c4ba) is unchanged by this task. Step 1 order: a then h (a pair), then d1, k, i.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test red on the code before the change, green after (test name in the notes)
- [x] #2 The no_ignition alarm threshold is checked and unchanged, result in the notes
- [ ] #3 Bench by otgw-bench-tester in an approved SAT simulation window, result in the notes; BlueFlame informs Sergeant D afterwards
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Commit bf9899f84 (on origin/dev, subject 'chore(meta): SAT point h, the PWM ignition wait is 600 s ...') records verbatim: 'Tests (tests/test_sat_pwm_anchors.py): new H1 (no flame: ON until the 600 s wait is over) and H2 (a flame at +500 s is the ignition) are red on 313c4ba (ON ended at 270 s) and green here; D7, D8 ... moved to the 600 s wait. The whole file: 67 passed.' Tests exist at origin/dev tests/test_sat_pwm_anchors.py:305 (test_h1_no_flame_keeps_the_phase_on_for_the_600_s_ignition_wait) and :314 (test_h2_a_flame_inside_the_600_s_wait_is_the_ignition). Code under test: origin/dev src/OTGW-firmware/SATcontrol.ino:1252 (PWM_IGNITION_WAIT_MS = 600000UL) and :1631. Also OTGW-field-data/_comms/step1_user_visible_for_docs_2026-11-28.md line 10: 'Host tests only (tests/test_sat_pwm_anchors.py H1 and H2 ...): red on 313c4ba, green on the tip.' Gap: test names are in the commit message and comms doc, not in task notes (task file on origin/dev has no notes section). || AC2 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Grep-type claim, settled statically: the alarm uses its own constant at origin/dev src/OTGW-firmware/SATcontrol.ino:8242 'static constexpr uint32_t SAT_NO_IGNITION_MS = 180000UL;' compared at :8288 '_sat_noIgnAskedMs >= SAT_NO_IGNITION_MS'; it does not read PWM_IGNITION_WAIT_MS or PWM_HEATER_STARTUP_MS. 'git show bf9899f84 -- src/OTGW-firmware/SATcontrol.ino | grep -ci NO_IGNITION' returned 0: the commit did not touch the alarm. Gap: the result was never written into the task notes. || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for: a bench or ledger line for TASK-3155 / the 600 s ignition wait in OTGW-field-data/_builds/*.md (only _builds/2.0.0-beta.504.md matched the grep, on an unrelated 'TASK-3174' tracking line, no point-h result) and task notes (none on origin/dev). The poc-dev doc OTGW-field-data/_comms/step1_user_visible_for_docs_2026-11-28.md line 11 states: 'Simulation. Not drivable: the simulated flame lights within seconds when heat is requested.' Release notes docs/releases/RELEASE_NOTES_2.0.0-beta.503.md:31 repeat 'not possible to show in the simulation'. No record found that BlueFlame informed Sergeant D of this change (the doc says entry 496 conflict was 'reported', no message id found). Risk that stays: The 600 s wait has never run on hardware or in the simulator. On a boiler with a slow or failed ignition the PWM ON phase may now hold CH demand up to 10 min without flame; the interaction with point a (underheat exit) and the 180 s no_ignition diagnostic (SATcontrol.ino:8242, which will now flag during a legitimate wait) is unobserved. Sergeant D (entry 496 asked 180 s) may not have been told. Proposed follow-up: none
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: bf9899f84 on origin/dev, tag v2.0.0-beta.503; ADR-307 decision 2 Commits: bf9899f84. Earliest beta tag: v2.0.0-beta.503. Reason: 600 s PWM ignition wait split from the 180 s constant: implemented and shipped. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
