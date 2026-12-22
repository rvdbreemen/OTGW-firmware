---
id: TASK-3390
title: >-
  Process doc: standing soak waiver by risk class (A full 60 min, B 15 min
  smoke, C host tests plus build), not active until the field-proof pilot is
  Done
status: To Do
assignee: []
created_date: '2026-12-10T22:05:59Z'
updated_date: '2026-12-22T12:02:38Z'
labels:
  - docs
  - process
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1322000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Docs only. From the 2026-12-10 optimisation audit (plan item C2). Robert, interactive 23:00 (relayed by the coordinator), chose 'B: staande waiver alleen voor klasse B en C'. Today every changed binary needs its own 60 min soak or a waiver quoting Robert's words (docs/guides/agent-build-and-bench.md, build ledger rule), so a REST or UI change waits as long as a heap change. This task writes the standing waiver text per class so a ledger waiver line can cite it. It takes effect only together with the daily field-proof line (remote telemetry as daily evidence, plan item B4) and is NOT marked active until the task that builds that pilot is Done. Class A is never waived by this text.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/guides/agent-build-and-bench.md has a section 'Soak classes (standing waiver)' defining class A (heap, boot, SAT control, OTA, partition: full 60 min soak), class B (REST, UI, telemetry payload, no heap-path change: 15 min smoke) and class C (host tests plus build only), who sets the class (the coordinator, raisable by the bench-tester) and that the covering soak is named in the ledger line
- [ ] #2 The section quotes Robert's choice verbatim, 'B: staande waiver alleen voor klasse B en C', stamped 'interactive 23:00, relayed by the coordinator', and gives the waiver line text for the ledger (waived soak, risk that stays, follow-up id or none) in the form the build-ledger rule asks for
- [ ] #3 The section says plainly that it is NOT active, names the pilot task whose Done activates it (the field-proof evaluator pilot; a task id is created if none exists), and the agent-build-and-bench.md line 'a different binary than the soaked one needs its own soak or a waiver' is amended to point at the section without contradicting it
- [ ] #4 The section states which soaks it does NOT cover until Robert says otherwise: the 60 min soak on the public beta release build (beta-release-2x Phase 0, Robert 2026-11-25). It also states the cap: The cap is 60 minutes for every validation run, also for the stable candidate (Robert, interactive 22:06: "A / altijd 60 min"); anything longer is read from remote telemetry of tester units as a TASK-3482 field row (F1 for the stable condition: no restart, no REST 503, largest block >= 8192 B). So the long release-candidate soak of TASK-1740 is not a bench soak at all; the open question to Robert about it is answered by his 22:06 reply and is closed.
- [ ] #5 Docs-only commit: evaluate.py --quick shows no new FAIL, counts quoted; no ledger tool, hook or gate is changed
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan 2026-12-10 (otgw-docs). Docs only; no ledger tool, hook or gate changes. Robert's choice (interactive 23:00, relayed by the coordinator): 'B: staande waiver alleen voor klasse B en C'.
1. Open docs/guides/agent-build-and-bench.md: the build ledger section (rule 'A different binary than the soaked one ... needs its own soak line or a waiver line', about line 70) and the soak preflight section (about line 146). Open scripts/buildledger.py (TYPES at line 26 includes waiver; the add and check commands) so the waiver text matches what 'check <build> --for publish' accepts. Open .claude/skills/beta-release-2x/SKILL.md Phase 0 (60 min soak on the public beta release build, Robert 2026-11-25) and TASK-1740 (long release-candidate soak) so the exclusions are exact.
2. Add a section 'Soak classes (standing waiver)': class A (heap, boot, SAT control, OTA, partition: full 60 min soak), class B (REST, UI, telemetry payload, no heap-path change: 15 min smoke), class C (host tests plus build only); who sets the class (the coordinator, raisable by the bench-tester, never lowered by the developer); the standing waiver covers class B and C only.
3. Quote Robert's choice verbatim with the stamp 'interactive 23:00, relayed by the coordinator'. Give the ledger waiver line text in the exact form the ledger rule asks for (waived soak, risk that stays, follow-up id or none).
4. State plainly that the section is NOT active. It activates when the field-proof evaluator pilot task is Done; name that task id (create one with the backlog CLI if none exists, and link it in the notes). Amend the line 'a different binary than the soaked one needs its own soak or a waiver' to point at the section without contradicting it.
5. State what it does NOT cover until Robert says otherwise: the 60 min soak on the public beta release build and the long release-candidate soak; the open question goes to Robert by DM through the coordinator.
6. Verify: python evaluate.py --quick, no new FAIL, counts quoted (only when commit charge is below 82 %); python scripts/buildledger.py check on a scratch ledger is not needed since no tool changes. Not verified: that class A/B/C boundaries match real incident history; say so in the Final Summary.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, 2026-12-16: (1) interactive 21:40, relayed by the coordinator in his own wording, NOT verbatim: no validation run longer than 60 minutes, shorter is fine, anything longer is taken from remote telemetry field data; (2) interactive 21:55, verbatim: "Ik wil niet dat je 24uur soaks doet, dat doen de testers voor mij, met remote telemetry. Dus stop daarmee in AC's. Verder kort de ACs in naar 60min, en kijk wat er al gedaan is."; (3) interactive 22:06, answer to "always, or an exception for the stable candidate?": "A / altijd 60 min". On that instruction the architect edited the soak-rule AC(s) so they carry the cap (old text kept in git history). No AC ticked.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
