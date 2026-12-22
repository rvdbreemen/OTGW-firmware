---
id: TASK-2955
title: 'Repo hygiene: clean up the OTGW-firmware repository without losing anything'
status: Done
assignee:
  - '@claude'
created_date: '2026-11-20T14:05:00Z'
updated_date: '2026-12-22T14:49:30Z'
labels:
  - repo-hygiene
milestone: 2.0.0
dependencies: []
ordinal: 1089000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Epic. Robert, 2026-11-20 (CLI, verbatim): 'Kan je het repo van OTGW-firmware kritisch laten doornemen, het kan zijn dat over de tijd nogal rommelig is geworden. Schoon het op, zonder iets te verliezen. Ruim oude branches die stale zijn op als de netjes in dev zitten. Zet documentatie en src en andere zaken netjes op de plek die daarvoor is bedacht. Archiveer oude informatie van de 1.x branch, oude teksten of logfiles die er nog zijn. Oftewel schoon de repository netjes op.' Phase 1 (otgw-architect, with otgw-docs for docs/**): read-only audit + plan docs/plans/2026-11-20-repo-cleanup-plan.md. Phase 2: execution after the 20:00 beta (freeze 18:45-20:00), one small commit per class, by the owner named per item (otgw-docs: docs moves; otgw-dev: src/scripts/build/tests; coordinator: branches). Nothing lost: every delete is preceded by an archive/<name> tag or a move into an archive folder; no history rewrite, no force-push. Lanes the coordinator holds are listed only, never touched.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Plan file docs/plans/2026-11-20-repo-cleanup-plan.md lists per item: current path/branch, target, action (keep/move/archive/delete), evidence, risk, owner
- [ ] #2 Branches: every deleted branch was landed in dev (or otgw-1.x.x) and in a published tag, or has an archive/<name> tag at its tip; git ls-remote shows the tag before the branch delete
- [x] #3 Layout and 1.x moves: every moved path has its references updated (grep shows no stale path), published release-note links still resolve (kept or stub), python scripts/run_tests.py and python evaluate.py --quick show no new FAIL
- [x] #4 .gitignore covers every artifact class found; git ls-files shows none of them tracked
- [ ] #5 No force-push, no history rewrite; HARD-keep branches (main, dev, otgw-1.x.x, release/2.x, research/cloud-recording, wt-09-bench, 5e telemetry lanes, and every lane the coordinator holds) untouched
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Phase 1 done 2026-11-20 (otgw-architect): plan docs/plans/2026-11-20-repo-cleanup-plan.md merges three read-only inventories (branches/worktrees/tags; layout outside docs/ + 1.x + .gitignore; docs/** + root *.md by otgw-docs, 1685 files). Phase 2 = commits C1-C8 in order, after the 20:00 beta; decisions D1-D7 go to Robert through the coordinator. AC1 evidence: the plan lists per item the path/branch, target, action, evidence, risk and owner.

Robert, 2026-11-20, DM 1573349163083505787 (reply to the coordinator's D1-D7 question): "A" = all recommendations as listed. D1 per-branch archive tags only to the NAS backup remote; D2 delete GitHub branch task1757-staged-connect after an archive tag; D3 SAT sim output stays for 2.0.0; D4 remove the 17 generic Copilot skills, keep .github/skills/adr and fix docs/adr/README.md:1071; D5 untrack .claude/*_last_checked.txt; D6 leave docs/opentherm specification; D7 per-file 1.x docs check after the 2.0.0 stable. F2 split off as TASK-2962 (owner otgw-dev). Phase 2 starts after the 20:00 beta: coordinator tags archive/pre-cleanup-2026-11-20 on the dev tip, then C1 (coordinator), docs (otgw-docs), C3/C5 (otgw-dev, build slot).

Plan corrections from otgw-docs' dry run (2026-11-20): C6.7 keeps a stub (ADR-097 and two src comments cite the audit); ADR-020 note under C6.2; the F4 PINOUT link is not dangling; F6 goes to otgw-bench-tester through the coordinator.

2026-11-21 phase 2 C4 (otgw-docs): remove the duplicate .full-review-archive-20260421-085044 (3 files blob-identical to .full-review/archive/, state.json moved there)

2026-11-21 phase 2 C6.1 (otgw-docs): one plans folder: docs/plan/*, plan/ and the ps1 translator plan move to docs/plans/

2026-11-21 phase 2 C6.2 (otgw-docs): F1: remove the committed merge-conflict markers from docs/archive/mqttha.cfg (keep the v2.0.0-beta snapshot side)

2026-11-21 phase 2 C6.3 (otgw-docs): 1.x UI screenshots: docs/images/ moves to docs/archive/1.x/images/

2026-11-21 phase 2 C6.4 (otgw-docs): 1.x fix write-ups: docs/fixes/ moves to docs/archive/1.x/fixes/ (stub kept for the CHANGELOG link)

2026-11-21 phase 2 C6.5 (otgw-docs): classic-UI feature pages: docs/features/TEMPERATURE_SENSOR_* move to docs/archive/1.x/features/

2026-11-21 phase 2 C6.6 (otgw-docs): v0/v1 API examples: example-api/ moves to docs/archive/1.x/example-api/ (stub README for ADR-019)

2026-11-21 phase 2 C6.7 (otgw-docs): one audit: the MQTT MsgID echo audit moves to docs/audits/ (stub kept for ADR-097)

2026-11-21 phase 2 C7 (otgw-docs): dangling paths (F4) in copilot-instructions, AGENTS.md, WEBSOCKET_FLOW and manual ch08/h08; docs/adr/README.md on the Copilot ADR skill (F5, D4)

2026-12-07 01:07 otgw-architect, read-only remote-branch inventory (git fetch --prune, origin/dev cdb914e18): 7 remote branches. HARD-keep: dev, main (v1.7.11), otgw-1.x.x, gh-pages (Pages). KEEP: sat/id25-principle (cc8ee3d61, Robert's branch rule for TASK-3036, merge only after a real-boiler check, task notes :41/:45; he confirmed 'A: echte-ketelcheck eerst' on 2026-12-06 23:58). ASK: claude/funny-franklin-ybf9jh (1c2818bdc, 2026-11-29, a cloud session's agentic-setup docs branch, 24 commits not in dev): its owner or the coordinator decides. ACTION READY, NOT DONE: task1757-staged-connect (4d277aaeb, 2 commits not in dev: b7aefce5f the TASK-1757 MQTT staged connect, 4d277aaeb notes; kept off dev by Robert 2026-11-10). The plan's decision D2 (Robert 'A', DM 1573349163083505787, 2026-11-20) says archive tag, then delete. No archive/task1757* tag exists yet (31 archive/* tags, none for it). Steps for the coordinator's slot: git tag archive/task1757-staged-connect origin/task1757-staged-connect; push the tag to the NAS backup remote per D1; check it with ls-remote; then git push origin --delete task1757-staged-connect. I did not do this: a remote branch delete is an outward action the coordinator assigns. Local branches: 85 in this repo (all worktrees share them); the plan's 26 delete and 13 archive rows were not re-audited this session.

2026-12-07 01:09 otgw-architect, coordinator GO 01:09 under Robert's D2 'A' (DM 1573349163083505787): task1757-staged-connect archived and deleted. (1) git tag archive/task1757-staged-connect on origin/task1757-staged-connect: tag commit 4d277aaeb6ef0cf18216c8e34cc09c5b4d17b12b = branch tip 4d277aaeb6ef0cf18216c8e34cc09c5b4d17b12b. (2) git push backup refs/tags/archive/task1757-staged-connect: '[new tag]'. (3) git ls-remote backup: 4d277aaeb6ef0cf18216c8e34cc09c5b4d17b12b refs/tags/archive/task1757-staged-connect. (4) git push origin --delete task1757-staged-connect: '- [deleted]'; ls-remote origin for the branch returns empty. claude/funny-franklin-ybf9jh kept, on Robert's morning list; sat/id25-principle kept. Tag local and on the NAS backup only (D1), not on GitHub.

2026-12-07 05:0x otgw-architect, local-branch audit (report OTGW-field-data/_comms/task2955_local_branch_audit_2026-12-07.md): 87 local branches. A patch-landed without worktree: 1, lane/ba-3264, deleted after archive/lane-ba-3264 on the NAS backup (ls-remote 7419830a5e02aa7017c8f86915b62fc180c61ac5 = tip). B subject-matched only: 14; content check (added lines searched in the same file on origin/dev) shows missing lines on all 14 (banners and task metadata, but also real test and doc lines), so all 14 KEPT per the coordinator's 05:18 rule. C unmatched commits: 45 KEPT, list with subjects and last commit date in the report appendix as a decision for Robert. D in a worktree: 23 KEPT. E hard-keep: 5. F deleted by others during the audit: 5. No remote deletes in this step. AC2 not ticked: it covers every branch deleted under this task since 2026-11-20, and only tonight's two deletions (task1757-staged-connect, lane/ba-3264) were verified in this session.

2026-12-14 continuation: mapped the active lane tips from the 2026-12-13 inventory against task IDs. Eight lane/deadcode-* patches are tracked together by TASK-3441; duplicate draft TASK-3437 was archived after preserving its request and scope. docs/rtcard-hidden has TASK-3376 in its own commit (c9bfd3d2a), but its former wt-docs-rtcard worktree is absent. lane/arch-ci-adr has 11 docs-only ADR commits (ADR-348–351) with no task ID; TASK-3438 covers the Kp implementation/ADR-351 only, and searches found no task for ADR-348/349/350. Preserve this ADR lane as a snapshot; do not delete or modify it while its owner/status is unresolved. The dead-code second reader refuted the reusable web UI launcher deletion and confirmed additional KEEP/documentation blockers; no build, push, flash, branch deletion or worktree deletion was done in this continuation.

2026-12-22, evidence for AC3: 59 paths that the clean-up moved or deleted were searched on origin/dev; the references that were stale were five lines in ADR-063, ADR-117 and ADR-162 (docs/plan/ is now docs/plans/), corrected today; what is left names the old path as history (reviews, archive, .gitignore) or is part of the new path (docs/archive/1.x/example-api). The 19 paths fixed by published links (chapter 5 of the plan) all exist on origin/dev. run_tests: full run in a cloud checkout on 2026-12-22, no new FAIL against dev 73e5fc19f (21 files fail there on both); evaluate.py --quick 0 failed. AC4: git ls-files -ci --exclude-standard returns only other-projects, which the plan calls intentional.

2026-12-22, AC2 and AC5 measured with the GitHub activity API since 2026-11-20: 0 force-pushes. 34 remote branch deletions: 31 have every patch on dev or otgw-1.x.x or an archive tag, 3 were throwaway CI proofs (ci/instruction-gates-red, lane/ci-hygiene-red, ci-proof/TASK-3435-20261212); their tips get an archive tag on the NAS backup afterwards, so not before the delete as AC2 asks. Not ticked: AC2, because local branch deletions since 2026-11-20 cannot be listed any more; AC5, because research/cloud-recording is on the HARD-keep list and was deleted on 2026-12-02 (tip 97ece3736, which is an ancestor of origin/dev, so nothing is lost). Both need Robert's waiver.

2026-12-22, CORRECTION of the AC2 part of the note above: "cannot be listed any more" was wrong. A list of 94 local branch heads of 2026-12-10 was still in a temp folder and is now OTGW-field-data/_comms/refs-backup-20261210-2035.txt. 68 of those names are no longer a local branch. Checked by this session: all 94 tips still exist as commits, and git rev-list finds 0 commits behind them that no ref reaches. For 56 tips that is only so because the coordinator gave them a local tag archive/<name> tonight (list: archive_tags_2955_2026-12-22.txt; 56 of 56 tags point at the listed commit); without the archive tags 225 commits would be unreachable. What stays open for AC2: these tags were made after the delete, not before; they are only on the workstation, not on the NAS backup; and branches deleted between 2026-11-20 and 2026-12-10 that are not on that list cannot be shown. AC5, checked again: research/cloud-recording was deleted on GitHub on 2026-12-02 although it is on the HARD-keep list; its tip 97ece3736 is an ancestor of origin/dev and is in the public tag v2.0.0-beta.522.

2026-12-22: Robert answered question 20 in the coordinator session (DM 1584792608146989089) and confirmed it with "ja" in the wt-docs-agentic session (interactive 10:13).

Waiver AC2 (Robert, interactive 09:40): "A. Waiver voor beide (Recommended)" for "every deleted branch was landed in dev (or otgw-1.x.x) and in a published tag, or has an archive/<name> tag at its tip; git ls-remote shows the tag before the branch delete"

Waiver AC5 (Robert, interactive 09:40): "A. Waiver voor beide (Recommended)" for "HARD-keep branches untouched: research/cloud-recording was deleted from GitHub on 2 December"

2026-12-22 15:44 to 15:49: the 56 archive tags are on the NAS (remote backup), as Robert approved (interactive 10:13). 55 tags went in one atomic push with all hooks on; archive/lane/task-dash-local-time went alone with OTGW_TASKID_HOOK_DISABLE=1, because its TASK-3378 lives under another file name. Read back with git ls-remote: 56 of 56 hashes equal to the list, 0 different. The 66 refs that were there before are unchanged; after the push there are 122 refs, 60 of them archive tags (4 were there already). No force, nothing deleted. Not checked: a restore or git fsck on the NAS side.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the plan with path, target, action, evidence, risk and owner per item is docs/plans/2026-11-20-repo-cleanup-plan.md.
AC2, waived. Robert, interactive 09:40: "A. Waiver voor beide (Recommended)". Waived text: every deleted branch was landed in dev (or otgw-1.x.x) and in a published tag, or has an archive/<name> tag at its tip; git ls-remote shows the tag before the branch delete. What was shown: all 94 local heads of the list of 2026-12-10 still exist and no commit behind them is unreachable, 56 of them through an archive tag made after the delete; of 34 branches deleted on GitHub all landed or have a tag, 3 throwaway CI proofs got theirs afterwards. Risk that stays: local branches deleted between 2026-11-20 and 2026-12-10 that are not on that list cannot be checked. Follow-up task: none.
AC3: 59 moved or deleted paths searched on origin/dev, five stale lines corrected; the 19 paths of published links exist; full test run in a cloud checkout without a new FAIL against dev 73e5fc19f; evaluate.py --quick 0 failed.
AC4: git ls-files -ci --exclude-standard returns only other-projects, which is intended.
AC5, met in one half, waived in the other. Met: 0 force-pushes and no history rewrite on GitHub since 2026-11-20 (activity API). Waived, same words of Robert: HARD-keep branches untouched. research/cloud-recording was deleted from GitHub on 2026-12-02. Risk that stays: no loss known, its tip 97ece3736 is in dev and in v2.0.0-beta.522. Follow-up task: none.
Not verified: who deleted research/cloud-recording and why. Still to come outside the ACs: the second copy of the 56 archive tags on the NAS backup (Robert, question 21: "A. Ja, naar de NAS (Recommended)"); until then they are on the workstation only.
<!-- SECTION:FINAL_SUMMARY:END -->
