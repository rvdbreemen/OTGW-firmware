---
id: "ADR-310"
title: "SAT exposes a read-only 7-day curve advice: one weighted daily mean per local day, median over the last 7 days, in its own small file"
status: "Superseded"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: "ADR-352"
related:
  - "ADR-319"
  - "ADR-340"
  - "ADR-352"
topics:
  - "sat"
  - "heating-curve-self-tune"
  - "curve-advice"
aliases:
  - "7-day median"
  - "implied coefficient"
  - "curve advisor"
  - "TASK-3163"
components:
  - "SAT heating curve self-tune"
symbols:
  - "satTuneCloseHour"
  - "satTuneFormat"
  - "satTuneParse"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-310 SAT exposes a read-only 7-day curve advice: one weighted daily mean per local day, median over the last 7 days, in its own small file

## Status

Superseded by ADR-352, 2026-12-18.

## Status History

```yaml
status_history:
  - date: 2026-11-28
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal for TASK-3163. Robert: 'Go' (#dev-sat-mqtt 1576323915670757437, register entry 548) and 'When are you building in the 7 day median function. Like SAT 5.1.0? Keep the memory to absolute minimum.' (1576355736194388069, relayed by the coordinator, not read back). Sergeant D entry 552."
    changed_via: adr-kit
  - date: 2026-11-28
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Revised to the implementation of otgw-poc-dev (b973c75b0): absolute implied coefficient per hour, own file /sat_advice7d.json, field days_with_data, flat MQTT topics without an HA entity for now. Decided by otgw-architect after review; still Proposed."
    changed_via: adr-kit
  - date: 2026-11-29
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "otgw-dev's review of b973c75b0 (relayed by the coordinator 02:41, not seen by otgw-architect): /sat_advice7d.json was missing from KEEP_LIST, the ring read in satAdviceFillProgress was unguarded, the 448 B buffer had no ADR-090 guard. Decision 5 now puts the file in KEEP_LIST (reverses the first revision); new decision 6 sets loop-task-only access and the buffer guard. Still Proposed."
    changed_via: adr-kit
  - date: 2026-11-29
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Amendment draft, decision 9 (TASK-3173): Robert 08:24 asks for the 5.1.0 advisor method on MQTT and in the log; Robert chose B2 (DM 1576502415773933589, relayed by the coordinator): samples kept across coefficient changes, 3 h settle after each change, a stated deviation from 5.1.0. Robert 10:15 (relayed): rename coeff/days_with_data to estimated/sample_days without aliases, a breaking change against beta.504. Not built; still Proposed."
    changed_via: adr-kit
  - date: 2026-12-03
    status: Accepted
    changed_by: "Robert van den Breemen (interactive, otgw-architect session 2026-12-03 18:59), recorded by Agent: Claude (otgw-architect)"
    reason: Accepted by Robert in an interactive question in the otgw-architect session, 2026-12-03 18:59
    changed_via: adr-kit lifecycle
  - date: 2026-12-18
    status: Superseded
    changed_by: Claude (otgw-architect)
    reason: Superseded by ADR-352, accepted by Robert 2026-12-18 (interactive, relayed)
    changed_via: adr-kit lifecycle
```

## Context

Terms: SAT (Smart Autotune Thermostat), PID (proportional-integral-derivative controller, the part of SAT that corrects the curve), RAM (random-access memory), MQTT (Message Queuing Telemetry Transport), PWM (pulse-width modulation), OTA (over-the-air update).

