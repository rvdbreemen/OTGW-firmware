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
  - "entry 619"
  - "entry 640"
  - "entry 649"
  - "entry 672"
  - "Q-MINSP1a"
  - "Q-MINSP1b"
  - "Q-MINSP1c"
  - "Q-MINSP3"
  - "SATminstartsetpoint"
  - "minimum start value"
components:
  - "SAT pre-flame control setpoint floor"
symbols:
  - "SATminstartsetpoint"
  - "satPwmFlameOffHold"
  - "satContinuousSetpoint"
  - "satApplyPWM"
  - "satIsFlameOn"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-332 SAT minimum start setpoint: a user setting, default 22, floors the CS only until the flame lights; the PWM off phase, cold cutoff and hot water keep their values (amends ADR-199)

## Status

Proposed, 2026-12-07; rewritten 2026-12-16 after an Opus second reader (six findings, all answered in this text); updated 2026-12-16 for Sergeant D's answer Q-MINSP3 = A (register entry 672); updated again 2026-12-16 after a second Opus reader (fixes below) and Robert's answers on OQ3 and OQ5. This ADR amends ADR-199 (Accepted, SAT cold state and CH-enable rule), on one point only: the control setpoint (CS) SAT sends before the flame lights. It is guideline-level (ADR-080): the host tests named in TASK-3269 are to check it.

Release 2.0.0, by register entry 600 (Robert van den Breemen, maintainer) and, for the continuous start hold, entry 649.

What is decided and what is open:
- Decided by the register: the setting and its default 22 (entry 561), the floor only until the flame lights (entry 596), the max() with the cold setpoint on the start-hold branches (entry 640), the continuous start hold floored too (entries 619 and 649), and the same max() on the branches that have no start hold (overshoot protection off, PWM idle without a flow temperature): Sergeant D answered Q-MINSP3 = A on 2026-12-16 (entry 672, a one-letter reply, read by us as option A as worded).
- Not decided by the register: the range 10 to 80 and the step 0.1. They are a design choice of TASK-3269; entries 595, 596 and 640 list range and step as open; the range is in the lane code (`b262b4978:src/OTGW-firmware/data/v2.js:1318`, "10 to 80, default 22"); the step was not checked.
- Split out, not part of this decision (OQ5, TASK-3453): the continuous no-return start-up window sends the request while entry 263 says the previous CS is kept. Branches 3 and 6 stay unfloored by the Must Not, whatever TASK-3453 finds.
- Answered, Robert (OQ3): accept now; the host tests of TASK-3269 are a gate for closing TASK-3269, not for the acceptance.

Robert chose on 2026-12-11 to keep it in 2.0.0 and to accept it after the host tests of TASK-3269 (option A, Discord DM 1580815474344722605, relayed by the coordinator; entry 634). That choice is replaced on 2026-12-16 by his answer, interactive in the coordinator session, to the question when to accept: "Nu accepteren, tests als taakgate (Recommended)", his words as the coordinator quoted them. The ADR becomes Accepted now; the host tests named under Verification stay a condition to close TASK-3269; if a test result changes the decision, a superseding ADR follows.

## Status History

```yaml
status_history:
  - date: 2026-12-07
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal for TASK-3269 (register entries 561, 595, 596, 600); coordinator order 19:52 after Robert's 'highest priority to SAT tasks'"
    changed_via: adr-kit
  - date: 2026-12-16
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Rewritten after an Opus second reader, then updated for Sergeant D's Q-MINSP3 = A (entry 672) and, after a second Opus reader, for Robert's answers of 2026-12-16 (OQ3 accept now with the host tests as a task gate; OQ5 split out to TASK-3453); cites re-anchored at origin/dev 405bf61da"
    changed_via: adr-kit
```

## Terms

