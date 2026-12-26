---
id: "ADR-320"
title: "SAT heating curve self-tune stays on ADR-319 (12 counted hours, emptied after a step, step at most 0.2): Sweep v4's 6-hour minimum and shift were measured and not taken"
status: "Accepted"
date: "2026-12-04"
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
  - "ADR-352"
  - "ADR-412"
topics:
  - "SAT heating curve self-tune"
  - "heating curve coefficient"
aliases:
  - "Sweep v4 self-tune"
  - "self-tune closed-loop replay verdict"
components:
  - "SAT self-tune decision"
symbols:
  - "satTuneCloseDay"
  - "satTuneDecideClock"
  - "SAT_CT_KEEP_HOURS"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-320 SAT heating curve self-tune stays on ADR-319 (12 counted hours, emptied after a step, step at most 0.2): Sweep v4's 6-hour minimum and shift were measured and not taken

## Status

Accepted, 2026-12-04 (proposed 2026-12-03). Keeps ADR-319 for the 2.0.0 beta and adds one point to it (simulation, P15).
Guideline-level (ADR-080): the check is the host test class `DayPartTune` of TASK-3237 in `tests/test_sat_curve_selftune.py`, and the
closed-loop replay of TASK-3236; no `evaluate.py` gate. Scope 2.0.0.

Decision maker: Robert van den Breemen (maintainer); register entries 585-591. Quoted verbatim, with the message ids:
- 2026-12-03 23:3x, interactive, relayed by the coordinator: Q1 A "A: dagdelen balanceren" (entry 585), Q2 A "A:
  afgestemde stap, max 0,2" (entry 586), Q3 B "B: 6 uur" (entry 587), Q4 A "A: tunen zoals nu" (entry 588);
- 2026-12-03 23:42, interactive: "ja, maar ik heb het self tune ontwerp aangepast en gevalideerd, dus hou dat aan."
  (entry 590);
- 2026-12-03, DM 1578180562768760994 (22:46:07 UTC): "A" = step cap 0.20, not 0.40 (entry 589);
- 2026-12-04 06:27, interactive: "Geef het implementeren van de nieuwe auto-self-tune prioriteit. We zorgen ervoor dat
  het zo snel mogelijk in de volgende beta komt.";
- 2026-12-04, DM 1578283783101218960 (05:36:16 UTC): "A", to the question "mag ADR-320 nu op Accepted?". Held by the
  coordinator and the architect, because the text he accepted then said "a 6-hour window", which misread Sweep v4;
- 2026-12-04, DM 1578289026597654631 (05:57:07 UTC): "A", to question 1578284382718918781 (A Sweep v4 exactly, B
  ADR-319 as accepted, C 6 hours); given 30 s before the correction 1578289152481566823 (05:57:37 UTC, advice B) and
  superseded by his next reply;
- 2026-12-04, DM 1578289785905352789 (06:00:08 UTC), his reply after the correction: "B" (entry 591).

The coordinator's reading of the 06:27 line (build first, the replay checks the build) is the coordinator's and the
architect's, not Robert's words.

## Status History

status_history:
  - date: 2026-12-03
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert's validated Sweep v4 design leads over ADR-319 (coordinator 23:44)"
    changed_via: adr-kit
  - date: 2026-12-04
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Rewritten to Robert's DM 'B' (1578289785905352789): ADR-319 stays; Sweep v4 parameters measured and not taken"
    changed_via: adr-kit
  - date: 2026-12-04
    status: Accepted
    changed_by: Robert van den Breemen (DM 1578289785905352789 'B', 06:00:08 UTC; relayed by the coordinator 07:00)
    reason: "Robert, DM 1578289785905352789: \"B\" (ADR-319 as accepted with step cap 0.20), answering the corrected question 1578289152481566823; his \"A\" DM 1578289026597654631 (05:57:07 UTC) came 30 s before the correction and is superseded"
    changed_via: adr-kit lifecycle

## Context

Terms: SAT (Smart Autotune Thermostat, our boiler control); ADR (Architecture Decision Record); coefficient (the
heating curve gain the tuner changes); counted hour (a clean tuner hour that enters the window, ADR-205); day-part
(night 22-06, morning 06-12, afternoon 12-18, evening 18-22, ADR-319); E (the day-part balanced room offset of the
window, in C); lag (how long a house takes to respond to a curve change: L22 one mass of 22 h, L66 one mass of 66 h,
L2M two masses, 30 % of 1 h and 70 % of 25 h); sd (the standard deviation of the day-to-day noise in the model).

ADR-319 (Accepted 2026-12-03) keeps 12 counted hours, balances them over day-parts, sizes the step 0.05-0.20 and empties
the window after a step. Robert then answered Q3 with "6 uur" and said his artifact Self-Tune Sweep v4 leads (23:42).
The first text of this ADR read Sweep v4 as "a 6-hour window". That was wrong: his script keeps the newest 12 counted
hours and decides once it has at least 6 (`OTGW-field-data/_comms/selftune_sweep_2026-11-29/deeper.py:46`, `:129`,
`:130`), then shifts the kept hours by step x shape/4 and waits 2 new counted hours.

