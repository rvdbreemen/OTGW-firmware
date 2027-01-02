---
id: TASK-4067
title: >-
  Stable 2.x release assets: SHA256SUMS asset missing (and merged-full, elf,
  safeboot per release-2x skill)
status: To Do
assignee: []
created_date: '2027-01-02 11:31'
labels:
  - release
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 11:30: v2.0.5 (and v2.0.4) have only 5 assets (flash zip, ino.bin, littlefs.bin, flash_otgw.bat, flash_otgw.sh), while .claude/skills/release-2x/SKILL.md step 3 lists SHA256SUMS, -merged-full.bin, .elf and OTGW-safeboot-<v>.bin and forbids loose .ino.bin/.littlefs.bin (TASK-3116). check_release_publication.py reports FAIL: SHA256SUMS is missing. Assets are immutable: fix the release procedure for the next stable 2.x release (v2.0.5 cannot be changed). Evidence: check_release_publication.py --tag v2.0.5 output.
<!-- SECTION:DESCRIPTION:END -->
