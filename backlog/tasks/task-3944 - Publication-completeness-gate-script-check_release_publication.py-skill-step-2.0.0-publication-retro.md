---
id: TASK-3944
title: >-
  Publication completeness gate: script check_release_publication.py + skill
  step (2.0.0 publication retro)
status: Done
assignee: []
created_date: '2026-12-29T21:20:19Z'
updated_date: '2026-12-29T21:44:49Z'
field_updated_at:
  content: '2026-12-29T21:44:49.967Z'
  status: '2026-12-29T21:44:49.967Z'
labels:
  - release
  - tooling
milestone: 2.0.1
dependencies: []
priority: high
type: task
ordinal: 3897000
workflow_history:
  - at: '2026-12-29T21:20:43Z'
    status: To Do
  - at: '2026-12-29T21:44:49Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3, 4, 5, 6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asked to evaluate the v2.0.0 publication, analyse what was forgotten and make sure it cannot happen again ("Evalueer de 2.0.0 publicatie, analyseer wat je nog vergeten was, en zorg ervoor dat dat niet meer kan gebeuren."). Evaluation: OTGW-field-data/_retro/2026-12-29-2.0.0-publication.md. What it found: Pages stable manifest missed and /update not acceptance-tested; README and branch pointers stale (main, stale v1.7.11 and /releases/latest); announcement drafts wrong (RC comparison, TASK numbers, missing frost protection and credits, sort wording, leading claim); an ad-hoc runbook beside the skill; DM outage; thanks/SAT note outstanding; branch rename sweep done after; Pages beta channel stale. Owner: otgw-dev-4 after TASK-3941 (the registration work).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 check_release_publication.py checks (a) the GitHub release is latest == tag, the assets count/names and the flash-zip sha256 equal the recorded values.
- [x] #2 check_release_publication.py checks (b) GitHub Pages channels.json stable == tag and releases/<tag>/manifest.json sha256/size equal the release .ino.bin and .littlefs.bin.
- [x] #3 check_release_publication.py checks (c) the README version and branch references on origin/dev, origin/release/2.x and origin/release/1.x: current stable mentions, 1.x links point at the v1.x tag not /releases/latest, no stale version like v1.7.11.
- [x] #4 check_release_publication.py checks (d) the /update GitHub source condition (channels stable) and prints PASS/FAIL lines plus an exit code; tests cover each FAIL path (red on the old state), run without network in tests (fixtures) and live.
- [x] #5 The release-2x skill and the 2.0.0/2.0.1 checklists call check_release_publication.py as the final publication gate (requires PASS, else 'not complete').
- [x] #6 check_release_publication.py is run for v2.0.0 and reports PASS now (result quoted in the notes).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: versioning rule from Robert (DM 2026-12-29 ~22:35 CET), verbatim: "De build nummering moet gebaseerd zijn op 2.0.1 (semver) en voor de nieuwe semver, moet je altijd ook de beta nummering herstarten. In dit geval gaan we voor een snelle upgrade naar 2.0.1 dan mag je ook overwegen om geen build of rc te doen." Build numbering follows semver (2.0.1+hash); every new semver resets the prerelease numbering (2.0.1-beta.1, ...); a fast minor may skip a public beta/RC build. After TASK-3941 merges the coordinator does a version commit on dev: version.h PATCH 1, prerelease beta.1, autoinc-semver.py --update-all (all banners); the release/2.x freeze drops the prerelease to 2.0.1 (stable, no beta/RC build for 2.0.1). Recorded in the release-2x skill (Versioning and build numbering) and docs/process/release-workflow.md; docs/releases/RELEASE_NOTES_2.0.1.md created naming v2.0.1 stable.

