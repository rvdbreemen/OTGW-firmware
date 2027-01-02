# SAT weekly schedule: market research and design proposal (2027-01-01)

**Status: proposal for TASK-2001, nothing decided, no firmware code written.** SAT behaviour is decided by Sergeant D, scope by Robert. Numbers such as "entry 308" refer to the private SAT decision register. Firmware references were opened at commit 2ca9524 (2.1.0-beta.2).

## 1. Summary

- Common practice is a 7-day program of switch points: a start time plus a temperature or a named preset, valid until the next point.
- A manual change normally lasts until the next switch point. eTwist, Anna, tado and Honeywell T10 all offer this; evohome asks for an end time. Most also have a longer or permanent hold.
- Proposal: 7 days, at most 8 switch points per day, steps of 15 minutes, each point a SAT preset or its own temperature, copy a day to other days, and hold until the next point by default.
- SAT already has six presets and a target path. The schedule is a new caller of that path; the control loop does not change.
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
5. **Presets and temperatures both occur.** With presets, a change of "Comfort" changes the whole week.
6. **Holiday must be separate from the schedule.** On Anna the holiday preset ends at the next point unless the user switches the schedule off; the manual has to warn for that [2]. eTwist has a separate holiday period with a start and an end.

## 3. What SAT has today

- Six presets with configurable temperatures (`SATtypes.h:55-59`, `:608-613`).
- `satHandlePreset()` and `satHandleTargetTemp()` set the target for the web UI, REST and MQTT (`SATcontrol.ino:2505`, `:4506`). A target equal to a preset value selects that preset.
- The active preset survives a restart in `/sat/sat_preset.json` (`SATcontrol.ino:2432`; entry 308).
- Local time with daylight saving through AceTime, loop task only (`satLocalClock()`, `SATcontrol.ino:7611`), and `isNTPtimeSet()` (`networkStuff.ino:2518`).
- No schedule and no expiry of a manual target. The latter is TASK-3510.

## 4. Proposal

### 4.1 Model

- 7 days, 0 to 8 points per day. A point is a local time in minutes plus a preset or a temperature (5 to 30 C).
- Before the first point of a day, the last point of an earlier day applies, across the week boundary too. An empty day is therefore valid. A schedule without any point does nothing.
- The switch is off by default. The editor starts with an example: workdays 06:30 Comfort, 08:30 Eco, 17:00 Comfort, 22:30 Sleep; weekend 08:00 Comfort, 23:00 Sleep.

### 4.2 Switching

Each minute the scheduler determines which point is in force and gives it an id (local day number x 1440 + minute). **It applies a point only when its id differs from the last applied id.** That single rule gives:

| Situation | Result |
|---|---|
| Manual change by web UI, MQTT, Home Assistant or thermostat | Stays until the next point, with no hook in those paths |
| Restart within the same point | The stored id is equal: a manual change survives |
| Power cut across a point | The id differs: the right point is applied as soon as the clock is set |
| No valid time | Nothing switches, the last target stays, the web UI says so |
| Schedule saved, switched on, or "Resume schedule" | The stored id is cleared, so the current point applies at once |
| Clock back in autumn | An id less than 2 hours older than the last one is ignored, so nothing switches twice |

"Hold" is a flag that stops switching until the user resumes. The timed hold stays in TASK-3510.

The scheduler runs only while SAT is enabled, on the loop task. It is called from `doTaskMinuteChanged()` and does not call `minuteChanged()` itself (ADR-086).

### 4.3 Existing mechanisms it must respect

