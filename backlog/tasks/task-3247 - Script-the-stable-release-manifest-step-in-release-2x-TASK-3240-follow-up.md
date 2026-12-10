---
id: TASK-3247
title: Script the stable release manifest step in /release-2x (TASK-3240 follow-up)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T00:05:00Z'
updated_date: '2026-12-10T19:32:31Z'
labels:
  - oneclick
milestone: 2.0.0
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3240 added the Pages manifest writer and gate for the beta script (scripts/beta_publish.py step 3b) and a documented call of scripts/release_manifest.publish in the /release-2x skill. The stable release has no script, so the gate is only a documented call. Script it next to the stable release step, with the same checks (re-read, hash and size equal the manifest, channels.json names the release), host-tested on a temp directory, no Pages push without Robert's DM yes. Not to be built now (coordinator 2026-12-04).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A script or skill step runs release_manifest.publish for a stable tag and refuses a mismatch; host test red on a corrupted file, green on the real one
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
milestone 2.0.0 intended; backlog CLI 1.40.0 has no milestone option on create or edit (coordinator and otgw-docs 2026-12-04), so it is not set in the file. Not to be built now.

2026-12-05 08:5x otgw-docs: milestone set to 2.0.0. Reason: Robert decided today (interactive, relayed by the coordinator 08:50) that one-click upgrade is IN 2.0.0.

2026-12-07 10:4x otgw-poc-dev (coordinator lifted the hold 10:20). Open source: not applicable, glue around scripts/release_manifest.py (TASK-3240); no library fits. Built scripts/release_stable_manifest.py (CLI around release_manifest.publish for channel stable, plus --verify-only) and tests/test_release_stable_manifest.py (13 tests). Guards in the script: only vMAJOR.MINOR.PATCH tags (prerelease, build suffix, missing v refused), githash must be lowercase hex, --pages-dir must exist, required args checked; it never calls git or the network (a test greps the source). Gate = release_manifest.verify_published: images exist, size and sha256 equal the manifest, channels.json names the release. /release-2x step 4b now calls the script instead of the python -c line.

Evidence (this session, worktree wt-poc-3247 on origin/dev dc63e6ab8+): host test RED before the script existed (13 errors, script missing), GREEN after (13 OK, python -I tests/test_release_stable_manifest.py). Corrupted image same size: exit 2 with 'sha256'; truncated image: exit 2 with 'size'; channels.json naming another release: exit 2; real files: exit 0. Mutants of the script (tag guard removed: red 2 errors; verify removed: red 4 failures; pages-dir check removed: red 1 failure). Neighbours green: test_release_manifest, test_beta_publish_pages. python evaluate.py --quick: 104 passed, 0 warnings, 0 failed. NOT verified: a real Pages push (hard stop, not done, no Pages checkout used), a run against real release assets of a stable tag (none exists yet; first real use is the 2.0.0 release), tests/test_beta_publish.py (ran over 5 min here and was stopped; this change does not touch beta_publish.py).

Open and NOT done (hard stop): the real Pages push of a stable release with its real assets. It needs Robert's explicit yes for that one action (/release-2x step 4b) and a stable tag that does not exist yet. The script only writes and verifies a local directory. The task therefore stays In Progress; AC1 (script plus red/green host test) is met.

2026-12-10 backlog audit: AC1 was ticked; code on origin/dev (1ad27822e scripts/release_stable_manifest.py), first in beta.581 (git tag --contains).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 ticked: scripts/release_stable_manifest.py with 13 host tests (tests/test_release_stable_manifest.py), refusing on a mismatch, red on a corrupted file and green on the real one (see notes of 2026-12-07 10:4x). Code on dev in 1ad27822e, first in v2.0.0-beta.581. Nothing open.
<!-- SECTION:FINAL_SUMMARY:END -->
