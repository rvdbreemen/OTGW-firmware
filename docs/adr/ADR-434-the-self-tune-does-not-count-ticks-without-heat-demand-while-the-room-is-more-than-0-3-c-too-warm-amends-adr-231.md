---
id: "ADR-434"
title: "The self-tune does not count ticks without heat demand while the room is more than 0.3 C too warm (amends ADR-231)"
status: "Accepted"
date: "2026-12-30"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-231"
  - "ADR-412"
topics:
  - "sat"
  - "heating curve self-tune"
  - "clean hour exclusions"
  - "night setback"
aliases:
  - "TASK-3948"
  - "no-demand ticks"
components:
  - "The rule that decides which hours the self-tune counts"
symbols:
  - "satTuneTickReason"
  - "satOwnChOn"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-434 The self-tune does not count ticks without heat demand while the room is more than 0.3 C too warm (amends ADR-231)

## Status

Accepted, 2026-12-30.

## Status History

```yaml
status_history:
  - date: 2026-12-30
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-30
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Accepted by Robert by Discord DM 1587905427188879415: \"Q14: ADR-434 geaccepteerd, met optie B\" (accept now with 0.3 C; a later correction by Sergeant D needs a new change)"
    changed_via: adr-kit lifecycle
```

## Context

Terms: SAT (Smart Autotune Thermostat), PWM (pulse width modulation: SAT heats in bursts with pauses in between), CH (central heating, here the bit that allows heating), PID (proportional, integral, derivative: the controller that turns the room error into a water temperature), tick (one control step, 30 seconds).

The self-tune of SAT compares the water temperature that SAT asks for with the heating curve, and moves the coefficient of the curve a little when they differ for long enough. An hour counts when at least 90 % of its ticks are clean (ADR-234).

After a night setback the room is far too warm for hours, and SAT asks for no heat. That says nothing about the curve. Still those ticks can count:

- Outside PWM they are already left out: with CH on and no flame as `flame_off`, and with the modulation at or below the minimum as `min_mod` (`satTuneTickReason()`).
- In PWM on a gas boiler ADR-231, Decision point 2, skips both of those reasons, because pauses belong to PWM. SAT stays in PWM mode during the cold cutoff and a tolerance band pause. So these ticks count as warm-up, with a request of 10 against a much higher curve.

In the field case behind the question the request was 10 C and the curve about 27 C, a difference of about -17 C. The self-tune lowered the coefficient step by step to its lowest value, 0.1. TASK-3695 describes the same symptom. ADR-412 leaves out the time after a target change, but for 4 hours at most, and a room can stay too warm longer than that.

Code references are at origin/dev 3f6dcf95f, `src/OTGW-firmware/SATcontrol.ino` and `SATcurveTune.h`.

## Decision

A tick does not count for the self-tune when the room is more than 0.3 C above the target and SAT itself asks for no heat.

**Decision Maker:** Sergeant D (SAT design owner), for the rule and for its condition. They chose A on 2026-12-30 (entry 714 of the private register of SAT decisions). The question had described the signal of the self-tune wrongly, so it was asked again with the right description and with the condition of point 1 (Q-SELFTUNESETBACK2). The answer was again A, on the same day (message 1587820143998935091, passed on by OMP-Coordinator). On a separate question about the room condition they answered B, also on that day: more than 1.0 C above the target stays a condition, together with no heat demand (message 1587823567964344442, passed on by OMP-Coordinator). Measurement 2 below then showed that 1.0 C does not solve the setback. On the question with those numbers they chose 0.3 C, again on that day (message 1587832439437525014, read by Claude-docs). A correction with the price of 0.3 C was posted 32 seconds after that answer; see the open question. The other details are by Agent: Claude (otgw-architect).

1. **The condition.** The room error is known, it is below -0.3 C (target minus room), and SAT's own CH is off. In code: `isfinite(in.error) && in.error < -0.3f && !in.chOn`.
2. **CH, not the flame.** A burst that waits for its flame does ask for heat, so the flame is the wrong sign. `chOn` comes from `satOwnChOn()` (`:717`), which does not count a CH that only the frost guard asked for.
3. **All modes and all heat sources.** The rule makes a difference in PWM on a gas boiler. Elsewhere such ticks are nearly always left out already.
4. **An own reason,** `no_demand`, the last one in the order, after `target_change`. A tick with another reason keeps that reason, so the counter shows what this rule costs.
5. **An own constant** for the 0.3 C. `SAT_CT_SETTLE_ERR_C` has the same value, but decides when the room has settled after a target change (ADR-412). The two were decided apart and can change apart.

The heating itself does not change: only what the self-tune counts.

This narrows entries 316 and 322. They let every PWM pause on a gas boiler count; now a pause does not count while the room is more than 0.3 C too warm.

## Decision Contract

### Must

- Judge the condition per tick, with SAT's own CH.
- Add the new reason just before `SATT_COUNT`, so that the numbers of the other reasons stay.
- Show the reason in the log, in the REST API and on MQTT, like the other reasons.
- Do the two measurements under Verification before the code is committed.

### Must Not

- Leave out ticks because the flame is off.
- Leave out a tick with an unknown room error because of this rule; `no_room` is there for that.
- Change the 90 % rule, the phases or the signal.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080). The gate is `tests/test_sat_curve_selftune.py` with new cases on the real code:

- In PWM on a gas boiler, room 0.5 C and 1.5 C too warm, CH off, longer than the 4 hours of ADR-412: the ticks count on the old code and do not count on the new. Outside PWM the old code already leaves them out, so a test there proves nothing.
- A PWM pause with the room 0.2 C too warm still counts. A burst that waits for its flame still counts.

