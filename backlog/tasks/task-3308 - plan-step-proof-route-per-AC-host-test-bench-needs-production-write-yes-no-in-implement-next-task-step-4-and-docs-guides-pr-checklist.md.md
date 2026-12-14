---
id: TASK-3308
title: >-
  plan step: proof route per AC (host test / bench / needs production write
  yes-no) in implement-next-task step 4 and docs/guides/pr-checklist.md
status: Done
assignee:
  - '@claude'
created_date: '2026-12-07T06:17:15Z'
updated_date: '2026-12-14T22:14:40Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1279000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the daily retro 2026-12-07 finding 5 (OTGW-field-data/_retro/2026-12-07.md). TASK-3199 AC4 (duplicate +1 per resend) cannot be proven without a write to production; it was designed, built and benched before anyone asked how to prove it, and the bench request already demanded it. Smaller cases of the same pattern: TASK-3049 AC2 ticked without own evidence and unticked at 34aee6371, TASK-3234 AC4 unticked at 5ebc5caa2. Scope: process text only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 .claude/skills/implement-next-task/SKILL.md step 4 requires, per acceptance criterion, a named proof route: host test, bench, or production write (yes or no, and if yes the maintainer is asked before the build)
- [x] #2 docs/guides/pr-checklist.md has the same line as a checklist item
- [x] #3 The text is checked against TASK-3199 AC4: with the new step the AC would have been routed to the maintainer before the build (quoted in the task notes)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Checked against TASK-3199 AC4, quoted verbatim: "Bench check by otgw-bench-tester with a forced duplicate (resend of a stored seq): server rows unchanged, unit duplicates +1, sent unchanged, no failed". That AC proves itself only by inspecting rows on the production telemetry server, not on a bench unit alone. Under the new step 4 the plan would have named it as a production write (yes) and put it to the maintainer before the build, instead of designing, building and benching first and asking how to prove it afterwards. Scope kept to process text: no code, no tests changed; evaluate.py --quick 114 checks, 0 FAIL.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Step 4 of the implement-next-task skill and the PR checklist now require a named proof route per acceptance criterion: host test, bench, or production write (yes or no). An AC that needs a production write (live server or database, customer unit, release) is put to the maintainer before the build, with the options and a recommendation. Checked against TASK-3199 AC4 (server rows on the production telemetry server), which the new rule would have routed to the maintainer before the build. Docs only; evaluate.py --quick 114 checks, 0 FAIL.
<!-- SECTION:FINAL_SUMMARY:END -->
