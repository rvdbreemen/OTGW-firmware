# SAT weekly schedule: market research and design proposal (2027-01-01)

**Status: proposal for TASK-2001; questions 1 to 3 were answered by Sergeant D on 2027-01-02 (register entries 729, 730, 732 and 733), question 4 (self-tune) is still open; no firmware code written.** SAT behaviour is decided by Sergeant D, scope by Robert. Numbers such as "entry 308" refer to the private SAT decision register. Firmware references were opened at commit 2ca9524 (2.1.0-beta.2). Updated 2027-01-02 by otgw-architect after the review of 2 January and the answers of Sergeant D. Early Stop (section 4.6) is a proposal of Sergeant D of 2027-01-02 (entry 735); Q-ES1 to Q-ES6 are answered (entries 736 to 741) and the five policy readings are decided by Robert (entry 742); no Early Stop question remains open.

## 1. Summary

- Common practice is a 7-day program of switch points: a start time plus a temperature or a named preset, valid until the next point.
- A manual change normally lasts until the next switch point. eTwist, Anna, tado and Honeywell T10 all offer this; evohome asks for an end time. Most also have a longer or permanent hold.
- Proposal: 7 days, at most 8 switch points per day, steps of 15 minutes, each point a SAT preset (Comfort, Eco, Sleep, Home, Away) or its own temperature, copy a day to other days. A manual change lasts until the next switch point when the checkbox "Keep manual override until next schedule change" is checked, otherwise for the period of the slider "Manual override period" (15 minutes to 12 hours, steps of 15 minutes; Sergeant D entries 729, 730 and 732).
- SAT already has six presets and a target path. The schedule is a new caller of that path; the control loop does not change.
- Early Stop (proposal of Sergeant D, 2027-01-02, entries 735 to 737): the Early Stop window is the last one duty cycle before the next scheduled switch point (15 minutes at 4x, 20 minutes at 3x); inside it SAT fires no heating cycle when the next scheduled room setpoint is lower than the current one and the flame is off; the skip holds until the switch point; only the live CH heating flame counts, a DHW burn is not a heating flame (entry 738); the window runs back from the next scheduled switch point as planned, also during an open-window pause or a keep-until override, and with the schedule off, held or no next point there is no window (entry 739); Early Stop works only in PWM mode and does nothing in continuous mode (entry 740); a cycle skipped by Early Stop counts as a no-heat cycle and starts the self-tune settle wait like after a stop (entry 741). Final rules in section 4.6.
- Two existing mechanisms need care: a preset change ends an open-window pause, and every target change of 0.5 C or more costs the curve self-tune 2 to 4 counted hours.

## 2. What common thermostats do

"-" means: not found in the source we read. It does not mean the product lacks it.

| Product | Points per day | Days | Point holds | Manual change | Early start |
|---|---|---|---|---|---|
| Remeha eTwist [1] | "maximaal 6 schakelpunten toevoegen", at least 1 | Each day, copy to another day, 3 week programs | Named activity with an adjustable temperature | Until the next point, or a set duration | - |
| Plugwise Anna [2] | At most 50 points in the schedule, steps of 15 min | Week schedule | Temperature; presets exist beside it | Until the next point | - |
| tado [3][4] | No maximum stated, blocks of at least 15 min | All days the same, weekdays and weekend, or each day; copy | Temperature or off | Until the next block, timer up to 12 h, or until resumed | Yes |
| Honeywell T10 [5] | 4 named periods | Grouped, weekdays and weekend, or single days | Temperature | Next period, a set time, or permanent | - |
| evohome [6] | 4 in the example; maximum not stated | Each day, copy | Temperature | Until a set time, or permanent | Optimum Start and Stop |
| Nest, 4th gen and Nest Thermostat [7] | No maximum stated, points at least 60 min apart | Each day, copy | Preset (Comfort, Eco, Sleep, own) | - | Up to 5 h ahead on models with Early-On, not with radiant systems [8] |
| Home Assistant schedule helper [9] | Free blocks with start and end | Each day, no copy described | On/off plus free data | Not applicable | No |
| scheduler-card for Home Assistant [10] | Free slots, steps of 15 min | Every day, workdays, weekend, custom | Any action | Not applicable; after a restart the active slot is applied at once | No |

What we take from it:

