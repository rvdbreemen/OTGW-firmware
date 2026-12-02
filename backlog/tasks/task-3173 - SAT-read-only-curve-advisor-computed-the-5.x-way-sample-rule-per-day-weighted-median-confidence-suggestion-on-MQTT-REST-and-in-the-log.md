---
id: TASK-3173
title: >-
  SAT: read-only curve advisor computed the 5.x way (sample rule, per-day
  weighted median, confidence, suggestion), on MQTT/REST and in the log
status: To Do
assignee: []
created_date: '2026-11-29T07:32:00Z'
updated_date: '2026-11-29T09:32:00Z'
labels:
  - sat
  - mqtt
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1208000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-29 08:24/08:25 (relayed by the coordinator): use the 5.1.0 approach, publish as MQTT values, decide the advice the same way, and put the output in the logging. Read-only: never feeds the tuner or control. Changes entry 548 (register entry by BlueFlame first). Reference: Alex's SAT 5.1.0, tag 9c2fad9 (other-projects/SAT-develop in the otgw-architect worktree; the main tree still has the older develop ba515c8). Design: OTGW-field-data/_comms/curve_advisor_5x_port_design_2026-11-29.md. After beta.504 is on origin/dev. Builds on TASK-3163 (ADR-310 amended, stays Proposed). Open decision before code: B1 drop all samples on every coefficient change vs B2 keep implied coefficients across self-tune steps (recommended).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The correction is unclamped praw rounded to 0.1 (pid.py:152-157), shown by a test where clamped and unclamped differ
- [ ] #2 Self-tune and control unaffected: existing tuner and PID tests pass unchanged and a test or grep shows the advisor writes no setting or control state
- [ ] #3 Static DRAM and flash deltas measured from old vs new esp32-combo build and reported in bytes; RAM budget 600 B; KEEP_LIST total unchanged (static_assert)
- [ ] #4 Logging round trip: SATADVS/SATADVD/SATADVE/SATADVX lines from the real format code parse in scripts/sat_log_to_csv.py and the resulting CSV fed to the oracle gives the same advice; lines use F/PSTR, no String, telnet only; measured volume reported
- [ ] #5 MQTT topics under sat/curve_tune/advice_7d/ (state, confidence, estimated, suggested, median_correction, sample_count, sample_days, daily/0..6) and the REST object present; docs/api/MQTT.md and REST docs updated; no HA discovery row added
- [ ] #6 Bench on .63 by otgw-bench-tester (prerelease, SAT debug on, >= 2 h steady heating): SATADVS lines appear, sample_count grows, state insufficient_samples with a reason, and SATTICK cs/pid unchanged against the run before
- [ ] #7 Oracle match, part a: on a fixture where every daily value, estimate and count is at least 0.05 from a rounding step, the +-0.2 threshold and the 60/180 limits, with no window-edge day, the real C++ advisor gives EXACTLY the same state, confidence, estimated, suggested, sample_days and sample_count as advisor_port.py and SAT-develop heating_curve.py on the same samples; red on b4467c7e8, green on the change
- [ ] #8 Oracle match, part b: named boundary cases with their stated deviation: A3 binning (estimated/suggested off by at most one 0.1 step), A5 confidence even-count tie, A9 window edge (whole days vs rolling 168 h), A6 median_correction within 0.2 C
- [ ] #9 Host test of the sample gate: each 5.1.0 condition (valves open, no solar gain, no hot water, driving room incl. cold floor and burn within a PWM period, sun below 0, room error 0.2, steady 1800 s range 0.4, median error 0.2, target settled 1800 s, shape 4, one sample per 60 s) rejects on its own, red/green
- [ ] #10 Coefficient change, B2 (Robert, DM 1576502415773933589): samples store the absolute implied coefficient and are kept across a coefficient change; after any change (self-tune or manual) no sample is taken for 3 h (RECOMMENDATION_COEFFICIENT_SETTLE_SECONDS, heating_curve.py:22, :189); host test red/green for a self-tune step and a manual change; the deviation from 5.1.0 (heating_curve.py:160-163 keeps no samples) is named in docs and in the ADR
- [ ] #11 Breaking rename (Robert 2026-11-29 10:15, relayed by the coordinator: 'Direct hernoemen', no aliases): MQTT sat/curve_tune/advice_7d/coeff and days_with_data and the REST curve_tune.advice_7d fields coeff and days_with_data no longer exist; estimated and sample_days replace them; a host test shows the old names are absent (red on beta.504 source a8a598948, green on the fix); the release notes of the shipping build have a BREAKING line naming old and new names and that the value changes from the median of daily weighted means to the median of daily weighted medians
- [ ] #12 Defined reset path for the advice store: one command (REST and MQTT, or the existing SAT/settings reset; the implementer names which in the plan and ADR-310 records it) clears the RAM ring/histograms AND /sat_advice7d.json together, after which REST/MQTT show state insufficient with sample_days 0; deleting the file alone is not a reset (bench finding 2026-11-29 10:20, relayed by the coordinator: a file deleted at runtime left advice ok days 2 until reboot, because satAdviceRestore loads the file once per boot)
- [ ] #13 Host test, red on beta.504 source a8a598948 and green on the fix: (a) the reset clears ring and file in one step, (b) a restore from a missing or empty file leaves an empty ring, so the next save cannot write back stale days and REST shows insufficient; ring and file contents agree after each step
- [ ] #14 scripts/otgw_capture.py SWEEP_FILES (:3335-3339 at 95ee1fc3c, today without it) includes /sat_advice7d.json; a host test on the list goes red without the entry and green with it
- [ ] #15 SATADVS/SATADVD/SATADVE/SATADVX are in the KINDS of scripts/sat_log_to_csv.py (:22 at 95ee1fc3c lists only SATTICK..SATTUNE) and a captured telnet log with those lines ends up as csv rows (same round trip as the logging AC)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-architect 2026-11-29 08:4x. Approximations against 5.x (SAT-develop ba515c8), plain words for BlueFlame and Sergeant D: A1 one room only, no multi-area room choice; A2 the steady check uses one room error per minute, not every control update; A3 the daily middle value is taken from 0.05-wide bins (at most 0.025 off before rounding to 0.1); A4 our coefficient range is 0.1 to 5, theirs 0.1 to 12; A5 confidence checks the share of samples in cold enough weather (shape 8 or more) per day instead of the middle shape of all samples, which differs only in a tie; A6 the median flow correction is the middle of the daily middles (0.2 C bins), not the middle of all samples; A7 no wind values; A8 only finished days are stored on flash, today's samples are lost on a restart; A9 the 7 days are whole calendar days, theirs is a rolling 168 hours. Open: B1 or B2 (Robert, DM by the coordinator 08:40). 5.x code check: a coefficient change takes effect through an options reload (__init__.py:62, :108-110); the new advisor then finds a different stored coefficient, keeps no samples and starts a 3 h settle (heating_curve.py:160-163, :22, :189). So ALL stored samples go, not only a settle window. The 30 min in 5.x is the separate target settle (const.py:29) and the steady window (heating_curve.py:29).