- SAT (Smart Autotune Thermostat): the firmware's own boiler controller. PWM (pulse-width modulation): SAT's on/off burn mode, with an ON and an off phase.
- **CS**: the control setpoint, the flow temperature SAT asks the boiler for (OpenTherm MsgID 1).
- **Cold setpoint**: the per-heating-system floor of ADR-199 (`satGetColdSetpoint()`, `SATcontrol.ino:456`): radiators 28.2, underfloor 22.0 (ADR-311).
- **Flame lit**: `satIsFlameOn()` returns true (`SATcontrol.ino:3231`).
- **Pre-flame branch**: a code path that picks the CS while heating is requested and the flame is not yet lit.
- **Hold branch**: a pre-flame branch that computes a start value, the flame-off hold of `satPwmFlameOffHold()` (return temperature + `fFlameOffOffset`, floored at the cold setpoint).
- **Carry branch**: a pre-flame branch with no start hold. It keeps the previous CS or passes the request through unchanged.
- All firmware line numbers in this ADR are at origin/dev `405bf61da` (read after fetch, 2026-12-16; `SATcontrol.ino` has no change before line 6438 since `b600c9e57`, `SATtypes.h` one changed line (line 4, no shift), and the five cites after line 8572 were moved by +36 on 2026-12-16) unless a lane commit is named. Comparisons with thermo-nova name version 7beaaf5 (`custom_components/sat/heating_control.py`); Alex Wijn's SAT 5.1.0 is `9c2fad9` and is a reference only (ADR-292, ADR-329).

## Context

Sergeant D settled three questions in the register:
- **Entry 561 (Q-MINSP1a, answer A):** there is a user setting for the minimum value that starts heating, default 22.
- **Entry 595 (Q-MINSP1c, answer A):** that value is the lowest setpoint at which the boiler starts, used to light the flame.
- **Entry 596 (Q-MINSP1b, answer A):** it applies only until the flame lights. After that SAT sends its own value, and the PWM off phase still sends 10.

Robert put these in release 2.0.0 (entry 600). The register is private, so this ADR cites the entries by number only.

origin/dev has no such setting: a grep of `src/OTGW-firmware` finds no `minstart`, `min_start` or "minimum start". The implementation lives on two lane branches that are not on origin/dev: `lane/sat-minstart` (`85c0855ca`, the setting and its plumbing) and `lane/sat-minstart-2` (`b262b4978`, the floor in the control code).

### The pre-flame branches today (origin/dev `405bf61da`)

| # | Branch | Where | Kind | CS sent while the flame is off |
|---|--------|-------|------|--------------------------------|
| 1 | PWM idle, no flow temperature | `SATcontrol.ino:1723-1724`, then `satApplyContinuous` flame-off return `:2583-2584` | carry | the request (`pidOutput`) |
| 2 | PWM ON, overshoot protection off | `:1735` | carry | the previous CS. thermo-nova 7beaaf5 `heating_control.py:385` also returns without an override |
| 3 | PWM ON, no-return start-up window (entry 263) | `:1741` | carry | the previous CS. thermo-nova 7beaaf5 `heating_control.py:392-395` |
| 4 | PWM ON, start hold | `:1742-1743`, `satPwmFlameOffHold` `:1279-1286` (floor `:1283`) | hold | return + offset, at least the cold setpoint |
| 5 | Continuous, start hold | `satContinuousSetpoint` `:2626-2631` | hold | the same hold, gated by overshoot protection, no hot water, request above the cold setpoint (ADR-305; entries 344, 347, 348) |
| 6 | Continuous, no-return start-up window | `:2629` | carry | the request (code). The comment at `:2628` says "it keeps the previous CS" |
| 7 | Continuous, overshoot protection off | falls through to `:2646` | carry | the request (`satApplyContinuous` flame-off return `:2583-2584`) |

Two facts about this table:
- Branch 6 contradicts entry 263 as the code comment reads it. Entry 263 (maintainer decision, 2026-11-04) says that in the window before the return temperature is known "the flame-off hold keeps the previous CS", as thermo-nova 7beaaf5 does (`heating_control.py:392-395`). `:2629` calls `satApplyContinuous(pidOutput, previousCS)`, and that function returns `pidOutput` as soon as the flame is off (`:2583-2584`). Whether entry 263 was meant for the continuous mode as well is not written in the entry. No task follows this mismatch yet (OQ5).
- On the hold branches (4, 5) the CS is already at least the cold setpoint, so at the default 22 the new floor changes nothing there, for radiators (28.2) and for underfloor (22.0). The carry branches (1, 2, 3, 6, 7) are not clamped at the cold setpoint in the code, but in normal running they send a value above it: branches 1 and 7 send the request, and a request at or below the cold threshold makes the cold cutoff send 10 (`:9053-9056`, `_sat_lastControlCS = 10` at `:1876`); branch 2 keeps `prevCS`, which is the request of the first ON tick after an OFF phase, a pause or a boot (`:1721`, past the gate at `:1726`), or, on the first ON tick after a switch from continuous to PWM without an OFF phase, the last continuous CS, max(request, flow minus offset) (`:2605-2609`), also above cold. A value below the cold setpoint can reach the boiler only in two rare cases, traced from the code by the second reader and by the architect, not reproduced on a unit: (i) the heating system is switched from underfloor to radiators while running; (ii) overshoot protection is switched off during a running ON phase and the flame then drops. The previous CS of 20 in the host test (`tests/test_sat_min_start_setpoint_3269.py:187-188`) is injected directly, it is not a state the controller reaches in normal running.

