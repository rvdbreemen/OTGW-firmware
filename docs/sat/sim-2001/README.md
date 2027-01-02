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

## Fix study: why the slow house drifts, and the rules tried (2027-01-01, evening)

Scripts and data are in `fix/`. Everything runs the real SAT control loop (PID, PWM, CH, self-tune) with in-memory patches.

**Cause** (`fix/decompose.py`, slow house, 4 points mild). The self-tune signal is almost only the P term of the PID: about
20 C of water per C of room error. The integral is zero after a target change and only works inside the 0.1 C deadband.
An hour in which the room is 0.35 C below the target reads as a curve that is 7 C too low, an hour 0.21 C above as 4 C too
high. The settle rule of ADR-412 lets hours count once the room is within 0.3 C, which is a signal of up to 6 C against a
decision band of 1.0 C. A slow house spends hours in that last stretch, so it drifts, in both directions.

**Rules tried** (`fix/rules.py`, criterion in its docstring, written before the first run):

| Rule | What it does | Source of the idea |
|---|---|---|
| today | within 0.3 C, wait 2 to 4 h | ADR-412 |
| room moving X | a tick does not count while the room error changed more than X C in the last hour (X 0.02 to 0.1) | this study |
| Alex-like | only within 0.2 C of the target, 30 minutes after a change | Alex Wijn's SAT, develop, HeatingCurveAdvisor |
| VTherm-like | within 0.3 C, wait 4.5 to 18 h, or 9 to 36 h | Versatile Thermostat Auto-TPI, 3 and 12 closed-loop times |

Alex's advisor also samples at night only and needs 5 days that agree, and it only advises: it writes no coefficient.
Those parts are not modelled. VTherm learns its closed-loop time per house; 90 and 180 minutes were assumed here.

**Screening** (houses 40, 100, 200 h; 2 seeds; 28 days; 54 cells; `fix/screen1.csv`, `fix/screen2.csv`). Cells that fail:
today 22, room moving 0.03: 13, 0.05: 16, 0.1: 16, 0.02: 16, Alex-like 14, VTherm-like 14 and 17. No rule passes.
Alex-like passes every cell of the 40 h house and fails in the 100 and 200 h houses. With a sensor that rounds to 0.1 C
and has 0.05 C noise (`fix/sensor.csv`) the room-moving rule behaves the same.

**Final run** (houses 20, 40, 100, 200 h; seeds 6 to 8, new for the room-moving rule; the rule of today ran seeds 6 to 10 before in the settle-rule study; 42 days; 72 cells; `fix/final.csv`):

| | today | room moving 0.03 |
|---|---|---|
| Cells that fail | 27 | 19 |
| Right curve drifts away (C1, 16 cells with a schedule) | 9 | 1 |
| Wrong curve is not corrected (C2, 32 cells) | 18 | 17 |
| Fixed target differs from today (C3, 24 cells) | 0 | 1 |
| Highest end value from a right curve of 0.8 | 2.60 | 1.00 |
| Counted hours per day, 100 h house, night setback / 4 points / 8 points | 10.4 / 5.0 / 1.9 | 3.3 / 0.9 / 0.0 |

**Reading.** The room-moving rule removes the drift: a right curve stays right in every house, also at 200 h. It does
not make learning work with a schedule: a curve that starts much too high (2.0) stays there, because hardly any hour
is left to learn from (8 points: none). A curve that starts too low (0.4) still moves up in most cells. With the rule
of today a start of 2.0 does come down in the faster houses, but the hours that do it are the same tainted hours after
a drop that cause the drift, so that is no proof of sound learning. In the 20 h house a start of 2.0 is not corrected
reliably even with a fixed target, under either rule.

Of the 9 drift cells of today, 2 are in the 20 h house and drift down (night 20/17 to a median of 0.40). The C3 failure of the room-moving rule is the 20 h house at a fixed 20 C from a start of 2.0: 1.4, 2.0, 2.0 against 0.60 to 0.78 today. The 0.9 counted hours for 4 points is the median over the three starts; the three runs from 0.8 counted 0.76, 1.0 and 1.67.

**What limits the numbers.** One-mass model house without wall mass, sun or hot water; a boiler that runs PWM most of the
time; 2 to 3 seeds per cell, so a single cell can flip; the 0.2 C criterion on a coefficient with steps of up to 0.2.
Not run on a device. The C2 criterion compares with a fixed target, and that reference is itself unreliable from 2.0.

**Options that follow** (for Sergeant D; none is implemented):
1. Room-moving rule on top of ADR-412. Stops the harm; with a busy schedule the self-tune mostly pauses.
2. Option 1 plus telling the user: "self-tune has too few steady hours with this schedule", and advise to tune with a fixed target first.
3. Change the signal so that it does not contain the P term on a moving room. Not simulated; it changes the warm-up versus floating design.
4. Keep today and accept the drift. Not advised: up to 2.6 from a right 0.8 in the model.

## The report page

The shareable report ("SAT weekly schedule") is built from this folder: `page/tpl.html` holds text, style and chart code, and `page/build.py` fills in the runs from `results.csv`, `results-limit8.csv` and the top-chart runs of `fix/final.csv`.

```
python docs/sat/sim-2001/page/build.py            # writes page/index.html (not committed)
node docs/sat/sim-2001/page/shot.js docs/sat/sim-2001/page/index.html <out dir>   # layout check, needs playwright
```

The output is one self-contained file. The template was taken back from the published page on 2027-01-02; a rebuild gave the same 639 lines, with the first and last data line equal to the published ones.
