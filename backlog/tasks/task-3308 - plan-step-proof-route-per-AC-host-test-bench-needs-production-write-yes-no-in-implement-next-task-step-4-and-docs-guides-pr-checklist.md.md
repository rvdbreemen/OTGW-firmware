---
id: TASK-3308
title: >-
  plan step: proof route per AC (host test / bench / needs production write
  yes-no) in implement-next-task step 4 and docs/guides/pr-checklist.md
status: To Do
assignee: []
created_date: '2026-12-07T06:17:15Z'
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
- [ ] #1 .claude/skills/implement-next-task/SKILL.md step 4 requires, per acceptance criterion, a named proof route: host test, bench, or production write (yes or no, and if yes the maintainer is asked before the build)
- [ ] #2 docs/guides/pr-checklist.md has the same line as a checklist item
- [ ] #3 The text is checked against TASK-3199 AC4: with the new step the AC would have been routed to the maintainer before the build (quoted in the task notes)
<!-- AC:END -->
