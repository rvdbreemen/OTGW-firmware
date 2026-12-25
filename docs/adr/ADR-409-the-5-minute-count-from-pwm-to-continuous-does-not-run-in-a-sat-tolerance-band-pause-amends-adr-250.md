---
id: "ADR-409"
title: "The 5 minute count from PWM to continuous does not run in a SAT tolerance band pause (amends ADR-250)"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: null
documents_shipped: true
verified_in:
  - "src/OTGW-firmware/SATcontrol.ino:satCycleSkipAutoSwitch"
  - "src/OTGW-firmware/SATcycles.ino:satCycleResetSustainGuards"
supersedes: []
superseded_by: null
related:
  - "ADR-250"
  - "ADR-305"
topics:
  - "sat"
  - "tolerance band"
  - "pwm"
  - "continuous mode"
aliases:
  - "entry 705"
  - "Q-PAUSECOUNT"
  - "saturation count in a band pause"
components:
  - "SAT control loop"
symbols:
  - "satCycleSkipAutoSwitch"
  - "satCycleResetSustainGuards"
  - "satCycleCheckPwmExits"
  - "SAT_SATURATION_SUSTAIN_MS"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-409 The 5 minute count from PWM to continuous does not run in a SAT tolerance band pause (amends ADR-250)

## Status

Accepted, 2026-12-25.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "ADR-250 does not say what the count to continuous does in a band pause; register entry 705 settles it"
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' They did not read this text; the coordinator read it at 25c49f163 and approved it, 2026-12-25 23:08. The behaviour itself is decided by Sergeant D in register entry 705."
    changed_via: adr-kit lifecycle
```

## Context

SAT (Smart Autotune Thermostat) heats in one of two modes: continuous, or PWM (Pulse Width Modulation), in which the boiler runs in on and off phases. In PWM it calculates how long the off phase should be. When that off time stays 0 for 5 minutes (300 s), SAT goes back to continuous (ADR-305, the saturation exit).

ADR-250 lets SAT pause heating when the rooms are 0.1 C or more above their target. In such a tolerance band pause only the CH (central heating) bit goes off. PWM stays active and its schedule keeps running, so the calculated off time can be 0 during a pause, for example because the flow cools down. ADR-250 does not say whether the 5 minutes run on at that moment.

## Decision

While a tolerance band pause holds heating off, the 5 minute count from PWM to continuous does not run.

**Decision Maker:** Sergeant D, register entry 705 (2026-12-25), for release 2.0.0.

The firmware already works this way, so no code changes. Two details are our reading of the code and not part of that decision:

1. **The count starts again from zero.** Minutes that were counted before the pause are lost. The new count starts at the last control tick of the pause, so it can end up to one tick (30 s) less than 5 minutes after heating is allowed again.
2. **The underheat count is cleared too.** This is the other way out of PWM: 180 s with a flow that is too low (ADR-305). It was not part of the question.

How it works: on every control tick of a pause SAT calls `satCycleSkipAutoSwitch()` (`SATcontrol.ino:9575`), which clears the start of all three sustained counts (`satCycleResetSustainGuards()`, `SATcycles.ino:250`). The check of the PWM exits later in the same tick (`SATcontrol.ino:9593`) may set a new start, and the next tick of the pause clears it again. Line numbers are of dev at c62e85b4b.

Everything else in ADR-250 stays: the band decides only the CH bit, and PWM stays active in a pause (entries 361, 384). Outside a pause the 5 minutes also run while the flame is off (entry 492).

## Decision Contract

### Must

- Keep SAT from going to continuous on the 5 minute count while a band pause holds heating off.
- Let the count begin only once the pause ends, give or take one control tick.

### Must Not

- Must not end PWM because of the pause itself (ADR-250).

### Exceptions

- A request at the maximum setpoint still switches PWM to continuous at once, also in a pause. That is a different rule, and entry 705 does not cover it.

### Verification

- By reading the code at the lines above, by two readers.
- No host test in the repository holds this behaviour yet. `tests/test_sat_tolerance_band.py` runs the real control tick and is the place for one: PWM with an off time of 0, a pause longer than 300 s, the mode stays PWM in the pause and becomes continuous about 300 s after it. The same test has to fail on a copy without the call in a pause.

## Alternatives Considered

- **Let the count run on during the pause (option B of the question).** Heating could then resume in continuous. Not chosen (entry 705).
- **Freeze the count and resume it after the pause.** Not asked. It needs extra state for each count, and the situation before a pause of at least 10 minutes says little about the situation after it.

## Consequences

**Benefits**

- A pause never changes the control mode through this count, so SAT resumes in the mode it had.
- It matches the way in: the count from continuous to PWM is also cleared in a pause (entry 410).

**Trade-offs**

- When the boiler really needs continuous heat after a pause, SAT gets there up to 5 minutes later than it would with option B.

**Risks and mitigations**

- *Risk:* the name `satCycleSkipAutoSwitch()` suggests that it only concerns the switch to PWM, so a later change could stop clearing the PWM exits without anyone noticing. *Mitigation:* the host test named under Verification.

## Related Decisions

- **ADR-250** (SAT tolerance band): amended by this record.
- **ADR-305** (mode switching): defines both PWM exits and their times, which stay the same.

## References

- Register entries 361, 384, 410, 492 and 705.
- `src/OTGW-firmware/SATcontrol.ino:9572-9596`, `src/OTGW-firmware/SATcycles.ino:211-219` and `:250-267`.
