---
id: "ADR-311"
title: "SAT underfloor cold setpoint is 22: a request of exactly 22 idles like 5.1.0 (amends ADR-199)"
status: "Accepted"
date: "2026-12-04"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-199"
  - "ADR-322"
  - "ADR-332"
topics:
  - "sat"
  - "cold-setpoint"
  - "ch-enable"
aliases:
  - "underfloor 22"
  - "TASK-3167"
  - "entry 560"
components:
  - "SAT cold state"
symbols:
  - "SAT_COLD_SETPOINT_FLOOR"
  - "satGetColdSetpoint"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-311 SAT underfloor cold setpoint is 22: a request of exactly 22 idles like 5.1.0 (amends ADR-199)

## Status

Accepted, 2026-12-04 (Proposed 2026-11-28). Robert van den Breemen, 2026-12-04 (interactive, 11:5x laptop time, relayed by the OTGW coordinator at 11:52): "Ja, beide accepteren (Recommended)" for ADR-308 and ADR-311. Guideline-level (ADR-080): checked by the host test `tests/test_sat_cold_setpoint_underfloor.py`. The hysteresis question to Sergeant D stays open (Open Questions).

## Status History

```yaml
status_history:
  - date: 2026-11-28
    status: Proposed
    changed_by: "Agent: Claude (otgw-poc-dev)"
    reason: "TASK-3167: Sergeant D answered Q-COLD21a with B (entry 560); ADR-199 names 21.0 C for underfloor."
    changed_via: manual
  - date: 2026-12-04
    status: Accepted
    changed_by: "Robert van den Breemen (interactive, 11:5x laptop time, relayed by the OTGW coordinator 11:52: 'Ja, beide accepteren (Recommended)'); recorded by Agent: Claude (otgw-architect)"
    reason: Accepted by Robert, interactive answer to the coordinator's acceptance question (ADR-308 and ADR-311 together). Four gates checked by otgw-architect 2026-12-04; open evidence items deferred to Verification.
    changed_via: adr-kit lifecycle
```

## Context

Terms:
- SAT: Smart Autotune Thermostat. CS: control setpoint, the flow temperature sent to the boiler (OpenTherm MsgID 1). CH: the central-heating enable bit. PWM: pulse-width modulation, SAT's on/off burn mode. Cold setpoint: the requested setpoint at or below which SAT idles the boiler (CS 10, CH 0).
- ADR-199 gives one cold setpoint per heating system: 28.2 C radiators, 21.0 C underfloor (entries 7 and 11), instead of thermo-nova's 22.
- SAT 5.1.0 (tag `9c2fad9a7`) idles at a request of 22 or lower for every system: heater state ON only above 22 (`heating_control.py:90`), CH on only when the control setpoint is above 22 (`:310`), `COLD_SETPOINT = 22` (`const.py:41`). Alexwijn/SAT issue 226 showed a request near 22.
- Sergeant D, Q-COLD21a answered B (entry 560, 2026-11-28 21:19 UTC): for underfloor a request of exactly 22 idles like 5.1.0. Our advice was A (keep 21).

## Decision

1. The underfloor cold setpoint is 22.0 C (`SAT_COLD_SETPOINT_FLOOR`, `SATcontrol.ino:142` at origin/dev `6759d7d0d`, 2026-12-04). The rule stays "at or below" (entry 98): exactly 22 idles, 22.1 heats.
2. Radiators stay 28.2 C (entry 7). They were not asked.
3. The hysteresis of 0.5 C (entry 199) stays: after a cutoff, heating resumes above 22.5. This is our interpretation, not asked of Sergeant D yet (a row in `open-questions.md` was requested from otgw-docs on 2026-12-04: it was missing); the constant is `SAT_COLD_HYSTERESIS_C`, `SATcontrol.ino:143`, used at `:486` and `:8760` at `6759d7d0d`; 5.1.0 has no hysteresis (resume above 22).

## Decision Contract

### Must

- Idle (CS 10, CH 0) for an underfloor request at or below 22.0, and heat above it.
- Keep radiators at 28.2 and the hysteresis at 0.5.

### Must Not

- Change any other cold-state, PWM or CH rule.

### Exceptions

- None.

### Verification

`tests/test_sat_cold_setpoint_underfloor.py` compiles the real `SATchEnable.h` with the constants read from `SATcontrol.ino`: red on the code before TASK-3167 (3 failures), green after (5 tests). Bench: an underfloor profile sends CH=0 at a request of 22 and CH=1 at 22.2 (otgw-bench-tester).

## Alternatives Considered

- **Keep 21 (our advice A).** Rejected: Sergeant D chose B.
- **Drop the hysteresis to match 5.1.0.** Not chosen: entry 199 stands until Sergeant D says otherwise.

## Consequences

**Positive:** underfloor idles exactly like 5.1.0 at a request of 22; our code and the reference agree on this threshold. Every place that reads `satGetColdSetpoint()` moves to 22 for underfloor with it, each now matching 5.1.0's single 22 (architect review, 2026-11-28; line numbers of that review):
- the cold cutoff latch and its threshold (`SATcontrol.ino:480`, `:8590`, the CH decision at `:8555` and `:8718-8720`);
- the PWM flame-off hold floor (`:1267`);
- the boiler-status overshoot latch (`:1050`; 5.1.0 `device/status.py:119`);
- the cycle classifier (`SATcycles.ino:933`; 5.1.0 `classifier.py:54`, `:88`);
- the CH bit and the cutoff in 5.1.0 `heating_control.py:90`, `:310`, `:613`.

**Negative:** an underfloor house whose request sits between 21 and 22 stops heating where it heated before. Mitigation: that is the decision of entry 560; the overshoot cap (22 + 10 - 4 x degrees over) and the PWM hold floor move up by 1 C with the constant.

## Open Questions

- [x] Robert: acceptance. — **Answered 2026-12-04 by Robert van den Breemen (interactive, 11:5x laptop time, relayed by the coordinator at 11:52):** "Ja, beide accepteren (Recommended)" (ADR-308 and ADR-311).
- [x] Sergeant D: does the hysteresis 0.5 stay for underfloor (resume above 22.5)? — **Answered 2026-12-04 by Robert van den Breemen (interactive, 11:5x, same answer):** Deferred, not answered: the question stays open with Sergeant D. It was not in `docs/sat/decisions/open-questions.md`; otgw-docs is asked to add the row (2026-12-04), and BlueFlame asks it. Decision 3 (0.5, entry 199) holds until he answers; an answer that changes it needs an amending ADR.

## Related Decisions

- **ADR-199:** amended in decision 1 only (the 21.0 value); everything else stands.

## References

- TASK-3167; register entries 7, 98, 199, 557, 560.
- 5.1.0 `heating_control.py:90`, `:310`; `const.py:41` at `9c2fad9a7` (https://github.com/Alexwijn/SAT/releases/tag/5.1.0).