Paths that send a fixed low CS or keep their own value, none of which is a start value:
- the PWM off phase sends 10 (`:1731`, entry 230);
- the cold cutoff sends `SAT_MIN_SETPOINT` 10 (`:9053-9054`, entry 12);
- hot water: the control tick returns at `:8655-8684` and sends no CS and no CH (MM goes to the maximum for the draw, `:8682`); the PWM branch that keeps the previous CS for hot water, or for a request at or below the cold threshold, is `:1726-1727`;
- SAT off and the frost guard (entries 460 and 461) keep their own values;
- the fault stop sends 10 while the boiler fault bit is set (`:8739-8743`, entries 606 and 623);
- summer simmer and all valves closed send 10 (`:8792`, `:8809`).
- the heat-pump wait `satPwmColdCutWaitsForMinBurn()` (`:1445-1451`, ADR-343, and a draft that holds the cold cutoff for a running heat-pump burn and is not yet on origin/dev) adds no route below the cold setpoint: it returns false while the flame is off (`:1448`), so it can never delay a pre-flame CS, and it gates the tolerance-band stop, not the cold cutoff (the comment at `:1441` says the cold cutoff no longer waits, TASK-3151.4). That draft would hold the cold cutoff for a running heat-pump burn, which is flame-on by definition.

### What the lane code does with the carry branches

On `lane/sat-minstart-2` (`b262b4978`), the floor is the helper `satMinStartFloor()` (`SATcontrol.ino:1299-1307`): `if (user > satGetColdSetpoint() && cs < user) cs = user;`, capped at the maximum setpoint. So on every branch it lifts the CS only when the user value is above the cold setpoint, and never to the cold setpoint itself. On the hold branches that is the same as max(cold setpoint, user value), because the hold is already floored at the cold setpoint. On the carry branches it is not the same, but only in the two rare cases of Context: there the literal max() of entry 640 would lift a below-cold previous CS to the cold setpoint (28.2 on radiators), the lane code leaves it. In normal running both give the same CS (the request is already above the cold setpoint). The host test file says so in a comment: "Our reading, pending the coordinator" (`tests/test_sat_min_start_setpoint_3269.py:184`). Entry 672 (Q-MINSP3 = A) decides for the literal max(): the lane code therefore has to change in two places, the cold-setpoint lift of a below-cold CS on the carry branches and the floor on the PWM idle path (`:1752-1753`), which the lane does not floor.

The lane code calls the helper in four places: `:1764` (branch 2), `:1772` (branch 4), `:2661` (branch 5) and `:2671` (end of `satContinuousSetpoint`, branch 7). A grep of that commit finds no call on branch 1 (PWM idle), so the idle path is not floored there. Branches 3 and 6 are left out on purpose (entry 263, TASK-3269 AC7).

### Settled by earlier ADRs, relevant here

- A paused PWM resumes after its off time (ADR-323, ADR-338; entry 593). `satPwmResumeAfterHeaterOff()` only clears the pause flag (`SATcontrol.ino:1881-1886`); the CS of the first ON phase after the resume comes from `satApplyPWM()` like any other ON phase, so it meets the same pre-flame branches. This is read from the code, not yet shown by a test.

