---
id: TASK-3164
title: >-
  ADR supersession metadata gap: ADR-305 replaces ADR-252 and ADR-296 in full,
  but the frontmatter does not say so
status: To Do
assignee:
  - '@otgw-docs'
created_date: '2026-11-28T20:49:00Z'
updated_date: '2026-11-28T20:54:00Z'
labels:
  - docs
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1207000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by otgw-architect 2026-11-28 (issue-226 note). ADR-305:42 says it replaces ADR-252 and ADR-296 in full, but ADR-305 has supersedes: [] and ADR-252 (and ADR-296, to check) keep status Accepted with superseded_by null. Fix the pointer through the adr-kit route (supersession metadata and README entries), never by editing the Accepted ADR text. Also grep for other prose like 'replaces ADR-NNN in full' or 'supersedes ADR-NNN' whose frontmatter does not match. Coordinator order 2026-11-28 21:55.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 ADR-305 frontmatter supersedes lists ADR-252 and ADR-296, and both carry superseded_by ADR-305 with the matching status, set through adr-kit
- [ ] #2 README entries of ADR-252, ADR-296 and ADR-305 show the supersession
- [ ] #3 adr-kit lint shows the chain ADR-252 -> ADR-305 and ADR-296 -> ADR-305 consistent (command and output in the notes)
- [ ] #4 A grep over docs/adr for prose replaces/supersedes lines lists every other mismatch with frontmatter; each is fixed or listed as a follow-up
<!-- AC:END -->
