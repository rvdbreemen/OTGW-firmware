---
id: TASK-3388
title: >-
  Drop the per-file Version banner (57 files in src/OTGW-firmware, 3 stale ones
  in src/libraries/Platform) as one sequenced unit; version.h stays the only
  version source
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T22:05:02Z'
updated_date: '2026-12-18T07:46:42Z'
labels:
  - tooling
  - versioning
  - wontfix
milestone: 2.0.0
dependencies: []
ordinal: 1322000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided interactively on 2026-12-10 at 23:00: banners 'A: laten vallen als één gesequeneerde eenheid'. A firmware commit touches about 60 files and about 95 percent of the file touches in the last 300 commits are one-line Version banner edits (coordinator plan opt_plan.md, C1). Delete the banner line, do not replace it with a pointer to version.h. Update every reader of the banner text (autoinc-semver.py, bin/bump-prerelease.sh, bin/rebump-range.sh, tests, docs, skills) and delete the dead merge=ours lines in .gitattributes. PLAN ONLY until the coordinator gives the freeze slot: no code and no build before the beta.593 stack has landed and a coordinator-announced push freeze is in force. The plan is docs/plans/2026-12-10-version-banner-removal.md in the lane branch lane/poc-fieldproof.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The plan lists every reader of banner text found by grep over src, data, safeboot, tests, scripts, bin, .githooks, .github, .claude, docs and CLAUDE.md/AGENTS.md, with file, line and what changes, and was reviewed by the coordinator before any code
- [ ] #2 Step order is verifiable unit by unit: the bump tools and tests first accept a tree with and without banners and are green on both, then the banner lines are deleted by one scripted commit (count before and after by grep), then the banner code in the tools is removed, then the docs and skills are corrected; each step ends green before the next starts
- [ ] #3 The Version banner line is deleted, not replaced, in the 57 files autoinc-semver.py rewrites (56 code files in src/OTGW-firmware and data/FSexplorer.html) and in the 3 stale files of src/libraries/Platform that no tool updates; git grep for the banner pattern over src returns 0 hits afterwards
- [ ] #4 data/FSexplorer.html carried a banner: shown from checklittlefshash() in helperStuff.ino that the ADR-027 mismatch check compares /version.hash with _VERSION_GITHASH and never reads banner text, and that after removal a bump-only commit changes only src/OTGW-firmware/version.h and data/version.hash
- [ ] #5 The two merge=ours lines in .gitattributes are deleted after showing that git config merge.ours.driver is empty and that a conflicting merge gives the same default text conflict with and without the attribute (temp-repo experiment, result in the plan)
- [ ] #6 bump-prerelease.sh, the pre-commit and pre-push bump checks, the per-commit tag and rebump-range.sh still work on a tree without banners (tests red on the old tools with banners removed, green on the changed tools), and run_tests.py plus evaluate --quick show no new FAIL
- [ ] #7 Deleting a line shifts __LINE__ in the debug output, so the result is a different binary (scripts/buildledger.py SAME_BINARY_PATHS covers src/): it gets its own bench and soak line in the build ledger or Robert's quoted waiver; the plan states the effect on the 5373 file:line citations in 288 docs, skills and rules files (no gate parses them)
- [ ] #8 One bump, one esp32-combo build, and a bench-tester check that the device reports the same version as version.h; executed only in the coordinator-announced push freeze after the beta.593 stack landed
- [ ] #9 Banner removal is its own build with its own bench and soak line in the ledger and is never bundled with a behaviour change: no other src/ commit is in that build between the first and the last commit of the unit (coordinator rule, 2026-12-10 23:16)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Decision, Robert, interactive 2026-12-10 23:00 (relayed by the coordinator at 23:01): banners 'A: laten vallen als één gesequeneerde eenheid'. Plan: docs/plans/2026-12-10-version-banner-removal.md on lane/poc-fieldproof. Plan only: no code and no build until the coordinator gives the freeze slot, after the beta.593 stack landed. Findings that changed the task text: data/version.hash still changes on every bump (so the filesystem image still changes, only FSexplorer.html stops); the result is a different binary because debug macros print __LINE__ (ledger rule SAME_BINARY_PATHS covers src/); 57 files carry the banner (56 code + FSexplorer.html), not 56, plus 3 stale ones in src/libraries/Platform that no tool maintains.

Coordinator, 2026-12-10 23:16: plan accepted. Decisions A (remove --update-all) and B (bench plus short soak for the different binary) go to Robert interactively. No code until his answer and the coordinator's freeze slot. Rule added as AC9: banner removal is its own build, never bundled with a behaviour change.

Decision of 2026-12-16, interactive 21:44 in the coordinator's CLI (option picked by Robert; the option text is the coordinator's, so this is a decision and NOT a waiver sentence): 'Voor de stable, eigen kandidaat'. The banner removal is its own candidate before the stable: own build, own bench line and own soak line of at most 60 minutes (rule below), push-freeze announced by the coordinator. His decisions A and B of the task text are still to be said by him; no code is started.

Rule of Robert, 2026-12-16, interactive 21:40 (relayed by the coordinator): no validation run longer than 60 minutes (shorter is fine); anything longer is taken from remote telemetry field data. For this task: the soak of AC7 and AC9 is at most 60 minutes.

