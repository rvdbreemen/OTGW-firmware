---
id: "ADR-310"
title: "SAT exposes a read-only 7-day curve advice: one weighted daily mean per local day, median over the last 7 days, kept in the self-tune file"
status: "Proposed"
date: "2026-11-28"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
format: "canonical"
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
---

<!-- markdownlint-disable MD025 -->

# ADR-310 SAT exposes a read-only 7-day curve advice: one weighted daily mean per local day, median over the last 7 days, kept in the self-tune file

## Status

Proposed, 2026-11-28. Guideline-level (ADR-080): checked by host tests of the pure tuner block (to be written with the code, TASK-3163).

## Status History

```yaml
status_history:
  - date: 2026-11-28
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal for TASK-3163. Robert: 'Go' (#dev-sat-mqtt 1576323915670757437, register entry 548) and 'When are you building in the 7 day median function. Like SAT 5.1.0? Keep the memory to absolute minimum.' (1576355736194388069, relayed by the coordinator, not read back). Sergeant D entry 552."
    changed_via: adr-kit
```

## Context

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

1. **Per counted hour.** When the tuner closes a counted hour (`satTuneCloseHour`, ADR-234), and the hour's mean shape is at least 4, it adds `w x delta` to the current day, with `delta = 4 x hour mean signal / hour mean shape` and the weight `w` = the hour mean shape. A not-counted hour adds nothing. The shape per tick is kept beside the signal, from the same curve computation.
2. **Per local day.** One slot: `sum(w x delta)` (float), `sum(w)` (float), `count` (u16). That is 10 B, 12 B aligned. There are 7 slots, about 84 B of RAM. The day is the local date from a valid NTP (network time protocol) time. Without a valid time, the day does not roll over and the advice reports `no_date`.
3. **Over the days.**
   - A day with data gives its weighted mean `sum(w x delta) / sum(w)`.
   - The advice is the median of those daily means over the last 7 days, as 5.1.0 does over its days (`heating_curve.py:266-298`).
   - It needs at least 2 days with data; otherwise the state is `insufficient` (5.1.0 `:23`).
   - Output: `coefficient + median delta`, clamped to 0.1..5.0 (the setting range), plus the number of days used.
4. **Deviation from 5.1.0, on purpose.** Within a day we take the weighted mean, not the weighted median (5.1.0 `:351`). An exact median needs every sample; we keep a fixed 12 B per day. The robustness against one odd day stays, because the median is over the days.
5. **Persistence.** The 7 slots and the current day's date go into `/sat_tune.json` with the window of ADR-260, with the file version raised by one. The block is written once a day, at the day rollover, next to the existing per-hour write (`SATcontrol.ino:7199`, `:7201`). A file of the older version keeps its window and starts the 7-day block empty.
6. **Exposure, read-only and additive.**
   - The REST field `sat.curve_advice_7d`: `coeff` (number or null), `days` (0..7), `state` (`ok`, `insufficient`, `no_date`).
   - One MQTT topic, `sat/curve_advice_7d`, published on change, with one Home Assistant sensor in discovery.
   - No new setting. No existing topic, field or setting changes.
7. **No behaviour change.** The tuner's decision is unchanged: the step, the 12-counted-hour window, the band and the phases (ADR-260, ADR-228, entry 552). The advice is never an input to the tuner.

## Decision Contract

### Must

- Add to a day only counted hours with a mean shape of at least 4.
- Roll the day over only on a valid local date.
- Take the median over the days with data in the last 7 days, and give no advice below 2 days.
- Keep the 7-day state within about 100 B of RAM, and write the file at most once a day for this block.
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
- a file round trip at the limits, and an old-version file that keeps its window.

Also:
- the replay test: identical tuner decisions;
- otgw-bench-tester: the REST field and the MQTT/HA sensor appear; a reboot keeps the 7-day block.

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

## Open Questions

- [ ] Robert: acceptance of this ADR.
- [ ] Whether the web UI shows the value, or only REST and MQTT (TASK-3163 AC3 lists the docs only).

## Related Decisions

- **ADR-205, ADR-228, ADR-234, ADR-260:** the tuner. Unchanged; this ADR reads its counted hours.
- **ADR-180, ADR-146:** coding constraints.
- **ADR-292:** Alex's SAT 5.1.0 is the reference (rank 4); the deviation in decision 4 is stated.

## References

- TASK-3163.
- 5.1.0 `custom_components/sat/heating_curve.py:20-27`, `:95-97`, `:125`, `:266-298`, `:341-366` at `9c2fad9`.
- `SATcontrol.ino:984-995`, `:6833-6870`, `:7199`, `:7201` at origin/dev `d20abbbe7`.
- `OTGW-field-data/_comms/curve_advisor_compare_2026-11-28.md` and `seven_day_store_2026-11-28.md`.
- Register entries 548 and 552.
