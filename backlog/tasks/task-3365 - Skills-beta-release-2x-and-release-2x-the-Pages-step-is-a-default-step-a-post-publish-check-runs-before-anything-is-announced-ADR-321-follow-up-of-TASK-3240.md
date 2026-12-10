---
id: TASK-3365
title: >-
  Skills beta-release-2x and release-2x: the Pages step is a default step, a
  post-publish check runs before anything is announced (ADR-321 follow-up of
  TASK-3240)
status: To Do
assignee: []
created_date: '2026-12-10T10:27:04Z'
labels:
  - release
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1306000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Context: a tester (gruijter, unit on 2.0.0-beta.577, 'Show beta releases' on) saw 'There is no newer release' on the /update page of the web UI on 2026-12-10 although v2.0.0-beta.581 had been public since 07:41Z. Diagnosis (webui session, read-only): the 'Update from GitHub' page reads https://rvdbreemen.github.io/OTGW-firmware/channels.json (src/OTGW-firmware/webui/update.html:973 and :1016), not the releases API; that file named beta.558 (Last-Modified 2026-12-06 23:03 GMT) because gh-pages has one commit (783128077, 2026-12-07 00:02) and no later push. scripts/beta_publish.py writes the Pages directory locally only (scripts/beta_publish.py:471-487), --require-pages is off by default, and .claude/skills/beta-release-2x/SKILL.md:278-285 said to leave it off. So betas 574 and 581 were published without their Pages step and nothing in the release flow noticed. The comparison logic (update.html:622-655) is correct: run against the live channels.json it returns null for a unit on beta.577 and 581 once channels.json names 581. This task changes the two release skills so the Pages step cannot be skipped by accident. A draft patch for beta-release-2x exists in the webui session scratch (scratchpad/skillpatch/skill-pages-default.patch, git apply --check clean on origin/dev of 2026-12-10); release-2x needs the same change near its line 200 (release_stable_manifest.py). Pushing the gh-pages branch stays a hard stop (TASK-3240 AC4); how that stop is worded depends on Robert's answer to the DM of 2026-12-10 11:19 (A this beta only, B standing yes, C no). Depends on the check-script task: the skills name scripts/check_pages_release.py only after that has landed on origin/dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 .claude/skills/beta-release-2x/SKILL.md: the Pages step is a default numbered step of every beta (scratch worktree of origin/gh-pages, beta_publish.py --pages-dir with --require-pages always set, layout and needs_usb_from copied from the previous manifest on gh-pages, output and git diff of channels.json shown to the coordinator, the push as a hard stop worded as Robert decided); the Pages check passes before the GitHub release is published and announced; Phase 5 verify runs it again against the published release and says 'announce nothing before RESULT: PASS'
- [ ] #2 .claude/skills/release-2x/SKILL.md: the same default step and the same checks for the stable channel (release_stable_manifest.py, channel stable)
- [ ] #3 Robert's answer to the gh-pages push question (A, B or C, DM of 2026-12-10 11:19) is quoted verbatim with its DM id in the Final Summary, and the hard-stop wording in both skills follows it
- [ ] #4 Both skills name scripts/check_pages_release.py only after its task has landed on origin/dev
- [ ] #5 python scripts/run_tests.py shows no new failure (tests that read the skills included) and neither skill gains an em dash
<!-- AC:END -->
