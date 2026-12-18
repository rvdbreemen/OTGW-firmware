---
id: "ADR-319"
title: "SAT heating curve self-tune balances the 12-hour window over four day-parts and sizes its step to the offset, at most 0.2 (amends ADR-260 and ADR-228)"
status: "Accepted"
date: "2026-12-03"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-205"
  - "ADR-228"
  - "ADR-260"
  - "ADR-310"
  - "ADR-320"
  - "ADR-352"
topics:
  - "SAT heating curve self-tune"
  - "heating curve coefficient"
aliases:
  - "day-part balanced self-tune"
  - "sized self-tune step"
components:
  - "SAT self-tune decision"
symbols:
  - "satTuneCloseDay"
  - "SAT_CT_STEP"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-319 SAT heating curve self-tune balances the 12-hour window over four day-parts and sizes its step to the offset, at most 0.2 (amends ADR-260 and ADR-228)

## Status

Accepted, 2026-12-03. Amends ADR-260 (the fixed 0.05 step and the plain window mean) and ADR-228 (adds a day-part
agreement next to the phase agreement). Guideline-level (ADR-080): the check is the host test on the real tuner block
(`tests/test_sat_curve_selftune.py`, TASK-3237) and the closed-loop replay with the real phase logic
(TASK-3236); no `evaluate.py` gate. Scope 2.0.0.

Decision maker: Robert van den Breemen (maintainer), interactive, relayed by the coordinator on 2026-12-03:
- 23:04, "Bouw het gewoon. En vraag later aan sergeant of hij het anders wil. Maar wil dat je doorbouwen." The
  design is built now. Sergeant D is asked afterwards whether he wants it changed (Q1-Q4); an answer that differs
  leads to an amending ADR.
- 23:06, "Scope 2.0.0".
- 23:06, "ADR 319 accepted.", repeated at 23:26, "Accepteer ADR 319".

Implementation: TASK-3236 (unit 1, the closed-loop replay with the real phase logic, the gate for the model numbers),
TASK-3237 (unit 2, the tuner change with the red/green host test), then unit 3 (REST, MQTT and UI surface) and unit 4
(bench and a multi-day field check), all milestone 2.0.0.

Robert decided this knowing it departs from Sergeant D's recorded decisions on two points: entry 423 (a fixed step of
0.05) and the day-part balance, which no entry covers. It keeps entries 552 and 423 on the 12 counted hours and the
empty window after a step, and entry 167 on the limit of 0.2 per change.

## Status History

```yaml
status_history:
  - date: 2026-12-03
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal, on the coordinator's order from Robert's self-tune sweep artifact
    changed_via: adr-kit
  - date: 2026-12-03
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen (maintainer), interactive, relayed by the coordinator: 23:06 \"ADR 319 accepted.\" and 23:26 \"Accepteer ADR 319\""
    changed_via: adr-kit lifecycle
```

## Context

Terms: SAT (Smart Autotune Thermostat, the firmware's heating controller); PID (proportional-integral-derivative
controller); NTP (Network Time Protocol, the clock source); ADR (Architecture Decision Record);
REST (Representational State Transfer, the gateway's HTTP API); MQTT (Message Queuing Telemetry Transport); UI (user
interface); RAM (random-access memory); PWM (pulse-width modulation).

The self-tune changes the heating curve coefficient from the curve integral: how far SAT's requested flow sits above
or below the plain curve. ADR-260 decides at every counted hour on the last 12 counted hours, with a fixed step of 0.05,
and empties the window after a step (`SATcurveTune.h:17`, `:28`; `SATcontrol.ino:6935-6992`). ADR-228 requires the
warm-up and floating phases to agree (`SATcontrol.ino:6975-6988`).

