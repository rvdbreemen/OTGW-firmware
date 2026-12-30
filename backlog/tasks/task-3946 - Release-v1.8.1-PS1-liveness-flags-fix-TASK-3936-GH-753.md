---
id: TASK-3946
title: 'Release v1.8.1: PS=1 liveness flags fix (TASK-3936, GH #753)'
status: To Do
assignee: []
created_date: '2026-12-29T21:42:11Z'
updated_date: '2026-12-29T21:44:03Z'
field_updated_at:
  content: '2026-12-29T21:44:03.040Z'
labels:
  - 1.x
  - release
dependencies: []
priority: high
type: task
ordinal: 3899000
workflow_history:
  - at: '2026-12-29T21:42:41Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's request (DM 2026-12-29 ~23:10 CET): "Kan je ook een release van 1.8.1 doen ten behoeve van pr://753" (GitHub issue #753, Domoticz: thermostatconnected/boilerconnected/otgwconnected false in PS=1 mode). The 1.x fix for processPSSummary is commit 84c87457a on branch lane/task-3936-1x (src/OTGW-firmware/OTGW-Core.ino + tests/test_ps_summary_liveness_3936.py; a valid PS=1 summary stamps epochBoilerlastseen/epochThermostatlastseen and calls evaluateOTBusLiveness(false); 3 s tick clears after 30 s silence). Ported to dev as TASK-3938 (ee2715e40). Worktree wt-1x-181 on branch lane/release-1.8.1 from origin/otgw-1.x.x; 1.x release flow in .claude/skills/release/SKILL.md (source branch otgw-1.x.x, release branch release/1.x).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The 1.x fix (84c87457a) is on otgw-1.x.x and on release/1.x.
- [ ] #2 release/1.x carries the 1.8.1 release content: version.h 1.8.1 (no prerelease), RELEASE_NOTES_1.8.1.md, RELEASE_GITHUB_1.8.1.md, CHANGELOG [1.8.1] - <date>, README What's New in v1.8.1 and latest 1.x = v1.8.1.
- [ ] #3 1.x build + bench on .15/.16 (TASK-3936 AC2: PS=1 flags true during heat demand) are done and quoted; Robert's go recorded.
- [ ] #4 GitHub release v1.8.1 published with assets, --latest=false (2.0.0/2.0.1 stays Latest); tag v1.8.1 on release/1.x.
- [ ] #5 Issue #753 outcome recorded (1.x fix in v1.8.1; 2.x side TASK-3938 follows in 2.0.1; bench/field evidence noted).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: 1.x release prep done. (1) Fix on otgw-1.x.x: cherry-pick -x of 84c87457a -> 87186a5b1 (src/OTGW-firmware/OTGW-Core.ino + tests/test_ps_summary_liveness_3936.py), pushed otgw-1.x.x 8603c17a4..87186a5b1. (2) release/1.x (worktree wt-1x-181, local branch lane/release-1.8.1-r1 from origin/release/1.x 01321bc71): cherry-pick a8d783e85 (same fix) + release content commit 965cc864d (version.h 1.8.1: PATCH 1, BUILD 3717, githash a8d783e, no prerelease; RELEASE_NOTES_1.8.1.md; RELEASE_GITHUB_1.8.1.md; CHANGELOG.md [Unreleased] empty + [1.8.1] - 2026-12-29; README.md What's New in v1.8.1 + Latest stable release v1.8.1 + banner link v1.8.1; docs/BREAKING_CHANGES.md v1.8.1 no breaking changes), pushed release/1.x 01321bc71..965cc864d. Not done yet (needs build/bench/Robert go): 1.x build, bench on .15/.16 (TASK-3936 AC2), tag v1.8.1, GitHub release with --latest=false, assets, 1.x issue #753 outcome. Coordinator asked the release notes to mention 'the 7 rules'; not found in the 1.x tree docs (release skill, CLAUDE.md, 1.8.0 notes) - asked the coordinator; notes describe the PS=1 liveness behaviour instead.
<!-- SECTION:NOTES:END -->
