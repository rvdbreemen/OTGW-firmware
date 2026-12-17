---
id: TASK-3358
title: >-
  scripts/buildledger.py check_for_publish: a rebuild with an empty git diff of
  src/ data/ platformio.ini counts as the same benched binary when one ledger
  note line holds the command and exit code (Robert B, DM 1580467253013512273)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T06:41:45Z'
updated_date: '2026-12-17T07:34:50Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1306000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Maintainer decision, Robert, DM reply "B" (id 1580467253013512273, to DM 1580462731851730945, 10 Dec 2026 07:12 by the coordinator clock): a rebuild whose `git diff --quiet <benched> <new> -- src/ data/ platformio.ini` is empty counts as the same binary as the benched one, with one ledger note line that holds the command and its exit code. i18n files live under data/, so an i18n-only delta does NOT qualify: the TASK-3350 case b0f20d6 to fc7732f changed data/i18n/de.json and still needs its own bench line. Encode this in scripts/buildledger.py check_for_publish, so the publish check reads the rule instead of a person remembering it. Today check_for_publish demands that the bench line and the soak or waiver line name the release githash or the .ino.bin sha prefix, so a rebuild with an identical binary (the 575 pair 4a1abd8 and 95f98c0, the 579 pair cccc48e and 5466af9) is refused until someone writes a waiver.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 check_for_publish accepts a bench, soak or waiver line that names another commit G1 when git diff --quiet G1 <release githash> -- <SAME_BINARY_PATHS> exits 0 (run by the check itself) and the ledger holds one note line with G1, the release githash, git diff --quiet and exit 0; the real pairs 4a1abd8 to 95f98c0, cccc48e to 5466af9 and a16d81378 to c0e3ee075 pass
- [x] #2 A pair whose diff touches any listed input is refused and the message names the changed path; the check never trusts the note line alone
- [x] #3 The language-pack pair b0f20d6 to fc7732f (i18n/de.json differs) is refused and still asks for its own bench line
- [x] #4 Without the note line that holds the command and exit code 0 the pair is refused even when the diff is empty, and the message says which line to write
- [x] #5 Red first: the new tests fail on the old check_for_publish and pass on the new one; the existing tests in tests/test_buildledger.py still pass; the evidence per AC is in the Final Summary
- [x] #6 SAME_BINARY_PATHS is the final list: src/ data/ i18n/ platformio.ini partitions_otgw_esp32.csv build.py safeboot/ scripts/webui_pages.py scripts/platformio_webui.py scripts/platformio_version.py scripts/autoinc-semver.py scripts/patch_pio_libs.py scripts/asynctcp_patch.py, each shown as an image input with file:line; stricter than the literal src/ data/ platformio.ini of decision B; Robert confirms through the coordinator DM batch
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Fact found while reading the code (10 Dec 2026 07:40): Robert's rule B and the coordinator's relay say the pathspec is `src/ data/ platformio.ini` and that i18n files live under data/. In this repo they do not. platformio.ini:14 sets data_dir = src/OTGW-firmware/data (under src/); there is no root data/ (git ls-files data prints nothing); the language packs are i18n/<lang>.json in the repo root and build.py:1073 stages them into the LittleFS image. So `git diff --quiet b0f20d6 fc7732f -- src/ data/ platformio.ini` exits 0 (checked, the TASK-3350 pair would pass as the same binary), and with i18n/ added it exits 1 (the diff is i18n/de.json). I added i18n/ to the pathspec (SAME_BINARY_PATHS in scripts/buildledger.py) because Robert's stated intent is that an i18n-only delta does NOT qualify. This is stricter than his literal words; it needs his confirmation, asked through the coordinator.
Coordinator decision, 10 Dec 2026 07:48 (stricter only, within Robert's intent that an i18n-only delta does NOT qualify): keep i18n/ in SAME_BINARY_PATHS and add the other inputs of the images, each shown with a file:line before listing. A refusal only costs one bench line, a false "same binary" would break the soaked-equals-published rule. AC6 (Robert's confirmation) goes into the coordinator's next DM batch to Robert; until his word AC6 stays unticked and the task In Progress.
Final list with the line that shows each as an image input (also in the comment above SAME_BINARY_PATHS in scripts/buildledger.py): src/ (platformio.ini:13-14, :20); data/ (Robert's literal list, no root data/); i18n/ (build.py:1072-1073, scripts/webui_pages.py:98); platformio.ini; partitions_otgw_esp32.csv (platformio.ini:242, build.py:93 app0 offset); build.py (:941 LittleFS staging, :2522-2534 safeboot build); safeboot/ (build.py:2457, :2532); scripts/webui_pages.py (build.py:67, :963); scripts/platformio_webui.py (platformio.ini:30, platformio_webui.py:18-20); scripts/platformio_version.py (platformio.ini:28) and scripts/autoinc-semver.py (platformio_version.py:25); scripts/patch_pio_libs.py (platformio.ini:29, :12-13 patch 4 changes the compiled AsyncTCP) and scripts/asynctcp_patch.py (patch_pio_libs.py:13). Not listed: platformio_*.py scripts that I did not show to shape an image, flash scripts, docs, tests, backlog, bin.

Decision of 2026-12-16, interactive 21:44 in the coordinator's CLI (option picked by Robert; the option text is the coordinator's, so this is a decision and NOT a waiver sentence): 'Ja, definitief'. SAME_BINARY_PATHS stays the strict list as written in AC6. The architect compared scripts/buildledger.py:325-327 at origin/dev f23db83e5 with the AC6 text: the same 13 entries (src/, data/, i18n/, platformio.ini, partitions_otgw_esp32.csv, build.py, safeboot/, scripts/webui_pages.py, scripts/platformio_webui.py, scripts/platformio_version.py, scripts/autoinc-semver.py, scripts/patch_pio_libs.py, scripts/asynctcp_patch.py). AC6 is NOT ticked here: it is ticked only with the quote of his own answer in the Final Summary.

