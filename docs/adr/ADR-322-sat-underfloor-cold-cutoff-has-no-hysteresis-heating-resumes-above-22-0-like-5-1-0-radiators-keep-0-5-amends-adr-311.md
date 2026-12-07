---
id: "ADR-322"
title: "SAT underfloor cold cutoff has no hysteresis: heating resumes above 22.0 like 5.1.0, radiators keep 0.5 (amends ADR-311)"
status: "Accepted"
date: "2026-12-07"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-311"
topics:
  - "sat"
  - "cold-setpoint"
  - "ch-enable"
  - "hysteresis"
aliases:
  - "entry 592"
  - "Q-COLD21b"
  - "underfloor hysteresis"
components:
  - "SAT cold state"
symbols:
  - "SAT_COLD_HYSTERESIS_C"
  - "satColdThreshold"
  - "satColdCutoffLatched"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-322 SAT underfloor cold cutoff has no hysteresis: heating resumes above 22.0 like 5.1.0, radiators keep 0.5 (amends ADR-311)

## Status

Accepted, 2026-12-07. Amends decision 3 of ADR-311 (Accepted 2026-12-04) for underfloor heating only. Guideline-level (ADR-080): checked by the host tests named in TASK-3253. Release 2.0.0: Robert van den Breemen, 2026-12-04 (interactive, 14:1x laptop time, relayed by the OTGW coordinator at 14:20): "2.0.0, met flap-simulatie als poort (Recommended)". Accepted by Robert van den Breemen, interactive, 20:41 laptop time, relayed by the OTGW coordinator: "Ja, accepteren (Recommended)", after the AC5 flap simulation (Open Questions).

## Status History

```yaml
status_history:
  - date: 2026-12-04
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal after register entry 592 (Q-COLD21b answered B); coordinator order 14:20"
    changed_via: adr-kit
  - date: 2026-12-07
    status: Accepted
    changed_by: "Robert van den Breemen (interactive, 20:41 laptop time, relayed by the OTGW coordinator 20:41: 'Ja, accepteren (Recommended)'); recorded by Agent: Claude (otgw-architect)"
    reason: "Accepted by Robert after the AC5 flap simulation (TASK-3253): max median extra starts/day 2.0, on the decision line; Sergeant D entry 592 (Q-COLD21b = B). Four gates checked by otgw-architect 2026-12-07."
    changed_via: adr-kit lifecycle
```

## Terms

- CH (central heating) enable bit: the OpenTherm bit that tells the boiler to heat.
- Cold cutoff: SAT sends CH 0 when its requested water temperature is at or below the cold setpoint of the heating system.
- Hysteresis (band): after a cutoff, heating resumes only when the request rises above cold setpoint plus the band.

## Context

ADR-311 set the underfloor cold setpoint to 22.0 and kept, as its decision 3, the 0.5 C hysteresis of register entry 199 for underfloor (resume above 22.5). That point was an open question to Sergeant D (Q-COLD21b). He answered B, register entry 592 (Discord message 1578384539061854299, 2026-12-04 12:16:39 UTC): no hysteresis for underfloor; heating resumes above 22.0, as SAT 5.1.0 does. Entry 592 revisits only the underfloor part of entry 199; radiators were not asked and keep 0.5 (resume above 28.7). Entry 98 ("at or below") and entry 560 (underfloor cold setpoint 22) stay.

Our code (origin/dev `ef6447f28`): one constant `SAT_COLD_HYSTERESIS_C = 0.5f` (`SATcontrol.ino:143`) serves both systems. It is read by `satColdThreshold()` (`:486`), by the latch `satColdCutoffLatched(...)` (`:8767`) and by the "Heating on" narration (`:8897`). The latch itself (`SATchEnable.h:71-74`) takes the band as an argument; with band 0 it is the bare "at or below" rule.

SAT 5.1.0 (`9c2fad9`): `heating_control.py:90` turns the heater on only when `requested_setpoint > COLD_SETPOINT`; `const.py:41` `COLD_SETPOINT = 22`; no latch, no band.

## Decision

The cold cutoff hysteresis depends on the heating system: 0.0 C for underfloor, 0.5 C for radiators. An underfloor house that was cut off at a request of 22.0 or below heats again at 22.1; a radiator house keeps resuming only above 28.7.

The value comes from one helper next to `satGetColdSetpoint()` (`SATcontrol.ino:455-459`), with the same `SAT_HSYS_UNDERFLOOR` test. The threshold, the latch and the narration all read that helper. `satColdCutoffLatched()` is not changed.

