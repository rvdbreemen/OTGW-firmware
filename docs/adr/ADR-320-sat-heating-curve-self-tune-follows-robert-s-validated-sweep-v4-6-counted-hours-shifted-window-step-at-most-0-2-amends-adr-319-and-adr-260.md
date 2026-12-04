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
is the host test of TASK-3237, and the closed-loop replay of TASK-3236 checks it after the build (Decision 8); no
`evaluate.py` gate. Scope 2.0.0.

Decision maker: Robert van den Breemen (maintainer), relayed by the coordinator; register entries 585-590:
- 2026-12-03 23:3x, interactive, his answers to the four self-tune questions: Q1 A "A: dagdelen balanceren" (entry
  585), Q2 A "A: afgestemde stap, max 0,2" (entry 586), Q3 B "B: 6 uur" (entry 587), Q4 A "A: tunen zoals nu"
  (entry 588);
- 2026-12-03 23:38, interactive: "Geef prioriteit aan 1-click upgrade en zelftune. Ga uit van mijn antwoorden. En vertel dat aan Sergant, als
  hij het niet eens is, dan mag hij dat wijzigen, maar we gaan niet op hem wachten.";
- 2026-12-03 23:42, interactive: "ja, maar ik heb het self tune ontwerp aangepast en gevalideerd, dus hou dat aan."
  His artifact "Self-Tune Sweep v4" is the validated design and leads over ADR-319 where they differ (entry 590);
- 2026-12-03, DM reply 1578180562768760994 (22:46:07 UTC, 23:46 laptop time): "A" = step cap 0.20, not 0.40 (entry
  589);
- 2026-12-04 06:27, interactive: "Geef het implementeren van de nieuwe auto-self-tune prioriteit. We zorgen ervoor dat
  het zo snel mogelijk in de volgende beta komt." The coordinator reads this as: build now, target the 11:00 beta; the
  replay (TASK-3236) no longer gates the build but checks it afterwards (Decision 8). That reading is the
  coordinator's and the architect's, not Robert's words.

Said plainly: emptying the window after a step (ADR-319 Decision 5) was the architect's choice, carried over from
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

The self-tune follows Sweep v4 on the window, the shift after a step, the minimum and the day-part of an hour; ADR-228's
phase agreement stays; the step cap is 0.20. The table below is the whole rule TASK-3237 builds; where Sweep v4, ADR-319
or ADR-260 say otherwise, this table wins.

Terms used in the table: E is the day-part balanced room offset of the window in C (ADR-319 Decision 2); shape_h is the
mean heating curve shape of counted hour h, and g_h = shape_h / 4 is how far one coefficient unit moves that hour's
setpoint in C (`satCurveShape()`, design note line 50); g is the mean of g_h over the window.

| # | Parameter | Built value | Source | Today (ADR-260) |
|---|---|---|---|---|
| P1 | Window | 6 counted hours (`SAT_CT_WINDOW_DAYS` 12 becomes 6) | Robert Q3 B, entry 587 | 12 |
| P2 | Minimum to decide | 6 counted hours covering at least 2 day-parts; otherwise hold, logged `few_parts` | Sweep v4 | full window |
| P3 | Day-part of an hour | the local clock at the START of the hour: night 22-06, morning 06-12, afternoon 12-18, evening 18-22 | Sweep v4 (ADR-319 used the midpoint) | none |
| P4 | Offset E | mean over day-parts of the per-part median of the hour means | ADR-319 Decision 2, Robert Q1 A | plain mean |
| P5 | Band | step only when abs(E) > 1.0 C | ADR-319 Decision 3, unchanged | 1.0 C |
| P6 | Part agreement | every part with 2 or more hours has a mean with the sign of E, otherwise hold `parts_disagree` | ADR-319 Decision 3 | none |
| P7 | Phase agreement | ADR-228's verdict must have the sign of E, otherwise hold `phases_disagree`; a verdict of 0 is a hold | ADR-228, ADR-319 Decision 3 | same |
| P8 | Step size | step = clamp(0.8 x abs(E) / g, 0.05, 0.20) x sign(E), then rounded to 0.01 and the coefficient clamped to 0.1-5.0 | ADR-319 Decision 4, Robert Q2 A | 0.05 |
| P9 | Step cap | 0.20; never 0.40 | Robert DM "A", entry 589; entry 167 | 0.05 |
| P10 | After a step | every stored hour is KEPT and its offset becomes offset_h - step x g_h (the change the step is expected to make in that hour); the window is not emptied | Sweep v4 | emptied |
| P11 | Next decision | only after 2 new counted hours since the last step, and P2 must hold again | Sweep v4 | 12 new hours |
| P12 | No valid clock | today's ADR-260 rule unchanged: its own 12 counted hours (the 12-slot ring), plain phase decision, step 0.05, window emptied after a step; no day-parts, no shift, no pending gate; logged `no_clock_legacy` | entry 588 "A: tunen zoals nu" (Robert Q4 A), ADR-319 Decision 6 | same |
| P15 | Simulation mode | the legacy path of P12: a simulated hour can be shorter than 3600 s, so a local-clock day-part has no meaning there; the new path is proven by the host test of TASK-3237, not by the simulation bench | architect ruling 2026-12-04 | same |
| P13 | ADR-310 advice slots | never written by a tuner step | ADR-319 Decision 8 | same |
| P14 | Log line per decision | the reason (`few_parts`, `parts_disagree`, `phases_disagree`, `inside_band`, `no_clock_legacy`, `pending`, `phases_agree`) with E, the per-part medians and the step | ADR-319 Decision Contract, plus `pending` for P11 | reason only |

