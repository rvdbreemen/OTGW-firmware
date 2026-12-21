---
id: TASK-3670
title: 'Hard stops: pre-push refuses a push to main and a force-push'
status: To Do
assignee: []
created_date: '2026-12-21T23:25:01Z'
labels:
  - tooling
  - process
  - agentic
  - needs-maintainer-ok
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: medium
ordinal: 3656000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A push to main and a force-push need Robert's explicit yes for that one action. No hook looks at either: .githooks/pre-push runs five checks and none reads the target branch or a rewrite of the remote history, and sessions run with bypassPermissions (.claude/settings.json). The third gap of F14, shell writes on task files, was closed by the backlog guard task of 2026-12-22. Whether GitHub protects main is not verified: the session that filed this had no access to the API.

Robert decides. Options:
A. Both: branch protection on GitHub and the check in pre-push.
B. Only pre-push. Works at once, but a machine without the hooks path passes.
C. Only GitHub. Catches every client, but the message comes after the attempt and a release needs a way through.
D. Nothing, the rule stays text.

Recommendation: A. The rule is a hard stop and has no gate at all today.

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F14) and chapter 14 (P14, question 3). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Robert's choice is quoted in the notes
- [ ] #2 The branch protection of main, release/2.x and otgw-1.x.x is read from GitHub and written in the notes with the date
- [ ] #3 With option A or B: pre-push refuses a push to refs/heads/main and a non-fast-forward push to dev, main, otgw-1.x.x and release/2.x, and names the variable that allows it for one push
- [ ] #4 The stable release skills (/release, /release-2x) name that variable in the step where main moves
- [ ] #5 A test with a temporary repository and a bare remote: red without the check, green with it; a normal push to dev and to an own lane is not blocked
<!-- AC:END -->
