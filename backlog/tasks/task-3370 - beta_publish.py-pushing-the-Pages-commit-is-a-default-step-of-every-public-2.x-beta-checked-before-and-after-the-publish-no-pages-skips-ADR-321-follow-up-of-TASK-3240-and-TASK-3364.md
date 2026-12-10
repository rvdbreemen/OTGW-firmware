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
updated_date: '2026-12-10T12:14:16Z'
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
