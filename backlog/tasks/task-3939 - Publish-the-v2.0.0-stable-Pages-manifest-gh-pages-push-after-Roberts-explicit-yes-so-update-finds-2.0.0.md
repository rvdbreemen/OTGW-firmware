---
id: TASK-3939
title: >-
  Publish the v2.0.0 stable Pages manifest (gh-pages push after Robert's
  explicit yes) so /update finds 2.0.0
status: Done
assignee: []
created_date: '2026-12-29T20:48:01Z'
updated_date: '2026-12-29T20:49:54Z'
field_updated_at:
  status: '2026-12-29T20:49:54.769Z'
  content: '2026-12-29T20:49:54.769Z'
labels:
  - release
milestone: 2.0.1
dependencies: []
priority: high
type: task
ordinal: 3892000
workflow_history:
  - at: '2026-12-29T20:48:23Z'
    status: To Do
  - at: '2026-12-29T20:49:54Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Incident 2026-12-29: v2.0.0 was published on GitHub (latest, 11 assets, tag on release/2.x 4391a1670, publish row in ledger 2.0.0+4391a16) but the GitHub Pages stable step (ADR-321, /release-2x step 4b) was skipped. gh-pages still says 'Pages: v2.0.0-beta.1044' and channels.json has 'stable': null, so the one-click /update page (which reads channels.json) cannot find 2.0.0 while the header chip (releases API) shows it. The v2.0.0 manifest was prepared and verified locally (channels.json stable -> v2.0.0, beta stays 1044); the gh-pages push is a hard stop and waits for Robert's explicit yes by DM naming that action.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 gh-pages is pushed with the verified v2.0.0 Pages manifest (channels.json stable -> v2.0.0, beta stays 1044) after Robert's explicit yes by DM naming that push.
- [x] #2 python -I scripts/check_pages_release.py --tag v2.0.0 --expect-app-sha256 <sha256 of the .ino.bin> --wait 900 passes.
- [x] #3 The /update GitHub source finds 2.0.0 (channels.json stable == v2.0.0) and the header chip agrees; the live site is checked.
- [x] #4 Release checklist and /release-2x skill carry the Pages manifest as a required gate of every stable release (incident 2026-12-29 recorded).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: RESOLVED. Robert's explicit yes for the gh-pages push: "push", 2026-12-29 ~21:42 CET (relayed by the coordinator). Pages commit pushed: gh-pages deffc9fad..9338275b4 ("Pages: v2.0.0 (manifest and images; release_stable_manifest.py, ADR-321)"). Live verified after deploy: https://rvdbreemen.github.io/OTGW-firmware/channels.json -> stable {version 2.0.0, tag v2.0.0, manifest releases/v2.0.0/manifest.json}, beta stays 2.0.0-beta.1044; releases/v2.0.0/manifest.json live with app.bin 2357792 B and fs.bin 655360 B; check_pages_release.py --tag v2.0.0 --expect-app-sha256 a82bb6df... --wait 30 -> RESULT: PASS (3 PASS: Pages images equal zip .ino.bin/.littlefs.bin; SHA256SUMS line; newest Pages build built at 9338275b4). The /update GitHub source now finds 2.0.0 (channels.json stable 2.0.0), the header chip agrees. Gate recorded in the 2.0.0 checklist (line 48 + GATE bullet + incident section, resolved) and release-2x skill steps 4b/5b + Important rules. AC1-AC4 ticked.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29: v2.0.0 Pages stable manifest published after Robert's explicit yes ("push", ~21:42 CET): gh-pages 9338275b4; channels.json stable -> v2.0.0 (beta stays 2.0.0-beta.1044); manifest app.bin 2357792 B, fs.bin 655360 B; check_pages_release PASS 3/3; /update finds 2.0.0. Pages gate recorded in the 2.0.0 checklist and the release-2x skill (4b/5b) for 2.0.1 and every stable release.
<!-- SECTION:FINAL_SUMMARY:END -->
