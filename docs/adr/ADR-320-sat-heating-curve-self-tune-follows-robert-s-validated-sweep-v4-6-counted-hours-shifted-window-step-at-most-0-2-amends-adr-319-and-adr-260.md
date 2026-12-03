---
id: "ADR-320"
title: "SAT heating curve self-tune follows Robert's validated Sweep v4: 6 counted hours, shifted window, step at most 0.2 (amends ADR-319 and ADR-260)"
status: "Proposed"
date: "2026-12-03"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-228"
  - "ADR-260"
  - "ADR-319"
topics:
  - "SAT heating curve self-tune"
  - "heating curve coefficient"
aliases:
  - "Sweep v4 self-tune"
  - "6-hour self-tune window"
components:
  - "SAT self-tune decision"
symbols:
  - "satTuneCloseDay"
  - "SAT_CT_WINDOW_DAYS"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-320 SAT heating curve self-tune follows Robert's validated Sweep v4: 6 counted hours, shifted window, step at most 0.2 (amends ADR-319 and ADR-260)

## Status

Proposed, 2026-12-03. Amends ADR-319 (window length, emptying after a step, the minimum before a decision) and
ADR-260 (12 counted hours, emptied after a step). ADR-228's phase agreement stays. Guideline-level (ADR-080): the check
is the closed-loop replay of TASK-3236 and the host test of TASK-3237; no `evaluate.py` gate. Scope 2.0.0.

Decision maker: Robert van den Breemen (maintainer), interactive, relayed by the coordinator on 2026-12-03:
- 23:3x, his answers to the four self-tune questions: Q1 A (balance over day-parts), Q2 A ("max 0,2"), Q3 B
  (6 hours, not 12), Q4 A (no clock: tune as today);
- 23:38: "Geef prioriteit aan 1-click upgrade en zelftune. Ga uit van mijn antwoorden. En vertel dat aan Sergant, als
  hij het niet eens is, dan mag hij dat wijzigen, maar we gaan niet op hem wachten.";
- 23:42: "ja, maar ik heb het self tune ontwerp aangepast en gevalideerd, dus hou dat aan." His artifact
  "Self-Tune Sweep v4" is the validated design and leads over ADR-319 where they differ.

Said plainly: emptying the window after a step (ADR-319 Decision 7) was the architect's choice, carried over from
ADR-260 and entry 423, not Robert's. His design shifts the window instead.

## Status History

status_history:
  - date: 2026-12-03
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert's validated Sweep v4 design leads over ADR-319 (coordinator 23:44)"
    changed_via: adr-kit

## Context

Terms: SAT (Smart Autotune Thermostat, our boiler control); ADR (Architecture Decision Record); PWM (pulse-width
modulation); coefficient (the heating curve gain the tuner changes); counted hour (a clean tuner hour that enters the
window, ADR-205); day-part (night 22-06, morning 06-12, afternoon 12-18, evening 18-22, ADR-319).

ADR-319 (Accepted 2026-12-03) kept ADR-260's 12 counted hours, emptied the window after each step, kept the ADR-228
phase agreement as a veto, and sized the step to the offset with a cap of 0.20. Robert then answered the four design
questions himself (Q3: 6 hours) and said his own artifact, Self-Tune Sweep v4, is the validated design. The coordinator
listed where the artifact differs from ADR-319 (23:44): (1) a 6-hour window; (2) after a step the stored hours are
shifted by the step's expected effect (step x shape/4) and kept, and the next decision comes after 2 new counted hours,
instead of an empty window; (3) a step cap of 0.40; (4) the ADR-228 phase agreement is not in the artifact's candidate
tests ('What this still does not show'): untested there, not dropped (coordinator correction 23:46, BlueFlame 23:50);
(5) a decision needs at least 6 counted hours that cover at least 2 day-parts; (6) an hour belongs to the day-part of
its start on the local clock (ADR-319: its midpoint).

Model results (the architect's tuner-level model, 14 days, 300 runs per house; no thermal lag, no phase logic; design
note `OTGW-field-data/_comms/selftune_daypart_design_2026-12-03.md`, matrix in its `matrix.txt`):

| Variant | House +0.67 | House +0.63 | Right house moved |
|---|---|---|---|
| ADR-319 (12 h, emptied, cap 0.20) | 3.4 days, overshoot 0.16, 1.76 flips | 3.3 days | 6 of 100 runs |
| 6 h, emptied, cap 0.20 | 2.8 days | 2.5 days | 12 of 100 runs |
| 6 h, shifted (2 new hours), cap 0.20 | 1.5 days, overshoot 0.19, 2.30 flips | 1.1 days | 12 of 100 runs |
| Sweep v4 as built (6 h, shifted, cap 0.40) | 2.0 days, 89 % reached, overshoot 0.29, 3.03 flips | not run | 12 of 100 runs |

These are model results, not evidence: the model has no thermal lag and no phase logic. The replay of TASK-3236 is the
evidence.

## Decision

The self-tune follows Sweep v4 on the window, the shift after a step and the minimum; ADR-228's phase agreement stays;
the cap is 0.20.

1. **Window: 6 counted hours** (`SAT_CT_WINDOW_DAYS` 12 becomes 6). Replaces ADR-260 and ADR-319 Decision 1.
2. **Decide only when the window holds at least 6 counted hours that cover at least 2 day-parts.** Otherwise hold
   (`few_parts`). The day-part balanced offset and the sized step of ADR-319 Decisions 2-5 stay.
3. **After a step the window is shifted, not emptied:** every stored hour's offset is moved by the step's expected
   effect, step x shape/4 with that hour's own shape (Sweep v4), and the hours are kept; the next decision comes after
   2 new counted hours. Replaces ADR-260's and ADR-319 Decision 7's emptying. The host test of TASK-3237 pins it.
