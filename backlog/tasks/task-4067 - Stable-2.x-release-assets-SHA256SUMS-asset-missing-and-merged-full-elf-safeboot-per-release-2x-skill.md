---
id: TASK-4067
title: >-
  Stable 2.x release assets: SHA256SUMS asset missing (and merged-full, elf,
  safeboot per release-2x skill)
status: In Review
assignee: []
created_date: '2027-01-02 11:31'
updated_date: '2027-01-02T13:13:00Z'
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

2027-01-02 14:20: README subcheck now PASS on all three branches (dev, release/2.x, release/1.x); it was raw.githubusercontent.com cache lag right after the README commits, not a text fault. check_release_publication.py --tag v2.0.5 now 8/10: only the missing SHA256SUMS asset and the flash zip sha check that depends on it remain FAIL (assets immutable; fix for next stable 2.x release: step 3 tooling must attach SHA256SUMS, -merged-full.bin, .elf, OTGW-safeboot-<v>.bin and no loose .ino.bin/.littlefs.bin; run check_release_publication.py before publishing).

2027-01-02 14:25: v2.0.5 is live and verified (8/10 check; remaining FAILs are the immutable asset gaps). Tooling points for the next stable 2.x release are recorded: step 3 must upload SHA256SUMS, -merged-full.bin, .elf, OTGW-safeboot-<v>.bin and no loose .ino.bin/.littlefs.bin; run check_release_publication.py before publishing. Status In Review (not implemented yet; acts at the next stable 2.x release).
<!-- SECTION:NOTES:END -->