Reference only (checked in the local copy `other-projects/SAT-develop`, `UPSTREAM_COMMIT` 9c2fad9): Alex Wijn's SAT 5.1.0 has a configurable `minimum_setpoint` (`config_flow.py:303-337`, migration in `__init__.py:137-143`, option default 10 in `const.py:161`), described as the minimum setpoint before the device starts to overshoot (`coordinator/__init__.py:283-285`). It is not an ignition floor: the PWM start override (`heating_control.py:535-560`) and the continuous setpoint (`heating_control.py:625-660`) do not use it; it feeds the frost request (`demand_control.py:1007`) and a stand-in flow temperature for devices without setpoint control (`heating_control.py:194-200`). thermo-nova 7beaaf5 does not use it in `heating_control.py` either (grep). Two differences in the carry branches, both read from the code and awaiting a second reader: 5.1.0 no longer skips the PWM start override when overshoot protection is off (`heating_control.py:540-541`, against 7beaaf5 `:385`). Whenever 5.1.0 runs PWM with overshoot protection off, its flame-off branch (`:551-560`) sends a hold clamped at no less than COLD_SETPOINT 22 (`:613`, `const.py:41`): a cold-setpoint floor on an overshoot-off pre-flame PWM path, so on that point 5.1.0 matches option A (floor 22, not 28.2) and not B. It runs PWM with protection off by forced PWM (`:191`, `:273-274`), the `set_pulse_width_modulation` service (`climate.py:73`, `:294-299`, `heating_control.py:134-136`) and the restore of the saved state (`pwm.py:146-149`); the overshoot routes need protection on (`:357`, `pwm.py:300-302`, gated off for continuous at `heating_control.py:347`), and no code disables PWM because protection is off, and its hold falls back to the flow temperature when there is no return temperature (`:605-613`, against 7beaaf5 `:393-395`). In continuous mode 5.1.0 sends the request while the flame is off (`heating_control.py:651-659`), like our branch 7. So the setting itself has no counterpart in 5.1.0; the PWM hold floor above is the only comparable point.

## Decision

SAT gets one user setting, `SATminstartsetpoint`:
- Default 22.0, range 10 (`SAT_MIN_SETPOINT`, `SATcontrol.ino:140`) to 80 (`SAT_MAXTSET_MAX`, `SATtypes.h:543`), step 0.1.
- It is the same value for every heating system.

The names differ per surface, because each surface keeps its own naming convention. At `lane/sat-minstart` (`85c0855ca`):
- `SATminstartsetpoint`: the settings file and the setting command (`settingStuff.ino:428`, `:1397`);
- `satminstartsetpoint`: the REST settings list and the web UI (`restAPI.ino:4806`, `data/v2.js:1318` and `:1432`);
- `min_start_setpoint`: the status JSON (`SATcontrol.ino:5096`) and the MQTT state topic `sat/min_start_setpoint` (`SATcontrol.ino:5925`, `docs/api/MQTT.md:1156`); the MQTT setting command maps it to `SATminstartsetpoint` (`MQTTstuff.ino:741`).

Before the flame lights, the CS SAT sends is at least this value on the branches below. The existing cap `satEffectiveMaxSetpoint()` still applies. Once `satIsFlameOn()` is true, the floor no longer applies and SAT sends its own value (entry 596).

**Hold branches (4 and 5): decided.** The floor is max(cold setpoint, `SATminstartsetpoint`). Sergeant D chose this on 2026-12-11 (Q-MINSP2a = A, entry 640). The hold is already floored at the cold setpoint, so only a user value above the cold setpoint changes anything, and the default 22 changes nothing. The continuous start hold is floored too: before the flame lights SAT sends the higher of the start hold and the user value (Q-MINSP2b = A, entry 619; its release in 2.0.0, Q-REL2 = A, entry 649). At flame-on the old hold (without the user value) stays for the usual 20 s (`fModSupDelay`, default 20.0, `SATtypes.h:566`). In the code this means the floor goes on the value returned before the flame lights (`satContinuousSetpoint`, `:2631`), not into `_sat_contFlameOffHold` (`:2630`): after flame-on the 20 s window returns that variable on a boiler with a return temperature (`:2635`; a no-return boiler recomputes the hold there), so a floored copy would keep the user value past the flame-on edge. The no-return flood also writes the hold into that variable after flame-on (`:1969-1971`). The PWM ON branch has the same shape: it stores the hold at `:1742`, returns it at `:1743` and returns the stored value after flame-on (`:1745-1749`), so its floor also goes on the returned value only.

**Carry branches (1, 2, 7): decided, option A.** Sergeant D answered Q-MINSP3 = A on 2026-12-16 (entry 672, id 1582683110045384735, a reply to 1582682243183280296; a one-letter reply, read by us as option A as worded). On the branches that have no start hold (overshoot protection off in the PWM ON phase, PWM idle without a flow temperature, continuous without overshoot protection) the CS before the flame lights is max(cold setpoint, `SATminstartsetpoint`), the same rule as on the hold branches. One rule for every pre-flame path. In normal running this gives the same CS as before, because a request at or below the cold setpoint already makes the cold cutoff send 10 and every other request is above the cold setpoint; it changes a CS only in the two rare cases of Context, where a below-cold CS is lifted to 28.2 (radiators) or 22 (underfloor). The cost of A is one more clamp on these paths and a changed setpoint in those two rare cases.

