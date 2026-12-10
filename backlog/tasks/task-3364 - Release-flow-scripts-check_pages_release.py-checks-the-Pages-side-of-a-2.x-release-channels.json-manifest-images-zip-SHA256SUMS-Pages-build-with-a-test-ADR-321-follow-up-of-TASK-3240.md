---
id: TASK-3364
title: >-
  Release flow: scripts/check_pages_release.py checks the Pages side of a 2.x
  release (channels.json, manifest, images, zip, SHA256SUMS, Pages build) with a
  test (ADR-321 follow-up of TASK-3240)
status: To Do
assignee: []
created_date: '2026-12-10T10:24:56Z'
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
- [ ] #1 scripts/check_pages_release.py exists (stdlib only, GET requests only, safe under python -I) and prints one PASS or FAIL line per check: channels.json names the tag for its channel; the manifest is consistent with the tag (tag, version, channel, prerelease, app and fs entries); both images have the size and sha256 of the manifest; the images equal an expected soaked sha256 when one is given; the images equal the .ino.bin and .littlefs.bin inside the release flash zip; the zip equals its line in SHA256SUMS; the newest GitHub Pages build is built (and is the pushed commit when given). It exits 0 only when every check passed
- [ ] #2 --wait SECONDS repeats the whole run every 15 s until it passes or the time is up (the Pages build takes about 34 s and channels.json is served with max-age=600)
- [ ] #3 A host test tests/test_check_pages_release.py serves a local Pages fixture and is green on a complete release, and red (exit 1 and the matching FAIL line) for each of: channels.json names an older tag, manifest missing, one flipped bit in an image, a wrong soaked sha256, a zip entry that differs from the Pages image, a SHA256SUMS line that differs. One test shows --wait passing once the files appear after a delay. Evidence: the same test fails on a mutant of the script and passes on the script
- [ ] #4 After the beta.584 push of gh-pages the script is run against the real Pages site and its full output ends in RESULT: PASS (output quoted in the notes)
- [ ] #5 python scripts/run_tests.py shows no new failure and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->
