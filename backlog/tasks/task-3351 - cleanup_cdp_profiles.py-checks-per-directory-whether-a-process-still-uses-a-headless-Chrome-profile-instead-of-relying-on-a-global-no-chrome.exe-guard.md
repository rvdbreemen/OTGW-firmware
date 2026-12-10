---
id: TASK-3351
title: >-
  cleanup_cdp_profiles.py checks per directory whether a process still uses a
  headless Chrome profile, instead of relying on a global no-chrome.exe guard
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T05:57:42Z'
updated_date: '2026-12-10T06:02:23Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1304000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
scripts/cleanup_cdp_profiles.py (TASK-1492) removes %TEMP%/otgw-cdp-* dirs older than 60 minutes and has no check whether a process still uses a dir. Agents therefore guard by hand (run only when no chrome.exe is running) and the dirs pile up: 348 leftover otgw-cdp-* dirs over two nights (coordinator, retro 2026-12-10). Replace the manual global guard by a per-directory check in the script: skip a dir when any running process command line names it (Windows: Win32_Process CommandLine with --user-data-dir=<dir>), remove the rest older than 24 h. --dry-run and --min-age-minutes stay. When the process list cannot be read, delete nothing. Agents never delete cdp dirs by hand.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A dir whose name appears in the command line of any running process is skipped and reported as in use, also when it is older than the age floor; Windows reads Win32_Process, other systems read ps; covered by a host test with a fake process list
- [x] #2 The default age floor is 24 h (--min-age-minutes still overrides it); a dir younger than the floor is never removed
- [x] #3 --dry-run lists what would be removed and removes nothing; when the process list cannot be read the script removes nothing and exits non-zero
- [x] #4 Red first: the new tests fail on scripts/cleanup_cdp_profiles.py from origin/dev (a16d81378) and pass on the fix, per test quoted in the Final Summary
- [x] #5 Real evidence: with one live headless Chrome on a profile dir and 5 old dirs, --dry-run lists the 5 and not the live dir, also when the live dir is aged past the floor so only the process check protects it; after the Chrome is stopped the script itself removes the dirs
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-10 07:0x. Found while reading the script: origin/dev a16d81378 scripts/cleanup_cdp_profiles.py had no global chrome.exe guard in the code, only a 60 minute age floor and no check whether a process uses a dir; the no-chrome.exe guard was a working habit of the agents. The per-directory check replaces that habit.

Design: run() with an injectable process lister, main() for the CLI. Windows lists processes with Get-CimInstance Win32_Process filtered inside PowerShell on the otgw-cdp- text, so command lines of other processes are never read out; other systems use ps -eo args=. A dir counts as in use when its last path component appears on a command line (case-insensitive, not a prefix of a longer name), so a command line with the path in 8.3 short form still matches. An unreadable process list removes nothing and exits 2. Default age floor 24 h (was 60 min), --min-age-minutes and --dry-run stay.

Not cleaned: the real %TEMP% still holds 266 otgw-cdp-* dirs; a dry run there reports found 185 older than 24 h, 0 in use (no chrome.exe running). The real removal is left to the coordinator. Not verified: the ps path for non-Windows systems is only covered by the fake-list tests and by reading.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Per-directory in-use check added to scripts/cleanup_cdp_profiles.py. AC1: a dir named on any process command line is skipped and reported as skip (in use), also when older than the floor; tests/test_cleanup_cdp_profiles.py has 6 tests with a fake process list and 3 tests that run the real script with a real process carrying --user-data-dir=<dir>. AC2: default floor 1440 min, test dir of 23 h kept and 25 h removed, --min-age-minutes 10 lowers it; real TEMP dry run: found 185 of 266 dirs older than 24 h. AC3: --dry-run lists would remove lines and removes nothing (dirs counted before and after); a lister that raises OSError removes 0 dirs, prints nothing removed, exit code not 0. AC4 red first: on the unchanged script (a16d81378) python -I tests/test_cleanup_cdp_profiles.py gives Ran 9 tests, FAILED (failures=9): the 3 subprocess tests fail on behaviour (no would remove list, the dir of the live process is removed) and the 6 import tests fail because the old flat script has no run() and deletes on import, so it is never imported; on the fix Ran 9 tests in 8.486s OK; mutant with the in-use check disabled (busy = set()) gives 6 of 9 failed, the 3 that do not need the check still pass. AC5 real evidence (scratch TEMP, real headless Chrome, 13 chrome.exe processes on the profile): fresh live profile plus 5 old dirs, dry run lists the 5 and not the live dir; live dir aged to 72 h so only the process check protects it: skip (in use) plus the same 5; real run: removed 5, live dir kept, 13 Chrome processes still running; after the Chrome was stopped the script removed the last dir, scratch empty, 0 chrome.exe left. Gate: python evaluate.py --quick exit 0, 111 checks, 104 passed, 0 warnings, 0 failed, 7 info, health 100.0 percent. Not verified: non-Windows ps path, the real removal of the 266 leftover dirs.
<!-- SECTION:FINAL_SUMMARY:END -->
