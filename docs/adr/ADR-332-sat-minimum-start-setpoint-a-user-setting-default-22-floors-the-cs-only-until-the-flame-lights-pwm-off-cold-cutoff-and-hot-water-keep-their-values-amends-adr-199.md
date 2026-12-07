---
id: "ADR-332"
title: "SAT minimum start setpoint: a user setting, default 22, floors the CS only until the flame lights; the PWM off phase, cold cutoff and hot water keep their values (amends ADR-199)"
status: "Proposed"
date: "2026-12-07"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-199"
  - "ADR-305"
  - "ADR-311"
topics:
  - "sat"
  - "cold-setpoint"
  - "start-setpoint"
  - "ignition"
aliases:
  - "entry 561"
  - "entry 595"
  - "entry 596"
  - "Q-MINSP1a"
  - "Q-MINSP1b"
  - "Q-MINSP1c"
  - "SATminstartsetpoint"
  - "minimum start value"
components:
  - "SAT pre-flame control setpoint floor"
symbols:
  - "SATminstartsetpoint"
  - "satPwmFlameOffHold"
  - "satContinuousSetpoint"
  - "satIsFlameOn"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-332 SAT minimum start setpoint: a user setting, default 22, floors the CS only until the flame lights; the PWM off phase, cold cutoff and hot water keep their values (amends ADR-199)

## Status

Proposed, 2026-12-07. This ADR amends ADR-199 (Accepted, SAT cold state and CH-enable rule), on one point only: the control setpoint (CS) SAT sends before the flame lights. It is guideline-level (ADR-080): the host tests named in TASK-3269 are to check it.

Release 2.0.0, by register entry 600 (Robert van den Breemen, maintainer).

Acceptance waits on three things:
- the answer to Open Question 1, put to Sergeant D;
- the host tests of TASK-3269;
- Robert's yes.

## Status History

```yaml
status_history:
  - date: 2026-12-07
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal for TASK-3269 (register entries 561, 595, 596, 600); coordinator order 19:52 after Robert's 'highest priority to SAT tasks'"
    changed_via: adr-kit
```

## Terms

- SAT (Smart Autotune Thermostat): the firmware's own boiler controller. PWM (pulse-width modulation): SAT's on/off burn mode, with an ON and an off phase.
- **CS**: the control setpoint, the flow temperature SAT asks the boiler for (OpenTherm MsgID 1).
- **Cold setpoint**: the per-heating-system floor of ADR-199, at origin/dev `14ef11e05`. Radiators 28.2, underfloor 22.0 (ADR-311).
- **Flame lit**: `satIsFlameOn()` returns true (`SATcontrol.ino:3156`).
- **Pre-flame branch**: a code path that picks the CS while heating is requested and the flame is not yet lit.

## Context

Sergeant D settled three questions in the register:
- **Entry 561 (Q-MINSP1a, answer A):** there is a user setting for the minimum value that starts heating, default 22.
- **Entry 595 (Q-MINSP1c, answer A):** that value is the lowest setpoint at which the boiler starts, used to light the flame.
- **Entry 596 (Q-MINSP1b, answer A):** it applies only until the flame lights. After that SAT sends its own value, and the PWM off phase still sends 10.

Robert put these in release 2.0.0 (entry 600). The register is private, so this ADR cites the entries by number only.

The firmware at origin/dev `14ef11e05` has no such setting: a grep of `src/OTGW-firmware` finds no `minstart`, `min_start` or "minimum start".

Today the CS before ignition comes from two places:
- **PWM ON phase, flame not lit** (`SATcontrol.ino:1716-1721`): the flame-off hold `satPwmFlameOffHold()` (`:1270-1278`) applies. That is the return temperature + `fFlameOffOffset` (the flow temperature on a boiler without a return), floored at the cold setpoint and capped at the max.
- **Continuous start, flame not lit** (`satContinuousSetpoint()`, `:2557-2565`): the same hold, gated by overshoot protection, no hot water, and a request above the cold setpoint. ADR-305 keeps this sequence (entries 344, 347 and 348).