1. **Points, not blocks.** A point runs until the next one, so there are no gaps or overlaps to validate.
2. **Eight per day is enough.** The stated limits are 4 and 6.
3. **15 minutes** is the step of Anna and the scheduler card, and the shortest tado block.
4. **Copying a day is basic equipment.** Without it a 7-day schedule is up to 56 points of typing.
5. **Presets and temperatures both occur.** With presets, a change of "Comfort" changes the whole week. Sergeant D chose both in one schedule (entry 729).
6. **Holiday must be separate from the schedule.** On Anna the holiday preset ends at the next point unless the user switches the schedule off; the manual has to warn for that [2]. eTwist has a separate holiday period with a start and an end.

## 3. What SAT has today

- Six presets with configurable temperatures (`SATtypes.h:55-59`, `:608-613`).
- `satHandlePreset()` and `satHandleTargetTemp()` set the target for the web UI, REST and MQTT (`SATcontrol.ino:2505`, `:4506`). A target equal to a preset value selects that preset.
- The active preset survives a restart in `/sat/sat_preset.json` (`SATcontrol.ino:2432`; entry 308).
- Local time with daylight saving through AceTime, loop task only (`satLocalClock()`, `SATcontrol.ino:7611`), and `isNTPtimeSet()` (`networkStuff.ino:2518`).
- No schedule and no expiry of a manual target. The timed manual override is TASK-3510; Sergeant D's model (entries 730 and 732) puts that period into this design (section 4.2).

## 4. Proposal

### 4.1 Model

- 7 days, 0 to 8 points per day. A point is a local time in minutes plus a preset or a temperature (5 to 30 C).
- A point holds one of the presets **Comfort, Eco, Sleep, Home or Away**, or its own temperature (5 to 30 C; Sergeant D entry 729, answer B). A point with its own temperature does not follow when a preset temperature changes. **Activity is not allowed**: the window pause uses the Activity preset (`SATcontrol.ino:2523`), so a point with Activity would mix with an open window. Our advice; not part of his answer.
- Before the first point of a day, the last point of an earlier day applies, across the week boundary too. An empty day is therefore valid. A schedule without any point does nothing.
- The switch is off by default. The editor starts with an example: workdays 06:30 Comfort, 08:30 Eco, 17:00 Comfort, 22:30 Sleep; weekend 08:00 Comfort, 23:00 Sleep.

### 4.2 Switching

Each minute the scheduler determines which point is in force and gives it an id (local day number x 1440 + minute). **Two rules decide:**

1. While a timed manual override runs (the checkbox is off and the stored end has not passed), the scheduler applies no point. At the end it clears the stored id.
2. Otherwise it applies a point only when its id differs from the last applied id.

Rule 2 alone is not enough for the period of entry 732. With a period of 12 hours a new point passes, its id differs, and it would overwrite the manual value. With a period of 15 minutes often no point passes, the id stays equal, and the schedule would not come back at the end. Clearing the id solves the second case. The two rules give:

| Situation | Result |
|---|---|
| Manual change by web UI, MQTT, Home Assistant or thermostat | With the checkbox "Keep manual override until next schedule change" checked (Sergeant D entry 730): stays until the next point, with no hook in those paths. Unchecked: lasts the period of the slider "Manual override period", 15 minutes to 12 hours in steps of 15 minutes (Sergeant D entry 732, Q-WS2b answer C; 0 hours is not possible); a point that passes meanwhile is not applied (rule 1); when the period ends SAT takes the switch point that is in force at that moment, also when that is the same point as before the change. A new manual change starts a new period |
| Restart within the same point | The stored id is equal: a manual change survives. For a timed override see the open point below the table |
| Power cut across a point, no timed override | The id differs: the right point is applied as soon as the clock is set |
| No valid time | Nothing switches, the last target stays, the web UI says so |
| Schedule saved, switched on, or "Resume schedule" | The stored id and the end of a timed override are cleared, so the current point applies at once |
| Clock back in autumn | An older id is ignored while the local time is less than 2 hours before the last applied id, so nothing switches twice. Comparing two ids by their age is wrong: with points at 22:30 and 02:30 it switched at 03:00 back to 22:30, and at 02:30 once more. Host test case for that night |

