---
id: TASK-4047
title: >-
  Tool: per-sensor temperature statistics (step, noise, spikes, update interval)
  from a remote telemetry bundle
status: In Review
assignee:
  - '@claude'
created_date: '2027-01-01T23:56:19Z'
updated_date: '2027-01-02T21:44:22Z'
field_updated_at:
  status: '2027-01-02T21:44:22.205Z'
  assignee: '2027-01-02T21:05:02.010Z'
  content: '2027-01-02T21:44:19.467Z'
labels:
  - sat
  - remote-telemetry
  - tooling
  - research
dependencies: []
priority: medium
type: task
ordinal: 3914000
workflow_history:
  - at: '2027-01-01T23:56:20Z'
    status: To Do
  - at: '2027-01-02T21:05:02Z'
    from: To Do
    status: In Progress
  - at: '2027-01-02T21:44:19Z'
    checked: {ac: [1, 2, 3, 4, 5, 6, 7]}
  - at: '2027-01-02T21:44:22Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
SAT regulates on a 0.1 C deadband (SATtypes.h:536) and a target + 0.1 stop band (SATchEnable.h:27-28), so the room temperature has to be quiet to a few hundredths of a degree. We have no measured figures for the sensors in the field: quantisation step, noise, spikes, update interval, difference between sources. This task adds an offline script that computes them from the decoded output of the dl-remote-telemetry skill (decoded/frames.csv for MsgID 24, 25, 27, 28 at full f8.8 resolution; decoded/sat_ticks.log for room= and raw= at 0.01 C, SATcontrol.ino:10214). No firmware change. Per-unit results stay local (opt-in contract of the skill); only aggregates over units may leave OTGW-field-data. The script cannot be run from a cloud session (no dashboard address, no field data): the run is for the laptop or coordinator session. Known limit: the SATTICK line does not name the room source, so noise cannot be split by BLE, external or thermostat until the firmware task for that field lands. Follow-up of Robert's question of 2027-01-01 about measurement accuracy for SAT.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A script under .claude/skills/dl-remote-telemetry/scripts/ (or tools/remote-telemetry/) reads one decoded bundle folder and writes decoded/sensor_stats.md and sensor_stats.json; it sends no network request and writes only inside the bundle folder
- [x] #2 Per series (MsgID 24 room, 25 flow, 27 outside, 28 return, SATTICK raw= and room=) it reports: sample count, quantisation step (smallest non-zero difference), noise as the robust standard deviation of first differences divided by sqrt(2), spike count above a stated k times sigma, reversals per hour between adjacent codes, and the median and maximum update interval
- [x] #3 It reports the noise reduction of the room filter (raw= against room=) and, where two sources overlap in time (MsgID 24 against raw=, MsgID 27 against the tick out=), the mean and spread of their difference
- [x] #4 Each figure carries its window, sample count and the method; a series with too few samples is reported as 'not enough data', never as 0
- [x] #5 A host test feeds a synthetic series with a known step, known Gaussian noise and known spikes and the script returns each within a stated tolerance; the test fails when the noise estimator is replaced by a plain standard deviation of the values
- [x] #6 Run on bundles of at least 3 opt-in units over at least 24 h each; the aggregate table (no unit id) is in the task notes together with what limits each number
- [x] #7 SKILL.md of dl-remote-telemetry describes the script and repeats that per-unit numbers stay local
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the session that does this task, 2027-01-02 21:00:38: "Implementeer TASK-4047". Work tree wt-claude-4047, branch lane/task-4047 from ee623426a, nothing committed yet: sensor_stats.py, tests/test_sensor_stats.py and the change of SKILL.md. Reported by that session: 20 tests green, and 4 red with a plain standard deviation as the estimator. A run over the local bundles (14 units, 24 h) was planned for 22:05. Claude-docs writes the notes and ticks for that session, because the backlog command refused its edits there.

Plan

1. Read the layout of a decoded bundle from one local run folder; no download. 2. Write scripts/sensor_stats.py next to the other skill scripts: standard library only, no network, writes only inside <bundle>/decoded. 3. Host test with synthetic series, red with a plain standard deviation as estimator, then green. 4. Smoke test on a partial copy of one real bundle; explain every odd number first. 5. Run on at least 3 units with 24 h each from the local OTGW-field-data. 6. SKILL.md, tests, evaluate, commit, push slot through the coordinator.

Reuse check (2027-01-02)

