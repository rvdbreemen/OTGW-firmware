---
id: "ADR-343"
title: "SAT tolerance band: a heat pump's CH burn runs 600 s before a band stop (amends ADR-250 and ADR-253)"
status: "Proposed"
date: "2026-12-11"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-250"
  - "ADR-253"
topics:
  - "sat"
  - "tolerance band"
  - "minimum burn"
  - "heat pump"
  - "ch enable bit"
aliases:
  - "entry 650"
  - "Q-HPBAND1"
  - "heat pump band minimum burn"
  - "600 s band burn"
components:
  - "satBandWaitsForMinBurn"
symbols:
  - "satBandWaitsForMinBurn"
  - "satPwmColdCutWaitsForMinBurn"
  - "satGetMinOnTimeSec"
  - "satGetEffectiveHeatingSource"
  - "PWM_HEATER_STARTUP_MS"
  - "SAT_SRC_HEAT_PUMP"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-343 SAT tolerance band: a heat pump's CH burn runs 600 s before a band stop (amends ADR-250 and ADR-253)

## Status

Proposed, 2026-12-11. Guideline-level per ADR-080: the host test named under Verification checks it once the code task (TASK-3422) adds it; it is not wired into evaluate.py. This ADR amends ADR-250 (the SAT (Smart Autotune Thermostat) tolerance band) and ADR-253 (its restart and 600 s minimum CH-off) in one point only: the minimum CH (central heating) burn before a band stop is 600 s for a heat pump instead of 180 s. adr-kit has no amend form, so the front-matter `supersedes` list stays empty and both ADRs stay Accepted for everything else.

## Status History

```yaml
status_history:
  - date: 2026-12-11
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
```

## Context

ADR-250 and ADR-253 (both Accepted) let a band stop at target + 0.1 take effect only after the running CH burn has lasted 180 s, for every heat source. ADR-250 states it in its Decision (`:94`), its Must (`:104`), its Verification (`:129`) and its Consequences (`:152`, `:158`); ADR-253 repeats the 180 s at `:81`, `:91`, `:106`, `:119` and `:143` (line numbers as of this commit, which adds one `related` line to each). Both rest on entries 275 and 376 of `docs/sat/decisions/sergeant-d-corrections.md`.

The code follows those ADRs (all lines opened at origin/dev `fb2ad9bee`, `src/OTGW-firmware/SATcontrol.ino`):
- The band stop waits through `satBandWaitsForMinBurn()` (`:1447-1452`). Its only caller is the band block at `:8848`, and `tests/test_sat_cold_cut_min_burn.py:267-273` pins that.
- In PWM (pulse-width modulation) mode it calls `satPwmColdCutWaitsForMinBurn()` (`:1436-1442`); in continuous mode it tests `:1451`. Both compare against `PWM_HEATER_STARTUP_MS` = 180000 ms (`:1257`). Neither has a heat pump term.
- The PWM ON phase itself already holds a heat pump's flame longer: `satGetMinOnTimeSec()` (`:511-514`) returns 600 for `SAT_SRC_HEAT_PUMP` and 180 otherwise (entry 197), and the ON phase hold is the larger of that and `PWM_HEATER_STARTUP_MS` (`:1645-1646`). So in PWM a heat pump's ON phase holds 600 s while the band can clear CH after 180 s.
- `satGetEffectiveHeatingSource()` (`:316-320`) maps the setting `SAT_SRC_AUTO` to the gas boiler, so only an explicit heat pump setting gets 600 s.

Sergeant D, who designs SAT behaviour, settled the gap on 2026-12-11 (entry 650): for a heat pump the band stop waits for 600 s of burn, not 180 s; gas boilers keep 180 s. Entry 479 already said the minimum burn is 600 s for a heat pump, counted from the real flame-on. Entry 376 had tied the band to "the same minimum as a PWM ON phase", which for a heat pump is 600 s (entries 197, 479); the code and ADR-250 read it as 180 s for every source. Entry 650 settles that reading for heat pumps. His view on the release was 2.0.0; Robert decided 2.0.0 on 2026-12-11 (entry 654, Open Question 1).

