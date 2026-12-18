---
id: "ADR-359"
title: "SAT floors the no-return start-up window before the flame like the other pre-flame paths (amends ADR-332 and entry 263)"
status: "Accepted"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-305"
  - "ADR-332"
topics:
  - "sat"
  - "cold-setpoint"
  - "start-setpoint"
  - "no-return-window"
aliases:
  - "entry 263 floor"
  - "entry 680"
  - "SD-AUTO-20261218-01"
  - "Q-MINSP4"
  - "TASK-3563"
components:
  - "SAT pre-flame control setpoint floor on the no-return start-up window"
symbols:
  - "satApplyPWM"
  - "satContinuousSetpoint"
  - "satPreFlameCarryFloor"
  - "satNoReturnTemp"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-359 SAT floors the no-return start-up window before the flame like the other pre-flame paths (amends ADR-332 and entry 263)

## Status

Accepted, 2026-12-18.

## Status History

```yaml
status_history:
  - date: 2026-12-18
    status: Proposed
    changed_by: Claude (otgw-architect)
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-18
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Accepted by Robert (interactive 10:20, relayed by the coordinator): \"Accepteren met interpretatie 2 (Aanbevolen)\". Second reader: a fresh Opus reader (adr359-reviewer) found 2 blockers and 12 smaller points, all fixed in adc09f9d8."
    changed_via: adr-kit lifecycle
```

## Terms

SAT is the smart autotune thermostat of the firmware. CS (control setpoint) is the temperature SAT sends to the boiler. PWM (pulse width modulation) is the on and off cycling mode of SAT; the other mode is continuous. The cold setpoint is the request at or below which SAT sends the cold cutoff instead of a heating CS (28.2 for radiators, 22.0 for underfloor; with hysteresis while the cold cutoff is active, `SATcontrol.ino:493-496`). The user value is the setting SATminstartsetpoint (default 22). The no-return window is the time in which SAT has no usable return temperature and the boiler does not yet count as a no-return boiler (`satNoReturnTemp()`, `SATcontrol.ino:3279-3287`: it turns true only after five minutes without a valid return sample). It follows a boot, and it can also open mid-run when the return feed stops being fresh.

## Context

Accepted ADR-332 floors the CS before the flame lights with the higher of the cold setpoint and the user value, on every pre-flame path, with two exceptions: the two situations of the no-return window of entry 263. Its Must Not says so (`ADR-332:182`: "Floor the no-return start-up window of entry 263 (`:1741`, `:2629`) unless Sergeant D says so"), its status text repeats it (`ADR-332:61`) and its Verification lists "the no-return window keeps the previous CS (PWM)" (`ADR-332:197`). Entry 263 is Robert's decision of 2026-11-04: in the window the CS stays the previous CS instead of a flat cold-setpoint hold. Sergeant D confirmed the batch of decisions that contains it in entry 265 (2026-11-04). The register is private: entries are cited by number only and not quoted.

The question Q-MINSP4 asked Sergeant D whether the 28.2 lower limit also acts in these two situations. He gave no answer in 24 hours. The coordinator decided, under the 24 hour rule (entries 678, 679), the option of the scope question that puts the limit on these two situations too (the option named A in the scope question, not option A of the first Q-MINSP4 wording in entry 676, which reads the other way). It is SD-AUTO-20261218-01, recorded as entry 680: the cold setpoint is also the lowest CS in these two situations, before the flame lights only. That rule covers an unanswered question, not an earlier decision of Robert that Sergeant D confirmed, so the resulting task TASK-3563 was put on hold: its change conflicts with the Must Not above (TASK-3563 note, 2026-12-18 09:45).