**Entry-263 window (3 and 6): no floor.** Kept out of the floor, as the maintainer decision of entry 263 stands. Branch 6 also carries the code and comment mismatch described in Context (OQ5).

The paths that send a fixed low CS are never lifted: the PWM off phase, the cold cutoff, hot water, SAT off, the frost guard, the fault stop, summer simmer and all valves closed.

## Decision Contract

### Must

- Apply the floor on the hold branches: the PWM ON start hold (`SATcontrol.ino:1742-1743`) and the continuous start hold (`:2626-2631`), as max(cold setpoint, user value).
- Apply it at the branch, not inside `satPwmFlameOffHold()`. That function is also called after flame-on on the no-return path (`:1749`, `:2635`, and the flood `:1969`), where the floor must not apply.
- Drop the floor on the first tick with `satIsFlameOn()` true.
- Carry nothing of a floor past flame-on through a "keep the previous CS" branch. On the first tick with the flame on, a branch that keeps the previous CS returns what it would have returned without the floor (entry 596). The lane code does this with two remembered values and `satMinStartUnfloor()` (`b262b4978:SATcontrol.ino:1295-1315`, `:1764`, `:2655`); the mechanism is a design choice of TASK-3269, but a host test that fails when it is removed is required (see Verification). This applies to the carry branches too, which carry the floor since entry 672.
- Apply the same max(cold setpoint, user value) on the carry branches (entry 672): PWM ON without overshoot protection, PWM idle without a flow temperature (`:1723-1724`, the lane does not floor it), and continuous without overshoot protection. The PWM idle floor is gated like the lane's continuous branch (`b262b4978:SATcontrol.ino:2670-2671`): flame not lit, no hot water, request above the cold threshold; otherwise the branch returns what it returns today. Without that gate the idle branch, which sits before the hot-water check (`:1723` against `:1726`), would floor a CS in a situation where hot water and the cold cutoff keep their values (Must Not). The lane helper (`:1299-1307`) lifts only above the cold setpoint and must be changed.
- Treat the first ON phase after a PWM pause resume like any other ON phase: the same pre-flame branches and the same floor.
- Expose the setting on every surface under the names listed in Decision, in settings, REST, MQTT (setting command and retained topic), settings help and the web UI.

### Must Not

- Lift the PWM off phase CS 10, the cold cutoff CS 10, the hot-water CS, the CS of SAT off or of the frost guard, the fault-stop CS 10, or the summer-simmer and valves-closed CS 10.
- Floor the no-return start-up window of entry 263 (`:1741`, `:2629`) unless Sergeant D says so (TASK-3269 AC7).
- On the hold branches, change any CS for a user who leaves the default 22.
- On the carry branches, change a CS at the default in normal running. Under option A (entry 672) a CS changes at the default only in the two rare cases of Context; the cold setpoint is the first operand of the max() there.

### Exceptions

- None beyond the Must Not list.

### Verification

Host tests on the real control code (TASK-3269 AC4), red on origin/dev and green on the fix.

Named by `tests/test_sat_min_start_setpoint_3269.py` at `b262b4978` (read by test name; the bodies were not re-run for this ADR):
- with a user value of 35 on radiators: the PWM ON start hold is at least 35 before the flame; the same on underfloor; PWM ON without overshoot protection floors the previous CS before the flame; the continuous start hold floors with 55; continuous without overshoot protection floors before the flame; a no-return boiler's continuous hold is floored before the flame;
- after flame-on SAT's own CS returns (PWM, PWM without overshoot protection, continuous), and a mutant that keeps the floor goes red;
- the PWM off phase sends 10; hot water keeps the previous CS; the no-return window keeps the previous CS (PWM); the cold cutoff sends 10, at the default and at 35;
- at the default 22: the PWM start hold is the cold setpoint as before on radiators and on underfloor, a hold above both floors is unchanged, the continuous start hold is the old hold, and, with an injected previous CS of 20 on radiators (the 20 is injected by the test, see Context), the two keep-previous branches are tested at `b262b4978:tests/test_sat_min_start_setpoint_3269.py:187` (PWM without overshoot protection, `"noos"`) and `:188` (PWM no-return window, `"noreturn"`). `:187` is option B (the helper lifts only above the cold setpoint, so it leaves the 20): under option A (entry 672) it must expect 28.2, the cold setpoint of radiators. `:188` is the no-return window of entry 263 (branch 3), which the Must Not keeps unfloored: it stays 20. Host tests for the two rare cases (underfloor to radiators mid-run; overshoot protection switched off during a running ON phase, flame drops) are required. Not run in this session.

