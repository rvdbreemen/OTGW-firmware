---
id: TASK-3466
title: >-
  Soak 15 min for small changes, 1 h otherwise: a definition of small for Robert
  to check, the beta-release-2x skill text and the ledger line format
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T12:23:47Z'
updated_date: '2026-12-17T08:40:04Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1376000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided on 2026-12-16, interactive, relayed by the coordinator, his words: "1 uur verkorten voor kleine wijzigingen" and, asked how long, "15 min voor klein". The rule today (.claude/skills/beta-release-2x/SKILL.md lines 56-62): a public beta needs a 60 min soak on the release build (Robert 2026-11-03 and 2026-11-25); his words of 2026-11-25 say that there is no shorter sanity soak for a beta release build. His words of today replace that for small changes only; the 1 h rule stays for everything that is not small. The skill gives a reason for 60 min: the hourly block of OTGW-firmware.ino runs only after uptime 3600 s (a leak in such a block killed 1.x units at 82 min). So a 15 min soak does not run that block: the definition of small must say how the build is proven for it. Not approved and NOT to be written: a rolling soak where bench units follow green CI artifacts. This task creates no code.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A definition of small is proposed in the task and checked by Robert, with his own words quoted. The coordinator's draft for him to check: small = web UI data files, docs, tests, translations, or a SAT calculation that has no boot, network, memory or storage path; anything that touches boot, WiFi, MQTT, heap, filesystem, OTA or the PIC link stays at 1 h. The task adds a proposal for the hourly-block point above, for example that small is measured against the last build that finished a 60 min soak (the diff since that build is small), and states what this leaves unproven.
- [x] #2 The beta-release-2x skill text changes: the soak levels paragraph names the 15 min level for small changes with Robert's words of 2026-12-16 next to his words of 2026-11-25 (both stay quoted; the later one wins for small only). Evidence: the diff of the skill file. The same paragraph states the upper bound: The cap is 60 minutes for every validation run, also for the stable candidate (Robert, interactive 22:06: "A / altijd 60 min"); anything longer is read from remote telemetry of tester units as a TASK-3482 field row (F1 for the stable condition: no restart, no REST 503, largest block >= 8192 B).
- [x] #3 The ledger line format (scripts/buildledger.py, rule in docs/guides/agent-build-and-bench.md) gets a field for the soak class (small or full) and the reason for small, so that a soak line that claims small without its reason is refused by check_for_publish. Red then green: a 15 min soak line without the class and reason is refused, with them it passes, and a 15 min soak line for a change that the definition does not call small is refused. Evidence: commands and exit codes.
- [x] #4 A worked example from a real past change of each class is listed with its diff stat, so Robert can see where the line falls (one that would be small, one that would not). Not known today: how many of the recent beta changes would have been small.
- [x] #5 The Final Summary states what was NOT verified and names the follow-up task id or none.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16, Robert's answer on the definition of small, interactive in the coordinator session (no clock time), his words verbatim: "Ja, zoals voorgesteld (Recommended)". Read as relayed by the coordinator: small = web UI data files in data/, docs, tests and translations, plus the version bump; anything that touches boot, WiFi, MQTT, heap, the filesystem, OTA or the PIC link stays at 1 h; the last full 60 min soak is the reference build; and the AC text must state that the hourly timer (the block after 3600 s uptime) is NOT exercised by a 15 min soak. The earlier draft clause 'or a SAT calculation without boot, network, memory or storage path' is not in this reading and is dropped from the text; if Robert's question held it, the coordinator says so. The draft text is in the beta-release-2x skill and the build guide on lane/arch-process, local, not pushed. The ledger-format code change (class and reason field, check_for_publish) is not in that text and stays for the developer. Agent: Claude (otgw-architect), 2026-12-16.

Robert, 2026-12-16: (1) interactive 21:40, relayed by the coordinator in his own wording, NOT verbatim: no validation run longer than 60 minutes, shorter is fine, anything longer is taken from remote telemetry field data; (2) interactive 21:55, verbatim: "Ik wil niet dat je 24uur soaks doet, dat doen de testers voor mij, met remote telemetry. Dus stop daarmee in AC's. Verder kort de ACs in naar 60min, en kijk wat er al gedaan is."; (3) interactive 22:06, answer to "always, or an exception for the stable candidate?": "A / altijd 60 min". On that instruction the architect edited the soak-rule AC(s) so they carry the cap (old text kept in git history). No AC ticked.

