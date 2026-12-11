---
id: TASK-3381
title: >-
  Backlog board and task create take minutes: turn off the cross-branch scan,
  prune landed lane branches, report upstream
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T19:56:16Z'
updated_date: '2026-12-11T07:58:20Z'
labels:
  - tooling
  - backlog
dependencies: []
ordinal: 1314000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
backlog board export took 220 s in the main tree and 78-89 s in a fresh origin/dev worktree (backlog.md 1.57.4 = latest, so no upgrade fix). GIT_TRACE: 94 per-branch git log walks over 30 days of shared history (3019 commits) ~107 s plus 2234 single git show spawns ~66 s. task create uses the same scan for the next free ID (getOccupiedTaskIds). With check_active_branches false: 13 s, 962 tasks. The 288 tasks only the scan finds are all old IDs (max 1984, dev max 3375) left on stale lane branches. Robert 2026-12-10 20:34: 'Doe 2 + 3 + 4'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 backlog/config.yml has check_active_branches: false on origin/dev
- [x] #2 backlog board export from an origin/dev tree runs in under 30 s, measured
- [ ] #3 Local lane branches whose content all landed on dev are deleted, with a ref backup to restore them
- [x] #4 Upstream issue filed at MrLesk/Backlog.md with the measurements
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC2 evidence 2026-12-10 ~21:05: backlog board export in a worktree on origin/dev 8c44a9278 with check_active_branches false: 12516 ms and 11195 ms, 963 tasks, exit 0. Same tree type with the default config: 89 s and 78 s, 1249 tasks. task list --plain 10.6 s. task create still took 60.7 s (it also reads the backlog dir of all 28 worktrees, loadTaskFileNameEntries).

ID safety: task create takes the next ID from getOccupiedTaskIds = branch-scan corpus + task files in every git worktree. With the scan off, IDs that exist only on a branch without a worktree no longer count. Today those are 288 old IDs, all <= 1984 while dev max is 3375, so next-ID = max+1 is unchanged. Remaining risk: a new task that exists only on a lane branch without a worktree.

AC3 result: 0 of 61 eligible local branches proved landed. git cherry: every branch has 1-12 commits with no patch-id twin on origin/dev. git merge-tree --write-tree against origin/dev: none gives the origin/dev tree; most conflict in ~60 files (version banners), some carry real unmerged work (lane-1689tls: scripts/tls, tests/test_tls_mini_bundle.py). Excluded: 21 branches checked out in a worktree, 4 younger than 24 h. Nothing deleted; the triage list goes to the coordinator. Ref backup of all local heads taken anyway: scratchpad refs-backup-20261210-2035.txt.

AC4: filed https://github.com/MrLesk/Backlog.md/issues/1324 (2026-12-10 ~21:15), with the measurement table, the GIT_TRACE breakdown, three untested fix ideas, and the task create next-ID cost (getOccupiedTaskIds with forceRemoteRefresh).

AC1: pushed to origin/dev 2026-12-10 22:2x, git rev-parse --short HEAD = be428c9f3 = origin/dev after fetch; git cherry origin/dev lane = 0 lines. AC3 open: 0 of 61 eligible lane branches proved landed (git cherry 1-12 unmatched each, merge-tree never yields the dev tree), nothing deleted; needs Robert's waiver or a new AC wording.

Waiver AC3 (Robert, interactive 22:32): "A" for "Local lane branches whose content all landed on dev are deleted, with a ref backup to restore them"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: check_active_branches false pushed to origin/dev in be428c9f3 (config + task), AC1 tick in 4ae55b26a; git rev-parse --short HEAD = origin/dev = 4ae55b26a after fetch, git cherry 0 lines. AC2: fresh origin/dev worktree, backlog board export 12516 ms and 11195 ms (963 tasks, exit 0) vs 89 s and 78 s with the default config (1249 tasks); limiter was 94 per-branch git log calls (~107 s) and 2234 git show calls (~66 s) in GIT_TRACE. AC4: https://github.com/MrLesk/Backlog.md/issues/1324, verified OPEN. AC3 WAIVED by Robert (interactive, 22:32, 2026-12-10), answer to 'Zie je AC3 af (A), zodat TASK-3381 naar Done kan?': "A". Waived AC text: 'Local lane branches whose content all landed on dev are deleted, with a ref backup to restore them'. Reason: 0 of 61 eligible lane branches proved landed (git cherry 1-12 unmatched commits each, merge-tree never yields the dev tree); nothing deleted; ref backup of all heads kept at refs-backup-20261210-2035.txt in the session scratchpad. Remaining risk: ~93 local branches stay; with the scan off they no longer cost board time; branch triage belongs to their owning sessions. Follow-up: none. Not verified: next-ID safety for a task that exists only on a lane branch without a worktree (scan off no longer sees it).
<!-- SECTION:FINAL_SUMMARY:END -->
