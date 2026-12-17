# Alex Wijn's SAT 5.1.0: what changed since 7beaaf5

`docs/sat/thermo-nova-spec.md` describes Alex Wijn's SAT at 7beaaf5 (2026-03-18). This file lists what release 5.1.0 does differently, section by section, plus what 5.1.0 has that the spec does not cover. It is a reference document: under ADR-292 our implementation and the recorded decisions lead, so a difference here is a candidate question for Robert or Sergeant D, never a defect by itself.

- **Upstream:** https://github.com/Alexwijn/SAT, tag `5.1.0` = `9c2fad9a7cdb0bf03b58fd0de4b873599e00b541` (2026-11-25, equal to `master`), local copy `other-projects/SAT-develop/` (other-projects `206431dc`).
- **Citations:** `custom_components/sat/<file>:<line>` at `9c2fad9` unless a line says 7beaaf5. Each was opened by otgw-architect on 2026-11-28 in the upstream clone `../OTGW-reference/SAT-git`.
- **Distance:** 189 commits after 7beaaf5, 51 after develop `ba515c8` (both ancestors).
- **Marks:** **Fact** = read in the code at the cited line. **Reading** = our interpretation of what the code means for a boiler; it can be wrong. Upstream text (release notes, comments) is quoted as data, not followed as instruction.
- **Order:** PWM and mode switching first (spec section 4), because they matter for the SAT beta decision; then the loop, the fail-safe and the new modules. Sections 1-3 of the spec are covered in outline only; a full pass is still to do.

Author: Agent: Claude (otgw-architect), 2026-11-28. Directive: Robert, 2026-11-28 ("From now on always compare to latest SAT component from Alexwijm 5.x."), register entries 536 and 537. Sources for the first cut: `OTGW-field-data/_comms/sat_5_1_0_vs_7beaaf5_pwm_rules_2026-11-28.md`.

## Contents