Candidates for the estimators. scipy 1.15.2 (installed, BSD-3, scipy.stats.median_abs_deviation): measured on synthetic series of 20000 samples, noise 0.004 C at step 0.01 C gives 0.0000 (true 0.0049) and noise 0.05 at step 0.1 gives 0.105 (true 0.058); a median of integer codes is itself a code, so it fails where the field sensors are, noise near or under the step. numpy 2.4.6 (installed, BSD-3): median and percentile only, same limit. statsmodels 0.15.0 (PyPI, BSD-3, robust.scale.mad): same estimator, large dependency, not installed. allantools 2024.6 (PyPI, LGPL-3): Allan deviation, which no criterion asks; not installed. Standard library statistics.median_grouped: interpolates inside a bin but takes the 0 bin as -0.5 to +0.5, measured 0.0039 where the truth is 0.0049. Chosen: build on the standard library; the estimator is about 25 lines and the script runs under python -I with no new dependency.

What was built

.claude/skills/dl-remote-telemetry/scripts/sensor_stats.py (version 2), tests/test_sensor_stats.py (43 tests), a section "Sensor statistics (TASK-4047)" in SKILL.md. Per series: samples, covered hours, step, noise, 95th/99th percentile and maximum of the sample-to-sample change, spikes, jumps, reversals per hour, median and maximum update interval, median change interval. Also the room filter (raw= against room= over quiet ticks) and the difference between two sources. Beyond the criteria, each with its reason: (a) no root mean square per series, because on the first real bundle 6 differences carried 88 to 99 % of the sum of squares; percentiles and a jump count replace it. (b) "not measurable" instead of a noise figure when at least half of the differences are equal: a source that updates slower than it is sampled gives zeros that say nothing about its noise (a source with 0.2 C noise read twice was first reported as "under 0.006 C"). (c) the noise is measured in steps of the sensor, not in units of 1/256 C, else a 0.1 C sensor reads 0.105 C whatever its noise.

Review

A review workflow of 10 agents (5 reviewers, 5 verifiers that had to reproduce each finding) reported 31 findings, all 31 reproduced. All are fixed in version 2: the two estimator faults of (b) and (c) above; the filter ratio for a change that stays is 2.0, not 2.5; writes go through a temporary file and a move, a decoded/ that is a link is refused, an OS error is reported without the bundle path; windows on the filter and overlap figures; the method text follows --k; a nan outside value, a non-UTF-8 frames.csv, samples with the same time and --min-samples under 10 no longer crash or mislead. Mutation run after the fixes: 46 mutants of the script, each one text change, 46 killed by the host test (first run 43 of 46; the three gaps were closed).

Evidence per criterion

AC1: `python -I sensor_stats.py <bundle>` writes decoded/sensor_stats.json and .md; tests test_it_writes_two_files_in_decoded_and_refuses_to_write_them_twice, test_a_decoded_folder_that_is_a_link_is_refused, test_force_replaces_a_hard_linked_file_and_leaves_the_other_name_alone, test_the_script_opens_no_connection. AC2: class KnownSeries and NoiseEstimator (step, noise, spikes at 5 sigma, reversals, intervals); k is stated in settings and in the method text. AC3: test_the_filter_reduction_is_the_one_of_a_45_s_filter_on_noise (2.80 expected from the variances written in the test, 2.65 to 2.95 accepted), test_a_change_that_stays_gives_a_filter_ratio_of_two, test_two_sources_show_their_offset_and_their_spread, test_the_other_source_is_only_used_while_it_is_fresh. AC4: test_every_figure_carries_window_count_and_method; "not enough data" on all five paths (tests with 20 and 49 samples, short stretches, few quiet pairs, a source that never answers). AC5: noise within 10 % of what was put in for sigma 0.008 to 0.15 C at steps 0.01 and 0.1 C, within 5 % for 0.3 and 0.5 C; red proof: with a plain standard deviation of the values as estimator the run ends in FAILED, the estimator then reports 0.70 C where 0.030 C was put in. AC6: run on the newest 24 h bundle of 14 units, exit 0, 78 s; table below. AC7: SKILL.md section, with "they stay in the run folder" and the rule for the --aggregate table. Gates: `python scripts/run_tests.py -j 1 --no-host sensor_stats dl_remote_telemetry`: 2 files passed, 0 failed (43 and 37 tests); `python evaluate.py --quick`: 129 checks, 0 failed, 2 warnings. Not run: the full test suite (no src/ change) and no build (no firmware change).