Where the code stands, read at origin/dev fc9638859 (`src/OTGW-firmware/SATcontrol.ino`), not run on a unit:
- PWM ON start, no return temperature, boiler not yet a no-return boiler: `:1783` `if (satGetReturnTemp() <= 0.0f && !satNoReturnTemp()) return prevCS;`, where `prevCS` (`:1759`) is the last CS above 10, or the PID output.
- Continuous start, same state: `:2679` `{ _sat_contFlameOffHold = 0.0f; return satApplyContinuous(pidOutput, previousCS); }`; with the flame off `satApplyContinuous()` returns the PID output unchanged.
- The other three pre-flame carry branches already have the floor, by entry 672: `satPreFlameCarryFloor()` (`:1315-1322`: the higher of the cold setpoint and the user value, capped at the maximum setpoint, only raising) at `:1764`, `:1777` and `:2699`. The two hold paths use `satMinStartFloor()` (`:1296-1302`).
- Both branches are reached only after the request is above the cold threshold (`satColdThreshold()` `:493-496`), so the floor changes the CS only where the previous CS is below the floor (PWM) or the user value is above the PID output (continuous). Narrow by reading; not measured.

Other references, opened in this session: thermo-nova 7beaaf5 `heating_control.py:392-395` returns without touching `_control_setpoint` when there is no return temperature, so the tick sends whatever value it already holds (`:236-238`); that value is `MINIMUM_SETPOINT` 10 at start (`:89`) and after every PWM off phase (`:389`), so thermo-nova sends 10 with the heater state off in this window. Our code does not: `prevCS` falls back to the PID output when the last CS is not above 10 (`SATcontrol.ino:1759`), which is why the window carries the request and not 10. Alex Wijn's SAT 5.1.0 (9c2fad9) falls back to the flow temperature (`heating_control.py:605-608`) and clamps the flame-off hold between `COLD_SETPOINT` 22 (`const.py:41`) and the maximum setpoint (`:613`); it leaves the control setpoint untouched (initial value at `:108`) only when both temperatures are missing (`:552-554`, `:610-611`). Both are references, not leading.

Entry 680 holds two readings that differ. Interpretation 2: the floor on these two situations is the one of entries 640 and 672 (higher of the cold setpoint and the user value). Interpretation 3: entry 263 stays intact except when the previous CS is below the cold setpoint. TASK-3563 and its tests follow interpretation 2.

## Decision

Robert decided on 2026-12-18 (interactive CLI, after 09:45 and before 09:58, the exact minute was not recorded; relayed by the coordinator), option label verbatim: "Jij beslist: ADR-332 en entry 263 amenderen". His description of the option: the architect writes an amend-ADR as Proposed, Robert accepts it, the specification and the task are adjusted; the consequence he accepted is that he overrules an earlier joint choice with Sergeant D.

Decision: in the two no-return window situations (PWM ON start and continuous start, with no return temperature and the boiler not yet a no-return boiler), before the flame lights, with heating wanted and no hot water, the CS is never lower than the higher of the cold setpoint and the user value, capped at the maximum setpoint. The previous CS (or the request) is kept when it is already at or above that floor. Interpretation 2 of entry 680 is decided: asked at acceptance whether the floor is the higher of the cold setpoint and the user minimum start value (interpretation 2) or only a previous CS below cold goes to the cold setpoint (interpretation 3), Robert chose, interactive 10:20 on 2026-12-18 (relayed by the coordinator, register entry 681), "Accepteren met interpretatie 2 (Aanbevolen)". The floor is then the same one as on every other pre-flame path (entries 640, 672), and interpretation 3 stays the rejected alternative C. It also fits entry 263's intent: entry 263 replaced a flat cold-setpoint hold by the previous CS, and this ADR only raises a CS that is below the floor, it does not bring the flat hold back.

Stated plainly: this amends a rule that Sergeant D confirmed (entry 265) and that Robert decided (entry 263), by Robert's decision, not by a word of Sergeant D. Sergeant D is told afterwards and may correct it; his correction would be a new register entry and a superseding ADR.

What stays as it is: the floor ends when the flame lights (entry 596); the PWM off phase, the cold cutoff, the fault stop and hot water keep their values (CS 10 or the previous CS); the cold setpoint per heating system (28.2, 22.0).