"Hold" is a flag that stops switching until the user resumes. Sergeant D's model replaces the timed hold of TASK-3510 (entries 730 and 732): the checkbox and the period above are that timed behaviour. Whether the existing Hold button stays next to them, and the other open points of entry 732 (default state of the checkbox and slider, whether the remaining period survives a reboot, what the period does with the schedule off, the REST and MQTT fields for the end), are still open. Our reading, not his answer: the period counts from the manual change and also runs past a switch point. Our advice for the reboot: store the end as UTC time (section 4.4), so a restart does not lengthen the period and a clock change does not move it. A period that ends during an open-window pause changes only the values that return at closing, as in section 4.3, point 1.

The scheduler runs only while SAT is enabled, on the loop task. It is called from `doTaskMinuteChanged()` and does not call `minuteChanged()` itself (ADR-086).

### 4.3 Existing mechanisms it must respect

1. **Open window.** `satHandlePreset()` with any preset other than Activity ends the window pause (`SATcontrol.ino:2519-2528`), which is right for a user's choice (entry 223). **Decided by Sergeant D (entry 733, Q-WS3 answer A):** a switch point during a window pause does not end the pause; the scheduler only replaces the values that are restored at closing (`fPreWindowTarget`, `iPreWindowPreset`), and when the window closes SAT uses the temperature of the new switch point. The code also keeps `fPreActivityTemp` equal to `fPreWindowTarget` (`SATcontrol.ino:2888-2889`), so that value follows too. Add a host test case: a switch point during the pause and the temperature after closing.
2. **Curve self-tune.** After a target change of 0.5 C or more, hours do not count until the room has settled: at least 2, at most 4 tuner hours (`SATcurveTune.h:89-92`, ADR-412, entry 707). Four changes a day cost 8 to 16 of the 24 hours. Measured in simulation ([sim-2001](sim-2001/README.md)): in a fast and a normal house the curve stays good and learning is slower; in a slow house (time constant 100 h) a day schedule makes a good curve too steep (0.8 to 1.4 or 1.6 in 42 days). The cause is the PID P term in the signal while the room still moves; skipping those hours stops the drift but leaves few hours to learn from (sim-2001, "Fix study"). Still open (question 4).
3. **PID reset.** A target change resets the control state, as for a manual change today. No new rule.
4. **Thermostat with its own program.** With Follow thermostat on, its changes reach SAT as manual changes (entry 25), so two programs compete. The web UI advises setting the thermostat to a fixed temperature. With Push setpoint on, the scheduled target goes to the thermostat as any other target does.
5. **Home Assistant automations** that set the target count as manual changes. Use one of the two schedules, not both.

### 4.4 Storage and interfaces

- `/sat/sat_schedule.json` for the program and a small state file for the last id, the hold flag and the end of a timed manual override, written only on change.
- **RAM.** The recorded static RAM is 197792 bytes (`scripts/static_ram_baseline.json`) and the build check flags growth. Keep only the current point and the next point in RAM (a few bytes) and read the program file when a point passes, when the program changes or when a schedule request arrives; do not hold the full 56 points in RAM (about 170 bytes). Flash cost is unknown until the first build.
- The JSON scanner for input is flat (ADR-146), so each day is one string: `{"mon":"06:30=comfort;08:30=eco;17:00=20.5", ...}`. A full week fits in the 2560 byte request limit (`webServerCompat.h:94`). An invalid point rejects the whole request with its day and position; the old program stays.
- REST: `GET` and `PUT /api/v2/sat/schedule`, `POST /api/v2/sat/schedule/mode` with `auto`, `hold` or `off`; the manual override control (checkbox and period) needs its fields here and over MQTT (see the open points of entry 732).
- MQTT: command and state for the mode, plus state topics for the next switch time and next target, through the ADR-111 helpers, with Home Assistant discovery. Editing the program over MQTT is not in the first version.
- **Files that survive a filesystem update.** The flash scripts name `sat_preset.json` explicitly (`flash_otgw.sh`, `flash_otgw.bat`), and the firmware has its own list of files that survive a filesystem update (`OTGW-ModUpdateServer-esp32.h:1016` holds `sat_preset.json`). Add `/sat/sat_schedule.json` and the state file to that list and to both flash scripts, so an update over the web UI or USB does not erase the schedule.

### 4.5 Web UI

- SAT page: one line with the state, for example "Schedule: Comfort until 22:30, then Sleep", or "Manual until 22:30". Manual override controls (Sergeant D entries 730 and 732): checkbox **Keep manual override until next schedule change**; when unchecked, slider **Manual override period** from 15 minutes to 12 hours in steps of 15 minutes (starts at 15 minutes, 0 hours not possible).
- Editor: seven day bars coloured by preset; tapping a day opens its list of points: the point editor offers Comfort, Eco, Sleep, Home, Away or its own temperature (5 to 30 C), not Activity. Buttons: add, delete, copy to workdays, weekend or all days.
- All texts in every language pack.

