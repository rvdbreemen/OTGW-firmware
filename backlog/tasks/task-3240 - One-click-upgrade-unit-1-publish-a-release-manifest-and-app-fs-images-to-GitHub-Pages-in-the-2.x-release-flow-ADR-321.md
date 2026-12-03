---
id: TASK-3240
title: >-
  One-click upgrade unit 1: publish a release manifest and app/fs images to
  GitHub Pages in the 2.x release flow (ADR-321)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T22:55:09Z'
updated_date: '2026-12-03 23:50'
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
- [x] #1 Publish step writes manifest and images and then re-reads the published files and checks every SHA-256 against the manifest; a mismatch fails the publish (host test red on a corrupted file, green on the real one)
- [ ] #2 A fetch from Origin http://192.168.1.20 of the published manifest returns Access-Control-Allow-Origin: * (curl evidence)
- [x] #3 The GitHub release assets and SHA256SUMS are unchanged (manual path untouched)
- [ ] #4 HARD STOP: enabling GitHub Pages on rvdbreemen/OTGW-firmware or pushing its Pages branch happens only after Robert's explicit yes for that one action by DM through the coordinator; nobody does it before. Pages holds release images and manifests only: no settings, no secrets, no per-device data
- [x] #5 Manifest format pinned by a host test: version, tag, channel stable/beta (prerelease), per file name/size/sha256/role, partition_layout, needs_usb_from
- [x] #6 The publish gate refuses a 2.x release whose Pages manifest or images are missing or do not match
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner per coordinator 00:19: otgw-poc-dev. ADR-321 Accepted (Robert DM 'A').

2026-12-04 00:5x otgw-poc-dev, host work on lane-oneclick (all against temp dirs; no Pages, no gh-pages, no GitHub call). Code: scripts/release_manifest.py (build_manifest, validate_manifest/channels, publish, verify_published = the gate, needs_usb), scripts/beta_publish.py step 3b with --pages-dir/--partition-layout/--needs-usb-from/--require-pages (writes locally, never pushes), skills beta-release-2x and release-2x updated. Evidence: RED first: python tests/test_release_manifest.py failed with FileNotFoundError (scripts/release_manifest.py absent); tests/test_beta_publish_pages.py: 4 of 5 errors (unknown options). GREEN: test_release_manifest.py Ran 21 OK (schema pinned by the fixtures; a corrupted image, wrong size, missing image, missing manifest, channels naming another release are all refused; only newest per channel kept; only images+manifests written); test_beta_publish_pages.py Ran 5 OK (dry run writes a manifest whose sha256/size equal the build; a corrupted published file refuses the release before any draft/tag; --require-pages without --pages-dir refused; without the options output unchanged). MUTANTS: 5 in test_release_manifest.py (sha256 compare, size compare, file existence, channels link, needs_usb <= instead of <) each make their gate test fail; beta_publish --require-pages mutant (BETA_PUBLISH_SCRIPT) makes test_require_pages_without_a_pages_dir_is_refused fail. Regression AC3: OTGW_BUILD_LEDGER=0 python tests/test_beta_publish.py Ran 57 OK (252 s): release assets and SHA256SUMS untouched (UPLOADED_KEYS unchanged). evaluate.py --quick 103 passed 0 failed. NOT done / not verifiable here: AC2 (curl with Origin http://192.168.1.20 against a real Pages URL) needs Pages enabled = AC4, a hard stop needing Robert's DM yes naming the action; AC4 open. --require-pages stays off by default until Pages exists, so today the gate is opt-in. Full suite via the NAS (bench-tester) not run.
<!-- SECTION:NOTES:END -->