The closed-loop replay of TASK-3236 measured the candidates before Robert chose. Python port proven against the compiled
block on today's rule; criteria fixed before the run (`criteria_fixed_before_run.txt`, sha256 0048add0..., amendment 1
of 2026-12-04 00:47); 300 runs per house, 4 houses, the same random draws for every candidate; reports on the NAS
(`/volume1/docker/otgw-bench/grid3236/render/`, read by the architect on 2026-12-04). Loss rules: L1 a right house
moves in more than 15 of 100 runs; L2 overshoot of the needy houses or excursion of the right house above 0.2; L3 more
than 3 direction changes in 14 days. At sd 0.6 (calibrated from the one multi-day run):

| Rule | Overshoot / right-house excursion, L22 | L66 | L2M | Median days to within 0.1 | Verdict |
|---|---|---|---|---|---|
| Today (ADR-260) | 0.02 / 0.12 | 0.03 / 0.14 | 0.01 / 0.12 | 18.9-19.4 | L1 |
| ADR-319 as accepted | not in that plan; with start-of-hour 0.05 / 0.20 | 0.18 / 0.14 | 0.07 / 0.14 | 4.3 | L1 only |
| Sweep v4 exactly (keep 12, decide from 6, shift) | 0.12 / 0.21 | 0.36 / 0.23 | 0.08 / 0.21 | 1.5 | L1 and L2 |
| 6-hour window, shift (this ADR's first reading) | 0.20 / 0.40 | 0.50 / 0.52 | 0.14 / 0.37 | 1.4-1.5 | L1, L2 and L3 |
| No tuning | 0 / 0 | 0 / 0 | 0 / 0 | never (error stays 0.63) | passes |

At sd 0 ADR-319 passes every criterion at L66 and L2M; Sweep v4 still overshoots 0.30 at L66 and the 6-hour window 0.43. At sd 1.0 and 2.0 every rule
fails L2. Every tuning rule fails L1 at sd 0.6 (a right house moves in 28 to 88 of 100 runs); no tuning never moves it.
These are model results, not field data; the noise level rests on one 73-hour run.

## Decision

The self-tune of the 2.0.0 beta stays on ADR-319 as accepted; Sweep v4's 6-hour minimum and its shift after a step are
not taken. The table is the whole rule; TASK-3237 builds it from one constant block in `SATcurveTune.h`.

g_h = shape_h / 4 is how far one coefficient unit moves hour h's setpoint in C (`satCurveShape()`); g is its mean over
the window.

| # | Parameter | Built value | Source |
|---|---|---|---|
| P1 | Kept hours | the newest 12 counted hours (`SAT_CT_KEEP_HOURS` 12) | ADR-319 Decision 1, entry 591 |
| P2 | Minimum to decide | 12 counted hours covering at least 2 day-parts (`SAT_CT_MIN_HOURS` 12, `SAT_CT_MIN_PARTS` 2); otherwise hold `few_parts` | ADR-319 Decision 2 |
| P3 | Day-part of an hour | the local clock at the hour's MIDPOINT (`SAT_CT_PART_AT_START` 0) | ADR-319 Decision 1; the start fails L2 at L66 (0.22) |
| P4 | Offset E | mean over the day-parts of the per-part median of the hour means | ADR-319 Decision 2, entry 585 |
| P5 | Band | step only when abs(E) > 1.0 C | ADR-319 Decision 3 |
| P6 | Part agreement | every part with 2 or more hours has a mean with the sign of E, otherwise hold `parts_disagree` | ADR-319 Decision 3 |
| P7 | Phase agreement | ADR-228's verdict must have the sign of E, otherwise hold `phases_disagree`; a verdict of 0 holds | ADR-228, ADR-319 Decision 3 |
| P8 | Step size | clamp(0.8 x abs(E) / g, 0.05, 0.20) x sign(E), rounded to 0.01, coefficient clamped to 0.1-5.0 | ADR-319 Decision 4, entry 586 |
| P9 | Step cap | 0.20 | entries 167, 589 |
| P10 | After a step | the window is emptied (`SAT_CT_AFTER_SHIFT` 0) | ADR-319 Decision 5, entry 423 |
| P11 | Next decision | after 12 new counted hours, through P2 (`SAT_CT_PENDING_HOURS` 0) | ADR-319 |
| P12 | No valid clock | ADR-260's rule unchanged: 12 counted hours, plain phase decision, step 0.05, emptied after a step, logged `no_clock_legacy` | ADR-319 Decision 6, entry 588 |
| P13 | ADR-310 advice slots | never written by a tuner step | ADR-319 Decision 8 |
| P14 | Log line per decision | `SATTUNEP` with the reason, E, the per-part medians, the hours, the parts and the step | ADR-319 Decision Contract |
| P15 | Simulation mode | the P12 path: a simulated hour can be shorter than 3600 s, so a local-clock day-part has no meaning there | this ADR (adds to ADR-319) |

Decisions in words:

1. **ADR-319 stays as accepted** (P1-P14). Robert's DM "B" (entry 591) replaces his Q3 answer "6 uur" (entry 587) and
   Sweep v4's lead (entry 590) on the window, the minimum and the after-step rule for 2.0.0.
2. **Simulation uses the no-clock path** (P15). The simulation bench therefore cannot test the clock path; the host
   test covers P1-P11.
3. **Sweep v4's switches stay in the code as constants** (`SAT_CT_MIN_HOURS`, `SAT_CT_PART_AT_START`,
   `SAT_CT_AFTER_SHIFT`, `SAT_CT_PENDING_HOURS`), tested in both settings. Switching to Sweep v4 later needs a new ADR
   and a field result that beats the model above.