2026-12-29 otgw-docs: addendum to the versioning rule from Robert (DM 2026-12-29 ~22:40 CET), verbatim: "Dus als je builds doet, dan moet het wel met een reset naar beta.1 en verder." Once 2.0.1 starts, dev is 2.0.1-beta.1 and every subsequent dev build counts up from there (beta.1, beta.2, ..., never beta.1057 from the old series); the fast stable release build from release/2.x is 2.0.1+<githash> without prerelease; the next new semver (2.0.2/2.1.0) restarts at beta.1 again. Recorded in the release-2x skill (Versioning and build numbering), docs/process/release-workflow.md and docs/releases/RELEASE_NOTES_2.0.1.md.

2026-12-29 otgw-docs: post-publication rule from Robert (DM 2026-12-29 ~22:50 CET), verbatim: "Bij publicatie van een release moet je dus in de post-publicatie ook altijd de publicatie terug naar dev brengen, en dan gelijk semver toepassen. Dus altijd minimaal een patch level omhoog en beta nummering resetten." After publishing a release, Phase 7 ALWAYS brings the publication back to dev (cherry-pick the release branch changes: docs and release code) and immediately applies semver: at least one patch level up and beta numbering reset to beta.1 (2.0.1 -> dev = 2.0.2-beta.1), all banners via scripts/autoinc-semver.py --update-all, committed and pushed before any next dev build or firmware commit; then dev counts up 2.0.2-beta.1, beta.2, ... and the next release repeats it (2.0.2 -> 2.0.3-beta.1). A release is not complete until dev is at <next patch>-beta.1 with the release content merged back. Recorded in release-2x skill (Phase 7 + versioning section + Important rules), 2.0.0 checklist Phase 7 gate bullet, docs/process/release-workflow.md and docs/releases/RELEASE_NOTES_2.0.1.md.

2026-12-29 otgw-docs: 2.0.1 closure prep (do not tick before the script merge): AC1 release latest/tag/assets/flash-zip sha; AC2 Pages channels.json stable == v2.0.1 + releases/v2.0.1/manifest.json sha256/size == release .ino.bin/.littlefs.bin; AC3 README version and branch refs on dev, release/2.x, release/1.x (dev/release2x README now says v2.0.1, release/1.x must point at the v1.x tag not /releases/latest, no stale v1.7.11); AC4 /update condition + PASS/FAIL + tests; AC5 release-2x skill Phase 5c + 2.0.0 checklist section already call the gate; AC6 run on v2.0.0 and quote PASS. Script name: scripts/check_release_publication.py --tag v<v>.

2026-12-29 otgw-docs: merged to dev as bfb5cde6c (feat(release): publication completeness gate check_release_publication.py (TASK-3944)). Files: scripts/check_release_publication.py + tests/test_check_release_publication_3944.py (test defs: baseline, latest!=tag, assets vs SHA256SUMS, flash-zip sha vs recorded, --expect-zip-sha256, Pages channels stable != tag, manifest vs release images, README dev stale, README release/2.x /releases/latest, README release/1.x not v1 tag, exit 0/1, invalid tag exits 1 without network; offline source object in tests + LiveSource live). Live run for v2.0.0: 10/10 checks PASS, exit 0 (GitHub release latest/public/assets 11/flash zip sha 567a8b0d...; Pages channels stable v2.0.0 + manifest app/fs sizes+sha equal zip images; /update condition; README dev, release/2.x, release/1.x). AC1-5 ticked: checks (a)-(d), PASS/FAIL lines + exit code, tests, gate called from release-2x skill Phase 5c and 2.0.0 checklist; AC6 ticked: v2.0.0 PASS quoted.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29, merged bfb5cde6c. check_release_publication.py checks release latest/assets/flash-zip sha, Pages channels.json stable + manifest vs release images, README version/branch refs on dev/release/2.x/release/1.x, /update channels stable; PASS/FAIL lines + exit code; tests offline + live; gate stated in release-2x skill Phase 5c and the 2.0.0 checklist. Live run for v2.0.0: 10/10 PASS, exit 0.
<!-- SECTION:FINAL_SUMMARY:END -->
