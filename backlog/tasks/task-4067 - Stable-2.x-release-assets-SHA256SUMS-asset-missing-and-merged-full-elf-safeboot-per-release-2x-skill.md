---
id: TASK-4067
title: >-
  Stable 2.x release assets: SHA256SUMS asset missing (and merged-full, elf,
  safeboot per release-2x skill)
status: To Do
assignee: []
created_date: '2027-01-02 11:31'
updated_date: '2027-01-02T11:33:00Z'
labels:
  - release
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 11:30: v2.0.5 (and v2.0.4) have only 5 assets (flash zip, ino.bin, littlefs.bin, flash_otgw.bat, flash_otgw.sh), while .claude/skills/release-2x/SKILL.md step 3 lists SHA256SUMS, -merged-full.bin, .elf and OTGW-safeboot-<v>.bin and forbids loose .ino.bin/.littlefs.bin (TASK-3116). check_release_publication.py reports FAIL: SHA256SUMS is missing. Assets are immutable: fix the release procedure for the next stable 2.x release (v2.0.5 cannot be changed). Evidence: check_release_publication.py --tag v2.0.5 output.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 11:32: v2.0.5 publication was NOT blocked by this task: release live, Pages/manifest/Latest/update source PASS; only check_release_publication.py --tag v2.0.5 fails on (a) missing SHA256SUMS asset (assets immutable) and (b) the README subcheck (title/header links) that keeps complaining despite README edits on dev 7be5b3abb, release/2.x 1bdeefbb1, release/1.x 3707bd593. After 14:55: find out what exact text the check expects or whether the READMEs must be identical; and make the release-2x tooling (step 3) upload the right asset set next time (SHA256SUMS, -merged-full.bin, .elf, OTGW-safeboot-<v>.bin; no loose .ino.bin/.littlefs.bin) and run check_release_publication.py before publishing.
<!-- SECTION:NOTES:END -->
