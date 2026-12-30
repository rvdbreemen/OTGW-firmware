---
id: "ADR-412"
title: "The self-tune does not count the hours in which the room settles after a target change (amends ADR-234)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-205"
  - "ADR-234"
  - "ADR-320"
  - "ADR-434"
topics:
  - "sat"
  - "heating curve self-tune"
  - "clean hour exclusions"
  - "target change"
aliases:
  - "TASK-3575"
  - "settle gate"
  - "night setback and the self-tune"
components:
  - "The rule that decides which hours the self-tune counts"
symbols:
  - "satTuneSettling"
  - "satTuneTickReason"
  - "SATT_TARGET_CHANGE"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-412 The self-tune does not count the hours in which the room settles after a target change (amends ADR-234)

## Status

Accepted, 2026-12-26.

## Status History

```yaml
status_history:
  - date: 2026-12-26
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-26
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert and Sergeant D chose option B on 2026-12-26 (entry 707). Accepted on Robert's advance approval, typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' (all ADRs you still want to put to me, I agree with in advance). The coordinator read the text on 2026-12-26; Robert did not read it"
    changed_via: adr-kit lifecycle
```

## Context

SAT (Smart Autotune Thermostat) has a self-tune: once per hour it compares the water temperature it asked for with the heating curve, and after enough hours it moves the coefficient of the curve a little. ADR-234 says which hours count: at least 90 % of the control steps ("ticks", one per 30 s) of the hour must be clean.

After a change of the target temperature the room is far from the target for some time. SAT then asks for much warmer or much colder water than the curve gives. That difference says nothing about the curve, but the hours counted all the same.

- **Simulation** (one simple house, 120 days). With a constant target the coefficient settles in about 4 steps. With a night setback of 3 C it takes 130 to 190 steps and keeps moving up and down.
- **Field data** (four houses, five to nine days each). In the house with a clean setback of 1 C the difference between the requested water temperature and the curve was about 8 C (median) in the hours within 2 hours after a change, and about 1.3 C in the other hours.

## Decision

After a target change of 0.5 C or more, no tick counts for the self-tune until 2 hours have passed and the room is within 0.3 C of the target; after 4 hours the ticks count again in any case.

**Decision Maker:** Robert van den Breemen and Sergeant D (SAT design owner), 2026-12-26, option B of question Q-SETTLE1, for 2.0.0. Their words are in entry 707 of the private register of SAT decisions. The details below are by Agent: Claude (otgw-architect).

1. **Both directions.** A higher and a lower target count the same.
2. **Per tick.** The settle time is one more exclusion in the list of ADR-234, point 1. The rule of 90 % does not change.
3. **Which target.** The target that the room is regulated to, so also a preset, a schedule, an open window or the boost for surplus solar power.
4. **Small changes** are added up within an hour of the self-tune, not over days.
5. **A second change** of 0.5 C or more in the settle time starts both times again.
6. **Visible.** A new reason, `target_change`, in the log, in the REST API (Representational State Transfer, Application Programming Interface) and on MQTT (Message Queuing Telemetry Transport). It is the last reason in the order, so a tick that is also excluded for another reason keeps that reason.
7. **Not saved.** After a restart the hours count at once.

The heating itself does not change: only what the self-tune counts.

## Decision Contract

### Must

- Judge the settle time once per control tick, from the regulated target, the room error and the clock.
- Count the times in hours of the self-tune, so that they shrink with the short hours of the SAT simulation.
- Skip the judgement on a hot-water tick, because that tick carries no target.

### Must Not

- Change a command to the boiler, the coefficient or the control error.
- Mark the whole hour as not counted.

### Exceptions

- None.

### Verification

- `tests/test_sat_curve_selftune.py`: the rule itself, on the real code.
- `tests/test_sat_tuner_settle_gate_3575.py`: the closed loop with a night setback. The same run without the rule must fail.

## Alternatives Considered

- **Count all hours, as before (option A).** With a night setback the coefficient keeps moving up and down.
- **Skip only after a lower target (option C).** In a noisy simulation 47 to 67 steps against 4 to 26 with both directions, and it is one-sided.
- **Mark the whole hour.** Simpler to read, but it also drops an hour in which only the first minutes were in the settle time.
- **No limit in time.** A house that reacts slowly then loses more hours: 36 to 48 % of all hours count in the simulation, against 50 to 68 % with the limit.
- **A limit of 6 hours.** In 6 of the 12 cases with a slow house the self-tune then made no step at all in 120 days.

The simulation of the chosen rule (2026-12-26, the proposed code in the real self-tune, 120 days, 5 runs per case, true coefficient 1.8, night setback of 1, 3 and 5 C, 24 cases):

| House | Rule | Mean steps in 120 days | Mean last coefficient |
| --- | --- | --- | --- |
| Normal | none | 55 to 235 | 1.76 to 2.08 |
| Normal | this decision | 4 to 52 | 1.76 to 1.89 |
| Reacts about 3 times as slowly | none | 17 to 230 | 2.05 to 4.41 |
| Reacts about 3 times as slowly | this decision | 10 to 81 | 2.00 to 3.23 |

The figures are the lowest and the highest of the cases; each case is the mean of its 5 runs. In each of the 24 cases this decision gives fewer steps on average, and a mean last coefficient that is at least as close to the true one. Single runs can differ.

## Consequences

**Positive:**

- A night setback no longer makes the coefficient move up and down in a normal house.
- The log, REST and MQTT show how many hours this rule costs.

**Negative:**

- The self-tune learns more slowly: in the field data of the four houses 27 to 72 % of the counted hours drop out.
- The morning heat-up after a night setback no longer counts. Entry 340 kept those hours; entry 707 replaces it on that point.
- In a house that reacts slowly the coefficient still ends too high after a night setback of 3 C or more, because the hours count again after 4 hours while the room is not at the target yet.
- The simulation is one simple house model with a simple controller, without sun and hot water.
- No proof yet that a real house ends with a better coefficient. Only the simulation shows that.

## Related Decisions

- **ADR-234**: the hour and its 90 % rule. This decision adds one exclusion to its point 1.
- **ADR-205**: the self-tune itself.
- **ADR-320**: how the counted hours lead to a step. Unchanged.

## References

- TASK-3575.
- `docs/sat/research/2026-12-22-settle-gate-field-check-and-question-v6.md`: the field data.
- `src/OTGW-firmware/SATcurveTune.h`, `src/OTGW-firmware/SATcontrol.ino` (`satTuneTickReason`, `satCurveTuneNoteTick`).
