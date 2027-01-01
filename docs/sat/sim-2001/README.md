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
