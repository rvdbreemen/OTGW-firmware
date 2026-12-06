---
id: TASK-3159
title: 'SAT 5.1.0 alignment: b and f, revisit with a capture count after step 1 and 2'
status: Done
assignee: []
created_date: '2026-11-28T17:51:00Z'
updated_date: '2026-12-06T23:35:41Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1204000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Points b and f: KEEP OURS FOR NOW, revisit with data (low priority). b: when heating demand stops 5.1.0 pauses PWM instead of ending it (heating_control.py:302, pwm.py:132-143); ours ends PWM (entries 12, 462, ADR-305). High risk (three code paths, a second change of a rule Robert accepted on 28 Nov, a restart in a pause would resume PWM). Count in the archived captures how often a heating restart after a pause overshoots into PWM within 10 min. f: after a restart PWM resumes in its off phase (pwm.py:167-190) needs a wall-clock stamp in flash (about 3 to 4 writes per hour, poc-dev estimate) and a valid time at boot; the gain is one burn per restart and restarts are rare (entry 462: the gateway rarely restarts). Revisit together with b (the same PWM state model). Conflicting entries: 12, 190, 462, 43, 121, 140, 363. The summer pause (entry 190) stays ours in any case. Part of the SAT 5.1.0 alignment (Robert, coordinator chat 2026-11-28 16:11, register entry 542: align to 5.1.0, ours only where better; the team decides each point). Decision table: OTGW-field-data/_comms/sat_5_1_0_decision_table_2026-11-28.md (architect, revised 16:3x after poc-dev), record ADR-307 (Proposed). 5.1.0 = Alexwijn/SAT tag 5.1.0, commit 9c2fad9, citations custom_components/sat/<file>:<line>; delta docs/sat/alex-sat-5.1.0-delta.md. Rank (ADR-292): our implementation and Sergeant D's recorded decisions first; a conflicting entry is named and Sergeant D is informed afterwards, not asked. The first beta (build 313c4ba) is unchanged by this task. Step 1 order: a then h (a pair), then d1, k, i.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Capture count for b (overshoot restarts after a pause) in the notes
- [x] #2 Decision for b and f with the numbers
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): OTGW-field-data/_comms/adr307_bf_capture_count_2026-12-04.md:7 "heating restarted 52 times after a pause and the control switched continuous to PWM within 10 min after **44** of them (85 %); the median is 330 s, the shortest 90 s, the longest 450 s"; same file :40 "Restarts 52; events 44; 8 restarts did not overshoot into PWM within 10 min." Recorded at origin/dev in docs/adr/ADR-307-...-amends-adr-305.md:188-198 (Verification, 'Capture count for (b) and (f)': 52 restarts, 44 within 10 min, 90/330/450 s, limits incl. 'unit reboots are not counted, so there is no evidence for (f)'), and ADR-307:236 'Count done 2026-12-04: 44 of 52'. || AC2 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): docs/adr/ADR-307-...-amends-adr-305.md:236 at origin/dev: "(b) and (f) are revisited after steps 1 and 2 - Answered 2026-12-04 by Sergeant D (entries 593 and 594): (b) B, see ADR-323; (f) A, no change. ... Count done 2026-12-04: 44 of 52"; ADR-307:121 (b) amended by ADR-323, implemented by TASK-3255 (satPwmPauseOnHeaterOff). Register at the pinned submodule commit c4bab33a6, sergeant-d-corrections.md:11460 "## 593. Q-PWMPAUSE1a answered B by Sergeant D ... (Sergeant D, 2026-12-04 12:55 UTC ...)" and :11481 "## 594. Q-PWMBOOT1a: Sergeant D answered A (our reading, no reply link): PWM starts fresh after a restart ... (Sergeant D, 2026-12-04 13:48 UTC ...)".
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: ADR-307 open questions b and f answered 2026-12-04; TASK-3255 implements b (43db88780 is a different docs commit, I; 7cc3c92bc/75c2de4ef per analyst, not opened) Commits: 7cc3c92bc, 75c2de4ef. Reason: Capture count done and decision for b and f recorded in ADR-307 (accepted). Medium confidence: counts commits not reopened here. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
