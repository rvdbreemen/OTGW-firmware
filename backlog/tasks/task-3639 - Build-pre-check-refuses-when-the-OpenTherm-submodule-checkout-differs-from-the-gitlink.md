---
id: TASK-3639
title: >-
  Build pre-check refuses when the OpenTherm submodule checkout differs from the
  gitlink
status: To Do
assignee: []
created_date: '2026-12-21T11:44:20Z'
labels:
  - tooling
  - build
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3631000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On 2026-12-21 two worktrees had src/libraries/OpenTherm checked out at 51aa68e while HEAD recorded e150abf (TASK-3620); a build there would ship the old library under the new githash. otgw-docs caught it by hand before the beta.694 build. Coordinator order 2026-12-21: a pre-check in the build entry (build.py through build.bat/build.sh) that compares the submodule HEAD with git ls-tree HEAD and refuses with the fix command (git submodule update -- src/libraries/OpenTherm).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The build refuses with a one-line reason and the fix command when a submodule checkout differs from its gitlink; shown red on a planted mismatch
- [ ] #2 A matching checkout builds as before, and the check prints one line on pass
- [ ] #3 No false refusal for the register submodule docs/sat/decisions, which is not built
<!-- AC:END -->
