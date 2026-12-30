---
id: TASK-3956
title: >-
  Dashboard: nightly backup of the PocketBase scripts and docs on the NAS (local
  copy, removed within 7 days)
status: To Do
assignee: []
created_date: '2026-12-30 13:41'
updated_date: '2026-12-30T15:32:00Z'
labels:
  - tooling
  - docs
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Claude-dashboard-builder's lane/claude-nightly-backup (wt-claude-dash-backup, 5 commits on 77de0ce): a small nightly copy of the PocketBase scripts and docs without telemetry, kept local (not on the NAS), removed within 7 days; install steps for /volume1/otgw-backup rehearsed as written; the copies folder can go to a root-only folder and is refused when it stays open; the backup test wrapper allows 400 s instead of 60 s on a busy laptop (12 tests, 11 green and 1 skipped on Windows, 24.8 s, rc 0). scripts docs/BACKUP.md sha256 unchanged (53c26c37/71f1dc1d). Tooling/docs lane, not firmware 2.0.2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The nightly backup lane (lane/claude-nightly-backup, eec8a4d) is reviewed and pushed to dev.
- [ ] #2 The backup tests pass (11 green, 1 skipped on Windows) and the documented install steps match the scripts.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 16:27 pushed to OTGW-dashboard origin/master: lane/exclude-all 77de0ce (live 0.14.3 code) then lane/claude-nightly-backup eec8a4d (backup lane). Nothing live changed: live stays 0.14.3; installation is a separate release with Robert's yes.

2026-12-30 16:31 Robert answered interactively 'Q3: C' on the dashboard testunit IDs: do nothing; 1341b21 is NOT pushed; the full testunit IDs stay in docs/DEPLOY-0.14.3.md and in the history; no history rewrite. If the repository is ever made public, sanitize the history first.

30 dec 2026: geland op OTGW-dashboard origin/master, eec8a4d (backup) en 9dff48d (grafieken + merge). Niet live; live blijft 0.14.3. Nacontrole vond 4 volledige IDs van eigen testunits in docs/DEPLOY-0.14.3.md (commit 77de0ce). Besluit Robert (Q3: C): laten staan, ook in de geschiedenis, niet herschrijven. Wordt de repo ooit openbaar, dan eerst de geschiedenis saneren.
<!-- SECTION:NOTES:END -->
