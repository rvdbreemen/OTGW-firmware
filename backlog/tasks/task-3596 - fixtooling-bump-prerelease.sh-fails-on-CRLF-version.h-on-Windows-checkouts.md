---
id: TASK-3596
title: 'fix(tooling): bump-prerelease.sh fails on CRLF version.h on Windows checkouts'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T19:41:54Z'
updated_date: '2026-12-19T19:44:15Z'
labels:
  - tooling windows
dependencies: []
priority: medium
ordinal: 3594000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
bin/bump-prerelease.sh reads the current tag from src/OTGW-firmware/version.h with grep and awk. Under a bash that keeps the CR inside command substitution (Linux, WSL, and the bash that PowerShell starts on Windows here) a CRLF version.h gives the tag a trailing CR, and the format check prints: bump-prerelease: tag beta.671 plus CR does not match the expected pattern. Seen 2026-12-19 on dev c3814fbc5 while working TASK-3582; worked around by running scripts/autoinc-semver.py with --prerelease --update-all --print-updated directly. The staging loop already strips CR from the Python output (TASK-851, 59e7f48e9), the read of the current tag did not. The commit hook enforces the bump, so agents on Windows hit this on every firmware commit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On a CRLF version.h the old script prints the tag-does-not-match error and does not bump (seen under WSL bash); after the fix it bumps and stages the files, same result on LF and CRLF.
- [x] #2 tests/test_bump_prerelease_crlf.py runs the script on a temp repo with LF and CRLF version.h and passes on the fix; it is red on the old script only under a CR-keeping bash (WSL/Linux).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Cause: bash keeps the CR in command substitution on Linux and WSL (and in the bash that PowerShell starts on this laptop), so the tag read got a trailing CR. Cygwin and Git-for-Windows bash strip it, so the bug does not show there.

Evidence: old script under WSL bash on a CRLF version.h printed the tag-does-not-match error (tag beta.41 plus CR). Not verified: the exit code of the old script (the echo after it showed 0, cause not found). With tr -d CR added, WSL bash gives beta.41 to beta.42 and stages files. After rebase on origin/dev c2f76e1ed: tests/test_bump_prerelease_crlf.py 2 tests OK, evaluate --quick 105 passed 0 failed.

Limit: the new test passes natively on the old script too; it is red only under a CR-keeping bash (WSL or Linux). Other readers of version.h checked: bin/rebump-range.sh and .githooks/pre-commit use sed or grep classes that exclude CR, no change needed. Renumbered from TASK-3595 after another session claimed that id on origin/dev.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Fix: bin/bump-prerelease.sh strips CR when reading the tag (tr -d CR). Landed on origin/dev as 2029af1f1. Evidence: tests/test_bump_prerelease_crlf.py 2 tests OK after rebase; evaluate --quick 105 passed 0 failed; WSL bash on a CRLF version.h: old script printed the tag error, fixed script bumped beta.41 to beta.42 and staged files. Not verified: exit code of the old script under WSL; the test is red on the old script only under a CR-keeping bash, not natively on Windows.
<!-- SECTION:FINAL_SUMMARY:END -->
