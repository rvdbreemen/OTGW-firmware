---
id: TASK-3365
title: >-
  Skills beta-release-2x and release-2x: the Pages step is a default step, a
  post-publish check runs before anything is announced (ADR-321 follow-up of
  TASK-3240)
status: Done
assignee: []
created_date: '2026-12-10T10:27:04Z'
updated_date: '2026-12-10T16:22:14Z'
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
- [x] #1 Robert's answer to the gh-pages push question (A, B or C, DM of 2026-12-10 11:19) is quoted verbatim with its DM id in the Final Summary, and the hard-stop wording in both skills follows it
- [x] #2 Both skills name scripts/check_pages_release.py only after its task has landed on origin/dev
- [x] #3 python scripts/run_tests.py shows no new failure (tests that read the skills included) and neither skill gains an em dash
- [x] #4 beta-release-2x/SKILL.md follows the beta_publish.py default: the Pages step runs inside the script (no manual scratch worktree), --no-pages is named as the exception that needs a reason in the report, the standing permission is quoted verbatim with DM id 1580549858341818459 and limited to betas, release-2x keeps its per-action yes
- [x] #5 beta-release-2x/SKILL.md names the loose capture assets: the Phase 1 'How to report' wording in the notes template points to them, the Phase 4 asset list has them (and the SHA256SUMS lines), the Phase 5 verify step checks them on the public release; Robert's words are quoted with their source
- [x] #6 beta-release-2x/SKILL.md describes the Pages step as a default step INSIDE beta_publish.py (3c prepare in an own clone, 7b one normal push then check_pages_release.py before the publish, 9b the check again on the published release), no manual scratch worktree; layout and needs_usb_from default from the previous manifest; a failure after the push prints the revert; the standing permission is quoted verbatim with DM id 1580549858341818459 and limited to betas; Phase 5 verify runs the check against the published release and says to announce nothing before it passes; the skill has a 'what this does not check' list
- [x] #7 release-2x/SKILL.md: a stable release keeps its own per-action yes (the standing permission covers betas only) and names the post-push check_pages_release.py run for the stable channel
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Scope grown 2026-12-10 12:46 (the Pages instruction is Robert's DM of 12:40 local, the capture instruction arrived at 12:44 local) (webui session, on the coordinator's instructions): (1) Pages push is a default step of every public beta, authority: Robert, DM 1580549858341818459 (author number3nl, read back by the webui session in the DM channel, 2026-12-10T11:40:51Z; relayed by OTGW Coordinator as his answer to the DM of 11:19, option B), verbatim: "B, you need to make SURE that with a public beta release the gh-pagina gets updated, otherwise the in-app update does NOT work. So do B! You have my persmission to always do that from now on, make it a default of the beta_publish.py script!" Scope: every public 2.x beta. A stable release (/release-2x) keeps its own per-action yes. The skills must say that a beta Pages push needs no new per-release yes while stable releases keep the per-action yes, quote these words verbatim with the DM id, and describe the order of beta_publish.py: draft verified, Pages push, check, publish, re-download, full check. (2) Capture tools as loose release assets: Robert, second instruction relayed verbatim by OTGW Coordinator on 2026-12-10 at 12:44 (no message id): "Make sure to always include the capture script in every beta release asset, so people can easily use it." The beta-release-2x skill (Phase 1 'How to report' wording of the notes template, Phase 4 asset list, Phase 5 verify) must name the loose capture assets. Both rest on the beta_publish.py tasks and on TASK-3364 landing on origin/dev first.