Field replays show that this rarely acts. Robert's sweep of 29 Nov (`OTGW-field-data/_comms/selftune_sweep_2026-11-29/`,
real counting from the compiled tuner, Python house model) gives: one of ten field runs decides at all; in a 14-day
closed-loop model a house that needs +0.67 reaches it in 13.5 days in 18 % of runs, another (+0.63) never. Two causes:
the plain mean over 12 hours is dominated by whichever part of the day the hours came from (mostly night), and a fixed
0.05 needs many steps for a typical offset of 0.3-0.8.

The curve is `setpoint = baseOffset + (coeff / 4) * shape` (`SATcontrol.ino:1012`; `satCurveShape()` `:993`), so one
coefficient unit moves the flow by shape/4 C, 3.3 to 8.3 C on the field runs (re-run 2026-12-03). An offset E in the
curve integral therefore asks for a coefficient change of E / (shape/4).

Sergeant D's register (private; entry numbers only): 165/167 bound a change to 0.2 from the previous curve and allow a
sized step with 3 decimals; 423 sets 12 counted hours, step 0.05 and an empty window after a step; 552 keeps the 12
counted hours; 168 gives a house response of 60-72 h; 303-306, 313, 315 and 424 are the phase rules kept here.

## Decision

The self-tune keeps its hour, its counting, its 12-counted-hour window, its +/-1.0 C band, its phase agreement and the
empty window after a step, and changes how it decides and how far it steps: it files each counted hour under a
day-part, decides on the mean of the per-part medians with all well-filled parts agreeing, and sizes the step to the
offset, between 0.05 and 0.20.

1. **Day-part per counted hour.** The local time at the hour's midpoint (close time minus 30 min, through the same
   `localtime_r` path as `satAdviceToday()` `SATcontrol.ino:7442`) gives night 22-06, morning 06-12, afternoon 12-18
   or evening 18-22. Stored per block as `uint8_t` (0xFF when the clock is not valid), next to the hour's mean shape
   (`float`, already computed per counted hour for ADR-310).
2. **Balanced offset.** With a full window and every part known: per part, the median of its hour means; E = the mean
   of those medians; at least 2 parts, otherwise hold (`few_parts`).
3. **Agreement.** |E| > 1.0 C (unchanged band); every part with 2 or more hours has an average with the sign of E
   (`parts_disagree` otherwise); and the ADR-228 phase verdict, unchanged, has the same sign (`phases_disagree`
   otherwise). A phase verdict of 0 (both phases inside their band) is a hold, as ADR-228 reads today. The phase
   means stay tick-weighted over the whole window, so this veto can bind often; the model numbers below assume it
   never binds, and the replay with the real phase logic gates them. If the decide rate collapses there, entry 303
   goes back to Sergeant D; the implementer does not choose.
4. **Sized step.** step = clamp(0.8 x |E| / g, 0.05, 0.20) x sign(E), g = mean window shape / 4; then today's rounding
   to 0.01 and range clamp 0.1-5.0. 0.20 is entry 167's limit per change.
5. **After a step** the window empties, as today (entry 423). No shift of stored hours.
6. **No valid clock** (any part 0xFF): today's rule exactly (plain phase decision, step 0.05), logged as
   `no_clock_legacy`, so an install without internet time still tunes.
7. **Persistence.** `/sat_tune.json` becomes format v4 with the part and shape per block; a v3 file is dropped at the
   upgrade (at most 12 counted hours lost). The 1024-byte buffer stays; a host test asserts a full window fits.
8. **ADR-310 is untouched.** The 7-day advice keeps its absolute implied coefficients (entry 566); a tuner step never
   writes an advice slot.

## Decision Contract

### Must

- Keep 12 counted hours, the +/-1.0 C band, the empty window after a step and the ADR-228 phase agreement.
- Clamp every step to 0.05..0.20 before rounding; never change the coefficient by more than 0.20 at once.
- Take the day-part from local time at the hour's midpoint; tuner hours are not clock-aligned.
- Fall back to today's rule when the clock is not valid.
- Log the reason per decision (`few_parts`, `parts_disagree`, `phases_disagree`, `inside_band`, `no_clock_legacy`,
  `phases_agree`) with E, the per-part medians and the step.

