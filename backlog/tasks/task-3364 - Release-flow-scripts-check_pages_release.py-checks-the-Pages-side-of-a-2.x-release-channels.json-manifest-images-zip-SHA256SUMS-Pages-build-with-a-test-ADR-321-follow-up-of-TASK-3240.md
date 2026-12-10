---
id: TASK-3364
title: >-
  Release flow: scripts/check_pages_release.py checks the Pages side of a 2.x
  release (channels.json, manifest, images, zip, SHA256SUMS, Pages build) with a
  test (ADR-321 follow-up of TASK-3240)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T10:24:56Z'
updated_date: '2026-12-10T16:21:56Z'
labels:
  - release
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1305000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Context: a tester (gruijter, unit on 2.0.0-beta.577, 'Show beta releases' on) saw 'There is no newer release' on the /update page of the web UI on 2026-12-10 although v2.0.0-beta.581 had been public since 07:41Z. Diagnosis (webui session, read-only): the 'Update from GitHub' page reads https://rvdbreemen.github.io/OTGW-firmware/channels.json (src/OTGW-firmware/webui/update.html:973 and :1016), not the releases API; that file named beta.558 (Last-Modified 2026-12-06 23:03 GMT) because gh-pages has one commit (783128077, 2026-12-07 00:02) and no later push. scripts/beta_publish.py writes the Pages directory locally only (scripts/beta_publish.py:471-487), --require-pages is off by default, and .claude/skills/beta-release-2x/SKILL.md:278-285 said to leave it off. So betas 574 and 581 were published without their Pages step and nothing in the release flow noticed. The comparison logic (update.html:622-655) is correct: run against the live channels.json it returns null for a unit on beta.577 and 581 once channels.json names 581. This task adds the missing post-publish check as a script with a host test. A working draft with red/green evidence exists in the webui session scratch (scratchpad/pagescheck: check_pages_release.py and red_green.py, run 2026-12-10 11:22: one green run, five red mutants, one live red against the real site); it is a draft, not committed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 scripts/check_pages_release.py exists (stdlib only, GET requests only, safe under python -I) and prints one PASS or FAIL line per check: channels.json names the tag for its channel; the manifest is consistent with the tag (tag, version, channel, prerelease, app and fs entries); both images have the size and sha256 of the manifest; the images equal an expected soaked sha256 when one is given; the images equal the .ino.bin and .littlefs.bin inside the release flash zip; the zip equals its line in SHA256SUMS; the newest GitHub Pages build is built (and is the pushed commit when given). It exits 0 only when every check passed
- [x] #2 --wait SECONDS repeats the whole run every 15 s until it passes or the time is up (the Pages build takes about 34 s and channels.json is served with max-age=600)
- [x] #3 A host test tests/test_check_pages_release.py serves a local Pages fixture and is green on a complete release, and red (exit 1 and the matching FAIL line) for each of: channels.json names an older tag, manifest missing, one flipped bit in an image, a wrong soaked sha256, a zip entry that differs from the Pages image, a SHA256SUMS line that differs. One test shows --wait passing once the files appear after a delay. Evidence: the same test fails on a mutant of the script and passes on the script
- [x] #4 After the beta.584 push of gh-pages the script is run against the real Pages site and its full output ends in RESULT: PASS (output quoted in the notes)
- [x] #5 python scripts/run_tests.py shows no new failure and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Move scripts/check_pages_release.py from the webui scratch draft (all checks, --wait) into scripts/, tidy, keep it stdlib and GET only. 2. Write tests/test_check_pages_release.py: a local http.server serves a fake Pages tree (small fake app and fs images, a fake flash zip, SHA256SUMS as beta_publish.py step 6 writes it); green on the complete release, one red case per defect named in AC3, a --wait case with files that appear after a delay; the script is run as a subprocess the way the skill runs it. 3. Red/green: the same tests against mutants of the script (a check removed) must fail. 4. python scripts/run_tests.py and python evaluate.py --quick. AC4 (PASS against the real Pages site) stays open until the beta.584 gh-pages push; it needs the coordinator's slot and Robert's yes, so it is not done by this task.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-10 12:08 (webui session), commit 125caa465: scripts/check_pages_release.py (stdlib, GET only) and tests/test_check_pages_release.py (12 tests).
AC1: every check is implemented with one PASS or FAIL line and exit 0 only when all pass. Real API shape, GET only, 11:38: check_pages_release.py --tag v2.0.0-beta.581 against the live site: release lookup PASS (prerelease, draft=False, 5 assets, flash zip found), Pages build via gh PASS (built at 783128077), channels.json FAIL (names beta.558), manifest 404 FAIL. That is the tester's defect, found by the script.
AC2: test_wait_passes_once_the_files_appear (channels.json is switched to the new tag after 2 s, the second run passes) and test_wait_gives_up_at_the_deadline.
AC3: python tests/test_check_pages_release.py: 12 tests OK in 27 s. test_every_defect_is_refused_with_its_own_line: 10 defects (older channels.json, manifest flag wrong, manifest and images missing, one flipped bit, wrong soaked sha, zip differs from Pages, SHA256SUMS line differs, release still a draft, Pages build running, Pages build is another commit), each exit 1 with its own FAIL line. test_each_mutant_misses_its_defect: the 8 marked checks, each replaced by good = True, let their own defect through (exit 0), so each check is what stops it. test_only_get_requests_are_made: only GET reaches the server.
AC5: python scripts/run_tests.py --no-host: 488 files, 487 passed, 0 failed, 1 skipped (tests/test_sat_classifier_parity.py, 5 tests skipped, not touched here), 1764 s. python evaluate.py --quick: 104 passed, 0 warnings, 0 failed.
AC4 stays open: it needs the gh-pages push of beta.584 (coordinator slot and Robert's yes).
Not verified: a green run against the real Pages site (only the local fake server and the live red above), and a run against a real draft release.

Where the code is (2026-12-10 12:26): the evidence above was gathered on lane/ba-satrail, where the script and test are commit 125caa465. That commit is not on origin/dev yet: this push carries the task files only (coordinator slot 12:24, docs only). scripts/check_pages_release.py and tests/test_check_pages_release.py reach dev with the next push of that lane, after their own gate (python scripts/run_tests.py and python evaluate.py --quick on the restacked tree). The shas in the notes above are lane shas.

AC4 evidence 2026-12-10 12:43 (webui session). Pages commit 630c9e852d6a23dfade12fc7d84344b75d4bfe8a (parent 783128077) was pushed to gh-pages with one push, no force; ls-remote after the push returned the same sha; the coordinator confirmed it independently at 12:46. The scratch worktree was removed after the push (the commit lives on origin/gh-pages). Authority: Robert, DM 1580549858341818459 (author number3nl, read back by the webui session in the DM channel, 2026-12-10T11:40:51Z; relayed by OTGW Coordinator as his answer to the DM of 11:19, option B), verbatim: "B, you need to make SURE that with a public beta release the gh-pagina gets updated, otherwise the in-app update does NOT work. So do B! You have my persmission to always do that from now on, make it a default of the beta_publish.py script!" Scope: every public 2.x beta. A stable release (/release-2x) keeps its own per-action yes.
Command: python -I scripts/check_pages_release.py --tag v2.0.0-beta.584 --expect-app-sha256 9d29cc0cc5e11020055717a4dbe762c6e716750bfe605c06d7b285aa78f11ecb --expect-fs-sha256 fb40b4afef0ba0a00e1f92dd5c91084789d24c3222c766365edbdcb9bac77bbb --pages-commit 630c9e852 --wait 900 (no --no-release: the release was already public). Try 1, 3 s after the push, was red as it should be: channels.json beta names v2.0.0-beta.558; manifest 404; images not checked; newest Pages build is building at 630c9e852; '--- not yet, retry in 15 s'. Try 2 was green, exit 0, 12:43:20:
[PASS] channels.json beta names v2.0.0-beta.584 (manifest releases/v2.0.0-beta.584/manifest.json)
[PASS] manifest releases/v2.0.0-beta.584/manifest.json: tag, version, channel and prerelease agree, app and fs listed (githash d4c9b7a, layout safeboot3, needs_usb_from 2.0.0-beta.522)
[PASS] image app.bin (app): 2289872 B, sha256 9d29cc0cc5e1; manifest says 2289872 B, 9d29cc0cc5e1
[PASS] image fs.bin (fs): 655360 B, sha256 fb40b4afef0b; manifest says 655360 B, fb40b4afef0b
[PASS] app image sha256 9d29cc0cc5e1 equals the soaked sha256 9d29cc0cc5e1
[PASS] fs image sha256 fb40b4afef0b equals the soaked sha256 fb40b4afef0b
[PASS] release v2.0.0-beta.584 is public (prerelease, draft=False), 5 assets, flash zip OTGW-firmware-esp32-combo-2.0.0-beta.584+d4c9b7a-flash.zip
[PASS] Pages images equal the .ino.bin and .littlefs.bin inside OTGW-firmware-esp32-combo-2.0.0-beta.584+d4c9b7a-flash.zip
[PASS] SHA256SUMS line for OTGW-firmware-esp32-combo-2.0.0-beta.584+d4c9b7a-flash.zip equals the zip sha256 f3e15c3cd25b
[PASS] newest Pages build is built at 630c9e852 (wanted 630c9e852)
RESULT: PASS
The real update.html comparison code (lines 620-655, run in node) on the live channels.json (GET 12:44, HTTP 200, 173 B, names 2.0.0-beta.584): a unit on beta.577 with the beta box on gets 2.0.0-beta.584; beta.558 and beta.557 get 584 as well; with the beta box off it says 'There is no newer stable release.' (correct, no stable exists).
Not verified: no browser click-through of the page and no unit did a one-click upgrade from Pages. channels.json is served with max-age=600, so a browser that fetched it in the last 10 minutes can still show the old answer; update.html fetches with cache:no-store.

Decision trail of the Pages push (2026-12-10): the question to Robert was DM 1580529322874249319 (via the coordinator, options A this beta only, B standing, C no); his answer is DM 1580549858341818459 (2026-12-10T11:40:51Z), option B, quoted verbatim in the AC4 note above. Open point kept honest: the script and test commit 125caa465 (scripts/check_pages_release.py, tests/test_check_pages_release.py) is NOT on origin/dev yet; it rides with the beta_publish.py lane after its own gate (the same two files, rebased, are commit 7c48fee68 on lane/ba-pagesdefault).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on origin/dev in the push 9422b1f93..92540c99d (2026-12-10 17:17, one push HEAD:dev, coordinator OK 17:17; git rev-parse --short HEAD = 92540c99d, git ls-remote origin refs/heads/dev = 92540c99d65625b81ab6c512999a3b5176a6f458, git cherry origin/dev HEAD = empty). Commit 25a6245c4 (scripts/check_pages_release.py, tests/test_check_pages_release.py). The commit ids in this task's earlier notes are from before the rebase onto 9422b1f93.

Authority: Robert, DM 1580549858341818459, 2026-12-10T11:40:51Z, his answer to the coordinator's question DM 1580529322874249319: "B, you need to make SURE that with a public beta release the gh-pagina gets updated, otherwise the in-app update does NOT work. So do B! You have my persmission to always do that from now on, make it a default of the beta_publish.py script!"

Evidence per AC. AC1 to AC3: scripts/check_pages_release.py is stdlib only and GET only; tests/test_check_pages_release.py (12 tests) serves a local Pages fixture and is green on a complete release and red for each broken check; green again on 92540c99d (PASS 33.6 s in the gate run). AC4: the run against the real Pages site after the beta.584 push, with the output ending in RESULT: PASS, is quoted in the notes (Pages commit 630c9e852d6a23dfade12fc7d84344b75d4bfe8a, coordinator confirmed 12:46). AC5: python scripts/run_tests.py --no-host beta_publish release_assets_3116 release_manifest check_pages_release paho_next_to_script docs_no_em_dash release_stable_manifest on 92540c99d (17:10-17:16) = 12 files passed, 0 failed, 0 timeout, 386.5 s pooled; python evaluate.py --quick = 104 passed, 0 warnings, 0 failed, health 100.0 %.

The script is also a step of the release flow now: beta_publish.py runs it after the Pages push (step 7b, on the draft) and after publish (step 9b, public) (TASK-3370).

Not verified: the script has not yet run inside a real beta publish (the host tests use a fake gh and a local Pages fixture); the first public beta that uses the Pages default is that run.
<!-- SECTION:FINAL_SUMMARY:END -->