1. **Open window.** `satHandlePreset()` with any preset other than Activity ends the window pause (`SATcontrol.ino:2519-2528`), which is right for a user's choice (entry 223). A schedule that calls it blindly would start heating with the window open at 06:30. Proposal: during a window pause the scheduler only replaces the values that are restored at closing (`fPreWindowTarget`, `iPreWindowPreset`).
2. **Curve self-tune.** After a target change of 0.5 C or more, hours do not count until the room has settled: at least 2, at most 4 tuner hours (`SATcurveTune.h:89-92`, ADR-412, entry 707). Four changes a day cost 8 to 16 of the 24 hours. Measured in simulation ([sim-2001](sim-2001/README.md)): in a fast and a normal house the curve stays good and learning is slower; in a slow house (time constant 100 h) a day schedule makes a good curve too steep (0.8 to 1.4 or 1.6 in 42 days). No waiting rule we tried solves this without stopping the learning.
3. **PID reset.** A target change resets the control state, as for a manual change today. No new rule.
4. **Thermostat with its own program.** With Follow thermostat on, its changes reach SAT as manual changes (entry 25), so two programs compete. The web UI advises setting the thermostat to a fixed temperature. With Push setpoint on, the scheduled target goes to the thermostat as any other target does.
5. **Home Assistant automations** that set the target count as manual changes. Use one of the two schedules, not both.

### 4.4 Storage and interfaces

- `/sat/sat_schedule.json` for the program and a small state file for the last id and the hold flag, written only on change. About 170 bytes of RAM for the points. Flash cost is unknown until the first build.
- The JSON scanner for input is flat (ADR-146), so each day is one string: `{"mon":"06:30=comfort;08:30=eco;17:00=20.5", ...}`. A full week fits in the 2560 byte request limit (`webServerCompat.h:94`). An invalid point rejects the whole request with its day and position; the old program stays.
- REST: `GET` and `PUT /api/v2/sat/schedule`, `POST /api/v2/sat/schedule/mode` with `auto`, `hold` or `off`.
- MQTT: command and state for the mode, plus state topics for the next switch time and next target, through the ADR-111 helpers, with Home Assistant discovery. Editing the program over MQTT is not in the first version.
- The flash scripts name `sat_preset.json` explicitly (`flash_otgw.sh`, `flash_otgw.bat`), so check there that the new files survive a filesystem write.

### 4.5 Web UI

- SAT page: one line with the state, for example "Schedule: Comfort until 22:30, then Sleep", or "Manual until 22:30" with **Resume** and **Hold**.
- Editor: seven day bars coloured by preset; tapping a day opens its list of points. Buttons: add, delete, copy to workdays, weekend or all days.
- All texts in every language pack.

## 5. Not in the first version

- Morning preheat: TASK-2002. The scheduler does supply what it needs: time and target of the next point.
- Timed hold: TASK-3510.
- Holiday period with start and end, hot-water program, several week programs, separate programs per zone. Holiday is the most useful next step.

## 6. Decisions needed

| # | Question | Options | Advice |
|---|---|---|---|
| 1 | What does a point hold? | A: preset only. B: preset or own temperature | B: both forms are common, and the extra cost is small |
| 2 | How long does a manual change last? | A: until the next point, with Hold as a choice. B: until the user resumes | A: matches eTwist, Anna and the standard options of tado and Honeywell |
| 3 | What does a point do during an open-window pause? | A: change only the target that returns at closing. B: end the pause | A: B heats with the window open |
| 4 | What should the self-tune do after a scheduled change in a slow house? | A: keep the limit of 4 hours and accept a curve that is too steep. B: learn only after the room has been steady (within 0.1 C for 2 hours). C: another approach | None yet: six waiting rules were tried and none passes both simulations ([sim-2001](sim-2001/README.md)). B is safer than A. Robert decided on 2027-01-01 that this is solved before the schedule ships, in 2.2.0 |

## 7. Build order

Each step ends in a checkable state.

1. Point calculation as a pure function with host tests: week boundary, empty days, both clock changes, restart, clock jump.
2. Storage and REST, with tests for invalid input.
3. Connection to the target path, with tests for window, manual change, hold, SAT off and no time.
4. Self-tune: the chosen rule through this simulation (first run done, [sim-2001](sim-2001/README.md)) and the 120-day cases of ADR-412.
5. MQTT and Home Assistant discovery.
6. Web UI and translations.
7. Bench run by the bench-tester, API docs and manual. An ADR for the new API contract comes before step 2.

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