## Decision Contract

### Must

- Apply `satPreFlameCarryFloor()` (`SATcontrol.ino:1315-1322`) at the two situations `:1783` and `:2679`, only while the flame is off, heating is wanted and no hot water is active. The helper, not a bare max(), is required: it sets `_sat_carryUnfloored` (`:1321`), so that the tick stores the unfloored value as the previous CS (`:9406-9411`) and the floor does not outlive the flame (entry 596). A plain max() would carry the floor past flame-on through `:1788` and `:2687`.
- Keep the previous CS (PWM) or the request (continuous) when it is already at or above the floor.
- Carry no floor through the previous CS: the value kept after flame-on is the unfloored one, as for the other three carry branches (ADR-332, the Must on the carry branches).
- Update, in the same change as the code (a follow-up edit, not part of this ADR), every place that says the window is unfloored. In `docs/sat/firmware-sat-spec.md` at origin/dev 0e4777c24: `:3786` (the paragraph "Minimum start setpoint", item (1); its 5.1.0 cites `:607-613` and `:569-573` should read `:605-613` and `:552-554`; its items (2) and (3) are older than entry 672 and need the same pass), `:1668` (the PWM table, row 2: the hold is the previous CS) and `:1694` (the paragraph on a boiler without a return temperature). In ADR-332 the text is superseded, not edited by hand: the status line (`:61`), the branch table rows 3 and 6 (`:115`, `:118`), `:138` (branches 3 and 6 left out), the Decision line `:163` (entry-263 window, no floor), the Must Not (`:182`), the Verification lines `:197` and `:198` (the test that the previous CS stays 20), the Negative `:225` and OQ5 `:236`.

### Must Not

- Lift the PWM off phase CS 10, the cold cutoff CS 10, the fault-stop CS 10, the hot-water CS, the CS of SAT off or of the frost guard, or the summer-simmer and valves-closed CS 10 (unchanged from ADR-332).
- Change any CS after the flame has lit.
- Change the rest of the window: the previous CS (or the request) is still kept when it is at or above the floor, and the five-minute rule that makes the boiler a no-return boiler (entry 217, `satNoReturnTemp()`) is not touched.

### Exceptions

- None.

### Verification

- Host tests on the real control code, red on origin/dev and green on the fix (TASK-3563, test file `tests/test_sat_cold_floor_no_return_3563.py` in worktree wt-3563, 15 tests; red 7 failures on the old code, green 15 on the change, as the task note reports; not re-run for this ADR): PWM at `:1783` with a previous CS below the floor; continuous at `:2679` only for the user-value part (with the flame off `satApplyContinuous()` returns the PID output, so the old code never sends below the cold setpoint there); a previous CS above the floor is unchanged; PWM off and fault stop keep 10; no change after the flame lights.
- `tests/test_sat_min_start_setpoint_3269.py` is edited on purpose in four places by TASK-3563 (the no-return expectations); the other `tests/test_sat_*.py` must stay green: four failures seen in a partial sweep (test_sat_autogains_removed, test_sat_ble_pin_only, test_sat_closedloop_sim_1412_19, test_sat_frost_guard) are not analysed yet and are a condition for TASK-3563, not proven to come from the change.
- Not verified, stated plainly: bench, field capture, a unit that boots with a previous CS below the cold setpoint.

## Alternatives Considered

- **A. Wait for Sergeant D's answer.** Keeps ADR-332 and entry 263 untouched and follows the rule that he decides SAT behaviour. Not chosen by Robert: the question has waited past the 24 hour rule and he decided to amend. Consequence: Robert overrules an earlier joint choice; the open correction window of Sergeant D stays.
- **B. Withdraw TASK-3563 and keep the Must Not.** The two situations stay unfloored; a previous CS below the floor (or a user value above the PID output) is sent in the first minutes after boot. Not chosen: Robert's choice; the effect is narrow but is the one gap in the "one rule for every pre-flame path" of ADR-332.
- **C. Floor with the cold setpoint only (interpretation 3 of entry 680).** Entry 263 stays intact except for a previous CS below the cold setpoint. Not chosen: a different rule on two paths than on the other three (where the user value also raises the floor), and the code and tests of TASK-3563 follow interpretation 2.

