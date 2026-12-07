---
id: TASK-2978
title: Formal model of the SAT control-mode state machine with a model checker
status: Done
assignee:
  - '@otgw-architect'
created_date: '2026-11-20T16:30:00Z'
updated_date: '2026-12-07T08:56:04Z'
labels:
  - tests
  - sat
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1110000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
test-pyramid gap analysis 2026-11-20 (Robert). Goal: check the SAT control-mode state machine (PWM, continuous, tolerance band, minimum CH-off; ADR-249, ADR-252, ADR-253) for unreachable states, missing transitions and timer interactions with a model checker, before field testers find them. Properties come from Sergeant D's recorded entries in docs/sat/sergeant-d-corrections.md (cited per property), not from the firmware (SAT ground-truth rules). Tool choice per the reuse rule: compare at least two open-source options on primary sources (for example TLA+ with TLC or Apalache, or SPIN/Promela) and record why. A deviation between the model's properties and the firmware becomes a Sergeant D question (docs/sat/open-questions.md), never a direct code change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Tool choice recorded: at least two model checkers compared (licence, maintenance, how the timers are modelled), with the reason
- [x] #2 Model of the control-mode machine plus properties, each property citing its Sergeant D entry number; committed under docs/sat/ or tools/research/
- [x] #3 One model-checker run with its output; every violation or ambiguity is queued as a Sergeant D question, not changed in code
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan (otgw-architect, 2026-12-07 05:2x), waits for the coordinator's OK before the spec is written.

1. What is modelled and what is checked:
- The model is the firmware's control-mode machine at the current origin/dev. Every transition cites the SATcontrol.ino/SATcycles.ino file:line it comes from.
- The properties come from register entries (numbers only, no quotes). A property that fails means the code and the register disagree.
- docs/sat/sat-state-machine.md (beta.99, 2026-11-05, pre ADR-305/307) is used only as a map of where to look, never as a source.

2. ADR basis, rebuilt because the task text is stale:
- ADR-252 is superseded by 305. ADR-249 is partly superseded by 305 (305's table line 289). ADR-236 and ADR-297 are partly superseded by 305.
- The current set: 305, 307 (Accepted 2026-12-06), 297, 236, 250, 253.
- 322 and 323 are Proposed. They stay out of the property set, or are marked optional.
- Each entry is checked for later supersession (577 et al.) before it is cited.

3. Scope, kept small:
- States: OFF, CONTINUOUS, PWM_ON, PWM_OFF, plus the band latch (CH off) and the minimum CH-off.
- Environment: nondeterministic predicates (flow vs request bands, room vs target band, flame, DHW, fault).
- Timers: saturating counters in ticks. No PID, no reals.

4. Properties already in today's question queue are parameterised and marked "pending Q-id". A violation there is expected, not new:
- Q-HPBAND1: band minimum burn 180/600 s.
- Q-CONTSTART1: the 348 start sequence.
- Q-FAULTKA1: the fault keepalive.
- Q-RET0WAIT1: the 0.0 return wait.

5. AC3 "queued as a Sergeant D question" means: a draft to the coordinator, who passes it to BlueFlame for his GO. open-questions.md belongs to otgw-docs. This agent never edits it and never posts.

6. Location: docs/sat/model/ (spec .tla, config .cfg, README with the tool choice and the run output). Docs-only, public repo: entry numbers only.

7. Process:
- The code-to-transition table gets a refuting second reader (workflow) before it is encoded.
- Then the spec, one TLC run, and the output in the README.
- The TLC jar goes into the scratchpad, not the repo.

Tool choice (AC1), primary sources from the GitHub API, 2026-12-07:
- TLA+ tools / TLC: MIT. Release v1.8.0 on 2026-12-06, pushed 2026-12-06. One jar on Java 17 (installed). Explicit state, so timers must be bounded discrete counters.
- Apalache: Apache-2.0. v0.63.0 on 2026-11-10. Symbolic (SMT, Z3), handles unbounded integers. Needs type annotations, a bigger install and bounded-length runs.
- SPIN: BSD-3-Clause (LICENSE read in full; GitHub shows NOASSERTION). Last push 2026-11-03, no GitHub releases. Promela, generates C, so it needs a C compiler. Timers are bounded counters too.
- Choice: TLC. The state space is tiny with bounded counters, the setup is a single jar with no C toolchain, and it is the most active of the three. Apalache adds nothing for a small finite machine. SPIN needs gcc and has no releases.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 09:5x otgw-architect: model docs/sat/model/SatMode.tla plus README.md (tool choice TLC v1.8.0 vs Apalache v0.63.0 vs SPIN, jar sha256 28db9aef...6f1b, transition table R01-R37 at 0758b2330 with second readers, 60 properties with entry numbers, run command, results). Runs: BAND_7, START_4, COLD_2, BAND_3(10), BAND_5 violated; C2P_1, COLD_3, BAND_2, BAND_3(3), BAND_4, DHW_1, P2C_1 no violation up to depth 6-8 (bounded, not a proof). Rerun of BAND_7 on the final file 09:49: rc=14, same Assert. New: TASK-3311 (Q-VERDICT1), TASK-3312 (Q-START1), drafts in OTGW-field-data/_comms/q_verdict1_q_start1_drafts_2026-12-07.md, in BlueFlame's queue after the coordinator's GO. Known: COLD_2 = entry 592/TASK-3253, BAND_3(10) = Q-HPBAND1. BAND_5: candidate Q-BAND5, coordinator 09:48: queued-not-written, to be added to open-questions.md by otgw-docs. No code changed.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: README docs/sat/model/README.md compares TLC v1.8.0 (MIT, chosen), Apalache v0.63.0 (Apache-2.0) and SPIN (BSD-3-Clause, no releases) on licence, maintenance and how timers are modelled, with the reason. AC2: docs/sat/model/SatMode.tla plus 60 properties by register entry number in the README, transition table R01-R37 with file:line at 0758b2330 (second readers); pushed as dc63e6ab8. AC3: one TLC run per rule, output in the README Results table; rerun of BAND_7 on the final file at 09:49 rc=14. Every violation is queued as a Sergeant D question or already covered: BAND_7 = Q-VERDICT1 (TASK-3311), START_4 = Q-START1 (TASK-3312), both drafts in BlueFlame's queue; COLD_2 = entry 592 / TASK-3253; BAND_3 with 600 s = Q-HPBAND1; BAND_5 = Q-BAND5 queued, not written (register commit aceb508, open-questions.md line 388, verified with git show origin/main). No code changed. Not verified: rules without a violation hold only up to depth 6-8 (bounded search); BAND_7 claims about current dev come from reading code, not a replay or bench.
<!-- SECTION:FINAL_SUMMARY:END -->