A hybrid is not part of the answer. Entry 186 had put the Hybrid appliance type on the heat pump path; entry 188 narrowed that to the heat pump PWM cycle only, everything else as for a gas boiler, and entry 197 gives a hybrid 180 s until asked. `satGetMinOnTimeSec()` follows that (comment `:508`).

## Decision

For a heat pump a tolerance band stop takes effect only after the running CH burn has lasted 600 s; for every other heat source it stays 180 s.

- The minimum burn before a band stop is the same figure as the PWM ON phase hold: the larger of `satGetMinOnTimeSec()` seconds and `PWM_HEATER_STARTUP_MS` (`SATcontrol.ino:1645`). That is 600 s when `satGetEffectiveHeatingSource()` returns `SAT_SRC_HEAT_PUMP`, and 180 s for a gas boiler, a hybrid and the `SAT_SRC_AUTO` setting.
- It applies in both branches of `satBandWaitsForMinBurn()`: the PWM branch and the continuous branch.
- The anchors stay as they are: in PWM the ignition anchor of the ON phase (`_pwm_flameOnMs`), in continuous mode the flame-on edge (`satCycleGetFlameOnStartMs()`). This ADR changes the figure, not the clock.
- Nothing else in ADR-250 or ADR-253 changes: the 600 s minimum CH-off after a band stop (`SAT_TOL_MIN_OFF_MS`, `SATchEnable.h:30`, entry 403) still counts from the moment CH goes off, now after a 600 s burn for a heat pump; the ignition wait `PWM_IGNITION_WAIT_MS` (`:1261`) and every other stop path (cold cutoff, fault, hot water, SAT off, safety, valves, summer) never read the band wait (comment `:1435`) and stay as they are.
- Read in ADR-250 and ADR-253, every "180 s minimum burn" before a band stop now means "the minimum burn: 600 s for a heat pump, 180 s otherwise". ADR-253's Must Not reads "while the minimum burn still holds CH on".

Decision on the behaviour: Sergeant D (entry 650). Release: 2.0.0, decided by Robert (entry 654, Open Question 1).

## Decision Contract

### Must

- For a heat pump (`satGetEffectiveHeatingSource()` returns `SAT_SRC_HEAT_PUMP`), let the running CH burn last 600 s before a band stop takes effect, in PWM and in continuous mode (entries 197, 479, 650).
- For every other source keep 180 s before a band stop (entries 275, 376, 650).
- Take the band wait and the PWM ON phase hold from one figure, so the two cannot drift apart again.

### Must Not

- Must not change the flame-on anchors, the 600 s minimum CH-off of ADR-253, the ignition wait, or any stop path other than the band.
- Must not add a setting or a REST or MQTT (message broker) field for the band times (as ADR-250 and ADR-253).

### Exceptions

- A hybrid keeps 180 s (entries 188, 197; entry 654 confirms it). Giving it 600 s needs an answer from Sergeant D and a new ADR.
- The thermal safe fallback keeps CH=1, as in ADR-250.

### Verification

- A host test in the code task TASK-3422 on the real `satBandWaitsForMinBurn()` and the real band block of `satControlLoopRun()`, next to the existing band tests in `tests/test_sat_cold_cut_min_burn.py` or `tests/test_sat_tolerance_band.py`. It checks:
  - heat pump in PWM: a lit ON phase in a warm room keeps CH=1 at 179 s and at 599 s after its anchor, and sends CH=0 at 600 s;
  - heat pump in continuous mode: the same at 599 s and 600 s after the flame-on edge;
  - gas boiler, hybrid and `SAT_SRC_AUTO`: CH=0 at 180 s in both modes, as today;
  - for a heat pump the 600 s minimum CH-off of ADR-253 starts at the CH-off after the 600 s burn, not at the stop decision;
  - the existing source check that only the band calls the two helpers (`tests/test_sat_cold_cut_min_burn.py:267-273`) still passes.