## Consequences

**Positive:**

- One floor on every pre-flame path (entries 640, 672 and this ADR); the user value can raise it everywhere before the flame.
- In the window the user value (SATminstartsetpoint) now reaches the boiler before the flame, which ADR-332 left out on purpose (its Negative on branches 3 and 6). That is the dominant effect.
- A CS below the cold setpoint can no longer be sent in the window in the two rare cases where the old code could: a previous CS that is not above 10 is already replaced by the PID output (`SATcontrol.ino:1759`), so the old window practically never sent below the cold setpoint.

**Negative:**

- Robert's decision overrules entry 263 for a narrow case that Sergeant D confirmed in entry 265. Mitigation: he is told afterwards, may correct it, and the change is small and local to two lines.
- It differs from thermo-nova 7beaaf5 in the window (it returns without an override) and from Alex 5.1.0 (flow temperature fallback, floor 22); both are references, not leading (ADR-292).
- Reach by reading only: the floor changes the CS rarely (a previous CS below the floor in PWM; a user value above the PID output in continuous). No field capture shows the case.
- The partial test sweep of TASK-3563 has four unexplained failures; the change must not land until they are explained.

## Open Questions

- [x] Robert accepts this ADR (he said he accepts it later, in the CLI, after a second reader) and, with it, confirms interpretation 2 of entry 680 over interpretation 3. - **Answered 2026-12-18 by User: Robert van den Breemen:** Accepted with interpretation 2 (Robert, interactive 10:20, relayed by the coordinator): "Accepteren met interpretatie 2 (Aanbevolen)"

## Open Points

Not blocking this decision; they are named so that they are not lost:

- Interpretation 1 of entry 680 (the lower limit follows the cold setpoint per heating system, not a fixed 28.2) and R2 (a lower limit after the flame lights) stay open for Sergeant D; this ADR does not decide them.
- Release scope: TASK-3563 carries milestone 2.0.0; Robert's own release choice for this change is not recorded.

## Related Decisions

- **ADR-332 (Accepted)**: amended for the two no-return window situations: Must Not `:181`, status text `:60` and Verification `:196` are replaced by this ADR's Decision Contract.
- **ADR-305 (Accepted)**: SAT mode switching; the start in continuous mode is where the second situation lives.
- **ADR-292 (Accepted)**: SAT ground truth; ADR-292 ranks the recorded decisions of Sergeant D and of Robert together at the top and the references below them; it has no tie-break between a later decision of Robert and an earlier confirmation by Sergeant D. That Sergeant D is informed afterwards and may correct comes from entries 678, 679 and `.claude/rules/sat-ground-truth.md`; this ADR relies on that reading.

## References

- Register entries 263, 265, 596, 640, 672, 676, 677, 678, 679, 680 (private register, cited by number); the new register entry recording Robert's decision of 2026-12-18 follows this ADR.
- TASK-3563 (the code and test change), TASK-3453 (entry 263 in continuous mode), TASK-3269.
- `src/OTGW-firmware/SATcontrol.ino:493-496`, `:1296-1302`, `:1315-1322`, `:1759`, `:1764`, `:1777`, `:1783`, `:2679`, `:2699` at origin/dev fc9638859.
- `docs/adr/ADR-332` lines 60, 181 and 196; `docs/sat/firmware-sat-spec.md:3786`.
- thermo-nova 7beaaf5 `custom_components/sat/heating_control.py:391-395`; Alex Wijn's SAT 5.1.0 9c2fad9 `heating_control.py:552-554`, `:605-613` and `const.py:41`.
