---
id: TASK-1711
title: >-
  Capture launcher (.bat): download portable Python without PowerShell (Defender
  quarantined it as a Trojan)
status: Done
assignee: []
created_date: '2026-11-07T20:28:00Z'
updated_date: '2026-12-17T09:47:31Z'
labels:
  - capture-tool
  - windows
dependencies: []
ordinal: 822000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tjfs (Discord #alpha-testing, 2026-11-07 19:45) got capture-mqtt-debug.bat quarantined by Windows Defender: 'Trojan, Severe'. The portable-Python bootstrap ran an inline PowerShell command with -ExecutionPolicy Bypass and Net.WebClient.DownloadFile, then started the downloaded python.exe: the download-and-run pattern AMSI inspects. Replace it with curl.exe, certutil -hashfile and tar.exe from System32 (Windows 10 1803+), keep the SHA-256 check before unpacking.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 no PowerShell, ExecutionPolicy or WebClient in the launcher
- [x] #2 download with System32 curl.exe, SHA-256 with certutil -hashfile before tar.exe unpacks
- [x] #3 a checksum mismatch deletes the zip, unpacks nothing and exits 1
- [x] #4 without curl.exe or tar.exe the launcher points to python.org and exits 1
- [ ] #5 the tester's Defender no longer quarantines the launcher
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-07 evidence. Red first: new tests/test_capture_launcher_bat.py, 4 of 6 failed on the old launcher (a no PowerShell, b curl/certutil/tar, c checksum before unpack, e order); 6/6 OK after. Real runs on Windows 11 (PATH=C:\Windows\System32 only, LOCALAPPDATA and TEMP in a scratch dir): first run downloaded python-3.12.10-embed-amd64.zip, checksum OK, unpacked, ran otgw_capture.py --help, exit 0, 4 s, zip removed; second run used the cache (--discover found 4 gateways, exit 0). Wrong pinned SHA (copy): 'SHA-256 mismatch ... got 4acbed6d...' (the real hash, so the certutil parse is right), zip deleted, nothing unpacked, exit 1. MpCmdRun -Scan (signature 1.463.176.0) finds no threat in the old or the new launcher, so the tester's detection was behavioural or cloud: AC 5 can only be confirmed by the tester. Not tested: the no-curl/tar branch (Windows older than 10 1803), win32 and arm64 downloads (checksums unchanged). test_build TestDistributionZipComplete OK, test_capture_launcher.py OK, evaluate --quick 0 failed.

Stale audit 2026-11-14 (coordinator decision): In Review. Waiting for a tester to confirm AC5 (launcher on a real Windows machine); the no-curl/tar branch and win32/arm64 downloads stay untested.

2026-11-16 AC4 (ba, local simulation on Windows 11, scripts/capture-mqtt-debug.bat from origin/dev 52283d842): the launcher ran under cmd.exe with SystemRoot pointing at a fake folder whose System32 holds only certutil.exe, PATH = an empty folder (no py/python/python3), LOCALAPPDATA and TEMP = empty scratch folders. Result: exit 1, stderr 'Python 3.9 or newer was not found, and this Windows has no curl.exe or tar.exe (Windows 10 1803 or later has both).' + 'Install Python 3.9 or newer from https://www.python.org/downloads/ and run this again.'; no zip downloaded, no Python folder created, otgw_capture.py not started. Variant with curl.exe present but tar.exe absent: the same message, exit 1, no download (the tar check sits before the curl call). AC5 (the reporting tester's Defender no longer quarantines the launcher) can only be confirmed by that tester; MpCmdRun locally found no threat (earlier note).

Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 1d96ac6c1 on origin/dev, earliest tag v2.0.0-beta.130; ACs 1-4 ticked, AC5 (tester's Defender no longer quarantines launcher) unticked in task file. Commits: 1d96ac6c1. Earliest beta tag: v2.0.0-beta.130. Reason for In Review: Code merged and shipped; only AC5 needs the reporting Windows tester to confirm, which cannot be produced here. Remaining: AC5 tester confirmation. Per Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom."

Waiver AC5 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "the tester's Defender no longer quarantines the launcher"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (waiver for AC5, quote in the notes). AC1-AC4 are ticked and covered by tests/test_capture_launcher_bat.py (6 tests, green this session with python -I scripts/run_tests.py -j 1; a copy run against the launcher text of 1d96ac6c1~1 gave 5 failures, of which the CRLF one is partly an LF artefact of git show). The fix landed in 1d96ac6c1 (scripts/capture-mqtt-debug.bat); tooling, no beta. NOT shown: the test reads the real launcher text for the PowerShell/AMSI pattern behind the quarantine, it does not execute the launcher; AC5 (the tester's Defender) has no host test and was not observed in the field. Risk that stays: Defender may still flag the launcher for another reason. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