4. **ADR-228's phase agreement stays in the code** as in ADR-319. What it does in practice: the floating phase votes only
   with at least 1 hour of its data in the window (`SATcurveTune.h:51`, `SATcontrol.ino:6975-6976`, entries 313/315);
   without that it takes the warm-up phase's verdict (`SATcontrol.ino:6979-6980`, Q-1787e B), so the warm-up phase
   decides alone (entry 305). otgw-dev reports (2026-12-04 00:18, relayed by the coordinator, not re-run by the
   architect) that in all 10 recorded runs the floating phase has a median of 0 and at most 16 ticks an hour, so a
   12-hour window never reaches the 120 ticks: the veto is in practice "the warm-up mean is outside the band, with the
   sign of E". A 6-hour window makes the floating vote rarer still. The replay of TASK-3236 measures the decide rate with
   and without it; if the veto kills the decide rate, that goes to Robert as one question.
5. **Step cap 0.20.** Sweep v4 uses 0.40. Robert chose 0.20: his Q2 answer "max 0,2", confirmed by DM on 2026-12-03
   (BlueFlame's question 1578180055014703277, his reply 1578180562768760994, "A", relayed by the coordinator 23:47).
   Agrees with entry 167.
6. **Day-part of an hour:** the start of the hour on the local clock is the main candidate (Sweep v4), the midpoint
   (ADR-319) the variant; the replay runs both, and this ADR states which one is built before it is accepted.
7. No clock: today's rule (ADR-319 Decision 8, Robert's Q4 A). The ADR-310 slots stay untouched.

## Alternatives Considered

- **Keep ADR-319 as accepted.** Rejected: Robert's validated design leads (23:42).
- **Take Sweep v4 whole, including the 0.40 cap.** Rejected by Robert (DM reply "A", 23:47); in the model 0.40
  overshoots more (0.29 against 0.19) and flips more (3.03 against 2.30).
- **6 hours but keep emptying.** Rejected: slower (2.8 against 1.5 days in the model) and not Robert's design.

## Consequences

**Benefits**
- In the model a house that is 0.6-0.7 off is corrected in about 1.1-1.5 days instead of 3.3-3.4 (ADR-319) or 13.5
  (today).

**Trade-offs and risks**
- *Risk:* a house that is already right is moved in about 12 of 100 runs against 6 (12 hours). *Mitigation:* the
  replay reports this number with the real phase logic before TASK-3237 ships; if it is too high, Robert decides.
- *Risk:* entry 168 (60-72 h system response): a decision after 2 new hours sees little of a step's effect; the shift
  assumes the effect instead of measuring it. *Mitigation:* the replay measures flips and overshoot; unit 4 runs a
  field check of at least 5 days.
- *Risk:* the phase veto was not in Sweep v4's model, so with 6 hours it may block most decisions. *Mitigation:* the
  replay reports the decide rate with and without it.
- *Risk:* with only 6 hours, a run of night hours fills the window from one day-part, so `few_parts` can hold often.
  The replay reports how often; if the day-part rule becomes nearly inert or blocks most decisions, it comes back to
  the coordinator.
- File format: the window shrinks; the ADR-319 v4 file layout holds 12 slots and is reused with 6 in use.

## Register entries this reopens

By Robert's decision, with Sergeant D told afterwards and free to change it (23:38):
- **552** (12 counted hours stay; a shorter window needs a replay first): conflict on the window. TASK-3236 is the
  replay 552 asks for, and it gates TASK-3237.
- **423** (12 hours, 0.05 step, empty after a step): conflict on the window and on emptying.
- **168** (60-72 h system response): tension with deciding after 2 new hours.
- **167** (0.2 per change): agrees.
A register entry for Robert's decision goes in through the comms lane before TASK-3237 lands.

## Open Questions

- [x] Robert: step cap 0.20 or 0.40 (Sweep v4). — **Answered** 2026-12-03 by Robert van den Breemen, DM reply
  1578180562768760994, "A" = 0.20 (relayed by the coordinator 23:47).
- [ ] Day-part of an hour: start (Sweep v4) or midpoint (ADR-319), from the replay. Owner: otgw-dev; the architect
  writes the result here.
- [ ] Thermal-lag model with ADR-228 in the loop (Robert 23:44: is Sweep v4 optimal?). Owner: otgw-dev runs it (TASK-3236 extension); otgw-architect validates the method and the verdict, then this ADR follows the verdict.
- [ ] The replay result (TASK-3236): right house moved at 6 h against 12 h, flips, overshoot, how often `few_parts`
  holds, with and without the phase veto. Owner: otgw-dev.

## Related Decisions

- **ADR-319**: amended on the window, the emptying and the minimum; its day-part balance, sized step and phase veto
  stay.
- **ADR-260**: its 12-hour window and emptying are replaced.
- **ADR-228**: unchanged; its agreement rule still vetoes a step.

## References

- Robert's artifact "Self-Tune Sweep", version 4: https://claude.ai/artifact/17WJTRbPzazLPaBGxxTcDB (live version
  1795986842-8a9e as BlueFlame read it at 23:4x; comparison by BlueFlame 23:50 and otgw-dev). Robert's Q3 answer is
  register entry 587.
- Design note and model: `OTGW-field-data/_comms/selftune_daypart_design_2026-12-03.md`,
  `OTGW-field-data/_comms/selftune_daypart_design_2026-12-03/matrix.txt`.
- Code: `src/OTGW-firmware/SATcurveTune.h:17-54`; `src/OTGW-firmware/SATcontrol.ino:6935-6992` (decision and emptying).
- Tasks: TASK-3236 (replay, gate), TASK-3237 (tuner).