Decisions in words:

1. **Window: 6 counted hours** (P1). Replaces ADR-260 and ADR-319 Decision 1.
2. **Decide only with at least 6 counted hours over at least 2 day-parts** (P2). The balanced offset, the band, the
   part agreement and the sized step of ADR-319 Decisions 2-4 stay (P4-P8).
3. **After a step the window is shifted, not emptied** (P10, P11). Replaces ADR-260's emptying and ADR-319 Decision 5.
   The artifact set a 2-hour pending gate that its own code never read (design note line 176); this ADR makes it a
   real gate, logged `pending`.
4. **ADR-228's phase agreement stays in the code** (P7). What it does in practice: the floating phase votes only with at
   least 1 hour of its data in the window (`SATcurveTune.h:51`, `SATcontrol.ino:6975-6976`, entries 313/315); without
   that it takes the warm-up phase's verdict (`SATcontrol.ino:6979-6980`, Q-1787e B), so the warm-up phase decides
   alone (entry 305). otgw-dev reports (2026-12-04 00:18, relayed by the coordinator, not re-run by the architect) that
   in all 10 recorded runs the floating phase has a median of 0 and at most 16 ticks an hour, so the veto is in practice
   "the warm-up mean is outside the band, with the sign of E". The first replay (biased plant, 2026-12-04 00:39) shows
   the veto changes overshoot by about 0.01 and holds 0-4 % of evaluations.
5. **Step cap 0.20** (P9). Sweep v4 uses 0.40; Robert chose 0.20. Agrees with entry 167.
6. **Day-part by the start of the hour** (P3), as Sweep v4 does. Robert's 23:42 rule (his design leads where it differs
   from ADR-319) decides this; the replay reports start against midpoint (Decision 8).
7. No clock: today's rule (P12, ADR-319 Decision 6, Robert Q4 A). The ADR-310 slots stay untouched (P13, ADR-319
   Decision 8).
8. **The replay checks the build; it does not gate it.** Robert's 06:27 line puts the build first. The closed-loop
   replay of TASK-3236 (criteria file `criteria_fixed_before_run.txt`, sha256 0048add0..., amendment 1 of
   2026-12-04 00:47) runs the built rule, P1-P11, as its main candidate. A parameter changes only through an amending
   ADR, and only on one of these results at the base noise (day-offset sd 0.6) on any gating lag (L22, L66, L2M):
   - the built rule loses on L2 (overshoot above 0.2) or L3 (more than 3 direction changes in 14 days) while a variant
     that waits 24 hours after a step passes both: then P10-P11 become that wait;
   - the built rule loses on L2 or L3 while the 12-hour window with the same after-step rule passes both: then P1 goes
     back to Robert as one question (it is his Q3 answer);
   - the midpoint variant beats the start by more than 0.5 day median reach, or by more than 5 points on the fine house
     moved, without losing a criterion the start passes: then P3 becomes the midpoint;
   - the phase veto halves the decide rate and slows the reach by more than 1 day: then P7 goes to Robert as one
     question (entry 303 to Sergeant D through BlueFlame);
   - every rule, including no tuning at all, fails L1: that is reported to Robert as a finding; it changes no parameter.
   Sensitivity rows (sd 0, 0.3, 1.0, 2.0) are reported and change nothing on their own.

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
  replay reports this number with the real phase logic after the build; the triggers of Decision 8 apply, and
  if it is too high, Robert decides.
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
  replay 552 asks for; Decision 8 says how it now relates to the build.
- **423** (12 hours, 0.05 step, empty after a step): conflict on the window and on emptying.
- **168** (60-72 h system response): tension with deciding after 2 new hours.
- **167** (0.2 per change): agrees.
Robert's decisions are register entries 585-590.

## Open Questions

- [x] Robert: step cap 0.20 or 0.40 (Sweep v4). — **Answered** 2026-12-03 by Robert van den Breemen, DM reply
  1578180562768760994, "A" = 0.20 (relayed by the coordinator 23:47; entry 589).
- [x] Day-part of an hour: start (Sweep v4) or midpoint (ADR-319). — **Answered** 2026-12-04 by Robert's 23:42 rule
  (his validated design leads where it differs): the start (P3). The replay can still move it (Decision 8).
- [x] Thermal-lag model with ADR-228 in the loop, and the replay result. — **Answered** 2026-12-04 by Robert's 06:27
  line (build first, into the next beta): the replay checks the build after the fact, with the triggers of Decision 8.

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