Two other paths:
- Without overshoot protection, the ON phase keeps the previous CS (`:1714`).
- In the no-return start-up window, the previous CS is kept (entry 263, `:1720` and `:2562`).

Four paths send a fixed low CS:
- the PWM off phase sends 10 (`:1710`, entry 230);
- the cold cutoff sends `SAT_MIN_SETPOINT` 10 (`:8916`, entry 12);
- hot water keeps the previous CS (`:1705`);
- SAT off and the frost guard (entries 460 and 461) also keep their own values.

The start hold is floored at the cold setpoint (`satPwmFlameOffHold`, `:1275`), so on the hold branches the pre-flame CS is already at least the cold setpoint, and at the default of 22 the new floor changes nothing there for radiators (28.2) or underfloor (22.0). The branches that keep the previous CS (overshoot protection off, `:1714`; the entry-263 no-return window, `:1720`, `:2562`) are not clamped today (otgw-docs second read, 2026-12-07); the host test of TASK-3269 AC4 point 5 must show the default changes nothing there either. It changes behaviour only when a user sets a value above their cold setpoint.

Reference only (ADR-292, ADR-329): Alex Wijn's SAT 5.1.0 (`9c2fad9`) has a configurable `minimum_setpoint` (`config_flow.py:303-337`, migration in `__init__.py:137-143`). How 5.1.0 applies it at ignition was not checked for this ADR.

## Decision

SAT gets one user setting, `SATminstartsetpoint`:
- Default 22.0, range 10 (`SAT_MIN_SETPOINT`, `SATcontrol.ino:140`) to 80 (`SAT_MAXTSET_MAX`, `SATtypes.h:537`), step 0.1.
- It is the same value for every heating system.

On the pre-flame branches only, the CS SAT sends is at least this value. The existing cap `satEffectiveMaxSetpoint()` still applies.

Once `satIsFlameOn()` is true, the floor no longer applies and SAT sends its own value (entry 596).

The paths that send a fixed low CS are never lifted: the PWM off phase, the cold cutoff, hot water, SAT off and the frost guard.

**Combining it with the cold-setpoint floor** (Open Question 1): the proposed rule is the pre-flame floor = max(cold setpoint, `SATminstartsetpoint`). That keeps ADR-199's floor (entry 7), so the default 22 changes nothing for anyone. This is our reading, not a recorded decision. TASK-3269 AC8 puts it to Sergeant D before any code is written.

## Decision Contract

### Must

- Apply the floor on the pre-flame branches:
  - the PWM ON hold before ignition (`SATcontrol.ino:1716-1721`);
  - the PWM ON path without overshoot protection (`:1714`) while the flame is not lit;
  - the continuous start hold (`satContinuousSetpoint`, `:2559-2565`);
  - continuous without overshoot protection while the flame is not lit.
- Apply it at the branch, not inside `satPwmFlameOffHold()`. That function is also called after flame-on on the no-return path (`:1725`, `satContinuousSetpoint`), where the floor must not apply.
- Drop the floor on the first tick with `satIsFlameOn()` true.
- Expose the setting with the same name in settings, REST, MQTT (setting command and retained topic), settings help and the web UI.

### Must Not

- Lift the PWM off phase CS 10, the cold cutoff CS 10, the hot-water CS, the CS of SAT off or of the frost guard.
- Floor the no-return start-up window of entry 263 (`:1720`, `:2562`) unless Sergeant D says so (TASK-3269 AC7).
- Change any CS for a user who leaves the default 22.

### Exceptions

- None beyond the Must Not list.

### Verification