### Must Not

- No heap allocation, `String` or ArduinoJson in the decision or file path (ADR-146, ADR-180).
- No write to the ADR-310 advice slots from the tuner.
- No step larger than 0.20, and no second step before 12 new counted hours.

### Exceptions

- None.

### Verification

- `tests/test_sat_curve_selftune.py` (extended): compiles the real `satTuneCloseDay()`; cases for part balancing, the
  sized and clamped step, the phase veto, the no-clock fallback, the v4 round-trip and buffer bound, and unchanged
  advice slots. Red on the code from before this ADR, green after.
- Closed-loop replay of the field runs with the real counting and both agreements.
- A multi-day field capture next to the 7-day advice (Open Questions).

## Alternatives Considered

- **Keep ADR-260 as is.** Rejected: in the model one house in two is never corrected within 14 days.
- **Robert's artifact candidate: 6 hours, cap 0.40, shift the stored hours by the expected effect instead of
  emptying.** Fastest first correction (about 2 days), but it conflicts with entries 167 (0.2 per change), 423 (empty
  window) and 552 (12 hours stay). The shift assumes an instant house response, which entry 168 contradicts. With only
  the cap changed (6 hours, shift, cap 0.40 vs 0.20), the model gives 2.0 vs 1.5 days, overshoot 0.29 vs 0.19 and
  direction changes 3.03 vs 2.30 on the +0.67 house. Like for like (both cap 0.20, both 12 new hours after a step),
  6 hours is about 0.6-0.8 day sooner than 12 (2.8 vs 3.4 and 2.5 vs 3.3 days) and moves a correct house twice as
  often (12 % vs 6 % of runs). The 6-hour window stays a question to Sergeant D (Q3).
- **Bigger fixed step (0.1).** Simpler, but either too slow for large offsets or overshooting small ones; the sized
  step follows the measured offset, which entry 167 allows.
- **Apply the ADR-310 7-day advice directly.** Rejected for now: the advice needs at least 2 local days and is
  read-only by decision (ADR-310); 5.1.0 also only publishes it.

## Consequences

**Positive:**

- Tuner-level model (14 days, 300 runs per house; re-run by the architect on 2026-12-03, details in the design note): +0.67 house
  3.4 days and 99 % reached (today 13.5 days, 18 %); +0.63 house 3.3 days and 99 % (today never); a house that is
  already right moved in 6 % of runs (today 98 % with small drifts, the artifact candidate 12 %).
- One odd part of the day no longer decides for the whole day.
- No new file, no new setting; about 60 B more RAM.

**Negative:**

- *Thermal lag* (entry 168: 60-72 h): 12 counted hours after a 0.20 step the house may not have settled, which can
  invite a second step. *Mitigation:* cap 0.20, damping 0.8, an empty window so the next decision measures instead of
  assuming; the multi-day capture is the proof; if it shows double steps, lengthen the spacing by amendment.
- *More direction changes than today* (model about 1.8 per 14 days on one house, today 0 because today barely moves).
  *Mitigation:* the part and phase agreements; the per-decision log.
- *Two decision paths* (clock / no clock). *Mitigation:* both host-tested; the legacy path is today's code.
- *The model has no thermal lag and no phase agreement.* The replay with both agreements and the field capture close
  that gap before acceptance. The phase veto may bind often (Decision 3), which would lower the decide rate below the
  model's.

## Open Questions