### 4.6 Early Stop (proposal of Sergeant D, 2027-01-02)

Sergeant D asked on 2027-01-02 in #dev-sat-mqtt (message [1588923683416703028](https://discord.com/channels/812969634638725140/1105556725714649128/1588923683416703028), 14:15 UTC = 15:15 local; register entry 735; verbatim text in `OTGW-field-data/_comms/sd_early_stop_1588923683416703028_verbatim.txt`) for an **Early Stop** checkbox in 2.2.0. When the next scheduled room setpoint is lower than the current room setpoint, SAT checks whether the last heating duty cycle occurred within the configured Early Stop period; if the condition is met, SAT skips the final heating cycle instead of firing it. Purpose: avoid unnecessary heat input before a scheduled temperature reduction, reducing thermal overshoot and improving overall heating efficiency.

**Answers (Sergeant D, 2027-01-02, register entries 736 and 737):**

- 15:29 local, Q-ES1, message [1588927278589546640](https://discord.com/channels/812969634638725140/1105556725714649128/1588927278589546640): "If the next schedule is lower than the current and flame is off for less than the time the next schedule change will occur then do not fire the cycle"
- 15:32 local, Q-ES1, message [1588927938680590390](https://discord.com/channels/812969634638725140/1105556725714649128/1588927938680590390): "The period is fixed and is the duty cycle. E.g 20 minutes if the 3x is selected or 15 minutes if the 4x option is selected"
- 15:49 local, Q-ES2, message [1588932328799993867](https://discord.com/channels/812969634638725140/1105556725714649128/1588932328799993867): "A" (option A as posted: the last 15 minutes before the switch point, 22:15 to 22:30 in the example with 4x, are the Early Stop window; inside it SAT fires no cycle when the next setpoint is lower and the flame is off; SAT stays off until 22:30).
- 16:16 local, Q-ES3, message [1588938922027786332](https://discord.com/channels/812969634638725140/1105556725714649128/1588938922027786332): "A" (option A as posted: inside the window only the CH heating flame counts; a hot-water burn is not a heating flame, so during DHW the heating flame is off and no heating cycle starts in the window; a very short heating ignition still counts as flame on while it burns).
- 16:23 local, Q-ES4, message [1588940700190249022](https://discord.com/channels/812969634638725140/1105556725714649128/1588940700190249022): "A" (option A as posted: the next change is the next scheduled switch point as planned, also during an open-window pause or a keep-until manual override; with the schedule off or held, or no point following within the week, there is no Early Stop window).
- 16:44 local, Q-ES5, message [1588946019402645605](https://discord.com/channels/812969634638725140/1105556725714649128/1588946019402645605): "C" (option C as posted: Early Stop works only in PWM mode; in continuous mode there is no cycle to skip, so SAT does nothing there when it holds the boiler on a calculated setpoint).
- 16:50 local, Q-ES6, message [1588947675384905824](https://discord.com/channels/812969634638725140/1105556725714649128/1588947675384905824): "B" (option B as posted: a cycle skipped by Early Stop counts as a no-heat cycle; after a skipped cycle the self-tune waits until the room has settled before tuning hours count, as after a stop).

Read from them:

- The Early Stop period is not a user setting. It is fixed and equal to the duty cycle: 15 minutes at 4x, 20 minutes at 3x. In our code that is the PWM period of a gas boiler: `satGetMaxCyclesPerHour()` returns 4 when `settings.sat.iCyclesPerHour >= 4`, else 3 (`SATcontrol.ino:519-527`); `satGetPwmPeriodSec()` returns `3600UL / satGetMaxCyclesPerHour()` (`SATcontrol.ino:550-559`, at `:558`), 900 s (15 min) or 1200 s (20 min). For a heat pump or hybrid the period is `iHpCycleSeconds` (1800, 2400, 3600 or 10800 s; hybrid 1800 or 2400, `SATcontrol.ino:551-557`) in PWM mode (Q-ES5, entry 740).
- Q-ES2 is answered with A: the Early Stop window is the last one duty cycle (15 or 20 minutes) before the next scheduled switch point. Inside that window, when the next scheduled room setpoint is lower than the current room setpoint and the flame is off, SAT fires no heating cycle; the skip holds until the switch point (22:20 stays off until 22:30). The threshold reading (B) and the literal off-duration < time-left reading (C) are rejected.
- Q-ES3 is answered with A: "flame is off" means the live CH heating flame (`satIsFlameOn() && !state.sat.bDhwActive`), not any boiler flame and not the cycle statistics; a DHW burn does not block the skip; a short CH ignition counts as flame on while it burns.
- Q-ES4 is answered with A: the window is counted back from the next scheduled switch point the scheduler will apply, also during an open-window pause (the point applies at closing, entry 733) and a keep-until override (ends at that point, entry 730); with the schedule off, held or no point following within the week there is no window. An override period end before the next switch point is not a change (our reading against option B).
- Q-ES5 is answered with C: the condition on the control mode is `state.sat.eControlMode == SAT_MODE_PWM`; in continuous mode Early Stop is inert. A running PWM ON phase is not cut short; only a new ON phase inside the window is not started. Because a heating run starts continuous and PWM begins only on a sustained overshoot or an OVERSHOOT end-of-cycle (ADR-305), Early Stop can only act once PWM is active. In PWM mode a heat pump or hybrid uses its `iHpCycleSeconds` period as the duty cycle (30 to 180 minutes); a gas boiler 15 or 20 minutes.
- Q-ES6 is answered with B: a skipped cycle starts the existing self-tune settling wait of TASK-3575 (ADR-412, entry 707): no tuning hours until the room is within 0.3 C of the target and at least 2 tuner hours passed, at most 4 (`SATcurveTune.h:89-95`, `satTuneSettling()` `SATcontrol.ino:7974-7990`); the constants and trigger semantics stay as they are (same rule, started by the skip), and the scheduled target change at the switch point still applies its normal 0.5 C rule. No flame means no cycle record (`SATcycles.ino:29`, `:1146`, `:1162-1174`).
- Our reading, not his words: evaluated when SAT would start a cycle; a cycle already burning when the window opens is not cut short; once its flame goes out inside the window, no next cycle starts until the switch point.

Where it sits in our code (lines at 2.2.0 dev, commit 2ca9524):

- The next scheduled room setpoint, the next switch point and the drop are new code of the weekly schedule (sections 4.1 and 4.2).
- SAT's heating cycles today: in continuous mode a burn from flame-on to flame-off, completed on the flame-off edge in `satCycleOnFlameChange()` (`SATcycles.ino:1073`, `:1146`). The off-time is `_cycle_flameOffStartMs` (variable `SATcycles.ino:142`, set at `:1146`); a flame with fewer than 3 one-second samples (`SAT_CYCLE_MIN_SAMPLES`, `SATcycles.ino:29`; frost-guard burns too) is dropped as a cycle (`SATcycles.ino:1162-1174`, only `_cycle_lastFlameOffMs` at `:1173`, variable `:164`, is remembered); recorded cycle end `state.sat.iLastCycleEndMs` (`SATtypes.h:241`, in `_cycleRecord()` `SATcycles.ino:852-862` at `:858`). In PWM mode an ON phase from `satPwmBeginOn()` to `satPwmEndOn()` (`SATcontrol.ino:1561`, `:1672`), with the duty cycle (`state.sat.fPwmDutyCycle`, `SATtypes.h:274`) and the period from `satGetPwmPeriodSec()` (`SATcontrol.ino:550-559`).
- Live boiler flame `satIsFlameOn()` (`SATcontrol.ino:3762-3766`, OT status bit 3; simulation via `bSimFlameOn`); hot water active `state.sat.bDhwActive` (`SATtypes.h:290`); a flame with the boiler DHW bit is a DHW flame, not a CH flame (`SATcontrol.ino:2142-2144`). The CH heating flame used by Early Stop is `satIsFlameOn() && !state.sat.bDhwActive` (`SATcontrol.ino:1600`, `:1649`, `:1807`); the cycle recorder's dropping of flames shorter than 3 samples (`SATcycles.ino:29`, `:1162-1174`) does not decide it.
- Mechanisms that must stay ahead of Early Stop: hot water stays free (ADR-380: SAT refuses outside heating commands, DHW is never blocked), the frost guard keeps acting while SAT asks for no heat (ADR-381), an open-window pause (section 4.3.1), and SAT switched off.

**Final rule set (Q-ES1..Q-ES6 answered, entries 736 to 741):**

1. **Checkbox and mode:** the Early Stop checkbox switches the rule on; it works only in PWM mode (`state.sat.eControlMode == SAT_MODE_PWM`). In continuous mode it does nothing: there is no cycle to skip (entry 740).
2. **Window:** the last one duty cycle before the next scheduled switch point: 15 minutes at 4x, 20 minutes at 3x for a gas boiler (duty cycle = `satGetPwmPeriodSec()`, `SATcontrol.ino:550-559`); in PWM a heat pump or hybrid uses its `iHpCycleSeconds` period (30 to 180 minutes). The period is not a user setting (entry 736).
3. **Trigger:** the next scheduled room setpoint is lower than the current room setpoint and the live CH heating flame is off (`satIsFlameOn() && !state.sat.bDhwActive`, `SATcontrol.ino:3762-3766` and `:1600`, `:1649`, `:1807`; a DHW burn is not a heating flame and does not block the skip; a very short CH ignition counts as flame on while it burns; the cycle statistics do not decide it, entry 738). SAT starts no new PWM ON phase inside the window and holds until the switch point; a running PWM ON phase is not cut short (entry 737).
4. **Next change:** the next scheduled switch point as planned, also during an open-window pause (the point applies at closing, entry 733) or a keep-until manual override (ends at that point, entry 730). With the schedule off or held, or no point following within the week, there is no window. An override period end before the next switch point is not a change (entry 739). Not in his answer: a timed override that runs past the next switch point. The target does not change at that point (section 4.2, rule 1), so our reading is that there is no window then. To confirm before step 8 of section 7.
5. **Self-tune:** a skipped cycle counts as a no-heat cycle and starts the existing settling wait of TASK-3575 (ADR-412, entry 707): no tuning hours until the room is within 0.3 C of the target and at least 2 tuner hours passed, at most 4 (`SATcurveTune.h:89-95`, `satTuneSettling()` `SATcontrol.ino:7974-7990`); the constants stay as they are and the target change at the switch point still applies its normal 0.5 C rule (entry 741).
6. **Guards that stay ahead:** hot water is free (ADR-380), the frost guard acts while SAT asks for no heat (ADR-381), an open-window pause (section 4.3.1), and SAT off.
7. **Consequence of ADR-305:** a heating run starts in continuous mode and PWM only begins on a sustained overshoot (flow at least setpoint + 3.0 C for 60 s) or an OVERSHOOT end-of-cycle, so Early Stop can only act once PWM is active.

**Policy readings decided by Robert (DM message 1588951899963527420, 2027-01-02 17:07 local, verbatim "Akkoord"):**
- Checkbox default: off; Early Stop ships off and users opt in (no change for existing installations).
- Next setpoint equal to the current one: not lower, so no Early Stop window.
- Presets and own temperatures: a point yields one target, so the comparison works the same for both.
- Room measured already below the new setpoint: the trigger compares the next scheduled room setpoint with the current room setpoint (both targets); the PID handles a satisfied room normally.
- No point following within the week: no window.

## 5. Not in the first version

- Morning preheat: TASK-2002. The scheduler does supply what it needs: time and target of the next point.
- Holiday period with start and end, hot-water program, several week programs, separate programs per zone. Holiday is the most useful next step.
- The timed manual override is no longer outside this design: TASK-3510 is the same subject as the checkbox and period of Sergeant D (entries 730 and 732); align its scope and milestone with the coordinator.

## 6. Decisions needed

| # | Question | Options | Advice / decision |
|---|---|---|---|
| 1 | What does a point hold? | A: preset only. B: preset or own temperature | **Decided 2027-01-02, Sergeant D entry 729: B.** A point holds Comfort, Eco, Sleep, Home, Away or its own temperature (5 to 30 C); a point with its own temperature does not follow a preset change. Activity is excluded (our advice, because it is the window-pause preset) |
| 2 | How long does a manual change last? | Checkbox "Keep manual override until next schedule change"; otherwise slider "Manual override period" | **Decided 2027-01-02, Sergeant D entries 730 and 732 (Q-WS2b answer C):** checked = until the next switch point; unchecked = 15 minutes to 12 hours in steps of 15 minutes, 0 hours not possible. Open: default state, reboot survival, schedule off, REST/MQTT fields (entry 732); Hold button and TASK-3510 alignment |
| 3 | What does a point do during an open-window pause? | A: change only the target that returns at closing. B: end the pause | **Decided 2027-01-02, Sergeant D entry 733: A.** The pause stays; at closing SAT uses the new switch point's temperature |
| 4 | What should the self-tune do after a scheduled change in a slow house? | A: keep the limit of 4 hours and accept a curve that is too steep. B: learn only after the room has been steady (within 0.1 C for 2 hours). C: another approach | Still open. Cause found on 2027-01-01 ([sim-2001](sim-2001/README.md), "Fix study"): the signal is almost only the PID P term, so a room that is still moving reads as a curve error. A rule that skips hours while the room moves stops the drift (1 of 16 cases against 9) but leaves too few hours to learn with a busy schedule. The options now put to him are in the [questions draft](research/2027-01-01-weekly-schedule-questions-draft.md), question 4; our advice there is the room-moving rule plus a message to the user. Robert decided on 2027-01-01 that this is solved before the schedule ships, in 2.2.0 |
| 5 | Early Stop: how does the period work and what does skipping do? | open; see section 4.6 | **Proposed by Sergeant D on 2027-01-02 (entry 735). Q-ES1 answered (entry 736): period fixed = duty cycle, 15 minutes at 4x, 20 minutes at 3x. Q-ES2 answered with A (entry 737): the last 15/20 minutes before the next scheduled switch point are the Early Stop window; inside it no cycle when the next setpoint is lower and the flame is off, until the switch point. Q-ES3 answered with A (entry 738): only the live CH heating flame counts, a DHW burn is not a heating flame. Q-ES4 answered with A (entry 739): the window runs back from the next scheduled switch point as planned, also during an open-window pause or a keep-until override; no window with the schedule off, held or no next point. Q-ES5 answered with C (entry 740): only PWM mode; continuous mode does nothing. Q-ES6 answered with B (entry 741): a skipped cycle is a no-heat cycle and starts the self-tune settle wait like after a stop. All six questions answered; the five policy readings are decided by Robert (entry 742) and listed in section 4.6** |

## 7. Build order

Each step ends in a checkable state.

1. Point calculation as a pure function with host tests: week boundary, empty days, both clock changes (including the autumn night with points at 22:30 and 02:30, where the clock-based rule applies each point once), restart, clock jump.
2. Storage and REST, with tests for invalid input; the files in the survive lists of section 4.4.
3. Connection to the target path, with tests for window (a switch point during the pause and the temperature after closing), manual change (checkbox and period), hold, SAT off and no time. For the period: a point passes while it runs (not applied), it ends without a point in between (the schedule comes back), it ends after a point (the new point applies), and it ends during an open-window pause.
4. Self-tune: the chosen rule through this simulation (first run done, [sim-2001](sim-2001/README.md)) and the 120-day cases of ADR-412.
5. MQTT and Home Assistant discovery.
6. Web UI and translations.
7. Bench run by the bench-tester, API docs and manual. An ADR for the new API contract comes before step 2.
8. Early Stop (section 4.6), after the schedule and manual override work: the answered rules, trigger and skip logic with host tests (among them a timed override that runs past the switch point), and an ADR for the new setting and interface.

## Sources

1. [Remeha eTwist user manual](https://www.feenstra.com/assets/Handleidingen/Thermostaat/Remeha-eTwist-gebruikershandleiding.pdf), sections 2.2 to 2.4
2. [Plugwise Anna manual](https://cdn.eneco.be/downloads/nl/general/anna/annahandleiding.pdf), chapters Schema and Presets
3. [tado: Smart Schedule](https://support.tado.com/en/articles/3387209)
4. [tado: manual control](https://support.tado.com/en/articles/3405566); Early Start comes from search results on the tado help centre, its own page was not read
5. [Honeywell Home T10: Scheduling](https://docs.honeywellhome.com/t10-t10plus-pro-product-data/Scheduling.htm)
6. [evohome user guide](https://evohome.resideo.com/app/uploads/2025/07/evohome_Userguide_EN.pdf)
7. [Google Nest: temperature schedules](https://support.google.com/googlenest/answer/10185085?hl=en)
8. [Google Nest: Early-On](https://support.google.com/googlenest/answer/9246532?hl=en)
9. [Home Assistant: Schedule](https://www.home-assistant.io/integrations/schedule)
10. [scheduler-card](https://github.com/nielsfaber/scheduler-card)
