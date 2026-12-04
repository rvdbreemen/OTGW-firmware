---
id: TASK-3250
title: >-
  Public beta v2.0.0-beta.535 (08:00 slot 2026-12-04, release commit over
  beta.522)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-04 05:40'
labels:
  - release
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Release commit for the 08:00 public beta of 2026-12-04: release notes, CHANGELOG rollover, README link. Covers builds beta.524, 525, 526, 531, 534 and 535 since the last public beta beta.522.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Release commit pushed to dev (docs only) on top of origin/dev
- [ ] #2 Build of the release commit soaked 1 h on bench unit .63 without restart, crashlog or heap trend
- [ ] #3 Tag v2.0.0-beta.535 on the release commit, GitHub prerelease published with --latest=false and asset sha256 verified
- [ ] #4 Alpha note, beta-testing announcement and contributor notice posted
<!-- AC:END -->