- [x] Q1 (Sergeant D): balance the window over night, morning, afternoon and evening? Recommendation A (yes). — **Answered 2026-12-03 by User: Robert van den Breemen:** Robert van den Breemen (maintainer), interactive 2026-12-03 23:04, relayed by the coordinator: "Bouw het gewoon. En vraag later aan sergeant of hij het anders wil. Maar wil dat je doorbouwen." Built as recommended (option A); Sergeant D is asked afterwards whether he wants it changed, and a different answer leads to an amending ADR.
- [x] Q2 (Sergeant D): size the change to the offset, between 0.05 and 0.2, instead of a fixed 0.05? Recommendation A. — **Answered 2026-12-03 by User: Robert van den Breemen:** Robert van den Breemen (maintainer), interactive 2026-12-03 23:04, relayed by the coordinator: "Bouw het gewoon. En vraag later aan sergeant of hij het anders wil. Maar wil dat je doorbouwen." Built as recommended (option A); Sergeant D is asked afterwards whether he wants it changed, and a different answer leads to an amending ADR.
- [x] Q3 (Sergeant D): keep 12 counted hours and empty after each change, or 6 hours? Recommendation A (12). — **Answered 2026-12-03 by User: Robert van den Breemen:** Robert van den Breemen (maintainer), interactive 2026-12-03 23:04, relayed by the coordinator: "Bouw het gewoon. En vraag later aan sergeant of hij het anders wil. Maar wil dat je doorbouwen." Built as recommended (option A); Sergeant D is asked afterwards whether he wants it changed, and a different answer leads to an amending ADR.
- [x] Q4 (Sergeant D): without a known time of day, tune as today or not at all? Recommendation A (as today). — **Answered 2026-12-03 by User: Robert van den Breemen:** Robert van den Breemen (maintainer), interactive 2026-12-03 23:04, relayed by the coordinator: "Bouw het gewoon. En vraag later aan sergeant of hij het anders wil. Maar wil dat je doorbouwen." Built as recommended (option A); Sergeant D is asked afterwards whether he wants it changed, and a different answer leads to an amending ADR.
- [x] Closed-loop replay with the real counting and both agreements: decide rate, days, flips. Owner: SAT developer. — **Answered 2026-12-03 by User: Robert van den Breemen:** Moved to TASK-3236 as its acceptance gate. Robert accepted the ADR on the design (23:06, 23:26) before this evidence; the model numbers in Consequences stay labelled as model results until TASK-3236 reports, and a collapse of the decide rate goes back to Sergeant D (entry 303).
- [x] Multi-day field capture (at least 5 days) next to the 7-day advice, showing a sized step and the next 12 hours.
  Owner: coordinator (tester).
  — **Answered 2026-12-03 by User: Robert van den Breemen:** Moved to unit 4 of the implementation (bench and field check, milestone 2.0.0), as its acceptance criterion; if it shows double steps, the spacing after a step is lengthened by an amending ADR.

## Related Decisions

- **ADR-205** (self-tune on the curve integral): the base; unchanged signal.
- **ADR-228** (phase agreement): amended; a day-part agreement is added, the phase rule stays.
- **ADR-230** (floating needs 1 h): unchanged.
- **ADR-231** (PWM ticks count for warm-up): unchanged.
- **ADR-234** (90 % clean hour): unchanged.
- **ADR-260** (12-hour window, 0.05 step): amended; the window and the emptying stay, the step becomes sized.
- **ADR-308** (very-low-power hours count): unchanged.
- **ADR-310** (7-day advice): untouched; shares the clock path.

## References

- Design note: `OTGW-field-data/_comms/selftune_daypart_design_2026-12-03.md` (code citations, register check, model
  tables, test plan, questions).
- Robert's artifact "Self-Tune Sweep" v4: https://claude.ai/artifact/17WJTRbPzazLPaBGxxTcDB.
- Sweep and model: `OTGW-field-data/_comms/selftune_sweep_2026-11-29/` (`deeper.py`, `example.py`,
  `fix_gain_output.txt`).
- Code: `src/OTGW-firmware/SATcurveTune.h:17-54`, `:119-122`; `src/OTGW-firmware/SATcontrol.ino:993`, `:1012`,
  `:6935-6992`, `:7235`, `:7246`, `:7442`.
- Reference only: Alex Wijn's SAT 5.1.0 (9c2fad9), `custom_components/sat/heating_curve.py:20-29`, `:95-97`,
  `:130-140`: daily median against an unusual day, gain 4 x correction / shape; advice published, not applied.
