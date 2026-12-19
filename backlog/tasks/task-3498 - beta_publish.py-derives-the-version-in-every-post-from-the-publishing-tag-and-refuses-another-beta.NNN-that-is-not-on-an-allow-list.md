---
id: TASK-3498
title: >-
  beta_publish.py derives the version in every post from the publishing tag and
  refuses another beta.NNN that is not on an allow-list
status: To Do
assignee:
  - '@poc-dev'
created_date: '2026-12-17T06:00:24Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1405000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: retro OTGW-field-data/_retro/2026-12-17.md finding 6. Public text named the wrong beta and was edited after publishing. Evidence in the retro (git and _comms only, Discord not read): 7745b93f0 (14:04, beta.635 notes heading fixed two minutes after 05c19e7d1), b635ba852 (17:21, 'corrected beta.635 notes' inside the beta.636 release notes), 5c55cabc5 (00:50, beta.637 notes amended with the soak result); _comms/beta636_draft holds a _final variant of every text beside the first draft, so each text needs two passes; _comms/beta635_draft/CLAIMS_CHECK_beta.635.md shows a claims check exists. Proposal: scripts/beta_publish.py takes the version from one source, the tag it publishes, and refuses a post whose text contains another 'beta.NNN' that is not in the release's own allow-list ('previous: beta.N' and the notes link list); the hourly post is generated from that source instead of free text. Retro estimate 1 to 2 hours; risk: false refusals when a post legitimately names the previous beta (the allow-list covers it). Not checked by the architect: scripts/beta_publish.py content (exists on origin/dev, not opened), the Discord edits. Owner: poc-dev. No src change; public text rules of the beta skill stay as they are.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 beta_publish.py takes the version of every post from the tag being published; a post text that contains a different beta.NNN outside the allow-list is refused with the offending string quoted; red: text with beta.635 while publishing beta.637 is refused
- [ ] #2 Green: the correct text passes, and a text that names the previous beta in the allow-listed form passes
- [ ] #3 The hourly post is generated from the tag source (no free version text); a dry run of the script prints the posts for a tag without publishing anything
- [ ] #4 python scripts/run_tests.py shows no new failure; the Final Summary names what was not verified (no real publish was run)
<!-- AC:END -->