Field table (14 units, newest 24 h bundle each, pulled 2027-01-01 and 2027-01-02; 'a (b to c)' is median over units with lowest and highest)

| Series | Units with data | Step (most frequent) | Noise: units not measurable | Noise of the others | Change p99 | Spikes per 24 h | Jumps per 24 h | Reversals/h | Interval s | Change interval s | Max interval s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ot24_room | 13 of 14 | 0.0156 (0.0039 to 0.1094) | 10 | 0.0187 (0.0081 to 0.0254) | 0.0391 (0 to 0.1094) | 0 (0 to 1) | 0 (0 to 7) | 3.63 (0 to 24.47) | 25 (18 to 112) | 73.7 (39.5 to 1931.6) | 100.2 (32.5 to 582.2) |
| tick_raw | 14 of 14 | 0.015 (0.01 to 0.1) | 14 | - | 0.07 (0.01 to 0.9) | 0 (0 to 0) | 0 (0 to 134.1) | 1.26 (0 to 24.22) | 30 (30 to 30) | 165 (60 to 570) | 645 (30.2 to 4740.3) |
| tick_room | 14 of 14 | 0.01 (0.01 to 0.01) | 12 | 0.0115 (0.008 to 0.015) | 0.035 (0.01 to 0.36) | 0 (0 to 48.8) | 0 (0 to 13.3) | 1.04 (0 to 19.55) | 30 (30 to 30) | 60 (30 to 150) | 645 (30.2 to 4740.3) |
| ot25_flow | 14 of 14 | 0.1016 (0.0078 to 1) | 9 | 0.0315 (0.0155 to 0.6586) | 2.2051 (0 to 15) | 59 (0 to 252.1) | - | 5.1 (0.13 to 112.84) | 8.2 (3 to 25) | 10.6 (3.6 to 49.9) | 36.5 (6.9 to 536.9) |
| ot28_return | 9 of 14 | 0.1016 (0.0039 to 1) | 5 | 0.034 (0.0122 to 0.1003) | 2 (0.6992 to 10.1016) | 26.2 (0 to 273) | - | 1.18 (0.04 to 35.25) | 25 (12.1 to 34) | 30.2 (12.1 to 121) | 58 (13.2 to 585.3) |
| ot27_outside | 4 of 14 | 0.625 (0.0039 to 1) | 3 | 0.0025 (0.0025 to 0.0025) | 0.75 (0.0117 to 1) | 0 (0 to 0) | 0 (0 to 0) | 15.75 (0.13 to 31.83) | 21.4 (9.5 to 912.1) | 50 (18.5 to 4560.7) | 218.7 (32.5 to 922.1) |

Room filter, 14 of 14 units: ratio 1.92 (1.07 to 2.26); tick-to-tick change of raw 0.0187 (0.0026 to 0.0652) C, of room 0.0095 (0.0024 to 0.0301) C; raw - room over all ticks 0.0152 (0.0025 to 0.1309) C root mean square. raw= against MsgID 24, 13 of 14 units: mean 0.0019 (-0.3233 to 4.4207) C, standard deviation 0.0057 (0.0011 to 0.4513) C; within 0.006 C in at least 95 % of the pairs at 7 units. Tick out= against MsgID 27, 4 of 14 units: mean 0.0017 (-0.0003 to 3.4858) C, standard deviation 0.0381 (0 to 0.7351) C.

What the table says and what limits each number

Facts. (1) The room value SAT reads has a step of 0.01 C at 12 units and 0.1 C at 2 units; at 0.1 C one step is the whole PID deadband. (2) Its noise is not measurable at any of the 14 units: the value changes every 165 s in the median (60 to 570 s) while it is read every 30 s, so most reads are repeats. This is not a finding that the sensors are quiet. (3) Jumps of more than 0.5 C between two ticks occur at 4 of 14 units (about 2, 5, 6 and 134 per 24 h); at one unit the thermostat's own MsgID 24 jumps by about 3 C and stays. (4) At 7 of 13 units raw= equals MsgID 24 within 0.006 C in at least 95 % of the pairs, which fits the thermostat as room source; at the other 6 it differs, up to 4.4 C in the mean, so the source is another sensor. (5) The filter ratio is 1.92 in the median and at most 2.26, against 3.2 for pure noise and 2.0 for a change that stays: what raw= does from tick to tick is mostly real movement or stepping, and the filter halves it. (6) Flow and return steps run from 0.004 C to 1 C (whole degrees at 3 units); the return temperature is absent at 5 of 14 units and the outside temperature from the boiler at 10 of 14.

