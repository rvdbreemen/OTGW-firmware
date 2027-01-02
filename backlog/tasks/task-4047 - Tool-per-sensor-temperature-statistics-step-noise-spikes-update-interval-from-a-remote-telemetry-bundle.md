---
id: TASK-4047
title: >-
  Tool: per-sensor temperature statistics (step, noise, spikes, update interval)
  from a remote telemetry bundle
status: In Progress
assignee:
  - '@claude'
created_date: '2027-01-01T23:56:19Z'
updated_date: '2027-01-02T21:05:04Z'
field_updated_at:
  status: '2027-01-02T21:05:02.010Z'
  assignee: '2027-01-02T21:05:02.010Z'
  content: '2027-01-02T21:05:04.823Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
SAT regulates on a 0.1 C deadband (SATtypes.h:536) and a target + 0.1 stop band (SATchEnable.h:27-28), so the room temperature has to be quiet to a few hundredths of a degree. We have no measured figures for the sensors in the field: quantisation step, noise, spikes, update interval, difference between sources. This task adds an offline script that computes them from the decoded output of the dl-remote-telemetry skill (decoded/frames.csv for MsgID 24, 25, 27, 28 at full f8.8 resolution; decoded/sat_ticks.log for room= and raw= at 0.01 C, SATcontrol.ino:10214). No firmware change. Per-unit results stay local (opt-in contract of the skill); only aggregates over units may leave OTGW-field-data. The script cannot be run from a cloud session (no dashboard address, no field data): the run is for the laptop or coordinator session. Known limit: the SATTICK line does not name the room source, so noise cannot be split by BLE, external or thermostat until the firmware task for that field lands. Follow-up of Robert's question of 2027-01-01 about measurement accuracy for SAT.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A script under .claude/skills/dl-remote-telemetry/scripts/ (or tools/remote-telemetry/) reads one decoded bundle folder and writes decoded/sensor_stats.md and sensor_stats.json; it sends no network request and writes only inside the bundle folder
- [ ] #2 Per series (MsgID 24 room, 25 flow, 27 outside, 28 return, SATTICK raw= and room=) it reports: sample count, quantisation step (smallest non-zero difference), noise as the robust standard deviation of first differences divided by sqrt(2), spike count above a stated k times sigma, reversals per hour between adjacent codes, and the median and maximum update interval
- [ ] #3 It reports the noise reduction of the room filter (raw= against room=) and, where two sources overlap in time (MsgID 24 against raw=, MsgID 27 against the tick out=), the mean and spread of their difference
- [ ] #4 Each figure carries its window, sample count and the method; a series with too few samples is reported as 'not enough data', never as 0
- [ ] #5 A host test feeds a synthetic series with a known step, known Gaussian noise and known spikes and the script returns each within a stated tolerance; the test fails when the noise estimator is replaced by a plain standard deviation of the values
- [ ] #6 Run on bundles of at least 3 opt-in units over at least 24 h each; the aggregate table (no unit id) is in the task notes together with what limits each number
- [ ] #7 SKILL.md of dl-remote-telemetry describes the script and repeats that per-unit numbers stay local
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the session that does this task, 2027-01-02 21:00:38: "Implementeer TASK-4047". Work tree wt-claude-4047, branch lane/task-4047 from ee623426a, nothing committed yet: sensor_stats.py, tests/test_sensor_stats.py and the change of SKILL.md. Reported by that session: 20 tests green, and 4 red with a plain standard deviation as the estimator. A run over the local bundles (14 units, 24 h) was planned for 22:05. Claude-docs writes the notes and ticks for that session, because the backlog command refused its edits there.
<!-- SECTION:NOTES:END -->