Terms:
- SAT: Smart Autotune Thermostat.
- Self-tune: our tuner, which changes the heating curve coefficient by itself (ADR-205, ADR-228, ADR-260).
- Signal: what the PID adds on top of the curve.
- Shape: the curve before scaling, `4 x (target - 20) + 0.03 x (outside - 20)^2 - 0.4 x (outside - 20)` (`SATcontrol.ino:984-995`; Alex Wijn's SAT 5.1.0 `heating_curve.py:70-72`).

Alex's SAT 5.1.0 (tag `9c2fad9`) has a read-only curve advisor (`heating_curve.py:125` onward).
- It turns each 60 s correction into a coefficient change, `4 x correction / shape` (`:95-97`), and takes samples only at shape >= 4 (`:27`).
- It takes a weighted median per local day (`:341-366`), then a median over the days of a 7-day window (`:20`, `:266-298`).
- It shows a suggestion in a sensor; it never changes the coefficient.
- It keeps every sample for 7 days, which does not fit our RAM and flash budget (`OTGW-field-data/_comms/curve_advisor_compare_2026-11-28.md`).

Decisions this rests on:
- **Entry 548 (Robert):** "Go" for a read-only implied coefficient after the beta.
- **Robert, 1576355736194388069:** the 7-day median like SAT 5.1.0, with the memory kept to an absolute minimum (relayed by the coordinator).
- **Entry 552 (Sergeant D, Q-3106c = B):** a 7-day store of daily values is fine; the 12 counted hours of the self-tune are not changed.

## Decision

The self-tune computes, next to its own decision and without feeding it, a read-only "7-day curve advice". It is the coefficient that would absorb the median correction of the last 7 local days. It stores one small block per day.

1. **Per counted hour.** When the tuner closes a counted hour (`satTuneCloseHour`, ADR-234), and the hour's mean shape is at least 4, it adds `w x implied` to the current day. Here `implied = coefficient + 4 x hour mean signal / hour mean shape` (5.1.0 `heating_curve.py:95-97`), stored as an absolute coefficient, and the weight `w` is the hour mean shape. A not-counted hour adds nothing, and neither does an hour while SAT runs in simulation (`satAdviceNoteHour`, `SATcontrol.ino:7473` at `a6fb2f6b0`), so simulated data never reaches the store. The shape per tick is kept beside the signal, from a copy of the curve formula (`satCurveShape`).
   - Why absolute, not a delta: the tuner may change the coefficient every 12 counted hours. A delta relative to the current coefficient would have to reset the days at each step, so 2 days of data would seldom exist. While the coefficient is constant, both forms are equal.
2. **Per local day.** One slot: `sum(w x implied)` (float), `sum(w)` (float), `count` (u16). That is 10 B, 12 B aligned. There are 7 slots, about 84 B of RAM. The day is the local date from a valid NTP (network time protocol) time. Without a valid time, the day does not roll over and the advice reports `no_date`.
3. **Over the days.**
   - A day with data gives its weighted mean `sum(w x implied) / sum(w)`.
   - The advice is the median of those daily means over the last 7 days, as 5.1.0 does over its days (`heating_curve.py:266-298`).
   - It needs at least 2 days with data; otherwise the state is `insufficient` (5.1.0 `:23`).
   - Output: the median, clamped to 0.1..5.0 (the setting range), plus the number of days with data.
4. **Deviation from 5.1.0, on purpose.** Within a day we take the weighted mean, not the weighted median (5.1.0 `:351`). An exact median needs every sample; we keep a fixed 12 B per day. The robustness against one odd day stays, because the median is over the days.
5. **Persistence.** The 7 slots and the current day go into their own file, `/sat_advice7d.json` (version 1, about 320 B). It is written when the local day changes, and otherwise at most every 6 hours, so a reboot loses at most 6 hours of the current day.
   - Why its own file: `/sat_tune.json` is at its 1 KB budget with 12 full blocks, and sits in the filesystem-OTA keep list with that size.
   - **The advice file is in the filesystem-OTA keep list** (`KEEP_LIST`, `OTGW-ModUpdateServer-esp32.h:974-985` at origin/dev `5b97013ea`), with its file buffer `SAT_CA_FILE_BUF` (448 B) as its maximum. Like `/sat_tune.json`, nothing writes it back from RAM after the remount, so only the keep-list copy carries it over (`:956-962`, `:973`).
   - Why: every filesystem update (each beta ships one) would otherwise wipe the 7 days. At least 2 days are needed before an advice exists, so a unit that gets a filesystem update every few days would seldom show one. That is a defect, not a trade-off. otgw-dev found it in the review of `b973c75b0`. This reverses the first revision of this decision.
   - Budget: the maxima on origin/dev add up to 12172 B against `KEEP_TOTAL_MAX` 12288 B (`:985-989`), so 116 B are left. The 448 B entry needs the total raised to at least 12620 B. The `static_assert` at `:993-994` checks the sum at compile time. The heap cost comes only while a file is copied, and each copy is made only while the largest free block stays above the reserve (`:987-988`).
6. **Task and buffer rules.**
   - The 7 slots (`_sat_adv`) and the file buffer are read and written on the loop task only: the tuner hour close, the day roll, the file write and `satAdviceFillProgress`. In `b973c75b0`, the last runs inside `satCurveTuneGetProgress`, which `satControlLoop()` calls (`SATcontrol.ino:8027`).
   - REST and MQTT never read the slots. They read the copy in `state.sat.tuneProgress` (`SATcurveTune.h:135`; REST `SATcontrol.ino:5000-5001`), as the rest of the tuner state does since TASK-1881.
   - The shared 448 B file buffer has a re-entrancy guard per ADR-090. A second user never writes into it while it is held.
   - The keep-list copy is not one of these users. It runs on the AsyncTCP task, but it reads the file from LittleFS into its own heap copy (`OTGW-ModUpdateServer-esp32.h:963-966`, `:1002`), not from `_sat_adv`.
7. **Exposure, read-only and additive.**
   - REST: `curve_tune.advice_7d` with `state` (`ok`, `insufficient`, `no_date`), `days_with_data` (0..7) and `coeff` (null unless `ok`). The name `days` is avoided: a test forbids that field name elsewhere.
   - MQTT: flat topics `sat/curve_tune/advice_7d/state`, `.../days_with_data` and `.../coeff`, published on change, like the other `sat/curve_tune` topics (ADR-101).
   - No Home Assistant discovery entity in this step, as for the other curve_tune topics. A later entity is an additive change.
   - No new setting. No existing topic, field or setting changes.
8. **No behaviour change.** The tuner's decision is unchanged: the step, the 12-counted-hour window, the band and the phases (ADR-260, ADR-228, entry 552). The advice is never an input to the tuner.
9. **Amendment draft (TASK-3173, not built; it replaces the method of decisions 1, 3, 4 and 7 when built).**
   - Order: Robert, 2026-11-29 08:24, relayed by the coordinator: "the same approach as 5.1.0", published on MQTT, with the advice decided the same way and the output in the logging. This changes register entry 548; BlueFlame records the new entry before code.
   - Reference: Alex's SAT 5.1.0, tag `9c2fad9`.
   - **Samples.** One sample per minute at most (`heating_curve.py:21`, `:179`), only when the 5.1.0 conditions hold (`demand_control.py:734-767`):
     - heating on, valves open, no solar gain, no hot water;
     - a driving room: request above the cold floor, a burn within a PWM period, request within 0.5 of the PID output;
     - sun below 0 degrees;
     - room error at most 0.2, steady for 30 minutes with a range of at most 0.4 and a median error of at most 0.2;
     - target unchanged for 30 minutes;
     - shape at least 4.
   - **Correction** = unclamped PID output (curve + P + I + D, rounded to 0.1, `pid.py:152-157`) minus the curve value.
   - **Per day:** the shape-weighted median of the implied coefficient. A day counts with at least 60 samples.
   - **Over the days:** the median over the qualifying days; at least 2 days and 180 samples, else `insufficient_samples` (`heating_curve.py:23-26`, `:266-298`).
   - **Advice:**
     - recommendation increase, decrease or hold at +-0.2 (`:34`, `:370-378`);
     - confidence low, medium or high (`:24`, `:33`, `:37`, `:380-388`);
     - suggested step limited to max(0.5, 0.5 x coefficient) (`:35-36`, `:390-398`);
     - median correction (`:315-319`).
   - **Coefficient changes (Robert: B2, DM 1576502415773933589, 2026-11-29, relayed by the coordinator: "B2, het risico is duidelijk dat accepteren").**
     - Samples store the implied coefficient as an absolute value (as decision 1), so they stay valid across a coefficient change.
     - After any coefficient change, the self-tune's own or a manual one, no samples are taken for 3 hours (`RECOMMENDATION_COEFFICIENT_SETTLE_SECONDS`, `heating_curve.py:22`, `:189`). Stored samples are kept.
     - **This deviates from 5.1.0.** There a coefficient change reloads the integration (`__init__.py:64`, `:122-124`), and the new advisor keeps none of the stored samples (`heating_curve.py:160-163`).
   - **Storage, approximations A1-A9** (`OTGW-field-data/_comms/curve_advisor_5x_port_design_2026-11-29.md`):
     - today's two histograms in RAM (implied coefficient 0.05 wide, correction 0.2 C wide);
     - 7 closed-day aggregates;
     - a 30-minute error ring;
     - about 536 B of RAM in total. The file stays within the 448 B entry of decision 5.
   - **Exposure:** MQTT `sat/curve_tune/advice_7d/{state, confidence, estimated, suggested, median_correction, sample_count, sample_days, daily/0..6}` and the same fields in REST. `coeff` and `days_with_data` (decision 7) are renamed to `estimated` and `sample_days`, in MQTT and in REST `curve_tune.advice_7d`, with no aliases. Still no HA entity.
     - **Breaking change (Robert, CLI 2026-11-29 10:15, relayed by the coordinator: "Direct hernoemen"; the coordinator had advised aliases).** beta.504 was published with `sat/curve_tune/advice_7d/coeff` and `.../days_with_data`. Anyone who uses those topics or REST fields (for example in a Home Assistant automation) loses them. The value also changes meaning: `coeff` was the median of the daily weighted MEANS; `estimated` is the median of the daily shape-weighted MEDIANS (5.1.0 method: per day `weighted_median` at `heating_curve.py:341-356`, then the median over the days at `:276`). Register: entry 568 records the rename as Robert's decision; entry 569 records the meaning change and the BREAKING line as otgw-architect's design detail, not as his decision.
     - The release notes of the build that ships this carry a BREAKING line in plain words: the old and the new topic and field names, and the change in meaning of the value.
   - **Logging:** telnet lines SATADVS (sample), SATADVD (day), SATADVE (evaluation) and SATADVX (hourly reject counts), rate-limited, parsed by `scripts/sat_log_to_csv.py`.
   - **Not changed:** decisions 2 (the slot becomes the day aggregate), 5, 6 and 8.

## Decision Contract

### Must

- Add to a day only counted hours with a mean shape of at least 4.
- Roll the day over only on a valid local date.
- Take the median over the days with data in the last 7 days, and give no advice below 2 days.
- Keep the 7-day data within about 100 B of RAM, and its file buffers small. Write the file on a day change and otherwise at most every 6 hours.
- Keep `/sat_advice7d.json` in `KEEP_LIST` with a maximum equal to its file buffer, inside `KEEP_TOTAL_MAX`.
- Touch the 7 slots and the file buffer on the loop task only; REST and MQTT read the `state.sat` copy.
- Guard the shared file buffer per ADR-090.
- Keep the tuner's decisions identical. A replay of a recorded run (indigo_light, the replay tools of `OTGW-field-data/_replay_tools`) gives the same decisions with and without the advice.

### Must Not

- Use the advice as an input to the tuner, or change the coefficient from it.
- Store per-sample data.
- Use the String class in the tuner or its publishers (ADR-180), or ArduinoJson (ADR-146).

### Exceptions

- None.

### Verification

Host tests on the pure tuner block, red on the code without the advice and green with it:
- delta = 4 x mean / shape;
- no contribution at shape < 4;
- the weighted daily mean;
- the median over 7 days, and `insufficient` below 2 days;
- `no_date` without a valid time;
- a file round trip at the limits, and an old-version file that keeps its window;
- the keep list holds `/sat_advice7d.json` with the buffer size, and the sum stays within `KEEP_TOTAL_MAX` (the existing `static_assert` fails the build otherwise);
- the buffer guard: a second user while it is held is refused, on a mutant without the guard the test goes red.

Also:
- the replay test: identical tuner decisions;
- otgw-bench-tester: the REST field and the MQTT topics appear; a reboot keeps the 7-day block; after a filesystem OTA `/sat_advice7d.json` still exists if it existed before.
- A short bench cannot show `days_with_data` above 0: that needs data across a local day boundary. The proof that a filesystem OTA keeps the 7 days is the host test of the keep list above; the bench only confirms that the file survives.

## Alternatives Considered

- **Port the 5.1.0 advisor as written.** Rejected: up to about 10,000 samples for 7 days (estimate), against "memory to absolute minimum".
- **A weighted median per day from a small histogram of deltas** (about 64 B a day). Not chosen for now: closer to 5.1.0, but five times the memory and a binning choice that needs its own evidence. It can replace decision 4 later.
- **Use the 7-day median for the tuner's decision.** Rejected: entry 552 keeps the 12 counted hours. A deciding median is a Sergeant D question.
- **Do nothing.** Rejected: Robert asked for it (entry 548, 1576355736194388069).

## Consequences

**Positive:**

- Users see the weather-scaled curve error that 5.1.0 shows, at about 84 B of RAM and one small write a day.
- It gives evidence for a later question to Sergeant D about weather scaling, without changing behaviour now.

**Negative:**

- The advice is less robust than 5.1.0's within a day (mean, not median). Mitigation: the median over days; this ADR states the deviation.
- It needs NTP. A unit without valid time shows `no_date`.
- The file format version changes. Mitigation: an old file keeps its window, and only the new block starts empty.
- Two coefficient numbers are on screen: the tuner's and the advice. Mitigation: the advice is labelled read-only.
- The keep list grows by 448 B, and `KEEP_TOTAL_MAX` rises with it. Mitigation: the copy is heap only during a filesystem update, and only while the largest free block keeps its reserve; otherwise that file alone is skipped (`OTGW-ModUpdateServer-esp32.h:963-966`).
- A reader on another task cannot read the slots directly. Mitigation: none needed; the `state.sat` copy already serves REST and MQTT.

## Open Questions

- [x] Robert: acceptance of this ADR. — **Answered 2026-12-03 by Robert van den Breemen (interactive, otgw-architect session 2026-12-03 18:59), recorded by Agent: Claude (otgw-architect):** Accepted (Robert, interactive 2026-12-03)
- [x] Whether the web UI shows the value, or only REST and MQTT (TASK-3163 AC3 lists the docs only). — **Answered 2026-12-03 by Robert van den Breemen (interactive, otgw-architect session 2026-12-03 18:59), recorded by Agent: Claude (otgw-architect):** REST and MQTT only, as built in beta.504; a web UI view may become its own task later (Robert, interactive 2026-12-03: 'Accepteren, alleen REST+MQTT')

## Related Decisions

- **ADR-205, ADR-228, ADR-234, ADR-260:** the tuner. Unchanged; this ADR reads its counted hours.
- **ADR-180, ADR-146:** coding constraints.
- **ADR-090:** the re-entrancy guard for the shared file buffer (decision 6).
- **ADR-292:** Alex's SAT 5.1.0 is the reference (rank 4); the deviation in decision 4 is stated.

## References

- TASK-3163; TASK-3173 (decision 9, amendment draft).
- 5.1.0 `9c2fad9`: `demand_control.py:734-767`, `heating_curve.py:21-37`, `:160-163`, `:189`, `:315-319`, `:370-398`, `pid.py:152-157`, `__init__.py:64`, `:122-124`.
- 5.1.0 `custom_components/sat/heating_curve.py:20-27`, `:95-97`, `:125`, `:266-298`, `:341-366` at `9c2fad9`.
- `SATcontrol.ino:984-995`, `:6833-6870`, `:7199`, `:7201` at origin/dev `d20abbbe7`.
- `OTGW-ModUpdateServer-esp32.h:956-994` at origin/dev `5b97013ea` (keep list and budget).
- `SATcontrol.ino:5000-5001`, `:7403-7413`, `:7482-7490`, `:8027` and `SATcurveTune.h:135` at `b973c75b0` (who reads the advice, on which task).
- `OTGW-field-data/_comms/curve_advisor_compare_2026-11-28.md` and `seven_day_store_2026-11-28.md`.
- Register entries 548 and 552.