## Alternatives Considered

- **Sweep v4 exactly (keep 12, decide from 6, shift, 2 new hours).** Not taken: in the model it passes the 0.2 limit at
  all three lags (overshoot 0.36 at L66, right-house excursion 0.21-0.23), for 1.5 instead of 4.3 days. Robert chose B.
- **A 6-hour window with the shift** (this ADR's first reading). Not taken: it fails L1, L2 and L3 at sd 0.6, and L2 also without noise.
- **ADR-319 with the day-part from the hour's start.** Not taken: at L66 its right-house excursion is 0.22.
- **No tuning.** Not taken: it never moves a right house, but it never corrects a wrong one either (error stays 0.63).

## Consequences

**Benefits**
- In the model a house that is 0.6-0.9 off reaches its curve in a median of 4.3 days, against 18.9 today, with an
  overshoot of 0.07-0.18 and 0.6 direction changes in 14 days.

**Trade-offs and risks**
- *Risk:* a house that is already right still moves in some runs (45 of 100 at L66, 37 at L2M, sd 0.6, by up to about 0.14
  in the model). *Mitigation:* every tuning rule does this on this noise; the field check of TASK-3239 measures it.
- *Risk:* 3 days slower than Sweep v4 in the model. *Mitigation:* the switches stay in the code; a field result can
  justify a later ADR.
- *Risk:* the model rests on one multi-day run for its noise. *Mitigation:* TASK-3239 (at least 5 days, next to the
  ADR-310 advice).
- File format: `/sat_tune.json` becomes version 4 (day-part and shape per hour); a version-3 file is dropped once at the
  upgrade, so the first 12 counted hours are collected again.

## Register entries

- **591** (Robert's "B"): this ADR records it. **585, 586, 588, 589, 167**: agree. **587, 590**: replaced on the window,
  the minimum and the after-step rule by 591. **423, 552**: hold again (12 hours, emptied); the replay 552 asked for has
  run (table above). **168** (60-72 h response): the L66 result is why the shift is not taken. **303, 305, 313, 315**:
  the phase veto and the 1-hour floating minimum stay. **564, 566**: the advice is untouched.

## Open Questions

- [x] Robert: step cap 0.20 or 0.40. — **Answered** 2026-12-03 by Robert van den Breemen, DM 1578180562768760994, "A"
  = 0.20 (entry 589).
- [x] Robert: Sweep v4 exactly or ADR-319 as accepted for the beta. — **Answered** 2026-12-04 by Robert van den
  Breemen, DM 1578289785905352789, "B" (entry 591).
- [x] Day-part of an hour: start or midpoint. — **Answered** 2026-12-04 by the replay and Robert's "B": the midpoint.

## Related Decisions

- **ADR-319**: stays; this ADR adds P15 (simulation) and records why Sweep v4 was not taken.
- **ADR-260**: its rule stays for the no-clock path (P12).
- **ADR-228**: unchanged; its agreement rule still vetoes a step (P7).

## References

- Robert's artifact "Self-Tune Sweep", version 4: https://claude.ai/artifact/17WJTRbPzazLPaBGxxTcDB (read by the
  architect 2026-12-04); its script `OTGW-field-data/_comms/selftune_sweep_2026-11-29/deeper.py`.
- Replay: `OTGW-field-data/_comms/selftune_closedloop_2026-12-04/` (criteria, proofs) and the NAS reports in
  `/volume1/docker/otgw-bench/grid3236/render/` (`REPORT_nas_full_sd0.6_with_notune.md` and five more).
- Code: lane/task-3237 20d42d778, `src/OTGW-firmware/SATcurveTune.h:56-84` (constants), `SATcontrol.ino`
  `satTuneDecideClock()`, `satTuneDecideLegacy()`, `satTuneShiftAfterStep()`.
- Tasks: TASK-3236 (replay), TASK-3237 (tuner), TASK-3239 (field check).