- Old-vs-fix: the heat pump cases fail on the code at origin/dev `fb2ad9bee` (180 s) and pass on the fix; the other cases pass on both.
- The same code task corrects the stale comment at `SATcontrol.ino:1537`, which says "180 s for every source" while `satGetMinOnTimeSec()` returns 600 for a heat pump.

## Alternatives Considered

- **Keep 180 s in the band for every source (option B of the question in entry 650).** Sergeant D chose A. B lets the band stop a heat pump after 180 s while its PWM ON phase holds 600 s, against the reason of entry 197 (a compressor must run at least 10 minutes).
- **Supersede ADR-250 and ADR-253 with one new ADR.** That rewrites two Accepted records to change one number while everything else in them stands. Rejected as a larger change than the decision needs.
- **README notes only.** A README note cannot change a Must line of an Accepted ADR. Rejected.
- **Give a hybrid the heat pump figure too.** The heading of entry 186 reads that way, but entries 188 and 197 narrow it and keep a hybrid at 180 s until asked; entry 650 does not cover a hybrid. Rejected as out of scope.

## Consequences

**Positive:**

- The band never stops a heat pump before 10 minutes, the same minimum as its PWM ON phase (entry 197).
- The band and the PWM ON phase use one minimum burn, which closes the two readings of entry 376 for heat pumps.

**Negative:**

- A heat pump room can stay above target + 0.1 for up to 420 s longer (600 s minus 180 s) before CH goes off. With the 600 s minimum CH-off after it, one heat pump band pause takes at least 20 minutes from the flame-on.
- The band gets one more source-dependent rule. The host test covers both sources, and the rule reuses the existing `satGetMinOnTimeSec()` instead of a new switch.
- Until the code task lands, ADR-250 and ADR-253 describe the code (180 s) and this ADR describes the target. The README notes under both ADRs say so.

## Open Questions

- [x] OQ1 (Robert): release of the code change: 2.0.0 or 2.1.0. Sergeant D's view is 2.0.0 (entry 650). — **Answered 2026-12-11 by Agent: Claude (otgw-architect):** 2.0.0. Robert chose "2.0.0 (Recommended)" (Robert, interactive 22:18, 2026-12-11, relayed by the coordinator; register entry 654). The behaviour stays Sergeant D's (entry 650); the code task is TASK-3422.
- [ ] OQ2 (Robert): acceptance, after the host test of the code task passes old-vs-fix.

## Related Decisions

- ADR-250 (SAT tolerance band): amended, the minimum burn before a band stop is 600 s for a heat pump; the rest stands.
- ADR-253 (band restart below target + 0.1 after a 600 s minimum CH-off): amended in its references to the 180 s minimum burn; the 600 s minimum CH-off is unchanged.
- ADR-292 (SAT ground truth order): the sources this decision is built from.
- ADR-080 (binding ADRs need a gate): this ADR is guideline-level.

## References

- `docs/sat/decisions/sergeant-d-corrections.md` entries 186, 188, 197, 275, 376, 403, 479, 650, 654.
- `src/OTGW-firmware/SATcontrol.ino` at origin/dev `fb2ad9bee`: `:316-320`, `:508-514`, `:1257`, `:1261`, `:1432-1452`, `:1537`, `:1644-1646`, `:8848`.
- `src/OTGW-firmware/SATchEnable.h:30` (`SAT_TOL_MIN_OFF_MS`).
- `tests/test_sat_cold_cut_min_burn.py:267-273`.
- ADR-250 `:94`, `:104`, `:129`, `:152`, `:158`; ADR-253 `:81`, `:91`, `:106`, `:119`, `:143` (as of this commit).
- Code task: TASK-3422.