2026-12-10 14:3x, coordinator decision (14:03): AC1 and AC2 are rewritten to the final design (default step inside beta_publish.py, betas only); the ORIGINAL texts are kept here verbatim. Why: Robert answered the gh-pages push question with DM 1580549858341818459 (2026-12-10): "B, you need to make SURE that with a public beta release the gh-pagina gets updated, otherwise the in-app update does NOT work. So do B! You have my persmission to always do that from now on, make it a default of the beta_publish.py script!" ORIGINAL AC1: .claude/skills/beta-release-2x/SKILL.md: the Pages step is a default numbered step of every beta (scratch worktree of origin/gh-pages, beta_publish.py --pages-dir with --require-pages always set, layout and needs_usb_from copied from the previous manifest on gh-pages, output and git diff of channels.json shown to the coordinator, the push as a hard stop worded as Robert decided); the Pages check passes before the GitHub release is published and announced; Phase 5 verify runs it again against the published release and says 'announce nothing before RESULT: PASS'   ORIGINAL AC2: .claude/skills/release-2x/SKILL.md: the same default step and the same checks for the stable channel (release_stable_manifest.py, channel stable)

Gate evidence 2026-12-10 14:51 on a3aebd625: python scripts/run_tests.py --no-host beta_publish release_assets_3116 release_manifest check_pages_release paho_next_to_script docs_no_em_dash release_stable_manifest = 10 files passed, 0 failed (test_beta_publish_pages_default 34 tests 438 s, test_beta_publish 60 tests, test_beta_publish_capture 12); python evaluate.py --quick = 104 passed, 0 failed, health 100.0 %. No em dash or en dash in any added skill line (git diff -U0 -- .claude/skills | grep -cE) = 0. AC1 (quote in the Final Summary) and AC2 (check script on origin/dev) are ticked after the push lands.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on origin/dev in the push 9422b1f93..92540c99d (2026-12-10 17:17, one push HEAD:dev, coordinator OK 17:17; git rev-parse --short HEAD = 92540c99d, git ls-remote origin refs/heads/dev = 92540c99d65625b81ab6c512999a3b5176a6f458, git cherry origin/dev HEAD = empty). Skills commits: 81a0cc5de, aff9c1978, a9983a56c (ids after the rebase; earlier notes cite the pre-rebase ids).

AC1, Robert's answer quoted verbatim with its DM id: Robert, DM 1580549858341818459, 2026-12-10T11:40:51Z, his answer to the coordinator's question DM 1580529322874249319: "B, you need to make SURE that with a public beta release the gh-pagina gets updated, otherwise the in-app update does NOT work. So do B! You have my persmission to always do that from now on, make it a default of the beta_publish.py script!" The hard-stop wording follows it: .claude/skills/beta-release-2x/SKILL.md:293-296 quotes the permission and limits it to the gh-pages push of every public 2.x BETA ("a stable release (/release-2x) keeps its own per-action yes, and beta_publish.py refuses a stable tag"); .claude/skills/release-2x/SKILL.md:203-204 keeps the stable Pages push a hard stop that needs Robert's yes by DM naming that action, and says the standing permission covers BETAS ONLY. Both lines read at HEAD 92540c99d.

AC2: scripts/check_pages_release.py and tests/test_check_pages_release.py are on origin/dev (git ls-tree origin/dev: blobs 44f7369b6 and 61c99c80f) since the same push (commit 25a6245c4, TASK-3364); the skills name the script (grep -c at HEAD: beta-release-2x 3, release-2x 1), so the names point at a file that exists on origin/dev.

AC3: python scripts/run_tests.py --no-host beta_publish release_assets_3116 release_manifest check_pages_release paho_next_to_script docs_no_em_dash release_stable_manifest on 92540c99d (17:10-17:16) = 12 files passed, 0 failed, 0 timeout, 386.5 s pooled; python evaluate.py --quick = 104 passed, 0 warnings, 0 failed, health 100.0 %; test_docs_no_em_dash (2 tests) green and no new em or en dash in the skill diffs. AC4 to AC7 were ticked earlier with their evidence in the notes.

Not verified: the skills are instructions, not code. Nobody has run /beta-release-2x end to end with the new text. The first public beta with the Pages default is that run: the coordinator reads the --dry-run [3c] output first, and the real [7b] 'pages check PASS on the draft' line and the ledger line are quoted to him before any announcement.
<!-- SECTION:FINAL_SUMMARY:END -->
