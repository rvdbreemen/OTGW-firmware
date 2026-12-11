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

Robert chose on 2026-12-11 to keep it in 2.0.0 and to accept it after the host tests of TASK-3269 (option A, Discord DM 1580815474344722605, relayed by the coordinator). Open Question 2 is answered (entry 619) and Open Question 1 is answered (entry 640, Q-MINSP2a = A). Acceptance waits on the host tests of TASK-3269 (Open Question 3).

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
- **Cold setpoint**: the per-heating-system floor of ADR-199, at origin/dev `fb2ad9bee`. Radiators 28.2, underfloor 22.0 (ADR-311).
- **Flame lit**: `satIsFlameOn()` returns true (`SATcontrol.ino:3200`).
- **Pre-flame branch**: a code path that picks the CS while heating is requested and the flame is not yet lit.

## Context

Sergeant D settled three questions in the register:
- **Entry 561 (Q-MINSP1a, answer A):** there is a user setting for the minimum value that starts heating, default 22.
- **Entry 595 (Q-MINSP1c, answer A):** that value is the lowest setpoint at which the boiler starts, used to light the flame.
- **Entry 596 (Q-MINSP1b, answer A):** it applies only until the flame lights. After that SAT sends its own value, and the PWM off phase still sends 10.

Robert put these in release 2.0.0 (entry 600). The register is private, so this ADR cites the entries by number only.

The firmware at origin/dev `fb2ad9bee` has no such setting: a grep of `src/OTGW-firmware` finds no `minstart`, `min_start` or "minimum start".

Today the CS before ignition comes from two places:
- **PWM ON phase, flame not lit** (`SATcontrol.ino:1725-1730`): the flame-off hold `satPwmFlameOffHold()` (`:1279-1286`) applies. That is the return temperature + `fFlameOffOffset` (the flow temperature on a boiler without a return), floored at the cold setpoint and capped at the max.
- **Continuous start, flame not lit** (`satContinuousSetpoint()`, `:2593-2601`): the same hold, gated by overshoot protection, no hot water, and a request above the cold setpoint. ADR-305 keeps this sequence (entries 344, 347 and 348).

Two other paths:
- Without overshoot protection, the ON phase keeps the previous CS (`:1723`).
- In the no-return start-up window, the PWM ON phase keeps the previous CS (entry 263, `:1729`). The continuous branch of that window (`:2598`) sends the request instead: it returns `satApplyContinuous(pidOutput, previousCS)`, and that function returns `pidOutput` while the flame is off (`:2551-2553`). The code comment at `:2597` says it keeps the previous CS; the code does not.

These paths send a fixed low CS or keep their own value:
- the PWM off phase sends 10 (`:1719`, entry 230);
- the cold cutoff sends `SAT_MIN_SETPOINT` 10 (`:8975`, entry 12);
- hot water keeps the previous CS (`:1714`);
- SAT off and the frost guard (entries 460 and 461) also keep their own values;
- the fault stop sends 10 while the boiler fault bit is set (`:8664`, entries 606 and 623);
- summer simmer and all valves closed send 10 (`:8719`, `:8735`).

The start hold is floored at the cold setpoint (`satPwmFlameOffHold`, `:1283`), so on the hold branches the pre-flame CS is already at least the cold setpoint, and at the default of 22 the new floor changes nothing there for radiators (28.2) or underfloor (22.0). The branches that keep the previous CS or pass the request through (overshoot protection off, `:1723`; the entry-263 no-return window, `:1729` in PWM and `:2598` in continuous) are not clamped today (otgw-docs second read, 2026-12-07); the host test of TASK-3269 AC4 point 5 must show the default changes nothing there either. It changes behaviour only when a user sets a value above their cold setpoint.

Reference only (ADR-292, ADR-329): Alex Wijn's SAT 5.1.0 (`9c2fad9`) has a configurable `minimum_setpoint` (`config_flow.py:303-337`, migration in `__init__.py:137-143`). How 5.1.0 applies it at ignition was not checked for this ADR.

## Decision

SAT gets one user setting, `SATminstartsetpoint`:
- Default 22.0, range 10 (`SAT_MIN_SETPOINT`, `SATcontrol.ino:140`) to 80 (`SAT_MAXTSET_MAX`, `SATtypes.h:538`), step 0.1.
- It is the same value for every heating system.

