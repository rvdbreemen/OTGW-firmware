---
id: TASK-3173
title: >-
  SAT: read-only curve advisor computed the 5.x way (sample rule, per-day
  weighted median, confidence, suggestion), on MQTT/REST and in the log
status: Done
assignee:
  - '@claude'
created_date: '2026-11-29T07:32:00Z'
updated_date: '2026-12-22T06:42:51Z'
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

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN 2026-12-02 (otgw-dev; no code yet; for architect + Robert). Reference for every SAT statement: Alexwijn/SAT 5.1.0 (tag 9c2fad9a7, 2026-11-25), checked 2026-12-02: 5.1.0 is the newest tag (gh api repos/Alexwijn/SAT/tags: 5.1.0, 5.0.0, 4.2.1). Citations are custom_components/sat/<file>:<line> at that tag, opened in wt-3177/other-projects/SAT-develop this session: heating_curve.py:20-37 constants (window 7 d, sample interval 60 s, settle 3 h, min days 2, high-confidence days 3, min samples 180, min daily 60, min shape 4, max error 0.2, steady 1800 s range 0.4, tolerance 0.5, sun < 0.0, reliable shape 8, hold 0.2, step limit 0.5/0.5, agreement 2/3), :160-163 coefficient change drops samples (B2 deviates), :179 sample interval, :189 settle, :222 prune, :266-290 _evaluate (daily estimates >= 60, median of daily deltas, >= 2 days and >= 180 samples, agreement, reliable = median shape of ALL samples >= 8), :367-398 estimated/recommendation/confidence/suggested; demand_control.py:734-767 sample gate; pid.py:152-157 output = round(curve+P+I+D, 1) unclamped. Design: OTGW-field-data/_comms/curve_advisor_5x_port_design_2026-11-29.md (otgw-architect, 16 KB; B2 decided by Robert; Direct rename decided; A1-A9 approximations stated there).

FINDING 1 (oracle): OTGW-field-data/_replay_tools/poc_dev_window/advisor_port.py (97 lines) is NOT usable as the AC7/8 oracle as it stands: it is a port of develop ba515c8 / manifest 5.0.1 (its own header says 5.1.0 is not on the machine), it is an open-loop replay of a sattick.csv (no sun column: sun filter off or a clock proxy; no settle; no driving-room), and it has no confidence/median_correction/state/suggested path against 5.1.0. Work item 0: extend it to a pure-Python mirror of 5.1.0 heating_curve.py:_evaluate + the demand_control gate on an explicit sample list (time, error, praw, curve, shape, plus the gate inputs), each rule annotated with its 5.1.0 file:line, and store it in the repo as scripts/sat_advisor_oracle.py (the oracle must live next to the test, not in the field-data repo). It is a hand-port, not 5.1.0 itself (5.1.0 needs Home Assistant); say so in the test header. What it proves: the AGGREGATION on identical samples, not that our PID equals 5.x's (entries 28/556 differ by design).
FINDING 2 (entry 548): the task says it changes entry 548; 548 is not readable in this tree (private submodule docs/sat/decisions). Coordinator is asking otgw-docs. NO CODE until a register entry that names 548 exists (SAT rule, design doc 'Register check').
FINDING 3 (overlap with TASK-3177, commit 9b93bb8ce on lane/task-3177-satadv): SATADV already prints ev=boot|day ... daily=v0..v6 method=mean from the 3163 weighted-mean ring. 3173 replaces the store, so (c) changes method=mean to method=median, daily= to the per-day weighted medians, estimated/sample_days/hours to the 3173 definitions, and ADDS SATADVS/SATADVD/SATADVE/SATADVX; the SATADV line and its csv kind/sweep entry stay (AC14/15 of 3173 are partly done by 3177: SWEEP_FILES entry and SATADV kind; 3173 adds the four other kinds). Land 3177 first, then rebase 3173 on it.
FINDING 4 (TASK-3178 neighbour): 3178 adds {"/sat_pwm_state.json",16} to KEEP_LIST (sum 12636); 3173 AC3 says KEEP_LIST total unchanged: the file /sat_advice7d.json is NOT in KEEP_LIST (ADR-310 decision) and stays out; the 7 closed days (~300 B) fit the 448 B SAT_CA_FILE_BUF. Rebase order 3178 after the flip, then 3177, then 3173.

