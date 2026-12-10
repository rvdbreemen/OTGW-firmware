---
id: TASK-3358
title: >-
  scripts/buildledger.py check_for_publish: a rebuild with an empty git diff of
  src/ data/ platformio.ini counts as the same benched binary when one ledger
  note line holds the command and exit code (Robert B, DM 1580467253013512273)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T06:41:45Z'
updated_date: '2026-12-10T06:46:47Z'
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
- [x] #1 A published build whose bench and soak lines name another githash G1 passes check_for_publish when git diff --quiet G1 <release githash> -- src/ data/ platformio.ini exits 0 (run by the check itself) and the ledger holds one note line with G1, the release githash, that command and its exit code 0; the real 575 pair (4a1abd8, 95f98c0) and 579 pair (cccc48e, 5466af9) pass
- [x] #2 A pair whose diff touches src/ is refused and the message names the changed path; the check never trusts the note line alone
- [x] #3 An i18n-only pair (the TASK-3350 case: data/i18n/de.json differs) is refused and still asks for its own bench line
- [x] #4 Without the note line that holds the command and exit code 0 the pair is refused even when the diff is empty, and the message says which line to write
- [x] #5 Red first: the new tests fail on the old check_for_publish and pass on the new one; the existing tests in tests/test_buildledger.py still pass; the evidence per AC is in the Final Summary
- [ ] #6 The pathspec of the same-binary check also holds i18n/ (the language packs live in the repo root and are staged into the LittleFS image), because the literal src/ data/ platformio.ini lets the TASK-3350 pair through; Robert confirms through the coordinator
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Fact found while reading the code (10 Dec 2026 07:40): Robert's rule B and the coordinator's relay say the pathspec is `src/ data/ platformio.ini` and that i18n files live under data/. In this repo they do not. platformio.ini:14 sets data_dir = src/OTGW-firmware/data (under src/); there is no root data/ (git ls-files data prints nothing); the language packs are i18n/<lang>.json in the repo root and build.py:1073 stages them into the LittleFS image. So `git diff --quiet b0f20d6 fc7732f -- src/ data/ platformio.ini` exits 0 (checked, the TASK-3350 pair would pass as the same binary), and with i18n/ added it exits 1 (the diff is i18n/de.json). I added i18n/ to the pathspec (SAME_BINARY_PATHS in scripts/buildledger.py) because Robert's stated intent is that an i18n-only delta does NOT qualify. This is stricter than his literal words; it needs his confirmation, asked through the coordinator.
Other inputs of the images that are outside the pathspec and not named by Robert: partitions_otgw_esp32.csv, build.py, scripts/webui_pages.py, scripts/patch_pio_libs.py, scripts/platformio_*.py, safeboot/. Not verified whether any of them should count; the rule stays as Robert worded it plus i18n/.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
What was built: scripts/buildledger.py check_for_publish(build, directory, githash, ino_sha, repo=None) now lets a bench, soak or waiver line that names another commit cover the release when that commit is the same binary (same_binary(), SAME_BINARY_PATHS = src/ data/ i18n/ platformio.ini): the check runs `git diff --quiet <benched> <release> -- <paths>` itself in the repo that holds the script (or `repo`), and requires one 'note' line that holds `git diff --quiet`, both short hashes and the exit code 0. A refused pair names the changed path, or the exact note line to write. Tests: class SameBinaryRule in tests/test_buildledger.py (10 tests; throwaway git repo plus the real commits).

AC1 (empty diff plus note passes; the real 575 and 579 pairs pass): test_an_empty_diff_with_the_note_line_counts_as_the_same_binary and test_the_real_575_579_pairs_pass_and_the_real_3350_pair_is_refused (real commits 4a1abd8 to 95f98c0 and cccc48e to 5466af9, repo = this clone). Raw git on the real pairs: `git diff --quiet 4a1abd82f 95f98c020 -- src/ data/ i18n/ platformio.ini` exit 0; `git diff --quiet 5466af9 cccc48e -- src/ data/ i18n/ platformio.ini` exit 0.
AC2 (a src change is refused, the note alone is not trusted): test_a_src_change_is_refused_even_with_a_note_that_claims_exit_0 (the message names src/OTGW-firmware/a.ino), test_a_platformio_ini_change_is_refused. Mutant with the git run skipped (both exit-code branches replaced by `if False:`): 5 of 10 tests fail (src, platformio.ini, i18n, literal pathspec, real pairs).
AC3 (an i18n-only pair is refused): test_an_i18n_only_change_is_refused_and_names_the_language_pack, and on the real TASK-3350 pair b0f20d6 to fc7732f the refusal names i18n/de.json. Raw git: `git diff --quiet b0f20d6 fc7732f -- src/ data/ platformio.ini` exit 0 (the literal pathspec would let it through), with i18n/ added exit 1. test_the_literal_pathspec_without_i18n_would_let_the_i18n_pair_through shows both.
AC4 (no note line, or a note with exit 1, is refused and the message says which line to write): test_without_the_note_line_the_pair_is_refused_and_the_message_names_the_line_to_write (the message holds `git diff --quiet <old7> <new7> -- src/ data/ i18n/ platformio.ini` and "exit 0"), test_a_note_that_says_exit_1_is_not_the_exit_code_0, test_the_old_rule_refuses_the_same_pair_so_the_new_one_is_a_change.
AC5 (red first, existing tests still pass): first red, old code: 10 of 10 errors (no repo parameter). Behavioural red, old code with only the signature and the constant added (OTGW_BUILDLEDGER_MODULE): `python -I tests/test_buildledger.py SameBinaryRule` Ran 10 tests FAILED (failures=7); the 3 refusal tests pass on the old code by design (they guard against a too lax rule). Green: `python -I tests/test_buildledger.py` Ran 21 tests in 11.928s OK (11 existing, 10 new). python evaluate.py --quick exit 0, 111 checks, 0 failed.
AC6 (added: the pathspec holds i18n/): see the notes; Robert's literal pathspec `src/ data/ platformio.ini` is wrong for this repo (no root data/, language packs in i18n/), so i18n/ is added. Needs Robert's confirmation through the coordinator.

Not verified: no real publish run (scripts that call check_for_publish were not run); the real ledger files in OTGW-field-data were not fed through the new check; the note's own pathspec text is not compared (git decides, the note is the audit trail), so the historical 575 note `git diff --quiet 4a1abd82f 95f98c020 -- src/ exits 0` would count as the note line; both commits must exist in the clone that runs the check (git fetch first); only Git for Windows git ran; other image inputs outside the pathspec (partitions_otgw_esp32.csv, build.py, scripts/webui_pages.py, safeboot/) are not covered, as Robert did not name them.
<!-- SECTION:FINAL_SUMMARY:END -->