Two measurements in the closed loop, before the commit, were set up for the first limit, 1.0 C:

1. **A curve that really is too steep, without a setback.** The room is then more than 1.0 C too warm in PWM. With CH off for more than about 10 % of an hour that hour does not count, so the self-tune may never lower this curve.
2. **A setback after which the room stays 0.3 to 1.0 C too warm.** Those ticks still count with a large negative difference, so the coefficient may still go down.

When one of them shows the problem, it goes to Sergeant D as a new question with the numbers. The rule is not changed on our own.

**Result, 2026-12-30** (Claude-dev; the real control loop around a model of one house, 24 days per run; the tables were checked against the raw runs for this record):

1. *Too steep, no setback.* Starts of 0.5, 1.0 and 2.0, three seeds, 40 and 100 h: 18 runs. With a limit of 1.0 C and with 0.3 C every run ends the same as with the code of today, and the rule left out no hour, because the room is at most 0.12 C too warm there (hour values, one seed). The coefficient ends at 0.68 to 0.85, except in one run (start 2.0, 40 h), which stays at 2.0 with the code of today too: only 10 of 575 hours count there. Starts of 3.0 and 5.0 also stay where they are with the code of today; those were not run with 0.3 C. So without a setback and without free heat neither limit blocks a curve that is too steep.
2. *Setback.* **The problem shows.** The start of 0.8 is right for this house. Final coefficient, three seeds:

| Night, time constant of the house | Code of today | Limit 1.0 C | Limit 0.3 C (decided) |
|---|---|---|---|
| 17 C, 40 h | 0.40 0.38 0.40 | 0.40 0.38 0.40 | 0.80 0.80 0.80 |
| 18 C, 40 h | 0.20 0.60 0.60 | 0.20 0.60 0.60 | 0.80 0.80 0.80 |
| 17 C, 60 h | 0.40 0.40 0.40 | 0.80 0.80 0.80 | 0.80 1.00 0.80 |
| 18 C, 60 h | 0.40 0.40 0.40 | 0.60 0.40 0.40 | 0.80 0.80 0.80 |

With 1.0 C the coefficient still goes down in three of the four cases. The limit of 0.3 C has a price: with free heat and a start of 2.0 (40 h) the curve stayed at 2.0, where the code of today goes far too low (0.19 and 0.46).

Limits: one kind of house, always in PWM, no hot water, and no hours left out because of the sun. It is a model, not a field measurement.

## Alternatives Considered

- **Count these ticks, as now.** The self-tune then lowers a good curve after a setback.
- **Leave out every PWM pause.** That takes back entries 316 and 322. A house that heats in PWM most of the time would then hardly get a counted hour.
- **Lengthen the 4 hours of ADR-412.** It starts only after a target change, so it does not help when the sun or a fireplace warms the room. A longer time also costs hours that are fine; a limit of 6 hours already stopped the self-tune in half of the slow cases there.
- **Use the flame instead of CH.** Then the wait for ignition in a burst is left out too, while SAT does ask for heat.
- **A limit of 1.0 C.** The first choice of Sergeant D. It leaves out fewer hours, but in measurement 2 the coefficient still went down in three of the four cases.

## Consequences

**Positive:**

- Hours in which a room that is more than 0.3 C too warm cools down no longer pull the coefficient down.
- The counter of the new reason shows how often this happens.

**Negative:**

- The rule works on one side only: a room that is too cold still counts. Entry 174 turned down such a one-sided rule for another case. In measurement 1 it did no harm.
- With free heat a curve that is too steep can stay too steep; see the risk below.
- The self-tune learns more slowly in houses that are often too warm.

**Risks and mitigations**

- *Risk:* a curve that is too steep stays too steep. An hour needs 90 % clean ticks (ADR-234), so about 6 minutes without heat demand in a room that is more than 0.3 C too warm already drop the whole hour. *Mitigation:* measurement 1 did not show this. With free heat it did happen: a start of 2.0 stayed at 2.0 (40 h), because only 8 to 10 of 575 hours counted. With a setback and a slow house (100 h) the coefficient came down less far in the same time, to 1.2 instead of 0.8. The counter of `no_demand` shows in the field how many hours are lost this way.

## Open Questions

- [x] **Does Sergeant D keep 0.3 C after the correction?** Not answered when this record was accepted. The question they answered did not name the price with free heat, nor that the numbers come from a model of one house; they were asked again on 2026-12-30 (message 1587833342685089956). Robert chose not to wait: "Q14: ADR-434 geaccepteerd, met optie B" (message 1587905427188879415, the same day). Option B was: accept now with 0.3 C, and when Sergeant D corrects it later, a new change is needed. That change is then a new record that amends this one.
- [x] **Which firmware made the field case?** Not known, and the decision does not depend on it. When it is older than ADR-412, that decision may already solve a part of that case, but measurement 2 ran on code that has ADR-412 and still shows the problem.

## Related Decisions

- **ADR-231**: amended, Decision point 2: one more exclusion for a PWM tick on a gas boiler.
- **ADR-412**: the settle time after a target change. Unchanged; this rule works after it.
- **ADR-234**: the 90 % rule. Unchanged.
- **ADR-205**, **ADR-228**: the self-tune and its phases. Unchanged.
- **ADR-381**: the frost guard, whose CH does not count as heat demand of SAT.

## References

- TASK-3948 (this change), TASK-3949 (the web page), TASK-3695 (the same symptom).
- Register entries 174, 316, 322, 340 and 714, and the two later answers of 2026-12-30 named under Decision (their entry numbers were not known when this was written).
- `satTuneTickReason()` (`SATcontrol.ino:7813`), `satOwnChOn()` (`:717`), the reasons in `SATcurveTune.h:97-101`.