On the pre-flame branches only, the CS SAT sends is at least this value. The existing cap `satEffectiveMaxSetpoint()` still applies.

Once `satIsFlameOn()` is true, the floor no longer applies and SAT sends its own value (entry 596).

The paths that send a fixed low CS are never lifted: the PWM off phase, the cold cutoff, hot water, SAT off, the frost guard, the fault stop, summer simmer and all valves closed.

**Combining it with the cold-setpoint floor** (Open Question 1): the rule is the pre-flame floor = max(cold setpoint, `SATminstartsetpoint`). That keeps ADR-199's floor (entry 7), so the default 22 changes nothing for anyone. Sergeant D chose this rule on 2026-12-11: Q-MINSP2a = A (entry 640, Open Question 1).

**The continuous start hold** is floored too: before the flame lights SAT sends the higher of the start hold and the user value, and at flame-on the old hold (without the user value) stays for the usual 20 s (`fModSupDelay`, default 20.0 at `SATtypes.h:561`). Sergeant D answered this as Q-MINSP2b = A (entry 619, Open Question 2). Entry 640 gives that max() reading, so entry 619 stands. In the code at origin/dev `fb2ad9bee` this means the floor goes on the value returned before the flame lights (`SATcontrol.ino:2600`), not into `_sat_contFlameOffHold` (`:2599`): after flame-on the 20 s window returns that variable on a boiler with a return temperature (`:2604`; a no-return boiler recomputes the hold there), so a floored copy would keep the user value past the flame-on edge. The no-return flood also writes the hold into that variable after flame-on (`:1957-1959`). The PWM ON branch has the same shape: it stores the hold at `:1730`, returns it at `:1731` and returns the stored value after flame-on at `:1737`, so its floor also goes on the returned value only.

## Decision Contract

### Must

- Apply the floor on the pre-flame branches:
  - the PWM ON hold before ignition (`SATcontrol.ino:1725-1730`; all line numbers in this ADR are at origin/dev `fb2ad9bee`);
  - the PWM ON path without overshoot protection (`:1723`) while the flame is not lit;
  - the continuous start hold (`satContinuousSetpoint`, `:2595-2601`);
  - continuous without overshoot protection while the flame is not lit.
- Apply it at the branch, not inside `satPwmFlameOffHold()`. That function is also called after flame-on on the no-return path (`:1737`, and `:2604` in `satContinuousSetpoint`), where the floor must not apply.
- Drop the floor on the first tick with `satIsFlameOn()` true.
- Expose the setting with the same name in settings, REST, MQTT (setting command and retained topic), settings help and the web UI.

### Must Not

- Lift the PWM off phase CS 10, the cold cutoff CS 10, the hot-water CS, the CS of SAT off or of the frost guard, the fault-stop CS 10, or the summer-simmer and valves-closed CS 10.
- Floor the no-return start-up window of entry 263 (`:1729`, `:2598`) unless Sergeant D says so (TASK-3269 AC7).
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
- **Alternative B: the user value replaces the cold-setpoint floor before ignition.** Rejected. With a user value below the cold setpoint (for example 15 on radiators), the pre-flame CS would drop below 28.2, against entry 7's floor. That is a behaviour change nobody asked for, and Sergeant D chose A, not this option (entry 640, Open Question 1).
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