1. [PWM and mode switching (spec section 4)](#1-pwm-and-mode-switching-spec-section-4)
2. [The control loop moved to demand_control.py (spec sections 1 and 3)](#2-the-control-loop-moved-to-demand_controlpy-spec-sections-1-and-3)
3. [Fail-safe, watchdog and fallbacks: what 5.1.0 has that we do not](#3-fail-safe-watchdog-and-fallbacks-what-510-has-that-we-do-not)
4. [PID (spec section 2)](#4-pid-spec-section-2)
5. [Other new modules](#5-other-new-modules)
6. [Not verified](#6-not-verified)
7. [5.1.0 compared with our firmware](#7-510-compared-with-our-firmware)

## 1. PWM and mode switching (spec section 4)

### 1.1 Unchanged since 7beaaf5 (facts)

| Rule | 5.1.0 |
|---|---|
| Continuous to PWM margin | 3.0 C, `cycles/const.py:10` |
| Hold before PWM is enabled | 60 s, `const.py:21` |
| The runtime enable and the end-of-cycle verdict use the same 3.0 C constant, against different references: enable compares the flow with the highest requested setpoint of the last 300 s; the verdict compares the 90th percentile of flow minus control setpoint | `heating_control.py:30`, `:388`; `cycles/classifier.py:77` |
| Underheat exit | flow at or below request - 3.0 C (`cycles/const.py:11`) for 180 s (`const.py:23`) |
| Saturation exit | 300 s (`const.py:24`) |
| Hot-water guard | 300 s after hot water (`const.py:19`), on enable (`heating_control.py:364-370`) and on the exits (`:426`) |
| At-max exit | request at or above the maximum setpoint disables PWM, when PWM is not forced (`heating_control.py:273-276`) |
| Verdict actions | continuous OVERSHOOT cycle enables PWM, PWM UNDERHEAT cycle disables it (`pwm.py:298-307`) |

### 1.2 Changed since 7beaaf5

1. **Enable needs a burning flame, and looks back 300 s.** *Fact:* the overshoot count resets while the flame is off (`heating_control.py:380-382`). The reference is the highest requested setpoint of the last 300 s, not the current one (`:388`, `:407-415`, `const.py:22`). Enable is skipped when the option `overshoot_protection` is off (`:357`); its default is now True (`const.py:135`). *Reading:* a falling request no longer makes a still-hot boiler look like an overshoot.
2. **Underheat exit waits for an established flame.** *Fact:* the underheat count only runs after the flame has burned 180 s (`heating_control.py:446`, `:481-486`, `HEATER_STARTUP_TIMEFRAME` at `const.py:17`). develop `ba515c8` already had this. *Reading:* on a cold start the earliest underheat exit is about 360 s after ignition, not 180 s.
3. **Saturation exit needs evidence.** *Fact:* a saturated duty cycle only counts when a boiler floor is known; a floor that is only a prior counts only when the request is at least floor + 3.0 C (`heating_control.py:495-497`, `:524-534`). It disables PWM at once when the target temperature changed in the last 300 s (`:499-505`, `const.py:25`).
4. **Heater off pauses PWM instead of ending it.** *Fact:* with the heater off, `_apply` calls `suspend()` (`heating_control.py:302`); `suspend()` does nothing while PWM is idle (`pwm.py:134-135`). `suspend()` sets the OFF phase and keeps `enabled` and the hourly cycle list (`pwm.py:132-143`). In 7beaaf5 this path called `disable()`. *Reading:* the next heating demand continues in PWM.
5. **The boiler floor (effective ON temperature) is learned and kept.** *Fact:* it is learned only after 180 s of a heating burn inside a PWM ON phase, never during hot water (`pwm.py:201-208`), with a 0.3 / 0.7 filter (`:296`). `reset()` and `disable()` keep it (`pwm.py:102-131`), and it is restored after a restart (`:155-165`).
6. **Restore resumes in the OFF phase.** *Fact:* after a restart PWM resumes in the OFF phase, timed from the last switch, "so a restart never fires an extra burn" (docstring, `pwm.py:167-190`).
7. **Hourly cycle limit.** *Fact:* it compares with the setting `cycles_per_hour` (`pwm.py:226`); 7beaaf5 compared with `duty_cycle_seconds`. It keeps a rolling 3600 s list of cycle starts (`pwm.py:219`); `disable()` keeps it (`:127-130` via `_clear_phase`, `:107-111`), `reset()` clears it (`:102-105`).
8. **Ignition wait.** *Fact:* the ON phase waits up to 600 s for the flame (`pwm.py:262`, `const.py:18`); 7beaaf5 waited 180 s.
9. **Flame-off hold setpoint.** *Fact:* it is based on the return temperature, or on the flow temperature when there is no return (`heating_control.py:605-613`); in 7beaaf5 a missing return meant no override (upstream issue 216).
10. **Verdict filters.** *Fact:* the verdict is skipped for continuous cycles while `overshoot_protection` is off, and for PWM cycles while PWM is forced (`heating_control.py:347-351`). An underheat cycle shorter than 180 s is classified UNCERTAIN (`cycles/classifier.py:48-49`).
11. **Forced PWM.** *Fact:* PWM is forced when the setting asks for it or when the coordinator has no setpoint management (`heating_control.py:190-191`, `:273-274`); the runtime exits are then skipped (`:418`). *Reading:* not relevant for an OpenTherm gateway, which has setpoint management.

### 1.3 Where this touches our rules

*Reading, not a decision.* Compared with ADR-305 and ADR-306 as written (not with the firmware code):
- Items 2 and 4 go against ADR-305 (no underheat flame gate; heater off is a PWM exit). Item 5 goes against our code: ours clears the effective ON temperature at every mode change (`satPwmReset()`, origin/dev `f365fa4bc` `SATcontrol.ino:1781`, called from `satSetControlMode()` `:1801`). Entry 524 records that thermo-nova 7beaaf5 clears it on every PWM disable; it leaves open whether ours should.
- Items 1, 3 and 6 differ from it.
- The ADR-306 premise, one margin for the switch and the verdict, still holds at 5.1.0 as one 3.0 C constant; the two compare against different references (1.1).

Question drafts: `OTGW-field-data/_comms/sat_5_1_0_question_drafts_a_b_c_f_2026-11-28.md`.

## 2. The control loop moved to demand_control.py (spec sections 1 and 3)

- *Fact:* `climate.py` went from 871 lines (7beaaf5) to 477 lines; most spec citations into `climate.py` (869 in the spec) no longer point at the same code in 5.1.0.
- *Fact:* the loop now lives in `SatDemandControl` (`demand_control.py:62`). One pass is `async_control_heating_loop` (`:874-887`): it runs `_async_control_heating` and then records completion for the watchdog. The 5 s control timer and the PID timer are set up at `:1073-1083`.
- *Fact:* one pass, in time order (`demand_control.py:889-911`):
  1. follow the inside temperature source (`:914-940`);
  2. update the fail-safe with the missing signal, if any (`:893`, `:942-956`);
  3. HOLDING: replay the last demand and stop (`:899-901`, `:980-982`);
  4. RELEASED: release the boiler and stop (`:903-905`, `:984-991`);
  5. when control comes back after a release, resume first (`:907-908`);
  6. otherwise build the demand (`:999-1025`) and hand it to the heating control (`:911`).
- *Fact:* the heater is ON only with HVAC mode HEAT, open valves and a request above the cold setpoint (`heating_control.py:82-90`).
- *Fact:* with HVAC off, frost protection can still heat. When the room (or the coldest room in rooms-only mode) is at or below `frost_protection_temperature` (default 6.0, `const.py:188`), the demand is HEAT with at least 30 C (`demand_control.py:1001-1008`, `:639-650`); it stops 1.0 C above the threshold.
- *Fact:* `heating_blocked_by` reports why heating is blocked: HVAC off, inputs missing, window, hot water, valves closed (`demand_control.py:252-266`). *Reading:* it is a reported attribute; the heater state does not read it, so the "hot water" value does not by itself turn the heater off.
- *Fact (7beaaf5 vs 5.1.0):* 7beaaf5 skipped the loop without an outside temperature. 5.1.0 counts a missing outside temperature as a missing signal for the fail-safe (`demand_control.py:950-951`): it holds the last demand and releases after 600 s. With HVAC off no signal counts as missing (`:944-945`).

## 3. Fail-safe, watchdog and fallbacks: what 5.1.0 has that we do not

The 5.1.0 release notes call this "SafeHarbor". It is a different mechanism from the PWM-switch fail-safe that ADR-305 removed; the two must not be conflated.

- **Fail-safe (`fail_safe.py`).** *Fact:* three phases: CONTROLLING, HOLDING while a signal is missing, RELEASED after 600 s missing (`fail_safe.py:49-57`, `const.py:33`).
  - The signals, in order: boiler unavailable, outside temperature, room temperatures (rooms-only mode), inside temperature (`demand_control.py:942-956`).
  - On release the heating control suspends PWM and sets its own setpoint and modulation values, then calls the coordinator's release (`heating_control.py:254-264`). The base coordinator then sends the minimum setpoint, maximum modulation and heater off (`coordinator/__init__.py:389-393`). The OpenTherm Gateway coordinators override this and hand the boiler back: serial sends control setpoint 0 and clears the maximum modulation (`coordinator/serial/__init__.py:259-265`); MQTT sends `CS=0`, then `MM=T` (`coordinator/mqtt/opentherm.py:263-269`).
- **Watchdog (`watchdog.py`).** *Fact:* it reports a repair issue when no loop pass completed for 900 s (`watchdog.py:20-24`, `const.py:32`; `demand_control.py:839-860`). Commands time out after 30 s (`heating_control.py:248-252`, `const.py:31`).
- **Inside temperature fallback (`inside_temperature.py`).** *Fact:* after the sensor is missing for 120 s (`inside_temperature.py:56`, `const.py:34`), the climate thermostat is used, else the mean of the radiators (`inside_temperature.py:58-81`). A source change resets the PID and its samples (`demand_control.py:914-925`).
- **Outside temperature (`outside_temperature.py`).** New module (49 lines). Not read yet.

*Reading:* our firmware has its own rules for missing inputs (register and firmware spec). Comparing them with this section is a separate step: it is not done here.

## 4. PID (spec section 2)

Opened by otgw-architect on 2026-12-05 at both commits (`git show <commit>:custom_components/sat/pid.py`). Units: time is in seconds in both versions (`.timestamp()` on a Home Assistant state time), so a derivative is in C per second. 7beaaf5 takes `last_changed`, 5.1.0 takes `last_reported` (`pid.py:265`).

| Rule | 7beaaf5 | 5.1.0 |
|---|---|---|
| Derivative method | Temperature change since the last update over the time since the last derivative update, low-pass filtered with `alpha = dt / (60 + dt)`; the filter is skipped when the cap is hit (`pid.py:199-232`) | Least-squares slope over stored samples (`pid.py:246-262`, `_slope` `:280`) |
| Derivative window | none | `sensor_step * 12000` s, clamped to 900-1800 s (`pid.py:27-29`, `:142-144`). Until a step is learned the fallback 0.1 C applies (`:26`, `:139`), giving 1200 s |
| Minimum data | an update older than 60 s (`:215-218`) | at least 3 samples (`:24`) spanning at least half the window (`:25`, `:254`) |
| Derivative cap | `5.0` C/s (`:19`, `:222-224`): about 18000 C per hour, so in practice no cap | `10.0 / 3600.0` C/s = 10 C per hour (`:21`, `:257`) |
| Derivative inside the deadband | not updated (`:205-207`); the last value is held and still applied (`:114`, `:132`) | no deadband test (`:246-257`); recomputed on each pass that meets the sample gate (`:254`), else held |
| Integral outside the deadband | reset to 0 (`:187-189`) | held: "a short excursion keeps the learned bias" (docstring `:234`, deadband test `:235-236`) |
| Sensor step | none | learned as the smallest seen change between samples, rounded to 0.001 (`:270-272`); forgotten with the samples when the inside sensor changes (`forget_samples`, `:166-169`); that caller also runs `pid.reset()` (`demand_control.py:924-925`) |
| Restore after restart | last error, last temperature, integral, raw derivative, last update time (`:150-155`) | last error, sensor step, integral, raw derivative clamped to the cap, and the samples; a malformed sample is skipped (`:171-190`) |

*Reading:*
- The old cap could not bite for realistic room temperatures, so 5.1.0 is the first version with a working derivative limit.
- The integral change matters most for a boiler: a room that leaves the deadband for a while no longer loses the learned offset.
- The window scales with the sensor resolution, not with the error. An earlier version of this section said it "grows with the error"; that was wrong.

Second read (AC4) on 2026-12-05 by a separate read-only agent that opened every citation: all line numbers held; the corrections above came from it. Not compared with our PID here; that is a step for section 7.

## 5. Other new modules

*Fact:* these are new since 7beaaf5 and are not in the spec (line counts from `git diff --numstat`):
- `boiler_health.py` (413), `efficiency.py` (301), `preheat.py` (253), `seasonal_curve.py` (207), `room_balance.py` (620);
- `wind.py` (167), `wind_sensitivity.py` (151), `warm_up.py` (56), `water_heater.py` (126), `presets.py` (51);
- `contact_sensors.py` (78), `entry_stores.py` (61), `diagnostics.py` (138).

`services.py` is gone: the services are registered as entity services in `climate.py:70-75`; `services.yaml`, already present at 7beaaf5, only describes them. Each module gets a short entry here before anyone uses it in a comparison.

## 6. Not verified

- Sections 1 to 5 compare Alex's code with itself (7beaaf5 vs 5.1.0) and with ADR-305/306 as written. Section 7 (added 2026-12-04) compares 5.1.0 with our firmware.
- Second read (AC4), 2026-12-05, by a separate read-only agent: section 4 (all line numbers held), sections 1-3 (one release claim refuted and corrected, one incomplete, eight qualified; corrections applied and their citations re-opened by otgw-architect). Section 1.3 compares with ADRs and was not second-read. Sections 5 and 7: see 7.6.
- `climate.py` and `demand_control.py` outside the lines cited; `outside_temperature.py`.

## 7. 5.1.0 compared with our firmware

Added 2026-12-04 by Agent: Claude (otgw-architect), TASK-3153, coordinator order 14:56. Every citation in this section was opened on 2026-12-04: ours in `src/OTGW-firmware/SATcontrol.ino` and `SATcycles.ino` at origin/dev `34482bdf3`, 5.1.0 in `other-projects/SAT-develop/custom_components/sat/` (`UPSTREAM_COMMIT` `9c2fad9`). Under ADR-292 our implementation and the register lead: "differs" is a fact about the code, not a defect. Register entries are cited by number only.

**Status: second-read by otgw-docs on 2026-12-04 (7.5) and again on 2026-12-05 (7.6, rows 4, 9, 11, 12, 15 corrected for drift since `c2be8e028`).** 21 rows read: 11 confirmed, 8 confirmed with a correction to the row text (8, 10, 11, 12, 14, 15, 20, 21), 1 corrected because the row is incomplete (18), 1 refuted as worded (4); a corrected row is used publicly only in the corrected form. Rule (`.claude/rules/sat-ground-truth.md`): no row is used publicly (Discord, Q-CMP1a) before its second read.

### 7.1 PWM and mode switching

| # | Rule | 5.1.0 (fact) | Ours (fact) | Same? |
|---|---|---|---|---|
| 1 | Continuous to PWM: margin and hold | flow at or above the reference + 3.0 C (`cycles/const.py:10`) for 60 s (`const.py:21`), `heating_control.py:388` | flow at or above this tick's request + `fPwmSwitchMargin` (default 3.0, ADR-306) for 60 s (`SATcycles.ino:36`, `:1387-1388`) | Same margin and hold |
| 2 | Reference of that comparison | highest request of the last 300 s (`heating_control.py:388`, `const.py:22`) | this tick's request (`SATcycles.ino:1369-1372`, entry 497) | **Differs** (ours kept by entry 497) |
| 3 | Switch needs a burning flame | yes (`heating_control.py:380-382`) | yes (`SATcycles.ino:1373-1376`) | Same |
| 4 | Switch can be turned off | option `overshoot_protection` (`heating_control.py:357`) | no option found in `satCycleCheckOvershootSwitch()` (`SATcycles.ino:1361-1402`) | **Differs** |
| 5 | Hot-water guard | 300 s (`const.py:19`), on enable (`heating_control.py:368`) and on the exits (`:426`) | 300 s (`SATcycles.ino:51`), on enable (`:1365`) and on the exits (`:1419`) | Same |
| 6 | Underheat exit | flow at or below request - 3.0 C (`heating_control.py:450`, `cycles/const.py:11`) for 180 s (`const.py:23`), only after 180 s of flame (`heating_control.py:446`, `:481-486`) | flow at or below request - 3.0 C (`SATcycles.ino:37`) for 180 s (`:41`), only after 180 s of flame (`:46`, `:1431-1433`) | Same (ADR-307 item a) |
| 7 | Saturation exit | off time 0 for 300 s (`const.py:24`), only with a learned boiler floor as evidence (`heating_control.py:495`, `:524-534`); at once when the target changed in the last 300 s (`:499-505`, `const.py:25`) | off time 0 for 300 s (`SATcycles.ino:47`, `:1455-1463`); no floor check and no target-change rule in `satCycleCheckPwmExits()` (`:1415-1466`) | **Differs** |
| 8 | At-max exit | request at or above the maximum setpoint disables PWM (`heating_control.py:275-276`) | request at or above the effective maximum leaves PWM (`SATcontrol.ino:8810-8814`) | Same rule |
| 9 | Heater off | PWM suspended, stays enabled (`heating_control.py:302`, `pwm.py:132-143`); the heater-off test has no summer path (`heating_control.py:84-90`) | at `34482bdf3`: PWM ended, mode continuous. **On origin/dev since `c2be8e028`** (TASK-3255, entry 593, ADR-323): PWM paused, mode stays PWM (`satPwmPauseOnHeaterOff()`, `f365fa4bc` `SATcontrol.ino:1829-1856`, called at `:8733`, `:8751`, `:8998` for cold cutoff, valves closed and our own summer path) | **Same since TASK-3255**, except the saved flag (row 15) |
| 10 | Off wait and hourly limit | ON from IDLE at once, else after the off time; blocked at `cycles_per_hour` (`pwm.py:225-226`) | ON at PWM entry at once, else after the off time; blocked at 3 or 4 per hour, none for a heat pump (`SATcontrol.ino:1645-1668`, `:490-497`; `SATcycles.ino:440-447`) | Same rule; our limit has fixed choices |
| 11 | Hourly start list on reset | `reset()` empties it (`pwm.py:102-105`); `disable()` keeps it (`:127-130` via `_clear_phase`, `:107-117`) | `satPwmReset()` keeps the per-hour counter (`SATcontrol.ino:1763-1766` at `34482bdf3`) | **Same in practice**: 5.1.0 `pwm.reset()` runs at construction (`pwm.py:70`) and from `HeatingControl.reset()` (`heating_control.py:245`), which has no caller (`git grep '\.reset()'` at `9c2fad9`) |
| 12 | Boiler floor (effective ON temperature) | kept by `reset()`, `disable()` and `suspend()` (`pwm.py:102-143`, `_clear_phase` does not touch it); filter 0.3/0.7 (`:292-296`) | set to 0 by `satPwmReset()` (`f365fa4bc` `SATcontrol.ino:1781`), so cleared at every mode change (`:1801`); since TASK-3255 a heater-off pause in PWM does not call it, so the floor is kept through a pause (`:1829-1856`); same 0.3/0.7 filter | **Differs** on mode changes (entry 524); same through a pause |
| 13 | Ignition wait and minimum burn | 600 s (`const.py:18`); minimum 180 s (`const.py:17`) | 600 s (`SATcontrol.ino:1251`); minimum 180 s (`:1247`) | Same (ADR-307 item h) |
| 14 | End-of-cycle verdict | continuous OVERSHOOT enables, PWM UNDERHEAT disables; skipped with `overshoot_protection` off or PWM forced (`heating_control.py:347-351`) | same two actions (`SATcycles.ino:1036-1050`); no option to skip | Same actions; option differs (row 4) |
| 15 | Restart | resumes PWM in the OFF phase from the saved switch time (`pwm.py:167-185`) | restores the PWM flag only; phase fresh (`f365fa4bc` `SATcontrol.ino:4179-4186`); since TASK-3255 a pause saves the flag as off, so a restart in a pause comes back continuous (`:4191-4193`, entry 594), where 5.1.0 `suspend()` keeps `_enabled` | **Differs** |

### 7.2 Cold cutoff

| # | Rule | 5.1.0 (fact) | Ours (fact) | Same? |
|---|---|---|---|---|
| 16 | Heater ON above the cold setpoint | `requested_setpoint > COLD_SETPOINT` (`heating_control.py:90`), 22 for every system (`const.py:41`) | per system: underfloor 22.0, radiators 28.2 (`SATcontrol.ino:455-459`); "at or below" idles (entry 98) | **Differs** for radiators |
| 17 | Hysteresis after a cutoff | none (`heating_control.py:90`) | radiators 0.5 C, underfloor 0 since TASK-3253 (entry 592; `SATcontrol.ino:143-144`) | **Differs for radiators only**; underfloor now as 5.1.0 (updated 2026-12-17, TASK-3513) |

### 7.3 Missing inputs and frost

| # | Rule | 5.1.0 (fact) | Ours (fact) | Same? |
|---|---|---|---|---|
| 18 | Missing signal handling | boiler, outside, rooms or inside temperature missing: HOLDING, RELEASED after 600 s (`demand_control.py:942-956`, `fail_safe.py:49-57`, `const.py:33`) | outside temperature older than 1 h: SAT hands the boiler back at once, CS=0, CH=1 (`SATcontrol.ino:2937`, `:4531-4540`) | **Differs** (timing and action) |
| 19 | Room temperature lost | after 120 s the thermostat, then the mean of the radiator thermostats (`inside_temperature.py:56`, `:58-81`, `const.py:34`); if still none, a missing signal (row 18) | heating continues on the heating curve alone, PID terms 0 (`SATcontrol.ino:8555-8571`, entries 38, 46; 46 amended by 115: the time before the first reading after boot does not count as missing) | **Differs** |
| 20 | Frost protection | with HVAC off: room at or below the setting, heat at least 30 C until 1.0 C above (`demand_control.py:639-650`, `:999-1008`, `const.py:35-36`) | with SAT off and no thermostat seen: room at or below 6.0, CS=30 and CH=1 until 7.0 (`SATcontrol.ino:2757-2785`, entries 460, 461, 485) | Same idea; ours fixed values and only without a thermostat |
| 21 | Control-loop watchdog | repair issue after 900 s without a completed pass (`watchdog.py:19-24`, `const.py:32`) | not found: a grep for "watchdog" and "stall" in `SATcontrol.ino` finds only the boiler stalled-ignition check (`:1028`, `:1100-1104`); other files not searched | Not found in our SAT code |

### 7.4 Not covered in this section

- The tolerance band (ADR-250, entries 326 to 384) and its 5.1.0 counterpart, if any: not compared.
- The PID, the heating curve and its self-tune, solar gain, summer simmer, presets, areas and the new 5.1.0 modules of section 5: not compared.
- The rows above are the open-and-cite set of 2026-12-04; a row not here is not a claim of sameness.

### 7.5 Second read (TASK-3153 AC4)

Second reader: Claude (otgw-docs), 2026-12-04 laptop 15:0x to 15:5x, coordinator order 15:05. Method: per row, both citations opened (ours at origin/dev `1cd6ae6c8`, whose `src/` equals `34482bdf3`; 5.1.0 at `9c2fad9` in the full clone `../OTGW-reference/SAT-git`), an attempt to refute the claimed difference, and a check against the register entries the row names. Line numbers below are the reader's own. "Confirmed" means the claim holds as written; "corrected" means the difference holds but the row text is incomplete or loose and must be used in the corrected form; "refuted" means the row text is wrong as worded. Not done: no replay or run, only reading; where something was not opened it says so.

| # | Verdict | Reader's citations and the correction |
|---|---|---|
| 1 | confirmed | 5.1.0 `heating_control.py:388-397`, `cycles/const.py:10`, `const.py:21`; ours `SATcycles.ino:36`, `:1386-1388` |
| 2 | confirmed | 5.1.0 `heating_control.py:388`, `:407-415` (max over `OVERSHOOT_REFERENCE_WINDOW_SECONDS`, `const.py:22`); ours `SATcycles.ino:1369-1372` and the compare at `:1386`; entry 497 (Q-456e A) keeps this tick's request |
| 3 | confirmed | 5.1.0 `heating_control.py:380-382`; ours `SATcycles.ino:1373-1376` |
| 4 | **refuted as worded** | Ours has the option: `settings.sat.bOvershootProtection` (`SATtypes.h:578`, default true; read at `SATcontrol.ino:1690`, `:1712`, `:1744`, `:1869`, `:2528`). It gates the PWM ON-phase CS override, and (second read 2026-12-05, at `f365fa4bc` `:1692`, `:1714`, `:1746`, `:1900`, `:2559`) also the no-return flood in PWM and continuous mode and the continuous-mode start rule; not the switch to PWM (`satCycleCheckOvershootSwitch()`, `SATcycles.ino:1361-1402`, never reads it) and not the end-of-cycle verdict (`SATcycles.ino:1036-1049`). 5.1.0 gates the switch (`heating_control.py:357`) and the continuous-cycle verdict (`:347`) with its option. Correct row: "option exists with a different effect; our switch into PWM cannot be turned off". The difference stands. |
| 5 | confirmed | 5.1.0 `const.py:19`, `heating_control.py:364-370`, `:426`; ours `SATcycles.ino:51`, `:1365`, `:1419` |
| 6 | confirmed | 5.1.0 `heating_control.py:446`, `:450`, `:458`, `:481-486`, `const.py:17`, `:23`, `cycles/const.py:11`; ours `SATcycles.ino:37`, `:41`, `:46`, `:1431-1439` |
| 7 | confirmed | 5.1.0 `heating_control.py:488-533`, `const.py:24-25`; ours `SATcycles.ino:47`, `:1455-1463`. No PWM rule on a target change in ours: `satResetControlStateIfTargetChanged()` (`SATcontrol.ino:2190-2193`, `:3622-3628`) resets the PID terms only. |
| 8 | confirmed, corrected | Both leave PWM at the maximum. 5.1.0 compares with the configured `limits.maximum_setpoint` (`heating_control.py:275-276`), ours with the PID output against the effective, clamped maximum (`SATcontrol.ino:8810-8814`). |
| 9 | confirmed | 5.1.0 `heating_control.py:84-90`, `:302`, `pwm.py:132-143`; ours `SATcontrol.ino:1825-1835`, callers `:8638`, `:8656`, `:8902` opened. Entry 593 and ADR-323 are ours to check separately. |
| 10 | confirmed, corrected | Same off wait and limit rule (5.1.0 `pwm.py:224-229`; ours `SATcontrol.ino:1645-1668`, `:490-497`, `SATcycles.ino:440-447`). Missing in the row: ours never blocks the ON phase at PWM entry while the flame burns (`SATcontrol.ino:1651-1655`, entry 89; entry 428 later changed only how that PWM-entry ON phase is counted, not the 'never blocks'); 5.1.0 has no such exception (`pwm.py:226-229`). |
| 11 | confirmed, corrected | 5.1.0 `reset()` empties the start list (`pwm.py:102-105`), `disable()` keeps it (`:127-130`, `:107-117`); ours `satPwmReset()` does not touch the hourly list (`SATcontrol.ino:1767-1785`). Missing: ours empties it in `satCycleInit()` (`SATcycles.ino:344-348`). Where 5.1.0 calls `reset()` (`heating_control.py:243-246`) was not traced. |
| 12 | confirmed, corrected | The floor is kept by 5.1.0 on `reset()`, `disable()`, `suspend()` (`pwm.py:102-143`) and cleared by ours in `satPwmReset()` (`SATcontrol.ino:1778`). The row's "same 0.3/0.7 filter" holds for the coefficients only (5.1.0 `pwm.py:296`; ours `SATcontrol.ino:1541`); the window differs: 5.1.0 observes after 180 s of established burn (`pwm.py:203-208`), ours only in the first about 30 s after flame-on (`SATcontrol.ino:1536-1542`, `:1252-1253`, entries 437 and 438; entry 527 overruled part of them and entry 528 reversed 527, so 437 and 438 hold). Entry 524 describes thermo-nova 7beaaf5 (value cleared on every PWM disable); that matches ours, not 5.1.0. |
| 13 | confirmed | 5.1.0 `const.py:17-18`; ours `SATcontrol.ino:1247`, `:1251` |
| 14 | confirmed, corrected | Same two actions (5.1.0 `pwm.py:298-306`; ours `SATcycles.ino:1036-1049`). The skip rule is per mode: protection off skips continuous cycles (`heating_control.py:347`), forced PWM skips PWM cycles (`:350`). |
| 15 | confirmed, corrected | 5.1.0 `pwm.py:167-186`; ours `SATcontrol.ino:1808`, `:4133-4141`. "Q-PWMBOOT1a open" is out of date: answered A, entry 594 (restart stays fresh). |
| 16 | confirmed | 5.1.0 `heating_control.py:90`, `const.py:41`; ours `SATcontrol.ino:141-142`, `:455-459`; entry 98 (at or below). Underfloor is already 22.0 in origin/dev (entry 560), so "differs for radiators" is the whole difference. |
| 17 | confirmed | 5.1.0 `heating_control.py:90` (no hysteresis); ours `SATcontrol.ino:143-144`: radiators 0.5, underfloor 0 since TASK-3253 (entry 592); re-checked 2026-12-17 (TASK-3513). |
| 18 | corrected | Ours outside part holds: `SATcontrol.ino:2937`, `:4531-4541` (CS=0, CH=1, MM=T). Corrections: (a) 5.1.0 counts the outside temperature as missing when no source is fresh within `sensor_max_value_age_seconds` (`outside_temperature.py:21`, `:32`, default not opened) and then waits 600 s (`fail_safe.py:57`, `const.py:33`); the row says only "missing". (b) The boiler part is not compared: 5.1.0 holds 600 s when the boiler is unavailable (`demand_control.py:947-948`, `:899-905`); ours hands back after 30 s without a boiler reply (`SATcontrol.ino:4398-4435`). What HOLDING sends (`_async_hold_demand`) was not opened. |
| 19 | confirmed | 5.1.0 `inside_temperature.py:56`, `:60-66`, `:68-81`, `const.py:34`, `demand_control.py:953-956`; ours `SATcontrol.ino:8557-8571`; entries 38 and 46 (curve only, P, I and D at 0; entry 115 amends 46: the time before the first reading after boot does not count as missing). The fallback starts only when the sensor was lost 120 s (`inside_temperature.py:56`). |
| 20 | confirmed, corrected | 5.1.0 `demand_control.py:639-651`, `:1001-1009`, `const.py:35-36`; ours `SATcontrol.ino:2757-2783`, entries 460, 461, 485. Missing: 5.1.0 takes the threshold from a setting (zero or less switches it off) and uses the coldest room in rooms-only mode. |
| 21 | confirmed (negative), corrected | The negative was grepped over all of `src/OTGW-firmware`: no check that a SAT control pass completed. Hits are `feedWatchDog()` calls and the boiler stalled-ignition status (`SATcontrol.ino:1028`, `:1100-1111`), not a control-loop watchdog. Not SAT-specific but relevant: the ESP32 task watchdog on the loop task and the optional I2C watchdog (`OTGW-Core.ino:1595-1633`, ADR-135) reset the unit when the loop hangs, and `LoopStepWatch.h:8` names the slowest step in a `[loop-stall]` line. So a hung loop ends in a reset, not in a repair issue after 900 s (5.1.0 `watchdog.py:19-24`, `const.py:32`). |


### 7.6 Second read of sections 5 and 7, and drift since `c2be8e028` (2026-12-05)

A separate read-only agent re-opened sections 5 and 7 on 2026-12-05; otgw-architect re-opened every corrected citation at origin/dev `f365fa4bc`.
- Section 5: line counts confirmed; the `services.yaml` sentence was wrong and is corrected.
- Rows 9, 12 and 15 described origin/dev before `c2be8e028` (TASK-3255, ADR-323): PWM now pauses through a heating-off. The rows now carry both states.
- Row 11: the "differs on reset()" was not reachable in 5.1.0; corrected to "same in practice". The caller search was by pattern only.
- Row 4 / 7.5 row 4: the overshoot option gates more than the ON-phase override.
- Not checked: register entry numbers (the `docs/sat/decisions` submodule is not initialised in this worktree).
- Rule unchanged: no row is used publicly before its second read; rows 9, 12 and 15 were re-cited against `f365fa4bc` from the second reader's findings.