Limits. Step: the smallest difference seen in 24 h, so a sensor that never moved one step shows a larger one. Noise: only from about half a step upwards and only when most samples are new values; for flow and return it holds real movement while the burner runs, an upper bound. Spikes: judged against 5 sigma with sigma from the changes when the noise is not measurable; on flow and return most are real short peaks of burner cycles, not sensor faults. Jumps: the 0.5 C limit is a choice (five times the deadband); the count at the unit with 134 per 24 h is with a 0.1 C step and many pauses (41 % of its ticks were left out of the filter comparison), so read it as "unstable source", not as a rate. Reversals: only A to B to A within 10 sample intervals over at most 1.5 steps. Intervals: the maximum includes pauses of the recorder and of SAT (ticks without a valid room are left out). Filter ratio: holds for 30 s ticks; the 0.01 C rounding of room= lowers it when raw changes less than about 0.02 C per tick (units with ratio 1.07 to 1.33 are in that range). Source comparison: a difference between two sources, never the error of one; the tick does not name the room source (TASK-4048). One window of 24 h per unit in mild winter weather; no repeat, so no spread over days. Run count 1 per unit; the script is deterministic, the same bundle gives the same file.

Landed and run again by Claude-docs on dev, 2027-01-02: tests/test_sensor_stats.py 43 OK and tests/test_dl_remote_telemetry.py 37 OK, each run directly (run_tests.py refuses in this clone without the submodule SimpleTelnet); evaluate.py --quick, no failure. The run over the 14 bundles was not repeated. In Review until Robert has read the outcome.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
What was built: .claude/skills/dl-remote-telemetry/scripts/sensor_stats.py (version 2), tests/test_sensor_stats.py (43 tests), a section "Sensor statistics (TASK-4047)" in SKILL.md. Per series: samples, covered hours, step, noise, 95th/99th percentile and maximum of the sample-to-sample change, spikes, jumps, reversals per hour, median and maximum update interval, median change interval. Also the room filter (raw= against room= over quiet ticks) and the difference between two sources. Beyond the criteria, each with its reason: (a) no root mean square per series, because on the first real bundle 6 differences carried 88 to 99 % of the sum of squares; percentiles and a jump count replace it. (b) "not measurable" instead of a noise figure when at least half of the differences are equal: a source that updates slower than it is sampled gives zeros that say nothing about its noise (a source with 0.2 C noise read twice was first reported as "under 0.006 C"). (c) the noise is measured in steps of the sensor, not in units of 1/256 C, else a 0.1 C sensor reads 0.105 C whatever its noise.

Evidence per criterion: AC1: `python -I sensor_stats.py <bundle>` writes decoded/sensor_stats.json and .md; tests test_it_writes_two_files_in_decoded_and_refuses_to_write_them_twice, test_a_decoded_folder_that_is_a_link_is_refused, test_force_replaces_a_hard_linked_file_and_leaves_the_other_name_alone, test_the_script_opens_no_connection. AC2: class KnownSeries and NoiseEstimator (step, noise, spikes at 5 sigma, reversals, intervals); k is stated in settings and in the method text. AC3: test_the_filter_reduction_is_the_one_of_a_45_s_filter_on_noise (2.80 expected from the variances written in the test, 2.65 to 2.95 accepted), test_a_change_that_stays_gives_a_filter_ratio_of_two, test_two_sources_show_their_offset_and_their_spread, test_the_other_source_is_only_used_while_it_is_fresh. AC4: test_every_figure_carries_window_count_and_method; "not enough data" on all five paths (tests with 20 and 49 samples, short stretches, few quiet pairs, a source that never answers). AC5: noise within 10 % of what was put in for sigma 0.008 to 0.15 C at steps 0.01 and 0.1 C, within 5 % for 0.3 and 0.5 C; red proof: with a plain standard deviation of the values as estimator the run ends in FAILED, the estimator then reports 0.70 C where 0.030 C was put in. AC6: run on the newest 24 h bundle of 14 units, exit 0, 78 s; table below. AC7: SKILL.md section, with "they stay in the run folder" and the rule for the --aggregate table. Gates: `python scripts/run_tests.py -j 1 --no-host sensor_stats dl_remote_telemetry`: 2 files passed, 0 failed (43 and 37 tests); `python evaluate.py --quick`: 129 checks, 0 failed, 2 warnings. Not run: the full test suite (no src/ change) and no build (no firmware change).
<!-- SECTION:FINAL_SUMMARY:END -->