## Decision Contract

### Must

- Return 0.0 for underfloor and 0.5 for radiators from one helper; every cold-cutoff call site uses it.
- Keep entry 98: a request of exactly 22.0 idles, 22.1 heats.
- Run the flap simulation (TASK-3253 gate) before this ships in 2.0.0.

### Must Not

- Change the radiator band or the radiator cold setpoint 28.2.
- Add a minimum burn or another delay to the cold cutoff as a side effect of this change.

### Exceptions

- None.

## Alternatives Considered

### Alternative A: keep 0.5 for underfloor (ADR-311 decision 3 as is)

Our advice on Q-COLD21b. It damps flapping near 22.0. Not chosen: Sergeant D chose B (entry 592), and he decides SAT behaviour (ADR-292).

### Alternative B: drop the hysteresis for radiators too

Matches 5.1.0 everywhere. Not chosen: entry 592 covers underfloor only; entry 199 stands for radiators, and the question did not ask about them.

## Consequences

**Benefits**

- Underfloor resumes at the same point as 5.1.0 (above 22.0), 0.5 C earlier than today. Fewer minutes with a cold floor after a cutoff.
- One helper replaces one shared constant, so the band per system is visible in one place.

**Trade-offs**

- The rule for underfloor is the bare "at or below" again, the rule TASK-1547 replaced with the latch.

**Risks and mitigations**

- *Risk*: flapping near 22.0. The cold cutoff acts at once, without the 180 s minimum burn (`tests/test_sat_cold_cut_min_burn.py:179`), so CH can toggle every control tick while the request hovers around 22.0. *Mitigation*: the flap simulation gate: `tests/sim_sat_cold_hysteresis_day.cpp` with cold 22.0, band 0 vs 0.5, counting starts, CH on-edges and room error. Decision line set before the run: more than 2 extra starts per day (median) with band 0 goes to Sergeant D before shipping. Limit: the sim's house model is a radiator house, a weak witness for a floor. After release, underfloor tester captures are checked for short "Heating off/on" pairs.

## Verification

- Host tests (TASK-3253): underfloor cut state at 22.1 heats (red on `ef6447f28`, green after); radiators unchanged; source test on the helper; the `test_sat_cold_cut_min_burn.py` mutant shown red again.
- Flap simulation result recorded in TASK-3253 before acceptance.
- First run, 2026-12-04 14:2x (otgw-poc-dev, uncommitted host sim with a cold-setpoint argument, real `SATchEnable.h`): cold 22.0, band 0 vs 0.5, 9 seeds, one day, 9 weather profiles. Highest median extra starts per day 2.0 (outside 14+-3 and 16+-6; worst seed 5), so on the decision line, not over it. Extra CH on-edges per day up to a median of 11 (14+-3). Heat and mean room within 1 %. Radiator-house model with its own PI and boiler, not the firmware PID (proportional-integral-derivative controller) and not a floor: weak evidence for underfloor.

## Open Questions

- [x] Flap simulation result: within the decision line, or back to Sergeant D? — **Answered 2026-12-07 by Agent: Claude (otgw-architect):** Within the decision line. otgw-poc-dev AC5 run 2026-12-07 (TASK-3253 notes): 162 runs, 9 outside configs x band 0/0.5 x seeds 1..9, cold 22.0, real SATchEnable.h; highest median extra starts/day 2.0 (14+-3 and 16+-6), ON the line 'more than 2 goes to Sergeant D', not over it. Flapping shows at 14+-3: median 11 extra CH on-edges/day (max 13 = 26 extra PWM (pulse-width modulation) flag writes). Radiator-house model, weak witness for underfloor. Robert accepted with this result, interactive 20:41.

## Related Decisions

- **ADR-311 (underfloor cold setpoint 22)**: amended; this ADR replaces its decision 3 for underfloor.
- **ADR-199 (cold state and CH-enable rule)**: the cold cutoff this band belongs to.
- **ADR-292 (SAT ground truth)**: Sergeant D decides SAT behaviour.

## References

- Register entries 592, 199, 560, 98 (private register, cited by number only).
- `src/OTGW-firmware/SATcontrol.ino:143`, `:455-459`, `:486`, `:8767`, `:8897`; `SATchEnable.h:71-74` at `ef6447f28`.
- SAT 5.1.0 `custom_components/sat/heating_control.py:90`, `const.py:41` at `9c2fad9`; release https://github.com/Alexwijn/SAT/releases.
- Draft: `OTGW-field-data/_comms/adr311_cold21b_followup_2026-12-04.md`.