This ADR does not claim the default is identical to origin/dev on every path. By test name, nothing covers the following, and TASK-3269 must add them before this ADR is accepted:
- the PWM idle path without a flow temperature (branch 1), at the default and with a user value above the cold setpoint;
- the continuous branch without overshoot protection (branch 7) at the default, and underfloor on the carry branches;
- the first ON phase after a PWM pause resume with the flame not lit;

## Alternatives Considered

- **Alternative A: no new setting; leave the cold-setpoint floor as the only pre-flame floor.** Rejected: entries 561, 595 and 596 ask for a user setting, and entry 600 puts it in 2.0.0.
- **Alternative B: the user value replaces the cold-setpoint floor before ignition.** Rejected. With a user value below the cold setpoint (for example 15 on radiators), the pre-flame CS would drop below 28.2, against entry 7's floor. Sergeant D chose max(), not this option (entry 640).
- **Alternative C: apply the floor inside `satPwmFlameOffHold()`.** Rejected: that function also runs after flame-on on the no-return path, so the floor would outlive the flame-on edge, against entry 596.
- **Alternative E: the carry branches get only the user value, and only above the cold setpoint (Q-MINSP3 option B).** Rejected by Sergeant D's A (entry 672). It is the lane code today.
- **Alternative F: the carry branches get no floor (Q-MINSP3 option C).** Rejected by entry 672. It would have made the setting work only with overshoot protection on.
- **Alternative D: one value per heating system.** Rejected by the coordinator's design note (TASK-3269 AC7, 2026-12-04 23:03): one value for all systems. The cold setpoint already carries the per-system difference.

## Consequences

**Positive:**

- A user whose boiler only lights at a higher flow temperature can set that value. SAT then asks for it until the flame lights and steers normally afterwards (entries 595, 596).
- On the hold branches there is no change for a user who sets nothing: at the default 22 the max() rule keeps every CS as it is today.

**Negative:**

