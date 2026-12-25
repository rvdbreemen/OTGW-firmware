---
id: TASK-3867
title: docs/sat/firmware-sat-spec.md describes the SAT code of today
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-25T19:14:40Z'
updated_date: '2026-12-25T22:07:05Z'
field_updated_at:
  status: '2026-12-25T22:00:56.126Z'
  assignee: '2026-12-25T22:00:56.126Z'
  content: '2026-12-25T22:07:05.044Z'
labels:
  - sat
  - docs
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3823000
workflow_history:
  - at: '2026-12-25T19:14:44Z'
    status: To Do
  - at: '2026-12-25T22:00:56Z'
    from: To Do
    status: In Progress
    checked: {ac: [5]}
  - at: '2026-12-25T22:02:58Z'
    checked: {ac: [2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
docs/sat/firmware-sat-spec.md says at the top that it describes commit 51df6b486 (2.0.0-alpha.455). Later changes were added piece by piece, so the text and its citations no longer belong to one version of the code.

Order of Robert, 2026-12-25, about 20:11, as passed on by the coordinator (not a literal quote): bring the document up to date with the firmware of today; this firmware is leading, others follow.

How:
- The code is 3e6b7e4b6 on dev (2.0.0-beta.895).
- The coordinator has the sections rewritten and checked. otgw-docs lands the file: tests, commit, push slot.
- The document describes what the code does. A difference between the code and a recorded decision is listed in the notes of this task and goes to the coordinator. It is not smoothed over in the text.
- No firmware change in this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every section of docs/sat/firmware-sat-spec.md is checked against commit 3e6b7e4b6; each statement about behaviour has a file:line citation that points to the right place in that commit, and the header of the document names this commit and version
- [x] #2 A second reader, who did not write the section, has checked every section against the code; the notes name per section what was found and what was changed
- [ ] #3 The document describes only what is in the code: settings, topics and functions that no longer exist are removed or named as removed
- [ ] #4 The decision register is cited by entry number only; no text of the register is in the document
- [x] #5 The SAT tests pass with the new file, tests/test_sat_ch_signals.py, tests/test_sat_ground_truth_block.py and tests/test_sat_rest_contract_1496.py included, and evaluate.py --quick shows no new FAIL
- [ ] #6 After RC3 a second round covers the SAT changes of the builds after beta.895 up to and including 933; the header then names the new commit
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 otgw-docs, the order in Robert's own words, typed at 20:11: "Er is een specificatie van SAT in de documentatie. Kijk naar de huidige firmware implementatie en update de documentatie die je hebt in vorm van de specificatie. Kortom, het wordt tijd om de specificatie bij te werken naar de laatste stand van zaken. Deze firmware is de bleeding edge. Alle andere volgen." Scope by the coordinator, 20:15: only firmware-sat-spec.md.

2026-12-25 otgw-docs, the new text of docs/sat/firmware-sat-spec.md is committed with this note. It describes 3e6b7e4b6 (2.0.0-beta.895). It is a description from reading the code; nothing in it was run on a unit or measured. sha256 of the file with LF line endings: 0422d3c9763e0d70f2a9e77ae93d9d19368568a08afcb3edaa5f7da436457ac0.

Second read per section, by a reader who did not write it. Corrected places: section 1 (start-up and timing) 17; section 2 (PID) 8; section 3 (heating curve) 14; section 4 (PWM and modulation) 17; section 5 (flame and cycles) 13; section 6 (areas, presets, windows) 13; section 7 (solar gain, summer, history) 17; section 8 (boiler, hot water, limits, defaults) 13. Section 9 (interfaces): 145 units of text read against the code, corrections made in that section.

What was found, in short. 1: no CS=0 and no MI=500 at start, 60 s silence, then a restart decision and the gates. 2: the PID has its own 60 s timer, the integral is halved once outside the deadband, gains have other factors. 3: coefficient default 2.0, outside temperature valid 1 hour, underfloor default maximum 50. 4: the control mode command accepts only off, minimum burn 180 s (heat pump 600 s), tolerance band. 5: end-of-cycle verdicts change the mode, the overshoot switch needs a flame. 6: presets and the window switch survive a restart, the room source is a setting. 7: low boiler output is flame off or modulation of 20 percent or less, no solar offset in ECO. 8: outside commands are refused while SAT is on, SH= for a chosen maximum. 9: the interfaces of today.

Limits of the second read. Every file:line citation points to an existing place in 3e6b7e4b6 (4212 checked by script), but not every citation was compared with its sentence: long ranges and lists were read in part. Of the ADRs mostly only the status and title were checked. The register was searched by keyword, not read in full. For section 9 it is not proven that the list of MQTT topics and discovery entries is complete. So criterion 1 stays open.

Differences between the code and an Accepted ADR or a decision, found in the read. (a) ADR-197 decision 7: the PID state is saved every 5 minutes, decided is every 15 minutes and only on a change: TASK-3872. (b) ADR-197 decision 7: the restore waits for the clock; TASK-1415 kept that on purpose, the ADR text is behind. (c) ADR-197 decisions 1 and 2: other rounding and other gain factors; register entries 477, 480, 490 and 666 back the code, the ADR text is behind. (d) ADR-250: in a band pause the exits from PWM do not count; register entry 705 confirms the code for the saturation exit, the ADR has to follow. (e) Decided and not in this commit: entries 697, 699, 700, 701 and 702 (ADR-374, 379, 381, 380 and 383).

Other findings, from reading only, not decided. The 45 C fallback after 2 hours cannot be reached: TASK-3871. A 16-bit counter of flow and return samples (SATcycles.ino:107, :1282-1283) may wrap in a long burn and disturb the mean per cycle; the pass rate was not measured. A save of the PID state before the clock is set may replace a good file; not checked on a unit.

Criterion 4: a script compared the text with the register in runs of 8, 10 and 12 words; the hits read (runs of 10 words) are ordinary technical phrases and an ADR title, no quote. The older appendix, which this change did not rewrite, still has two words between quotation marks with a question id. So criterion 4 stays open.

Tests on the new file, in wt-satspec at 3e6b7e4b6 with only this file changed, 2026-12-25 22:34: test_sat_ch_signals, test_sat_ground_truth_block and test_sat_rest_contract_1496: 4, 7 and 17 tests, OK. evaluate.py --quick: 121 checks, 113 passed, 0 warnings, 0 failed, 8 info. The other SAT tests were not run: no firmware file changed.

2026-12-25 otgw-docs, criterion 2 ticked with the word of the coordinator, 23:03: a second reader has read all nine sections. What was found and changed per section, and the limits of that read, are in the notes above. The reports of sections 1 to 8 were opened by otgw-docs; for section 9 the source is the message of the coordinator.

2026-12-25 otgw-docs, follow-up on the differences (b) and (c) with ADR-197 above: they are settled in ADR-408, Accepted, which changes ADR-197 and ADR-198. Of ADR-197 only (a) stays, and TASK-3872 brings the code in line.
<!-- SECTION:NOTES:END -->
