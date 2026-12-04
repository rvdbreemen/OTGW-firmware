# SAT log format and levels (TASK-1521)

SAT logs on two telnet levels and in the SAT narration log.

| Level | Telnet key | Default | What it prints |
|---|---|---|---|
| SAT (low volume) | `5` | on | decisions, one `SATTICK` line per control tick (30 s), boot milestones, event records below |
| SAT trace (high volume) | `8` | off | per-pass and per-value detail: loop start line, MQTT publish passes, sensor and MQTT value pushes, zone values, 4 h / 24 h stats, cycle samples and classifier detail, HCR samples, simulation flame edges |
| Narration (SAT log in the web UI) | none (always on) | on | plain-language decisions: restart and hand-back, outside temperature missing or back, OT link lost or back, control mode changes, PWM ON / OFF, hot water start / end, room temperature lost or back, safety |

Both telnet keys are toggles. The REST debug dump (`/api/v2/debug`) shows `state.debug.sat` and `state.debug.sat_trace`.

## Record lines (low volume, machine-readable)

Every line starts with the device time `HH:MM:SS.uuuuuu` and the usual debug prefix. The record is `KIND key=value ...`.

| Record | When | Keys |
|---|---|---|
| `SATTICK` | every control tick that reaches the end of the tick (not during hot water, a boiler fault or the summer / valves-closed shortcuts) | `room` filtered room °C, `target`, `out` outside, `curve`, `p`, `i`, `d`, `pid` (= curve + P + I + D), `cs` final control setpoint, `mm` max modulation sent, `ch` CH enable sent, `mode` 0 off / 1 continuous / 2 PWM, `pwm` 1 when this tick's CS comes from the PWM ON phase, `duty`, `pon` / `poff` mapped ON / OFF phase seconds of the tick (0 outside PWM), `starts` PWM ON-phase starts counted in the rolling hour, `flame`, `flow`, `ret`, `fc` / `fage` flow feed class and sample age (ms, 4294967295 = none), `rc` / `rage` the same for the OpenTherm MsgID 28 return feed only, `rsrc` where `ret` comes from (TASK-1590): `OT` a fresh MsgID 28 feed, `BRD` only the PIC board sensor (PR=E, entry 135; then `rc` can read `U` and `rage` 4294967295 while `ret` is valid), `-` no return temperature. The hot-water SATTICK (`dhw=1`) carries the same fields. PWM keeps three outputs apart (TASK-1412.9): commanded = `pwm`, `duty`, `pon`, `poff` (what SAT asked for; `pon` is a commanded duration, no flame guarantee); counted = `starts` (taken at the ON start, lit or not; a rise between two ticks is a counted start, the `PWM ON:` narration line is the same edge); observed = `flame` (the boiler's flame bit) |
| `SATBOOT phase=decide` | once per boot, at the restart decision | `ms` since boot, `valid` restored state usable, `pidload` (0 none, 1 restored, 2 waiting for NTP), `ntp`, `tc` push setpoint on |
| `SATBOOT phase=takeover` | once per boot, first pass through all gates | `ms` since boot, `since_sat_start_ms` |
| `SATMODE` | every control mode change | `from`, `to` |
| `SATTC push=` | every TC= push to the thermostat | pushed value |
| `SATTC refused=` | when the push-refused verdict changes | `refused`, `thermostat`, `pushed` |
| `SATFOLLOW` | a new thermostat setpoint recorded but not adopted (first value, echo of SAT's TC=, or no TC= since boot) | `recorded`, `adopted=0`, `last_tc`, `push` |
| `SATDHW start` / `SATDHW end` | hot water starts or ends (SAT pauses heating control) | `event` column in the CSV |
| `SATTUNEH` | every tuner hour (heating curve self-tune, ADR-205; 3600 s blocks on the device clock, 60 s minimum in simulation) | `hour` counter since the tuner started, `mean` mean signal of the hour in C (`na` without a sample), `ticks` control ticks seen, `counted` 1 when the hour is clean, `reason` first exclusion that applied: `none`, `not_sat`, `dhw`, `no_sun`, `sun`, `pwm`, `flame_off`, `min_mod`, `coeff_changed`, `no_ticks`, `not_controlling` (a control path returned early: boiler fault, thermal-safe fallback, summer simmer, valves closed, OT link lost, restart hold, MQTT fallback, safety trip), `few_ticks` (fewer than 75 % of the expected ticks, hour length / control interval), `no_room` (the room temperature was lost in the hour; such an hour is not counted, Sergeant D entry 225, TASK-1559), `diag_event` (a no-ignition or heating-failure event was active; such an hour is not counted, Sergeant D entry 358, TASK-1882). `reason` is the first exclusion in time. Per phase (ADR-228, TASK-1796): `wmean` / `wticks` mean signal and signal ticks of the warm-up phase (PID error outside the 0.1 C deadband, either side of the target), `fmean` / `fticks` the same for the floating phase (inside the deadband); `na` without a tick; a tick without a room temperature has no phase. Heat pumps only (`satsource` 2): an extra `pwm` field (last) with the control ticks of the hour spent in SAT PWM, so the mean curve signal of PWM hours can be read from the log; the tuner still excludes those hours (Sergeant D entry 205, TASK-1551). Gas boilers and hybrids: no `pwm` field. PWM rule (ADR-231, TASK-1817, entries 316, 318, 319, 322, 323): on a gas boiler (`satsource` 1, and 0 AUTO) a PWM tick does not exclude its hour for `pwm`, `flame_off` or `min_mod`, and it counts in `wticks` / `wmean` whatever its PID error; a heat pump or a hybrid still gets `reason=pwm` |
| `SATTUNED` | every 24th tuner hour | `day`, `clean` clean hours, `counted` 1 with at least 6 clean hours, `days_in_window` counted days the decision used, `mean3` hour-weighted mean of the clean hours of the last 3 counted days (`na` before 3; ADR-205 value, logged for comparison, it no longer decides), `decision` `raise` / `lower` / `hold`, `reason` `day_not_counted`, `few_days`, `no_phases` (no tick with a room temperature in the window), `inside_band` (both phases inside +-1.0 C; a phase without data takes the other's verdict, Q-1787e B), `phases_disagree`, `at_limit` or `phases_agree` (the change). ADR-228 per phase: `wmean3` / `wticks3` / `wsay` tick-weighted warm-up mean over the window, its ticks and its verdict (`higher` above +1.0 C, `lower` below -1.0 C, `hold`), `fmean3` / `fticks3` / `fsay` the same for the floating phase; `fvote` 1 when the floating phase took part in the decision, 0 when it had less than 1 hour of data in the window (its ticks times the control interval), so the warm-up phase decided alone (Sergeant D entries 313 and 315, TASK-1816). The coefficient changes only when `wsay` and `fsay` are both `higher` or both `lower` (Sergeant D entries 303, 304). Before TASK-1796 the decision was on `mean3` and a change had reason `outside_band` |
| `SATTUNER` | once per boot, when the tuner first starts outside simulation | `restored` counted days taken back from `/sat_tune.json` (0 = none: no file, it belongs to another coefficient, or it is a version-1 file from before ADR-228 without `"v":2`), `coeff` |
| `SATTUNE` | the self-tune changed the coefficient (at most once a day) | `old`, `new` coefficient, `mean3` (all clean hours, for comparison), `wmean3` and `fmean3` (the two phase means that agreed, ADR-228). The same change is also a narration line: "Heating curve self-tune: coefficient 2.0 -> 2.1 (3-day warm-up +1.50 C and floating +1.20 C, both above the curve)" |

Self-tune window file (`/sat_tune.json`, Sergeant D log entry 183): the counted days of the window (clean hours and signal sum per day) and the coefficient they belong to, written once a day at the daily decision (removed when the window is empty). It is restored once per boot only when its coefficient equals the current one; a manual coefficient change, switching the tuner off, or leaving simulation removes it. Simulation never reads or writes it. The partial counters of the current day are not kept. In simulation with short hours (`tune_hour`), set the control interval to 10 s so an hour still reaches 75 % of its expected ticks.

7-day curve advice file (`/sat_advice7d.json`, ADR-310, TASK-3163): `{"v":1,"d":<local day number>,"h":<ring head>,"n0":<counted hours>,"a0":<sum shape x implied coefficient>,"b0":<sum shape>, ... }` with 7 slots (n0..n6, a0..a6, b0..b6), about 320 bytes, written when the local day changes and at most every 6 hours; a wrong version or a value out of range drops the file. It is read-only advice (REST `curve_tune.advice_7d`, MQTT `sat/curve_tune/advice_7d/*`) and never feeds the tuner. The implied coefficient of a counted hour is the coefficient in force plus 4 x mean signal / shape (shape >= 4), stored as an absolute value so a tuner step does not reset the days (a deviation from Alexwijn SAT 5.1.0, which restarts its samples on a coefficient change; within a day a weighted mean, not 5.1.0's weighted median).

Self-tune signal (TASK-1525): per control tick `clamp(praw, 10, system maximum) - curve`, where the system maximum is the effective ceiling SAT applies to the setpoint it sends (`satEffectiveMaxSetpoint()`: the boiler MaxTSet MsgID 57 / SH=, the user max, the hard ceiling; Sergeant D entry 317, TASK-1815), and `praw` is the SATTICK field (curve + P + I + D before zones, solar offset and the MaxTSet clamp). The SATTICK `pid` field is not used. A hot-water tick is not a SATTICK line but is noted by the tuner as `dhw`.

An adopted thermostat setpoint keeps its existing line `SAT: follow thermostat: target ...`.

## Turning a capture into CSV

```
python scripts/sat_log_to_csv.py <transcript.txt> --out-dir <dir>
```

Writes `<transcript>-sattick.csv`, `-satboot.csv`, `-satmode.csv`, `-sattc.csv`, `-satfollow.csv`, `-satdhw.csv`, `-sattuneh.csv`, `-sattuned.csv`, `-sattune.csv`, one row per line and the keys as columns. `tests/test_sat_log_to_csv.py` checks that the firmware's format string and the parser agree.

## Inventory (alpha.568 source, before TASK-1521)

The full inventory of SAT log calls and decision points (which level each call got, which decisions logged nothing) is in the TASK-1521 task notes. Decisions that still log only through `SATTICK` values: the MM decision, the CH rule, the cold-setpoint cutoff and the max/min setpoint clamp (their result is in `cs`, `mm` and `ch` of every tick).
