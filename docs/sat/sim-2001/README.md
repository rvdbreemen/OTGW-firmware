# What a weekly schedule does to the self-tune (TASK-2001, 2027-01-01)

Real SAT control code, model house and boiler, 42 days, 5 weather runs per case. No change to `src/`.

| File | Content |
| --- | --- |
| `sim_weekly_schedule.py` | The study. The criterion is in the docstring and was committed before the first result (160989f). |
| `results.csv` | 270 runs with the rule of today (at most 4 hours). Two runs of the script gave identical values. |
| `results-limit8.csv` | 180 runs with `SETTLE_LIMIT=8`, patched in memory. Added after the first result. |
| `diagnose_settle_cap.py` | Follow-up: which hours push the curve up, and limits of 4, 8, 12 and 24 hours. |

## Result

Median end value (lowest to highest) from a start of 0.8:

| Schedule | 20 h house | 40 h house | 100 h house | 100 h house, limit 8 h |
| --- | --- | --- | --- | --- |
| Fixed 20 | 0.60 (0.55-0.98) | 0.80 (0.73-0.86) | 0.80 (0.75-0.99) | not run |
| Fixed 21 | 0.60 (0.52-1.01) | 0.72 (0.60-1.01) | 0.60 (0.58-0.94) | not run |
| Night 20/17 | 0.60 (0.60-0.80) | 0.80 (0.80-0.80) | 1.00 (1.00-1.00) | 1.00 (1.00-1.00) |
| 4 points 20/18.5/20/17 | 0.60 (0.60-0.80) | 0.80 (0.80-0.80) | 1.40 (1.40-1.60) | 0.80 (0.60-1.00) |
| 4 points 21/18/21/16 | 0.60 (0.40-0.76) | 0.80 (0.60-1.01) | 1.60 (1.40-2.00) | 1.00 (1.00-1.20) |
| 8 points 20/18, night 17 | 0.80 (0.80-0.80) | 0.80 (0.78-0.80) | 1.40 (1.20-1.60) | 1.40 (1.20-1.60) |

- **The criterion fails in the slow house.** Accepting slower learning is not enough: a good curve becomes too steep.
- **Part 1 of the criterion holds in the other two houses** (median within 0.2 of the fixed target). Part 2 (no run outside 0.6 to 1.0) was too strict: fixed targets break it too.
- **A limit of 8 hours helps but does not pass.** The 21/18/21/16 schedule still fails both parts and 8 points a day does not change at all. Limits of 12 and 24 hours gave practically the same as 8.
- **Cause, partly shown.** The strongest upward signals come in the first hours after the 4 hour limit, and the longer limit alone stops the climb of the 20/18.5/20/17 schedule. The climb with 8 points a day is not explained.
- **Price of 8 hours.** In the slow house, in the comfort periods from 4 hours after the change, the room is 0.15 C below the target on average instead of 0.07 C (21/18/21/16: 0.19 instead of 0.10 C).

ADR-412 already names this weakness of the 4 hour limit, and rejected a limit of 6 hours because 6 of 12 slow cases then made no step in 120 days. An 8 hour limit must pass those cases first.

Limits of this study: one model house and boiler, no sun, no hot water, mean outside temperature 5 C, minimum power 7.2 kW, no data from a real house.

## Follow-up: a settle rule for both directions (2027-01-01, after Robert's answers)

Robert decided that the self-tune must be solved before the schedule ships (now planned for 2.2.0), the night setback included. Six rules of one family were tried: after a target change, count again after `min` hours once the room has been within `band` C for `hold` hours, or after `cap` hours. Today is 2 h, 0.3 C, no hold, cap 4 h.

| File | Content |
| --- | --- |
| `hour_signals.py` | Counted hours by time since the last change, rule of today. |
| `settle_rules.py`, `results-rule-today.csv`, `results-rule-stable.csv` | This study's model with new weather seeds 6 to 10; 54 cases of 5 runs. Criterion in the docstring, committed before the first run (0b5a56c). |
| `adr412_cases.py`, `settle_rule.py` | The 120 day simulation of ADR-412 (simple controller, true coefficient 1.8, start 1.0), with a house that reacts 3 times as slowly, a 4 point day and a sensor with steps of 0.1 C and noise. |

- **Where the pull comes from.** In the slow house the counted hours 3.5 to 5.5 h after a rise have a mean signal of +5.6 to +8.7 C while the room is already within 0.2 to 0.3 C of the target; hours 5.5 to 8.5 still +2.1 to +3.2 C. In the normal house +1.5 to +1.9 C in the first of those blocks. With a fixed target the signal is near 0.
- **Rule of today.** 11 of 54 cases fail, all in the slow house, upward. From a start of 0.4 the slow house overshoots to 1.4 with 4 points a day. In the 120 day simulation the slow house ends at 2.0 to 2.6 with a night setback (true 1.8), as ADR-412 recorded.
- **Steady room (2 h within 0.1 C, cap 48 h).** 1 of 54 cases fails (0.39 from a start of 0.4). The price is learning: from a start of 2.0 only 27 of 90 runs came down at all, against 74 of 90 with the rule of today, and the fast and normal house stayed at 2.0 with every schedule. In the 120 day simulation it fails 11 of 16 cases: the slow house makes no step at all, and with a sensor noise of 0.2 C neither does the normal house.
- **The other four** (8 h wait; 4 h wait with cap 8 h; 2 h steady within 0.3 C or 0.2 C; 0.1 C with cap 12 h) fail 8 to 10 of 16 cases in the 120 day simulation.
- **Conclusion.** No rule of this family passes both simulations. A short wait learns wrong in a slow house; a wait for a steady room learns little or nothing there. The two simulations disagree on how bad the second is; the 120 day one has a simple controller, not the SAT control loop, and that difference is not explained.

Not tried: a rule on the signal itself instead of the room, a correction for the heat the house still takes up, or a pause of the self-tune on days with target changes.