COMMITS (each: red/green host tests on the REAL code blocks, evaluate --quick, own bump, architect second read; none builds before a slot; bench via the bench-tester; effort in hours of my work, excl. waiting):
(a) STORE + GATE + EVALUATION, no outputs yet (AC1,2,7,8,9,10, and the DRAM part of 3): new pure block satAdvice5x (histograms of implied coefficient 0.05 bins and correction 0.2 bins, 7 closed days of {count, count shape>=8, median coeff, median correction}, 30-entry 1-minute error ring, timestamps) in SATcurveTune.h/SATcontrol.ino next to the 3163 block; the 11-condition gate in the glue (valves, solar, hot water, driving room incl. cold floor and a burn within a PWM period, sun below 0 only when valid, |error|<=0.2, steady 1800 s range 0.4 with >=3 samples covering 80 %, median error<=0.2, target settled 1800 s, shape>=4, one per 60 s) from existing state (state.sat.bValvesOpen, bSolarGainActive, fSunElevation, fError, _sat_requestedSetpoint, _bs_flameOffMs, satGetColdSetpoint), correction = unclamped round(praw,0.1) (AC1); B2: implied coefficient stored absolute, kept across any coefficient change, 3 h no-sample settle after a self-tune or manual change (AC10: satCurveTuneNoteManualChange + the tuner's own step); evaluation per 5.1.0 :266-398 incl. >=180 samples, confidence, suggested, median_correction; scripts/sat_advisor_oracle.py + tests/test_sat_advisor_5x.py (exact-match fixture AC7, named boundary cases A3/A5/A6/A9 with stated deviation AC8, one test per gate condition AC9 red/green by mutant, correction clamp test AC1, advisor-writes-nothing grep AC2). ~12-16 h.
(b) OUTPUTS + BREAKING RENAME (AC5, AC11): MQTT sat/curve_tune/advice_7d/{state,confidence,estimated,suggested,median_correction,sample_count,sample_days,daily/0..6} flat on change not retained (ADR-101; ADR-088 burst windowing check); REST curve_tune.advice_7d same fields; coeff and days_with_data removed outright (no alias, Robert 'Direct hernoemen'), host test shows old names absent; docs/api/MQTT.md + REST docs + release-notes BREAKING line; no HA discovery row. ~5-7 h.
(c) RESET PATH + LOGGING (AC4, AC12-15 remainder, AC13): one reset: I propose the existing SAT state reset path plus an MQTT/REST command 'advice_reset' (decide with architect, record in ADR-310 amendment) that clears RAM and /sat_advice7d.json together; restore from a missing/empty file leaves an empty ring (red on a8a598948 per AC13); SATADV method=median, SATADVS/D/E/X lines (PSTR, no String, telnet only, volume measured), sat_log_to_csv KINDS +4, round trip: csv fed to the oracle gives the same advice (AC4). ~5-7 h.
Then (d) not code: build size/DRAM delta (AC3 bytes, RAM budget 600 B) after a build slot; bench by bench-tester (AC6 >=2 h steady heating, SATTICK cs/pid unchanged vs the run before). Total ~22-30 h of work in 3 commits. ADR-310 amendment by the architect before (a) is accepted.
SCOPE NOTE for Robert: breaking MQTT/REST rename after beta.504 is public; 2.0.0 or 2.1.0 is his call. OPEN QUESTIONS (none are mine to decide): (1) entry 548 recorded? (2) 2.0.0 vs 2.1.0; (3) reset command surface (REST+MQTT vs existing reset).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-architect 2026-11-29 08:4x. Approximations against 5.x (SAT-develop ba515c8), plain words for BlueFlame and Sergeant D: A1 one room only, no multi-area room choice; A2 the steady check uses one room error per minute, not every control update; A3 the daily middle value is taken from 0.05-wide bins (at most 0.025 off before rounding to 0.1); A4 our coefficient range is 0.1 to 5, theirs 0.1 to 12; A5 confidence checks the share of samples in cold enough weather (shape 8 or more) per day instead of the middle shape of all samples, which differs only in a tie; A6 the median flow correction is the middle of the daily middles (0.2 C bins), not the middle of all samples; A7 no wind values; A8 only finished days are stored on flash, today's samples are lost on a restart; A9 the 7 days are whole calendar days, theirs is a rolling 168 hours. Open: B1 or B2 (Robert, DM by the coordinator 08:40). 5.x code check: a coefficient change takes effect through an options reload (__init__.py:62, :108-110); the new advisor then finds a different stored coefficient, keeps no samples and starts a 3 h settle (heating_curve.py:160-163, :22, :189). So ALL stored samples go, not only a settle window. The 30 min in 5.x is the separate target settle (const.py:29) and the steady window (heating_curve.py:29).

otgw-architect 08:5x correction: the first design version read the stale 5.0.1 copy (develop ba515c8) in the main tree; re-checked against 5.1.0 (9c2fad9): heating_curve.py, temperature/history.py, solar_gain.py identical; demand_control.py sample rule same logic at :734-767 (driving room :769-, cold floor :773, request tolerance :776), const.py COLD_SETPOINT :41, heating_control.py burned_within_pwm_period :471-479, __init__.py reload :64, :122-124, pid.py output :152-157 unchanged. The coefficient reload rule (heating_curve.py:160-163) is the same in both.

otgw-architect 08:5x: B2 chosen by Robert (DM 1576502415773933589, relayed by the coordinator 08:38). Approximation list gets B2: our advisor keeps stored samples across a coefficient change (absolute implied coefficient) and only skips 3 h after each change; 5.1.0 keeps no samples after a change (heating_curve.py:160-163). The oracle fixtures of AC7/AC8 use a constant coefficient, because there the two differ by design. ADR-310 decision 9 (amendment draft, local, Proposed) carries the same text.

2026-11-29 10:2x otgw-architect: Robert chose the rename WITHOUT aliases (CLI 10:15, relayed by the coordinator; the coordinator and I had advised aliases). beta.504 is published with advice_7d/coeff and days_with_data, so this is a breaking change for HA automations that use them. AC5 topic list already uses the new names; new AC covers absence of the old names and the BREAKING release-note line. ADR-310 decision 9 amended to match. The register entry for this choice is written by otgw-docs.

2026-11-29 10:4x otgw-architect: register citations for the rename (register main ef847df, from otgw-docs 10:20; I did not open the entries): entry 568 = Robert's decision 'Direct hernoemen' (coeff to estimated, days_with_data to sample_days, no aliases). Entry 569 = NOTE, otgw-architect's design detail: the value moves to the 5.1.0 meaning, plus the BREAKING release-note line and the rejected aliases. 569's open point is closed here: the 5.1.0 median of daily weighted medians is heating_curve.py:341-356 (per day weighted_median of coefficient_delta, weight = shape) and :276 (the median over the qualifying days), opened in 5.1.0 9c2fad9 in this session. The meaning change follows from Robert 08:24 'the same approach as 5.1.0' (relayed), and not from his 10:15 words.

2026-11-29 10:2x otgw-architect, coordinator 10:28 (Robert asked in #dev-sat-mqtt whether advisor info is in the captures): today it is not. /sat_advice7d.json is missing from SWEEP_FILES (otgw_capture.py:3335-3339) and sat_log_to_csv.py KINDS (:22) has no SATADV* kind; both opened at 95ee1fc3c. The file already exists in beta.504, so the SWEEP_FILES line could also ship ahead of TASK-3173 as a one-line tooling fix, if the coordinator wants it sooner.

2026-11-29 10:3x otgw-architect: TASK-3177 split out (Robert 1576529927514103920: 'Yes add daily log lines in next build for the advice.'). TASK-3177 ships first and owns: the SATADV daily + boot line (method=mean), the sat_log_to_csv.py SATADV kind, and /sat_advice7d.json in SWEEP_FILES. For TASK-3173 this means: the SWEEP_FILES AC is met by TASK-3177 (verify, do not duplicate); TASK-3173 switches the SATADV line to method=median and adds median_correction to it, and its own SATADVD per-day line carries the per-day detail. No second advice summary line per day.

SCOPE DECISION 2026-12-02 (Robert, answer A, DM 1577690394823491627, reply to the coordinator's question 1577685026026561707): TASK-3173 moves to milestone 2.1.0. Reasons: the breaking rename (coeff to estimated, days_with_data to sample_days, no aliases, entry 568) lands after the public beta.504, effort is 22-30 h in three commits, and the 5.1.0 port needs a new Python oracle. Plan commit stays local on lane/task-3173-plan (docs-only) for the next docs push.

Register mapping (from otgw-docs, private register 581): entry 548 is the OLD design (Robert 28 Nov 19:48 UTC, 'Go' for the read-only implied coefficient after the beta, no SAT behaviour change, no 1:1 advisor port; its task was TASK-3163). Entry 564 (Robert 29 Nov 08:24) AMENDS 548 to the 5.1.0 approach, so the blocker 'entry 548 first' is replaced by 564-570. AC coverage: AC1, AC7-AC9 (sample rule, per-day weighted median, confidence, 5.1.0 tag 9c2fad9) = 564 + 567 (line corrections); AC10 (B2, samples kept across coefficient changes, conscious deviation) = 566; AC11 (rename, no aliases) = 568; AC4/5/14/15 (logging, topics, capture sweep, csv kinds) = 570 (daily log lines in the build after beta.504) + 569 (architect design detail, not Robert's words); AC2/3/6 (read-only, budgets, bench) = 548 + 564; AC12/13 (reset path) have no entry yet. Also relevant: 546, 550, 551, 552, 565. Caveat: 548 cites entries 165 and 228 for the self-tune band: 165 (coefficient change max +-0.2) fits, 228 does not (heat-pump PWM 60 min; ADR-228 is probably the mixup). Self-tune window rule today: entry 423 (rolling window of the last 12 counted hours, step 0.05, window empties after a step) plus 303-307, 340, 502, 513, 552. Architect nit (3177 read): a SATADV catch-up line carries the date it is PRINTED, not midnight, and ev=boot can come later than the boot itself; the csv parser must not assume otherwise.

Open for 2.1.0 (not decided): (1) the reset command surface (REST and MQTT 'advice_reset' versus the existing SAT reset, AC12; ADR-310 must record it, architect amends ADR-310 before commit (a)); (2) nothing else blocks the start; no code before the architect has amended ADR-310.

2026-12-07 01:02 otgw-architect: ADR-310 amended by ADR-331 (Proposed; acceptance is Robert's): AC12 reset surface = its own command 'advice_reset' on both SAT surfaces (POST /api/v2/sat/advice_reset, MQTT sat/advice_reset in the SAT command table, payload ignored). REST only queues, loop() clears ring and /sat_advice7d.json in one pass (the reset_water_total pattern, restAPI.ino:900-909). reset_integral and flush never touch the advice. Restore: satAdviceRestore() must clear the ring before its early return on a missing file (today SATcontrol.ino:7623 returns without clearing; AC13(b) targets this). No HA discovery row. The 'architect amends ADR-310 before commit (a)' blocker is met by the Proposed ADR; whether commit (a) may start before Robert accepts ADR-331 is the coordinator's call.

2026-12-10 otgw-architect: ADR-331 (the advice reset command, sat/advice_reset on MQTT and POST /api/v2/sat/advice_reset) is Accepted for 2.1.0 (Robert, interactive at about 07:54 via the BlueFlame session, relayed by the coordinator: "A: Accepteren voor 2.1.0 (Recommended)").

Robert 2026-12-10, interactive 23:04: 'Ja, in de volgende beta'. Milestone changed from 2.1.0 to 2.0.0 (ships in the next beta, relayed by the coordinator).

Waiver AC1 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "The correction is unclamped praw rounded to 0.1 (pid.py:152-157), shown by a test where clamped and unclamped..."

Waiver AC2 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Self-tune and control unaffected: existing tuner and PID tests pass unchanged and a test or grep shows the adv..."

Waiver AC3 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Static DRAM and flash deltas measured from old vs new esp32-combo build and reported in bytes; RAM budget 600..."

Waiver AC4 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Logging round trip: SATADVS/SATADVD/SATADVE/SATADVX lines from the real format code parse in scripts/sat_log_t..."

Waiver AC5 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "MQTT topics under sat/curve_tune/advice_7d/ (state, confidence, estimated, suggested, median_correction, sampl..."

Waiver AC6 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Bench on .63 by otgw-bench-tester (prerelease, SAT debug on, >= 2 h steady heating): SATADVS lines appear, sam..."

Waiver AC7 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Oracle match, part a: on a fixture where every daily value, estimate and count is at least 0.05 from a roundin..."

Waiver AC8 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Oracle match, part b: named boundary cases with their stated deviation: A3 binning (estimated/suggested off by..."

Waiver AC9 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Host test of the sample gate: each 5.1.0 condition (valves open, no solar gain, no hot water, driving room inc..."

Waiver AC10 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Coefficient change, B2 (Robert, DM 1576502415773933589): samples store the absolute implied coefficient and ar..."

Waiver AC11 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Breaking rename (Robert 2026-11-29 10:15, relayed by the coordinator: 'Direct hernoemen', no aliases): MQTT sa..."

Waiver AC12 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Defined reset path for the advice store: one command (REST and MQTT, or the existing SAT/settings reset; the i..."

Waiver AC13 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "Host test, red on beta.504 source a8a598948 and green on the fix: (a) the reset clears ring and file in one st..."

Waiver AC14 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "scripts/otgw_capture.py SWEEP_FILES (:3335-3339 at 95ee1fc3c, today without it) includes /sat_advice7d.json; a..."

Waiver AC15 (Robert, interactive 20:53 as relayed by the coordinator): "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." for "SATADVS/SATADVD/SATADVE/SATADVX are in the KINDS of scripts/sat_log_to_csv.py (:22 at 95ee1fc3c lists only SAT..."

2026-12-19 otgw-docs, interpretation (ours, not his words): Robert chose 'Superseded door ADR-352 (Aanbevolen)' for the 15 open ACs of this task (answer relayed by the coordinator, interactive 'about 15:3x'; the time in the lines below is 15:39, the minute the relay arrived, not his own clock). A waiver form is used because the removal has not landed: the advice code is still in src until TASK-3483 lands (TASK-3483 is To Do on 2026-12-19; git grep advice_7d finds it in SATcontrol.ino). Risk that stays: the shipped advice of ADR-310 and the reset command of ADR-331 stay in the firmware until then. Follow-up: TASK-3483, which rewrites these lines as Superseded when it is In Review or Done.

Superseded AC1: TASK-3483 | the unclamped correction is part of the advice store, which is removed
Superseded AC2: TASK-3483 | no advisor exists, so none writes a setting or control state
Superseded AC3: TASK-3483 | no advisor code is built, so there is no memory delta to measure
Superseded AC4: TASK-3483 | the SATADV log lines and their round trip are not built
Superseded AC5: TASK-3483 | the advice_7d MQTT topics and REST object are removed
Superseded AC6: TASK-3483 | there is no advisor to run on the bench
Superseded AC7: TASK-3483 | there is no C++ advisor to compare with the oracle
Superseded AC8: TASK-3483 | without an advisor there are no boundary cases to name
Superseded AC9: TASK-3483 | the advisor sample gate is not built
Superseded AC10: TASK-3483 | no samples are stored, so no coefficient change rule is needed
Superseded AC11: TASK-3483 | advice_7d is removed as a whole, so no field is renamed
Superseded AC12: TASK-3483 | there is no advice store left to reset
Superseded AC13: TASK-3483 | there is no advice store or reset path to test
Superseded AC14: TASK-3483 | /sat_advice7d.json is removed, so there is no file to collect
Superseded AC15: TASK-3483 | the SATADVS, SATADVD, SATADVE and SATADVX lines do not exist

Rewritten by TASK-3483: the 15 waiver lines of 19 December (Robert, interactive 15:39, his choice "Superseded door ADR-352 (Aanbevolen)") are now Superseded lines, because the removal has landed.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Dropped by the maintainer, not implemented, no code landed (checked at origin/dev ef6fc4714: git grep for satA5, SATADVS and SAT_A5_ over src, tests and scripts finds 0 files). Closed 2026-12-16 by otgw-architect on the coordinator's order. Robert (maintainer), interactive in the coordinator's CLI on 2026-12-16, around 20:53 laptop time as relayed, verbatim: "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted.". Register entry 674 (private; by number only). ADR-340 (the as-built contract of this task) is Rejected through adr-kit on the same day.

Where the work is: the lane branch lane/task-3173 and its worktree wt-3173 hold the unpushed implementation; this closure does not touch them (off-limits to the architect); the coordinator decides whether the branch and worktree are archived to the leftovers folder or deleted. What stays unchanged: the advice that shipped earlier under ADR-310 (TASK-3163, build beta.504, REST and MQTT advice_7d fields, /sat_advice7d.json) and the advice_reset command of ADR-331 are NOT decided by Robert's sentence; whether they stay is an open question to him.

Waiver of every open acceptance criterion (all 15 are unticked; none was started on origin/dev). Waiver sentence for each, Robert's own words: "Vergeet deze 7-daags optie. Dat is een AlexWijn implementatie. Laat ADR-340 als dat daarover gaat ook maar vervallen. Not accepted." Risk that stays for each: the 5.1.0 style advice is never built; the shipped beta.504 advice and its rename debt (coeff and days_with_data) stay as they are. Follow-up: none, unless Robert decides on the shipped advice (open question).

Waived AC #1, text of the AC verbatim: The correction is unclamped praw rounded to 0.1 (pid.py:152-157), shown by a test where clamped and unclamped differ

Waived AC #2, text of the AC verbatim: Self-tune and control unaffected: existing tuner and PID tests pass unchanged and a test or grep shows the advisor writes no setting or control state

Waived AC #3, text of the AC verbatim: Static DRAM and flash deltas measured from old vs new esp32-combo build and reported in bytes; RAM budget 600 B; KEEP_LIST total unchanged (static_assert)

Waived AC #4, text of the AC verbatim: Logging round trip: SATADVS/SATADVD/SATADVE/SATADVX lines from the real format code parse in scripts/sat_log_to_csv.py and the resulting CSV fed to the oracle gives the same advice; lines use F/PSTR, no String, telnet only; measured volume reported

Waived AC #5, text of the AC verbatim: MQTT topics under sat/curve_tune/advice_7d/ (state, confidence, estimated, suggested, median_correction, sample_count, sample_days, daily/0..6) and the REST object present; docs/api/MQTT.md and REST docs updated; no HA discovery row added

Waived AC #6, text of the AC verbatim: Bench on .63 by otgw-bench-tester (prerelease, SAT debug on, >= 2 h steady heating): SATADVS lines appear, sample_count grows, state insufficient_samples with a reason, and SATTICK cs/pid unchanged against the run before

Waived AC #7, text of the AC verbatim: Oracle match, part a: on a fixture where every daily value, estimate and count is at least 0.05 from a rounding step, the +-0.2 threshold and the 60/180 limits, with no window-edge day, the real C++ advisor gives EXACTLY the same state, confidence, estimated, suggested, sample_days and sample_count as advisor_port.py and SAT-develop heating_curve.py on the same samples; red on b4467c7e8, green on the change

Waived AC #8, text of the AC verbatim: Oracle match, part b: named boundary cases with their stated deviation: A3 binning (estimated/suggested off by at most one 0.1 step), A5 confidence even-count tie, A9 window edge (whole days vs rolling 168 h), A6 median_correction within 0.2 C

Waived AC #9, text of the AC verbatim: Host test of the sample gate: each 5.1.0 condition (valves open, no solar gain, no hot water, driving room incl. cold floor and burn within a PWM period, sun below 0, room error 0.2, steady 1800 s range 0.4, median error 0.2, target settled 1800 s, shape 4, one sample per 60 s) rejects on its own, red/green

Waived AC #10, text of the AC verbatim: Coefficient change, B2 (Robert, DM 1576502415773933589): samples store the absolute implied coefficient and are kept across a coefficient change; after any change (self-tune or manual) no sample is taken for 3 h (RECOMMENDATION_COEFFICIENT_SETTLE_SECONDS, heating_curve.py:22, :189); host test red/green for a self-tune step and a manual change; the deviation from 5.1.0 (heating_curve.py:160-163 keeps no samples) is named in docs and in the ADR

Waived AC #11, text of the AC verbatim: Breaking rename (Robert 2026-11-29 10:15, relayed by the coordinator: 'Direct hernoemen', no aliases): MQTT sat/curve_tune/advice_7d/coeff and days_with_data and the REST curve_tune.advice_7d fields coeff and days_with_data no longer exist; estimated and sample_days replace them; a host test shows the old names are absent (red on beta.504 source a8a598948, green on the fix); the release notes of the shipping build have a BREAKING line naming old and new names and that the value changes from the median of daily weighted means to the median of daily weighted medians

Waived AC #12, text of the AC verbatim: Defined reset path for the advice store: one command (REST and MQTT, or the existing SAT/settings reset; the implementer names which in the plan and ADR-310 records it) clears the RAM ring/histograms AND /sat_advice7d.json together, after which REST/MQTT show state insufficient with sample_days 0; deleting the file alone is not a reset (bench finding 2026-11-29 10:20, relayed by the coordinator: a file deleted at runtime left advice ok days 2 until reboot, because satAdviceRestore loads the file once per boot)

Waived AC #13, text of the AC verbatim: Host test, red on beta.504 source a8a598948 and green on the fix: (a) the reset clears ring and file in one step, (b) a restore from a missing or empty file leaves an empty ring, so the next save cannot write back stale days and REST shows insufficient; ring and file contents agree after each step

Waived AC #14, text of the AC verbatim: scripts/otgw_capture.py SWEEP_FILES (:3335-3339 at 95ee1fc3c, today without it) includes /sat_advice7d.json; a host test on the list goes red without the entry and green with it

Waived AC #15, text of the AC verbatim: SATADVS/SATADVD/SATADVE/SATADVX are in the KINDS of scripts/sat_log_to_csv.py (:22 at 95ee1fc3c lists only SATTICK..SATTUNE) and a captured telnet log with those lines ends up as csv rows (same round trip as the logging AC)

All 15 open criteria are superseded by TASK-3483, which removed the 7-day curve advice (ADR-352).
<!-- SECTION:FINAL_SUMMARY:END -->