- **More settings surface:** one more setting in REST, MQTT, the UI and the docs, under three spellings (see Decision).
- **Hidden state in the lane code.** The floor on a keep-previous branch needs two remembered values (`_sat_minStartRawCS`, `_sat_minStartSentCS`) so that it does not outlive the flame-on edge. It is a place for a stale-value bug, so the mutant test above is required.
- **Branches 3 and 6 stay unfloored** (entry 263). A user value of 35 does not reach a boiler that sits in the five-minute no-return window; after the window it does.
- **One more clamp on the carry branches, and a changed setpoint in two rare cases** (entry 672, option A): a below-cold CS goes out as 28.2 or 22 instead of unchanged. In normal running nothing changes. On the continuous path this also departs from 5.1.0, which sends the request with no floor in continuous mode with the flame off (5.1.0 `heating_control.py:633-658`; the flame-off lines are `:651-658`), and from thermo-nova 7beaaf5, which does the same (`heating_control.py:458-482`; the flame-off lines are `:476-482`; `:385` is the PWM function and is not the continuous path). Our implementation is leading (entry 672 is Sergeant D's decision). The line `:385` that register entry 672 cites for the continuous departure is the PWM function; the continuous lines are `:476-482`.
- **A high user value raises the ignition CS on every start.** With overshoot protection this is the hold before ignition. The floor ends at flame-on, so the steady-state CS is SAT's own.
- **Not verified on a real boiler.** The bench can show the CS sequence, not that a boiler lights more reliably.

## Open Questions

- [x] OQ1 (Sergeant D, through BlueFlame, TASK-3269 AC8): before the flame lights, is the floor the higher of the cold setpoint and the user value (max), or does the user value replace the cold-setpoint floor? Asked on 2026-12-10 as Q-MINSP2a (Discord 1580483896150073479; A = the higher of the two, B = the user value replaces the floor). His reply (entry 618) names one start value and no option letter, so it was not recorded as A. A short re-ask followed (Discord 1580510892246835294), a bare "A" without reply link followed (1580545901640810570, entry 627: not resolved), and the question was re-posted on 2026-12-11 (Discord 1581023706434769049). -- **Answered 2026-12-11 by Agent: Claude (otgw-architect):** A, the higher of the two: before the flame lights the floor is never lower than the cold setpoint of the heating system (28.2 radiators, 22 underfloor), and the user value can only raise it. Sergeant D replied "A" on 2026-12-11 at 19:04:51 UTC (Discord 1581023981207814265, a reply to 1581023706434769049; the reply link was read back through the Discord REST API by the coordinator; register entry 640). That is the max() rule of the Decision on the hold branches. Entry 640 speaks of "the lowest control setpoint SAT sends as a start value"; whether that covers the carry branches is OQ4.
- [x] OQ2 (Sergeant D): is the continuous start hold of entry 348 (return + 18 while the flame is off) floored by the user value too, so the CS is max(hold, user value)? -- **Answered 2026-12-11 by Agent: Claude (otgw-architect):** Yes. Sergeant D answered Q-MINSP2b = A on 2026-12-10 (Discord 1580510375902973993, a reply to 1580483905562218551; register entry 619): before the flame lights SAT sends the higher of the continuous start hold and the user value; at flame-on the user value ends and the old hold stays for fModSupDelay. Entry 649 (Q-REL2 = A) ships it in 2.0.0.
- [x] OQ3 (Robert): acceptance after the host tests of TASK-3269 (including the gaps listed under Verification). -- **Answered 2026-12-16 by Agent: Claude (otgw-architect):** accept now, the host tests as a task gate. Robert, interactive in the coordinator session on 2026-12-16 (no clock time and no message id for an interactive answer), his words: "Nu accepteren, tests als taakgate (Recommended)"; the option text read: the ADR becomes Accepted now, the host tests of TASK-3269 stay a condition to close TASK-3269, and if a test result changes the decision a superseding ADR follows. This replaces his earlier choice of 2026-12-11 ("A", Discord DM 1580815474344722605, entry 634: accept after the host tests): both quotes stand, the later one wins. The Verification section stays the gate for TASK-3269.
- [x] OQ4 (Sergeant D, through the coordinator, one question): before the flame lights, on the carry branches (overshoot protection off; PWM idle without a flow temperature; continuous without overshoot protection), which floor? A: the cold setpoint as well (max of the two, like the hold branches). In normal running the CS is the same as with B; only the two rare cases change, a below-cold CS is lifted to the cold setpoint. B: only the user value, and only when it is above the cold setpoint (the lane code on the two overshoot-off paths; the PWM idle path is not floored there and would be added). A user value of 25 on radiators does nothing on these branches. C: no floor on these branches; the only option that changes normal running: the setting then works only with overshoot protection on. Architect's recommendation: A, weakly, on the merits: one rule without an exception, and 5.1.0 floors its overshoot-off PWM hold at 22 (`heating_control.py:613`); the real choice is A or B against C. Baseline for 'changes': the lane code, not origin/dev. The question text with citations is in the architect's evidence file `OTGW-architect-evidence/2026-12-16/q-minsp3-sergeant-d.md`; the coordinator posts it. -- **Answered 2026-12-16 by Agent: Claude (otgw-architect):** A. Sergeant D answered Q-MINSP3 on 2026-12-16 08:57:38 UTC (Discord 1582683110045384735, "@BlueFlame Bot A", a reply to part 1/2, 1582682243183280296; register entry 672). It is a one-letter reply, recorded as an interpretation: option A as worded in the question. Effect: the carry branches get max(cold setpoint, user value); the lane code and its test change as in Decision and Verification.
- [x] OQ5 (Robert, through the coordinator; follow-up task TASK-3453, plan only): the continuous no-return start-up window (branch 6) sends the request (`SATcontrol.ino:2629`, `:2583-2584`), the comment at `:2628` and entry 263 say the previous CS is kept. Decide whether entry 263 covers the continuous mode: if yes, the code is a bug; if no, the comment is wrong. Entry 263 is a maintainer decision; thermo-nova 7beaaf5 has no continuous-mode counterpart that was checked for this ADR. -- **Answered 2026-12-16 by Agent: Claude (otgw-architect), on the coordinator's order, Robert agreeing to the split:** split out to TASK-3453; it does not change this decision. Branches 3 and 6 stay unfloored by the Must Not whatever TASK-3453 finds; if TASK-3453 changes branch 6 of the code, that is a bug fix or a comment fix under entry 263, and a decision for Robert there, not here.

## Related Decisions

- **ADR-199 (SAT cold state and CH-enable rule)**: amended. The cold setpoint stays the CH-enable threshold and the pre-flame floor on the hold branches. This ADR adds a user floor on the pre-flame branches and, by entry 672, also makes the cold setpoint the floor on the pre-flame branches that have no start hold (overshoot protection off, PWM idle without a flow temperature): a second change to ADR-199, beside the user floor. Both apply before the flame lights only.
- **ADR-311 (underfloor cold setpoint 22)**: no conflict. The underfloor cold setpoint stays 22 and the default of this setting equals it; under option A the floor on the carry branches is the cold setpoint of the heating system in use, so 22 on underfloor and 28.2 on radiators, as ADR-311 sets them.
- **ADR-305 (start in continuous, the entry-348 start sequence kept)**: the continuous start hold is one of the floored branches; its sequence is unchanged.
- **ADR-323 and ADR-338 (PWM stays paused and resumes)**: the first ON phase after a resume meets the same pre-flame branches; no change to those ADRs.

## References

- Register entries (private register, `docs/sat/decisions/`, checked at remote HEAD `2d1b6f8`, entry 672; a grep of the headings of entries 650 to 671 finds none on this subject):
  - read again for this rewrite: 7, 263, 561, 593, 595, 596, 600, 619, 640, 649; and entry 672 (the answer to OQ4, written for this update);
  - carried over from the earlier text, not re-read: 12, 98, 230, 344, 347, 348, 460, 461, 560, 618, 627, 634.
- Discord #dev-sat-mqtt: Q-MINSP2a 1580483896150073479, its re-ask 1580510892246835294, Q-MINSP2b 1580483905562218551, Sergeant D's replies 1580510206977114113 and 1580510375902973993, the unlinked "A" 1580545901640810570 and BlueFlame's follow-up 1580546390612770859; the re-post of Q-MINSP2a 1581023706434769049 and Sergeant D's answer 1581023981207814265 (entry 640).
- Q-MINSP3: part 1/2 1582682243183280296, part 2/2 1582682248078037055, Sergeant D's answer 1582683110045384735 (entry 672, register commit `2d1b6f8`).
- Robert's choice: Discord DM 1580815474344722605 (option A, relayed by the coordinator; entry 634).
- `src/OTGW-firmware/SATcontrol.ino` at origin/dev `405bf61da`: `:140` (`SAT_MIN_SETPOINT`), `:456` (`satGetColdSetpoint`), `:1279-1286` (`satPwmFlameOffHold`, floor `:1283`), `:1718-1750` (`satApplyPWM`), `:1883-1886` (PWM resume), `:1969-1971` (no-return flood), `:2583-2584` (`satApplyContinuous` flame-off return), `:2624-2646` (`satContinuousSetpoint`), `:3231` (`satIsFlameOn`), `:8655-8684` (hot-water return), `:8739-8743` (fault stop), `:8792` (summer simmer), `:8809` (valves closed), `:9053-9054` (cold cutoff).
- `src/OTGW-firmware/SATtypes.h` at origin/dev `405bf61da`: `:543` (`SAT_MAXTSET_MAX`), `:566` (`fModSupDelay`), `:581` (`bOvershootProtection`, default true).
- Lane code, not on origin/dev: `lane/sat-minstart` `85c0855ca` (setting and plumbing) and `lane/sat-minstart-2` `b262b4978` (`SATcontrol.ino:1295-1315` the floor helper, `:1764`, `:1772`, `:2655`, `:2661`, `:2671`; `tests/test_sat_min_start_setpoint_3269.py:184`).
- thermo-nova 7beaaf5 (`git -C ../OTGW-reference/SAT-git show 7beaaf5:custom_components/sat/heating_control.py`): `:385` (PWM function, overshoot protection off returns without an override), `:392-395` (no return temperature returns), `:458-482` (continuous: the request is sent while the flame is off, `:476-482`). Alex Wijn's SAT 5.1.0 (`9c2fad9`): `custom_components/sat/config_flow.py:303-337`, `__init__.py:137-143`, `const.py:41`, `:161`, `coordinator/__init__.py:283-285`, `heating_control.py:194-200`, `:535-560`, `:605-613`, `:625-660`, `demand_control.py:1007`.
- TASK-3269 (implementation).