Host tests on the real control code (TASK-3269 AC4), red on origin/dev and green on the fix, with a user value of 35 on radiators:
- before flame-on, the CS is at least 35 in PWM ON and in a continuous start;
- after flame-on, SAT's own CS returns, and a mutant that keeps the floor goes red;
- the PWM off phase sends 10;
- the cold cutoff sends 10;
- at the default 22, the CS is identical to origin/dev on every path, for radiators and underfloor.

## Alternatives Considered

- **Alternative A: no new setting; leave the cold-setpoint floor as the only pre-flame floor.** Rejected: entries 561, 595 and 596 ask for a user setting, and entry 600 puts it in 2.0.0.
- **Alternative B: the user value replaces the cold-setpoint floor before ignition.** Rejected for now. With a user value below the cold setpoint (for example 15 on radiators), the pre-flame CS would drop below 28.2, against entry 7's floor. That is a behaviour change nobody asked for. It stays open until Sergeant D answers Open Question 1.
- **Alternative C: apply the floor inside `satPwmFlameOffHold()`.** Rejected: that function also runs after flame-on on the no-return path, so the floor would outlive the flame-on edge, against entry 596.
- **Alternative D: one value per heating system.** Rejected by the coordinator's design note (TASK-3269 AC7, 2026-12-04 23:03): one value for all systems. The cold setpoint already carries the per-system difference.

## Consequences

**Positive:**

- A user whose boiler only lights at a higher flow temperature can set that value. SAT then asks for it until the flame lights and steers normally afterwards (entries 595, 596).
- No change for a user who sets nothing: at the default 22 the max() rule keeps every CS as it is today.

**Negative:**

- **More settings surface:** one more setting in REST, MQTT, the UI and the docs.
- **Possible conflict with the no-return window** (entry 263). It is kept out until Sergeant D decides.
- **A high user value raises the ignition CS on every start.** With overshoot protection this is the hold before ignition. The floor ends at flame-on, so the steady-state CS is SAT's own.
- **Not verified on a real boiler.** The bench can show the CS sequence, not that a boiler lights more reliably.

## Open Questions

- [ ] OQ1 (Sergeant D, through BlueFlame, TASK-3269 AC8): before the flame lights, is the floor the higher of the cold setpoint and the user value (max), or does the user value replace the cold-setpoint floor?
- [ ] OQ2 (Sergeant D): is the continuous start hold of entry 348 (return + 18 while the flame is off) floored by the user value too, so the CS is max(hold, user value)? This ADR assumes yes, because both are pre-flame branches.
- [ ] OQ3 (Robert): acceptance after the host tests of TASK-3269 and the answer to OQ1.

## Related Decisions

- **ADR-199 (SAT cold state and CH-enable rule)**: amended. The cold setpoint stays the CH-enable threshold and the pre-flame floor. This ADR adds a user floor on the pre-flame branches only.
- **ADR-311 (underfloor cold setpoint 22)**: unchanged. The default 22 equals the underfloor cold setpoint.
- **ADR-305 (start in continuous, the entry-348 start sequence kept)**: the continuous start hold is one of the floored branches; its sequence is unchanged.

## References

- Register entries 7, 12, 98, 230, 263, 344, 347, 348, 460, 461, 561, 595, 596, 600 (private register, `docs/sat/decisions/`).
- `src/OTGW-firmware/SATcontrol.ino` at origin/dev `14ef11e05`:
  - `:140` (`SAT_MIN_SETPOINT`), `:1270-1278` (`satPwmFlameOffHold`), `:1705-1721` (`satApplyPWM` pre-flame branches);
  - `:2557-2565` (`satContinuousSetpoint`), `:3156` (`satIsFlameOn`), `:8916` (cold cutoff).
- `src/OTGW-firmware/SATtypes.h:537` (`SAT_MAXTSET_MAX`).
- Alex Wijn's SAT 5.1.0 (`9c2fad9`): `custom_components/sat/config_flow.py:303-337`, `custom_components/sat/__init__.py:137-143`.
- TASK-3269 (implementation).