otgw-architect 08:5x correction: the first design version read the stale 5.0.1 copy (develop ba515c8) in the main tree; re-checked against 5.1.0 (9c2fad9): heating_curve.py, temperature/history.py, solar_gain.py identical; demand_control.py sample rule same logic at :734-767 (driving room :769-, cold floor :773, request tolerance :776), const.py COLD_SETPOINT :41, heating_control.py burned_within_pwm_period :471-479, __init__.py reload :64, :122-124, pid.py output :152-157 unchanged. The coefficient reload rule (heating_curve.py:160-163) is the same in both.

otgw-architect 08:5x: B2 chosen by Robert (DM 1576502415773933589, relayed by the coordinator 08:38). Approximation list gets B2: our advisor keeps stored samples across a coefficient change (absolute implied coefficient) and only skips 3 h after each change; 5.1.0 keeps no samples after a change (heating_curve.py:160-163). The oracle fixtures of AC7/AC8 use a constant coefficient, because there the two differ by design. ADR-310 decision 9 (amendment draft, local, Proposed) carries the same text.

2026-11-29 10:2x otgw-architect: Robert chose the rename WITHOUT aliases (CLI 10:15, relayed by the coordinator; the coordinator and I had advised aliases). beta.504 is published with advice_7d/coeff and days_with_data, so this is a breaking change for HA automations that use them. AC5 topic list already uses the new names; new AC covers absence of the old names and the BREAKING release-note line. ADR-310 decision 9 amended to match. The register entry for this choice is written by otgw-docs.

2026-11-29 10:4x otgw-architect: register citations for the rename (register main ef847df, from otgw-docs 10:20; I did not open the entries): entry 568 = Robert's decision 'Direct hernoemen' (coeff to estimated, days_with_data to sample_days, no aliases). Entry 569 = NOTE, otgw-architect's design detail: the value moves to the 5.1.0 meaning, plus the BREAKING release-note line and the rejected aliases. 569's open point is closed here: the 5.1.0 median of daily weighted medians is heating_curve.py:341-356 (per day weighted_median of coefficient_delta, weight = shape) and :276 (the median over the qualifying days), opened in 5.1.0 9c2fad9 in this session. The meaning change follows from Robert 08:24 'the same approach as 5.1.0' (relayed), and not from his 10:15 words.

2026-11-29 10:2x otgw-architect, coordinator 10:28 (Robert asked in #dev-sat-mqtt whether advisor info is in the captures): today it is not. /sat_advice7d.json is missing from SWEEP_FILES (otgw_capture.py:3335-3339) and sat_log_to_csv.py KINDS (:22) has no SATADV* kind; both opened at 95ee1fc3c. The file already exists in beta.504, so the SWEEP_FILES line could also ship ahead of TASK-3173 as a one-line tooling fix, if the coordinator wants it sooner.

2026-11-29 10:3x otgw-architect: TASK-3177 split out (Robert 1576529927514103920: 'Yes add daily log lines in next build for the advice.'). TASK-3177 ships first and owns: the SATADV daily + boot line (method=mean), the sat_log_to_csv.py SATADV kind, and /sat_advice7d.json in SWEEP_FILES. For TASK-3173 this means: the SWEEP_FILES AC is met by TASK-3177 (verify, do not duplicate); TASK-3173 switches the SATADV line to method=median and adds median_correction to it, and its own SATADVD per-day line carries the per-day detail. No second advice summary line per day.
<!-- SECTION:NOTES:END -->
