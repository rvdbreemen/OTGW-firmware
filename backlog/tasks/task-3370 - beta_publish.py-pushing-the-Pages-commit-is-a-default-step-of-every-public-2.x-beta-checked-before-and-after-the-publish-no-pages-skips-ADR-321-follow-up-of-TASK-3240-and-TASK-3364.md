---
id: TASK-3370
title: >-
  beta_publish.py: pushing the Pages commit is a default step of every public
  2.x beta, checked before and after the publish; --no-pages skips (ADR-321,
  follow-up of TASK-3240 and TASK-3364)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T12:10:37Z'
updated_date: '2026-12-10T12:51:48Z'
labels:
  - release
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1312000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Why: betas 574 and 581 were published without their Pages step, so channels.json on GitHub Pages kept naming beta.558 and the 'Update from GitHub' page said 'There is no newer release' to a tester on beta.577 (gruijter, 2026-12-10); the header chip reads the releases API and showed the update, the install page reads Pages. Fixed for beta.584 by hand (gh-pages 630c9e852, TASK-3364 AC4). Scripts today: scripts/beta_publish.py writes the Pages directory locally only (step 3b, scripts/beta_publish.py:471-487) and scripts/check_pages_release.py (TASK-3364) checks the result. Authority: Robert, DM 1580549858341818459 (author number3nl, read back by the webui session in the DM channel, 2026-12-10T11:40:51Z; relayed by OTGW Coordinator as his answer to the DM of 11:19, option B), verbatim: "B, you need to make SURE that with a public beta release the gh-pagina gets updated, otherwise the in-app update does NOT work. So do B! You have my persmission to always do that from now on, make it a default of the beta_publish.py script!" Scope: every public 2.x beta. A stable release (/release-2x) keeps its own per-action yes. Order (agreed with the coordinator 2026-12-10): the Pages push comes after the draft is verified and before the publish, because the immutable step must come last and a Pages push can be reverted.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A real run (--yes-publish) makes its own clone of origin/gh-pages in the scratch directory (never the main tree, never a worktree of the repo), writes releases/<tag>/ and channels.json with release_manifest.publish after step 7 (draft verified) and before step 8 (publish), commits, and pushes with one git push origin HEAD:gh-pages, never forced. partition_layout and needs_usb_from default to the previous manifest of the same channel when the partition tables are unchanged since its githash; otherwise the run refuses and asks for --partition-layout and --needs-usb-from
- [ ] #2 After the push the script runs scripts/check_pages_release.py --wait on the draft (local zip and SHA256SUMS, --no-release) and, after publish and re-download, once more in full mode against the public release; a failed check makes the script exit non-zero, and the result is written into the per-build ledger line
- [ ] #3 When the publish or the later check fails after the Pages push, the script exits non-zero, prints the exact revert (the previous gh-pages sha and the git commands to put the old channels.json and images back), and records it in the ledger line; it never reverts by itself
- [ ] #4 --no-pages skips the step with a loud line, a ledger line and a line in the final report; --pages-dir keeps its old local-only meaning; --require-pages is accepted and does nothing (Pages is the default now); the --help text says that stable releases (/release-2x) are out of scope and keep their per-action yes
- [ ] #5 A dry run does everything except the push: it prepares and commits in the scratch clone, prints git diff --stat origin/gh-pages HEAD, and pushes nothing
- [ ] #6 Host tests (tests/test_beta_publish_pages.py or a new file) are red on the old script (no Pages step) and green on the new one for: the push happens exactly once between draft and publish; a refused push stops before the publish; a failed check exits non-zero; a failed publish after the push prints the revert; a second run on already-pushed content makes no new commit; --no-pages; the dry run pushes nothing. python scripts/run_tests.py and python evaluate.py --quick show no new failure
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-10 13:5x evidence (commit 09b66c74d on lane/ba-pagesdefault, not pushed). Rehearsal in the throw-away test world (repo, bare origin with a gh-pages branch, fake gh, recording Pages check; no network, no real release), output sent to the coordinator: A dry run: clone of origin/gh-pages in the scratch dir, one commit on top, diff stat printed (channels.json, releases/<old> removed, releases/<new> added), origin gh-pages tip unchanged, 0 Pages checks. B real run: [7] draft ok, [7b] pages pushed gh-pages 27fa14c61..74544eb3f, [7b] check PASS on the draft (called with --no-release --zip --sums --pages-commit; at that moment the draft flag was True and origin gh-pages already at the new tip), [8] published, [9] re-download, [9b] check PASS on the published release (draft flag False). C failed check after the push: exit 2, release stays a draft, stderr 'PAGES WAS PUSHED' with the two revert commands, both run as printed (exit 0 and 0): channels.json back to the previous beta, gh-pages has 3 commits (old tip, new, revert). D --no-pages: loud [3c] line, report line 'pages : SKIPPED', gh-pages untouched. Read-only against the REAL gh-pages (clone, nothing pushed) with the beta.584 build files: prev tip 630c9e852, layout safeboot3 and needs_usb_from 2.0.0-beta.522 taken from the live manifest, partition-table check against the real history passed, result 'nothing to commit: the live Pages images equal the build files'. Tests: tests/test_beta_publish_pages_default.py 17 of 19 red on the old script (the 2 that pass are guards), green on the new; the crash/Ctrl+C test is red (0 != 1 revert notes) on a mutant with the old 'except Refuse', green on the real code. Bug found by the tests: shutil.rmtree(ignore_errors=True) leaves a clone with read-only git pack files on Windows, so a second run with the same --scratch failed to clone; fixed with rmtree_force and a regression test. Known limits, not implemented: no downgrade guard (if channels.json already names a NEWER beta than the one being published, publish() moves the channel back); the tag and draft stay after a failure (the tag is burned, next beta).
<!-- SECTION:NOTES:END -->