2026-12-17, otgw-poc-dev (Claude Sonnet 5.5): code part done, no firmware src. scripts/buildledger.py: a soak line under 60 min is evidence for a publish only with 'class small', 'reason: <text>' and 'ref <githash of the last full 60 min soaked build>', at least 15 min long, and the diff from ref to the release may hold only src/OTGW-firmware/data/, i18n/, docs/, tests/, backlog/ and version lines (banner, version.h, version.hash); else check_for_publish lists what is missing. scripts/beta_publish.py: 15 to 59 min passes only with soak_class: small, reason and reference_build in the verdict file. Red first on the old code: 5 of 7 new buildledger tests and 2 of 4 new beta_publish tests failed; green after: tests/test_buildledger.py 40 OK, tests/test_beta_publish.py 64 OK (exit 0). Texts: beta-release-2x skill (soak class paragraph, the cap of 60 min for every validation run with Robert's 2026-12-16 22:06 words, verdict file line) and docs/guides/agent-build-and-bench.md (soak class bullet).

NOT verified: AC1 (Robert's check of the definition and the hourly-block proposal) and AC4 (worked examples from real past changes) are not done and not ticked; no real beta ledger was run through the new check; the full run_tests.py sweep is still to run.

2026-12-17 reconcile (Coordinator, option A, kept: the 22:06 words 'A / altijd 60 min' answer the question about the upper bound of a validation run, not the small class; the user also answered 'A' to the option question). Two conditions added: (1) class small never applies to the soak of a public beta or stable release binary: scripts/beta_publish.py now refuses soak_class small in the verdict file and any soak under 60 min (MIN_SMALL_SOAK_MINUTES removed; tests: 15 min with or without class refused, class small refused even at 60 min, 60 min passes, 63 tests OK), and scripts/buildledger.py soak_problem refuses a line with class small that names its run a release soak (new test red on the old buildledger.py: False is not true, green after; 41 tests OK); (2) the cap sentence (max 60 min for every validation run, longer = remote telemetry field row TASK-3482) is in the skill and in the beta_publish.py docstring and --verdict help. AC1: the definition check stands on Robert's earlier answer, interactive 2026-12-16 in the coordinator session (no clock time recorded, see the first note): 'Ja, zoals voorgesteld (Recommended)'; the 15 min level itself: '15 min voor klein'. AC4 worked examples, measured 2026-12-17 with BL.not_small_files over the last 60 non-merge commits that touch src/OTGW-firmware on origin/dev: 15 small, 45 not small. Small example abcfb3783 TASK-3461 (Credits page text, 67 files changed 181+ 76-, all of it web UI data, i18n or version banner lines); not small example 595625910 TASK-3429 (restAPI.ino, 65 files 573+ 74-). Note most firmware commits touch 58 banner files, so the name list alone is not the measure; the tool compares the diff lines. Not verified: no real beta ledger run through the new check; the full run_tests.py sweep has not run; AC5 Final Summary open.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Pushed as 1b6c3dbb7 on origin/dev (2026-12-17 09:38, coordinator slot). Per AC: AC1 definition of small: scripts/buildledger.py soak_problem and tests/test_buildledger.py class SoakClassRule; Robert's words "Ja, zoals voorgesteld (Recommended)" (interactive 2026-12-16, no clock minute recorded) and "15 min voor klein". AC2 skill text: .claude/skills/beta-release-2x/SKILL.md carries both level words, the cap sentence (max 60 min for every validation run, longer = remote telemetry field row TASK-3482) and the rule that class small never applies to the soak of a public beta or stable release binary. AC3 ledger format: soak line needs class small, reason and ref, at least 15 min, diff from ref limited to web UI data, i18n, docs, tests, backlog and version lines; a line naming a release soak with class small is refused; scripts/beta_publish.py takes 60 min only and refuses soak_class small. Red then green: the new release-soak test failed on the old buildledger.py (False is not true) and passes on the fix. AC4 worked examples measured with the tool on the last 60 non-merge firmware commits of origin/dev: 15 small, 45 not small; small example abcfb3783 (TASK-3461 Credits page text, data, i18n and version lines only), not small example 595625910 (TASK-3429, restAPI.ino).

Evidence: tests/test_buildledger.py 41 tests OK, tests/test_beta_publish.py 63 tests OK (rerun on 4b939e705, passed 2, failed 0, exit 0, 478 s); the 14-file run (--changed selection plus every file naming buildledger, beta_publish, check_done_gate or soak): passed 14, failed 0, timeout 0, exit 0, 1583 s; python evaluate.py --quick: exit 0, 113 checks, 106 passed, 0 failed, health 100 percent.

NOT verified: no real beta ledger was run through the new check; no real publish run with beta_publish.py; the full run_tests.py sweep was NOT run (stopped at 14 of 571 files by the coordinator's decision, diff touches only scripts, skill, docs and tests, src 0); the 15 min class has no use yet until a small change is soaked. Risk that stays: a small-class soak does not exercise the hourly block after 3600 s; the ledger says so. Follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->
