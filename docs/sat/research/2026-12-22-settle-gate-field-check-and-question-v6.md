# Settle gate after a target change: field check (TASK-3575 AC2) and question Q-SETTLE1, version 6

Status: approved by the coordinator on 2026-12-22 with one correction (the measured quantity is named at its first use), not posted yet.
It replaces version 5 of the same day.
Reason for a new version: version 5 says "no field data yet" and gives a cost for option B of a quarter to a third of the time.
Field data now exists, and it shows a higher cost in houses with a deep setback.

## Field check

Data: remote telemetry of four units with a changing target, 8 to 17 December 2026 (five to nine days each, with gaps), builds beta.574 to beta.635. All four
builds have the clock path of ADR-320. "Counted" is the flag the tuner logged itself (`SATTUNEH counted=1`). The offset is the
logged hourly mean (`SATTUNEH mean=`): the requested water temperature (limited to 10 C and the maximum setpoint) minus the heating
curve value (`SATcontrol.ino:9381-9384`). The window offset E is built from it; E itself exists only per window. An hour is
"within 2 h" when it overlaps the 2 hours after a target change of 0.5 C or more.

| Unit | Setback | Counted hours within 2 h | Median size of the offset, within 2 h / other hours |
|---|---|---|---|
| 1 | 1 C, fixed times | 17 of 60 (28 %) | 8.1 / 1.3 C |
| 2 | about 2 C, partly by hand | 33 of 77 (43 %) | 5.9 / 2.5 C |
| 3 | about 5 C, many changes by hand | 48 of 88 (55 %) | 13.5 / 14.1 C |
| 4 | about 2 C | 18 of 34 (53 %) | 7.0 / 16.4 C |

Option B recomputed on the same hours (a tick is gated until 2 h have passed and the room is within 0.3 C of the target, at most
4 h; an hour is lost when more than 10 percent of its ticks are gated):

| Unit | Counted hours lost with B | Median size of the offset, all hours / hours that B keeps |
|---|---|---|
| 1 | 18 of 66 (27 %) | 1.7 / 1.3 C |
| 2 | 37 of 75 (49 %) | 2.9 / 2.2 C |
| 3 | 63 of 87 (72 %) | 13.9 / 11.4 C |
| 4 | 17 of 34 (50 %) | 11.7 / 14.2 C |

Reading:
- Unit 1 is the clean case. The hours after a change are far off there, and B removes them at the cost the simulation gave.
- In units 3 and 4 the other hours are far off too, so B does not solve it there. Part of the hours that B keeps (10 of 24 and 5 of
  17) have a requested setpoint at the 10 C minimum for at least half of the hour, with a median offset of 15 to 17 C. Why the tuner
  counts those hours is not traced.
- Limits: four units, five to nine days each with gaps, hours after one change are not independent, and the coefficient itself moved during the
  data. Whether the coefficient ends up better with B is not shown by this data; only the simulation shows that.

The table was made twice with separate scripts. The two agree on unit 1 within one hour of the 2 h rule; on the other units the
counts differ by a few hours because brief changes and data gaps are treated differently. No conclusion depends on it.

## Second finding: the day-parts run on UTC

ADR-320 (P3) takes the day-part of an hour from the local clock. The firmware reads it with `localtime_r()`
(`SATcontrol.ino:8026-8037`) while the clock is set with `configTime(0, 0, ...)` (`networkStuff.ino:1413`) and no time zone is set
anywhere in `src/`; `RemoteTelemetryDevice.h:885` records the same effect for another function. In the logs of the four units 64
window lines can be rebuilt only with UTC and none only with Central European Time (3 fit both, 157 fit neither, because hours
before the log or in a gap are missing). So in winter the parts start one hour late, in summer two. This is a separate defect.

## Message

> @sergeantd (real mention when posted): 1 question left (this one included): this one for 2.0.0.
>
> Q-SETTLE1 (curve self-tune): should the self-tune skip the hours right after the target temperature changes?
>
> Today those hours count. In our simulation (a simple house, 120 days) a constant target settles the curve coefficient in about 4 steps. With a 3 C night setback it never settles: 130 to 190 steps, swinging between about 1.6 and 2.0.
>
> Field data from four houses, five to nine days each. We looked at the value the self-tune averages per hour: the water temperature SAT requests minus the water temperature of the heating curve. It should be close to 0. In the house with a clean 1 C setback the size of that difference was about 8 C (median) in the hours within 2 hours after a change, and about 1.3 C in the other hours. In two houses with bigger setbacks it was big in the other hours too.
>
> A) No gate. Count all hours as today. With a night setback the coefficient keeps moving up and down.
> B) Gate both ways. After a target change of 0.5 C or more, hours do not count until 2 hours have passed and the room is within 0.3 C of the target, for at most 4 hours. In the simulation the setback cases came back to about the constant-target result. Cost: in the four houses 27 to 72 percent of the counted hours drop out, so a step takes longer. It also drops the morning heat-up after a night setback, which your earlier decision (entry 340) chose to keep. The 4 hour limit is not simulated.
> C) Gate only after a downward change. In the simulation it is worse than B when the room is noisy (47 to 67 steps against 4 to 26), and it is one-sided, which Robert rejected before (entry 174).
>
> We recommend B. It fixes the hours after a change; it does not fix everything we see with big setbacks. Robert decided that a change here goes into 2.0.0 (so B or C ship in the stable; A changes nothing).
>
> If we have no answer in 24 hours we follow our recommendation and tell you. You can always correct it. Which one?