- [x] OQ1 (Sergeant D, through BlueFlame, TASK-3269 AC8): before the flame lights, is the floor the higher of the cold setpoint and the user value (max), or does the user value replace the cold-setpoint floor? Asked on 2026-12-10 as Q-MINSP2a (Discord 1580483896150073479; A = the higher of the two, B = the user value replaces the floor). His reply (entry 618) names one start value and no option letter, so it is not recorded as A. A short re-ask followed (Discord 1580510892246835294; A = never below the cold setpoint of the heating system, 28.2 radiators and 22 underfloor, and the user value can only raise it; B = always 28.2, also for underfloor, whatever the user sets). No answer to the re-ask is recorded. Sergeant D later posted a bare "A" without reply link (Discord 1580545901640810570, 2026-12-10); entry 627 records it as not resolved, and the re-ask is one of the two questions it may answer. BlueFlame's question which one it answers (Discord 1580546390612770859) has no reply. Asked a third time on 2026-12-11 as number 3 of 18 in BlueFlame's round (Discord 1580912461723209739, 11:41:42 UTC, read back by the architect from #dev-sat-mqtt on 2026-12-11); no reply from Sergeant D in the channel up to BlueFlame's update of 13:51:45 UTC. Why it stays open although entry 618 names it in its Task line: that entry quotes free text without an option letter, so ticking OQ1 would record a choice he did not make (`scripts/sat_open_questions.py:20-21` names this case). Still open. — **Answered 2026-12-11 by Agent: Claude (otgw-architect):** A, the higher of the two: before the flame lights the floor is never lower than the cold setpoint of the heating system (28.2 radiators, 22 underfloor), and the user value can only raise it. Sergeant D replied "A" on 2026-12-11 at 19:04:51 UTC to the re-post of the question (Discord 1581023981207814265, a reply to 1581023706434769049; the reply link was read back through the Discord REST API by the coordinator; register entry 640). That is the max() rule of the Decision. The release, 2.0.0, comes from entries 600 and 634, not from this answer.
- [x] OQ2 (Sergeant D): is the continuous start hold of entry 348 (return + 18 while the flame is off) floored by the user value too, so the CS is max(hold, user value)? This ADR assumes yes, because both are pre-flame branches. — **Answered 2026-12-11 by Agent: Claude (otgw-architect):** Yes. Sergeant D answered Q-MINSP2b = A on 2026-12-10 (Discord 1580510375902973993, a reply to 1580483905562218551; register entry 619): before the flame lights SAT sends the higher of the continuous start hold and the user value; at flame-on the user value ends and the old hold stays for fModSupDelay. Entry 619 holds under the max() reading of OQ1, which entry 640 gives (entry 618 named one start value and left OQ1 open). See Decision.
- [ ] OQ3 (Robert): acceptance after the host tests of TASK-3269 and the answer to OQ1.

## Related Decisions

- **ADR-199 (SAT cold state and CH-enable rule)**: amended. The cold setpoint stays the CH-enable threshold and the pre-flame floor. This ADR adds a user floor on the pre-flame branches only.
- **ADR-311 (underfloor cold setpoint 22)**: unchanged. The default 22 equals the underfloor cold setpoint.
- **ADR-305 (start in continuous, the entry-348 start sequence kept)**: the continuous start hold is one of the floored branches; its sequence is unchanged.

## References

- Register entries 7, 12, 98, 230, 263, 344, 347, 348, 460, 461, 560, 561, 595, 596, 600, 618, 619, 627, 634, 640 (private register, `docs/sat/decisions/`).
- Discord #dev-sat-mqtt: Q-MINSP2a 1580483896150073479, its re-ask 1580510892246835294, Q-MINSP2b 1580483905562218551, Sergeant D's replies 1580510206977114113 and 1580510375902973993, the unlinked "A" 1580545901640810570 and BlueFlame's follow-up 1580546390612770859 (opened 2026-12-11); the re-post of Q-MINSP2a 1581023706434769049 and Sergeant D's answer 1581023981207814265 (entry 640).
- Robert's choice: Discord DM 1580815474344722605 (option A, relayed by the coordinator; entry 634).
- `src/OTGW-firmware/SATcontrol.ino` at origin/dev `fb2ad9bee` (re-read on 2026-12-11; earlier versions of this ADR cited `14ef11e05` and `977ed9940`):
  - `:140` (`SAT_MIN_SETPOINT`), `:1279-1286` (`satPwmFlameOffHold`, floor `:1283`), `:1714-1730` (`satApplyPWM` pre-flame branches), `:1730-1737` (PWM ON hold);
  - `:1957-1959` (no-return flood), `:2593-2606` (`satContinuousSetpoint`), `:3200` (`satIsFlameOn`);
  - `:8664` (fault stop), `:8719` (summer simmer), `:8735` (valves closed), `:8975` (cold cutoff).
- `src/OTGW-firmware/SATtypes.h` at origin/dev `fb2ad9bee`: `:538` (`SAT_MAXTSET_MAX`), `:561` (`fModSupDelay`).
- Alex Wijn's SAT 5.1.0 (`9c2fad9`): `custom_components/sat/config_flow.py:303-337`, `custom_components/sat/__init__.py:137-143`.
- TASK-3269 (implementation).
