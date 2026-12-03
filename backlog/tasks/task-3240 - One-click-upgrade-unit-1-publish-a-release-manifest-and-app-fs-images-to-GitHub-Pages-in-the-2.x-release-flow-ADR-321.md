---
id: TASK-3240
title: >-
  One-click upgrade unit 1: publish a release manifest and app/fs images to
  GitHub Pages in the 2.x release flow (ADR-321)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T22:55:09Z'
updated_date: '2026-12-03 23:36'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1238000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-321 option A (pending Robert's answer). Plan: OTGW-field-data/_comms/oneclick_upgrade_plan_2026-12-03.md. beta_publish.py and the /beta-release-2x and /release-2x skills also publish manifest.json (version, tag, prerelease, files with name/size/sha256/role, partition_layout, needs_usb_from) and channels.json plus the .ino.bin and .littlefs.bin to the Pages branch; keep only the newest per channel.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Publish step writes manifest and images and then re-reads the published files and checks every SHA-256 against the manifest; a mismatch fails the publish (host test red on a corrupted file, green on the real one)
- [ ] #2 A fetch from Origin http://192.168.1.20 of the published manifest returns Access-Control-Allow-Origin: * (curl evidence)
- [ ] #3 The GitHub release assets and SHA256SUMS are unchanged (manual path untouched)
- [ ] #4 HARD STOP: enabling GitHub Pages on rvdbreemen/OTGW-firmware or pushing its Pages branch happens only after Robert's explicit yes for that one action by DM through the coordinator; nobody does it before. Pages holds release images and manifests only: no settings, no secrets, no per-device data
- [ ] #5 Manifest format pinned by a host test: version, tag, channel stable/beta (prerelease), per file name/size/sha256/role, partition_layout, needs_usb_from
- [ ] #6 The publish gate refuses a 2.x release whose Pages manifest or images are missing or do not match
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner per coordinator 00:19: otgw-poc-dev. ADR-321 Accepted (Robert DM 'A').
<!-- SECTION:NOTES:END -->