2026-12-17 otgw-dev, AC6 CONFIRMATION (a confirmation, not a waiver). Robert, interactive 08:18 in the coordinator CLI (coordinator clock at receipt, relayed, not seen by otgw-dev), his sentence: “De lijst SAME_BINARY_PATHS van TASK-3358 is definitief zoals in AC6 staat.” The sentence was drafted by the coordinator in the question and adopted by Robert as his own by choosing the option Waiver, zin is van mij; the time is the coordinator clock at receipt, relayed by the coordinator, not seen by otgw-dev. The list is the 13 entries of AC6, equal to scripts/buildledger.py:325-327 per the architect comparison of 2026-12-16. Sign 2026-12-17
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
What was built: scripts/buildledger.py check_for_publish(build, directory, githash, ino_sha, repo=None) lets a bench, soak or waiver line that names another commit cover the release when that commit is the same binary (same_binary(), SAME_BINARY_PATHS, 13 entries, list and file:line evidence in the notes and in the comment above the constant). The check runs `git diff --quiet <benched> <release> -- <paths>` itself in the repo that holds the script (or `repo`) and requires one 'note' line with `git diff --quiet`, both short hashes and exit 0. A refused pair names the changed path, or the exact note line to write. Tests: class SameBinaryRule in tests/test_buildledger.py (12 tests: a throwaway git repo plus the real commits).

AC1 (empty diff plus note passes; the real pairs pass): test_an_empty_diff_with_the_note_line_counts_as_the_same_binary and test_the_real_575_579_pairs_pass_and_the_real_3350_pair_is_refused (real commits in this clone: 4a1abd8 to 95f98c0, cccc48e to 5466af9, and the beta.581 pair a16d81378 to c0e3ee075, a docs-only commit). Raw git with the final list: `git diff --quiet 4a1abd82f 95f98c020 -- <list>` exit 0; `5466af9 cccc48e` exit 0; `a16d81378 c0e3ee075` exit 0.
AC2 (a change in any listed input is refused, the note alone is not trusted): test_a_src_change_is_refused_even_with_a_note_that_claims_exit_0 (the message names src/OTGW-firmware/a.ino), test_a_platformio_ini_change_is_refused, test_every_listed_image_input_refuses_when_it_changes (one commit per entry of SAME_BINARY_PATHS, all 13 refuse and the message names the changed path), test_a_tool_that_is_no_image_input_does_not_block_the_same_binary (scripts/some_tool.py passes). Mutant with the git run skipped: 6 of 12 fail.
AC3 (the language-pack pair is refused): test_an_i18n_only_change_is_refused_and_names_the_language_pack and, on the real pair b0f20d6 to fc7732f, the refusal names i18n/de.json. Raw git: with the literal `src/ data/ platformio.ini` exit 0 (it would pass), with the final list exit 1. test_the_literal_pathspec_without_i18n_would_let_the_i18n_pair_through shows both. Mutant with the list cut to src/ data/ platformio.ini: 4 of 12 fail.
AC4 (no note line, or a note with exit 1, is refused and the message says which line to write): test_without_the_note_line_the_pair_is_refused_and_the_message_names_the_line_to_write, test_a_note_that_says_exit_1_is_not_the_exit_code_0, test_the_old_rule_refuses_the_same_pair_so_the_new_one_is_a_change.
AC5 (red first, existing tests still pass): old code with only the signature and the constant added (OTGW_BUILDLEDGER_MODULE): `python -I tests/test_buildledger.py SameBinaryRule` Ran 12 tests FAILED (failures=9); the 3 refusal tests pass on the old code by design. Green: `python -I tests/test_buildledger.py` Ran 23 tests in 33.890s OK (11 existing, 12 new). python evaluate.py --quick exit 0, 111 checks, 104 passed, 0 failed.
AC6 (the list is final and Robert confirms): the list is in place (coordinator decision 07:48, evidence per entry in the notes). Robert's confirmation is NOT given yet: AC6 stays unticked and the task stays In Progress until his word through the coordinator.

Not verified: no real publish run (scripts/beta_publish.py calls check_for_publish positionally and stays compatible, it was not run); the real ledger files in OTGW-field-data were not fed through the new check; the note's own pathspec text is not compared (git decides, the note is the audit trail); both commits must exist in the clone that runs the check (git fetch first); only Git for Windows git ran; whether a platformio_*.py script or flash script not listed shapes an image was not shown.

UPDATE 2026-12-17 (otgw-dev, docs only): AC6 is confirmed and ticked. Robert, interactive 08:18 (coordinator clock at receipt), his sentence: “De lijst SAME_BINARY_PATHS van TASK-3358 is definitief zoals in AC6 staat.” This replaces the line above that says AC6 is not given yet. Evidence for AC1 to AC5 is the text above (12 new tests in class SameBinaryRule, 23 tests OK, evaluate --quick 111 checks 0 failed), nothing re-run today. Still NOT verified, as listed above: no real publish run, the real ledger files were not fed through the check.
<!-- SECTION:FINAL_SUMMARY:END -->