2026-12-17 otgw-dev, AC7 DECISION, NO waiver. Robert, interactive 08:18 in the coordinator CLI (coordinator clock at receipt, relayed, not seen by otgw-dev), picked the option Eigen kandidaat, eigen soak van 60 min (an option pick, not a sentence of his own). Reading: the banner removal is its own candidate before stable, with its own bench run and its own soak line in the build ledger (soak at most 60 min, per the 60 minute rule of 2026-12-16), never bundled with a behaviour change. AC7 is NOT ticked and NOT waived by this note; the plan text of AC7 and AC9 stands. The task stays In Progress. Sign 2026-12-17

Decisions A and B, Robert, interactive 2026-12-18 08:44 in the coordinator CLI (relayed by the coordinator at 08:45; his picks verbatim). Decision A (remove autoinc-semver.py --update-all and the banners?): "Nee, banner blijft". The Version banner stays in the 57 files and autoinc-semver.py --update-all stays. Decision B (check for the different binary): "Bench plus korte soak van 60 min"; it is moot with A and recorded for completeness. No code was started on this task.

Evidence for the cost Robert accepted (otgw-dev report 08:29, 2026-12-18, relayed by the coordinator): the rebase of lane/task-3537-fix had 60 banner-only conflicts, handled by taking the origin/dev side and a re-bump. Note: this supersedes the decision of 2026-12-10 23:00 (A: laten vallen) and the candidate-before-stable decision of 2026-12-16 21:44, which were not carried out.

Waiver AC1 (Robert, interactive 08:44): "Nee, banner blijft" for "The plan lists every reader of banner text found by grep over src, data, safeboot, tests, scripts, bin, .githooks, .github, .claude, docs and CLAUDE.md/AGENTS.md, with file, line and what changes, and was reviewed by the coordinator before any code"

Waiver AC2 (Robert, interactive 08:44): "Nee, banner blijft" for "Step order is verifiable unit by unit: the bump tools and tests first accept a tree with and without banners and are green on both, then the banner lines are deleted by one scripted commit (count before and after by grep), then the banner code in the tools is removed, then the docs and skills are corrected; each step ends green before the next starts"

Waiver AC3 (Robert, interactive 08:44): "Nee, banner blijft" for "The Version banner line is deleted, not replaced, in the 57 files autoinc-semver.py rewrites (56 code files in src/OTGW-firmware and data/FSexplorer.html) and in the 3 stale files of src/libraries/Platform that no tool updates; git grep for the banner pattern over src returns 0 hits afterwards"

Waiver AC4 (Robert, interactive 08:44): "Nee, banner blijft" for "data/FSexplorer.html carried a banner: shown from checklittlefshash() in helperStuff.ino that the ADR-027 mismatch check compares /version.hash with _VERSION_GITHASH and never reads banner text, and that after removal a bump-only commit changes only src/OTGW-firmware/version.h and data/version.hash"

Waiver AC5 (Robert, interactive 08:44): "Nee, banner blijft" for "The two merge=ours lines in .gitattributes are deleted after showing that git config merge.ours.driver is empty and that a conflicting merge gives the same default text conflict with and without the attribute (temp-repo experiment, result in the plan)"

Waiver AC6 (Robert, interactive 08:44): "Nee, banner blijft" for "bump-prerelease.sh, the pre-commit and pre-push bump checks, the per-commit tag and rebump-range.sh still work on a tree without banners (tests red on the old tools with banners removed, green on the changed tools), and run_tests.py plus evaluate --quick show no new FAIL"

Waiver AC7 (Robert, interactive 08:44): "Nee, banner blijft" for "Deleting a line shifts __LINE__ in the debug output, so the result is a different binary (scripts/buildledger.py SAME_BINARY_PATHS covers src/): it gets its own bench and soak line in the build ledger or Robert's quoted waiver; the plan states the effect on the 5373 file:line citations in 288 docs, skills and rules files (no gate parses them)"

Waiver AC8 (Robert, interactive 08:44): "Nee, banner blijft" for "One bump, one esp32-combo build, and a bench-tester check that the device reports the same version as version.h; executed only in the coordinator-announced push freeze after the beta.593 stack landed"

Waiver AC9 (Robert, interactive 08:44): "Nee, banner blijft" for "Banner removal is its own build with its own bench and soak line in the ledger and is never bundled with a behaviour change: no other src/ commit is in that build between the first and the last commit of the unit (coordinator rule, 2026-12-10 23:16)"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The task is closed as dropped by the maintainer (Won't do; the board convention is status Done plus label wontfix, as for TASK-3200). Robert, interactive 08:44 on 2026-12-18 in the coordinator CLI session, picked decision A: "Nee, banner blijft" (the per-file Version banner stays and autoinc-semver.py --update-all stays) and decision B: "Bench plus korte soak van 60 min" (moot with A, recorded). No code was started and no build or bench was run for this task. No AC is met: AC1 to AC9 are waived by the drop, each with its own waiver line in the notes (AC texts verbatim). Risk that stays: every rebase keeps producing banner-only conflicts (60 in the rebase of lane/task-3537-fix on 2026-12-18, otgw-dev report 08:29), resolved by taking the origin/dev side and a re-bump; Robert accepted that cost. Follow-up: none; reopen as a new task only if Robert changes the decision.
<!-- SECTION:FINAL_SUMMARY:END -->
