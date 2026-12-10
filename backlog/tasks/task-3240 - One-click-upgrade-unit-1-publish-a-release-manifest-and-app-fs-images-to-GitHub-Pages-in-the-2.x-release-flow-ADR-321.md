---
id: TASK-3240
title: >-
  One-click upgrade unit 1: publish a release manifest and app/fs images to
  GitHub Pages in the 2.x release flow (ADR-321)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T22:55:09Z'
updated_date: '2026-12-10T19:32:21Z'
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
- [x] #2 A fetch from Origin http://192.168.1.20 of the published manifest returns Access-Control-Allow-Origin: * (curl evidence)
- [x] #3 The GitHub release assets and SHA256SUMS are unchanged (manual path untouched)
- [x] #4 HARD STOP: enabling GitHub Pages on rvdbreemen/OTGW-firmware or pushing its Pages branch happens only after Robert's explicit yes for that one action by DM through the coordinator; nobody does it before. Pages holds release images and manifests only: no settings, no secrets, no per-device data
- [x] #5 Manifest format pinned by a host test: version, tag, channel stable/beta (prerelease), per file name/size/sha256/role, partition_layout, needs_usb_from
- [x] #6 The publish gate refuses a 2.x release whose Pages manifest or images are missing or do not match
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner per coordinator 00:19: otgw-poc-dev. ADR-321 Accepted (Robert DM 'A').

2026-12-04 00:5x otgw-poc-dev, host work on lane-oneclick (all against temp dirs; no Pages, no gh-pages, no GitHub call). Code: scripts/release_manifest.py (build_manifest, validate_manifest/channels, publish, verify_published = the gate, needs_usb), scripts/beta_publish.py step 3b with --pages-dir/--partition-layout/--needs-usb-from/--require-pages (writes locally, never pushes), skills beta-release-2x and release-2x updated. Evidence: RED first: python tests/test_release_manifest.py failed with FileNotFoundError (scripts/release_manifest.py absent); tests/test_beta_publish_pages.py: 4 of 5 errors (unknown options). GREEN: test_release_manifest.py Ran 21 OK (schema pinned by the fixtures; a corrupted image, wrong size, missing image, missing manifest, channels naming another release are all refused; only newest per channel kept; only images+manifests written); test_beta_publish_pages.py Ran 5 OK (dry run writes a manifest whose sha256/size equal the build; a corrupted published file refuses the release before any draft/tag; --require-pages without --pages-dir refused; without the options output unchanged). MUTANTS: 5 in test_release_manifest.py (sha256 compare, size compare, file existence, channels link, needs_usb <= instead of <) each make their gate test fail; beta_publish --require-pages mutant (BETA_PUBLISH_SCRIPT) makes test_require_pages_without_a_pages_dir_is_refused fail. Regression AC3: OTGW_BUILD_LEDGER=0 python tests/test_beta_publish.py Ran 57 OK (252 s): release assets and SHA256SUMS untouched (UPLOADED_KEYS unchanged). evaluate.py --quick 103 passed 0 failed. NOT done / not verifiable here: AC2 (curl with Origin http://192.168.1.20 against a real Pages URL) needs Pages enabled = AC4, a hard stop needing Robert's DM yes naming the action; AC4 open. --require-pages stays off by default until Pages exists, so today the gate is opt-in. Full suite via the NAS (bench-tester) not run.

2026-12-07 00:0x otgw-docs, Pages enabled (ADR-321 option A). Authority: Robert, interactive 2026-12-06 23:55 (question named: enable GitHub Pages on rvdbreemen/OTGW-firmware and push its Pages branch, TASK-3240/3241/3243), answer 'A: Pages aan voor echte releases'; relayed by the coordinator, who also stated the reading: Robert's 2026-12-04 07:34 condition 'Pas na de bench van TASK-3243' still holds for publishing real stable releases, so the first content is test content only. His first answer at 23:34 was 'B: eerst alleen testrelease (Aanbevolen)' and is replaced by the 23:55 answer.

What was done (gh output, 2026-12-07 00:0x laptop clock): orphan branch gh-pages pushed to origin, commit 783128077c642c616bc83556748f9be6f88e93af ('git ls-remote --heads origin gh-pages' = 783128077c642c616bc83556748f9be6f88e93af refs/heads/gh-pages). The push itself turned Pages on; my explicit POST repos/rvdbreemen/OTGW-firmware/pages returned 409 'GitHub Pages is already enabled'. State: gh api repos/rvdbreemen/OTGW-firmware/pages --jq '{status,source,https_enforced,public}' = {"https_enforced":true,"public":true,"source":{"branch":"gh-pages","path":"/"},"status":"built"}. Content, only what ADR-321 lists: channels.json (173 B) and releases/v2.0.0-beta.558/ with manifest.json (681 B), app.bin (2287280 B), fs.bin (655360 B); built with scripts/release_manifest.py publish() (its verify_published gate passed) from the flash zip of the v2.0.0-beta.558 prerelease only. app.bin sha256 99d344fb729711d2da41d180daca75ab4692d1d1b5d0e524463f90c67e6cb997 and fs.bin 27b981f7981b04af7654723ff2220b34d6c843854cb1625a95d389513248f260 equal the .ino.bin and .littlefs.bin lines of the release SHA256SUMS; the zip itself checks OK against SHA256SUMS. Branch tree (gh api .../git/trees/gh-pages?recursive=1): exactly those 4 files, no settings, no secrets, no per-device data. No stable, no v1.7.11, nothing else.

AC2 evidence (curl -H 'Origin: http://192.168.1.20' against https://rvdbreemen.github.io/OTGW-firmware/): channels.json 200, manifest.json 200, app.bin 200 (Content-Length 2287280), fs.bin 200 (655360), each with 'Access-Control-Allow-Origin: *'. The bytes GitHub serves re-hash to the manifest values (curl | sha256sum = 99d344fb... and 27b981f7...). manifest.json values: partition_layout safeboot3, needs_usb_from 2.0.0-beta.522. Sources: OTGW-ModUpdateServer-esp32.h:147 '#define OTGW_PARTITION_LAYOUT "safeboot3"' at tags v2.0.0-beta.558 and v2.0.0-beta.522, but :145 '"safeboot"' at v2.0.0-beta.504; ADR-316 (layout safeboot3, app0 2368K, LittleFS 640K, ADR-316 context: units on beta.496 and beta.504 refuse an image with another layout word over WiFi); the first public tag whose partitions_otgw_esp32.csv has 2368K is v2.0.0-beta.522; per docs/design/oneclick-manifest-schema.md a unit running a version below needs_usb_from needs USB. Public root URL answers 404 (no index page, by design).

Still open on purpose: the stable channel. Stable releases go to Pages only after the TASK-3243 bench passes (Robert 2026-12-04 07:34 condition, kept by the coordinator's reading above). Only the beta channel holds content (beta.558 as test content).

2026-12-10 backlog audit: all 6 ACs were already ticked; code on origin/dev (52c5de2b8, 1c61b587c, d3a472e16), first in beta.535 (git tag --contains).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All six ACs ticked with evidence in the notes (publish step re-reads and checks SHA-256, CORS header, release assets unchanged, hard-stop kept, manifest format pinned by a host test, publish gate). Code on dev, first in v2.0.0-beta.535. Nothing open, nothing forced.
<!-- SECTION:FINAL_SUMMARY:END -->
