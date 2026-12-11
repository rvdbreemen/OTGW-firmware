---
id: TASK-3413
title: >-
  Remote telemetry: mask the fallback AP name in the recorder and rerun the
  TASK-3010 AC5 scan (TASK-3010 AC5 finding)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-11T13:40:17Z'
updated_date: '2026-12-11T14:50:37Z'
labels:
  - remote-telemetry
  - privacy
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1347000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Finding of the TASK-3010 AC5 scan (otgw-poc-dev, build 2.0.0-beta.574+46af8c8: 4 raw 'WiFi AP: fallback started' lines on 1 of 4 units; counts as in the TASK-3010 notes, not re-run by otgw-docs): the remote telemetry recorder logs the name of the fallback WiFi AP unmasked. The name is OTGW- plus the last three MAC bytes (built at networkStuff.ino:510 and logged at networkStuff.ino:521; lines opened on origin/dev 3973d0c24). The word list the recorder masks (remoteTelemetryScrubWords, RemoteTelemetryDevice.h:421) holds the AP password (REMOTE_TELEMETRY_AP_PASS) and the joined SSID, not the AP name. Robert, interactive 13:56 on 2026-12-11 (question 8 of 23, answer batch relayed by the coordinator), picked the option 'A: bevinding': this counts as a finding. Fix: add the AP name to the words the recorder masks, then rerun TASK-3010 AC5 on a new build. The name carries three MAC bytes, and the fix is one more masked word. Milestone 2.0.0, before the stable gate.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real remote telemetry scrub: a debug line 'WiFi AP: fallback started SSID=[OTGW-<6 hex digits>] ...' has the AP name masked; red on the code before the change and green on the fix, both runs quoted
- [ ] #2 The firmware commit carries its own prerelease bump; python evaluate.py --quick shows no new FAIL; python scripts/run_tests.py is green
- [ ] #3 Bench check by otgw-bench-tester on the new esp32-combo build: the recorder download of a unit that started the fallback AP holds no raw AP name; evidence line in the build ledger
- [ ] #4 TASK-3010 AC5 is rerun on a download from the new build (field scan with its scanner and the spec TASK-3010-AC5): 0 raw fallback AP names besides the other patterns; the result is quoted in TASK-3010 and AC5 is ticked there on it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-dev, fix and AC1 evidence. Fix: src/OTGW-firmware/RemoteTelemetryDevice.h gets one more cached word, remoteTelemetryApName[12], filled in remoteTelemetryScrubWordsInit() from the eFuse MAC with the same format startAPFallback() uses (PSTR OTGW-%02X%02X%02X, mac[3], mac[4], mac[5], networkStuff.ino:510), added to remoteTelemetryScrubWords() and REMOTE_TELEMETRY_SCRUB_WORDS 12 to 13. It is built at init, not cached by the 10 s loop like the joined SSID, so the first 'WiFi AP: fallback started' line is already masked (the line is logged right after the name is built). One word covers every place the name is printed: networkStuff.ino:521 (fallback started), :1165 (AP-Fallback active), OTGW-firmware.ino:407 (running in AP fallback mode) and the REST field ssid (restAPI.ino:3653), because every debug line, MQTT value and REST body goes through the same word list. The other AP name startWiFi() builds (hostname plus the full MAC with colons, networkStuff.ino:334) is already masked by the colon-MAC and hostname scrub. No consent text change: the dialog already promises that the Wi-Fi name is removed (dlg_masked), this makes it true for the fallback AP. Test: tests/test_remote_telemetry_ap_name_3413.py (7 tests) compiles the real word list, init, remoteTelemetryScrub() and remoteTelemetryPrepareBody() with the real localRecording.h and scrubs the four lines above plus a REST body. Red on origin/dev before the change: Ran 7 tests, FAILED (failures=6), the line came out as SSID=[OTGW-21B4F8] IP=*********** pass=******** (the IP and the password masked, the name in clear), the body as {ssid:OTGW-21B4F8,...}. Green on the fix: Ran 7 tests OK, SSID=[***********], body ssid masked, neighbours OTGW-firmware and the OTGW/ topic prefix unchanged. A mutant with the wrong MAC bytes leaves the real name in the line, so the test can fail; a source check ties the format string of the recorder to startAPFallback(). Guard test test_remote_telemetry_privacy_wiring.py test_10 lists the new word. Neighbours before the rebase: python scripts/run_tests.py -j 1 remote_telemetry local_recording telemetry: files 58, passed 58, failed 0, timeout 0. After the rebase onto origin/dev 50a0cdb2a and the bump to beta.604: the new test (7), privacy_wiring (10), no_mac_hostname (3) and consent_scrub_drift (6) green; python evaluate.py --quick: 111 checks, 104 passed, 0 warnings, 0 failed. Open: the full tests folder (AC2), the bench check on a unit that started the fallback AP (AC3) and the TASK-3010 AC5 rerun (AC4). Not verified: a real unit; the assumption that the Wi-Fi station MAC that WiFi.macAddress() returns in startAPFallback() equals the eFuse MAC used here (the same assumption the existing MAC words rely on) is for the bench check to confirm with the real name.

2026-12-11 otgw-dev, re-bump: beta.604 is taken by the TASK-3405 lane (poc-dev, commit 20b11b5a4, pushes first), so this lane bumps from beta.604 to beta.605; my own unpushed local commit was redone with a soft reset and one bump run, nothing was pushed. Banner-only check on the staged tree: against origin/dev 50a0cdb2a the 60 changed files under src/OTGW-firmware differ only in version lines, except RemoteTelemetryDevice.h which carries exactly the 8 changed lines of the fix (3 comment lines, the cached word, its entry in the word list, the list size 12 to 13, the init line); against my previous commit 70ea01836 only the 604 to 605 lines changed (58 files, 64 insertions, 64 deletions). After poc-dev pushes, this lane gets a banner-only rebase on top and keeps beta.605.

2026-12-11 otgw-dev, rebase onto the TASK-3405 push: origin/dev moved to d5445c021 (poc-dev's beta.604 on 291fd2784, then docs-only commits). The lane was redone on a second worktree at that tip: my four non-banner files (RemoteTelemetryDevice.h, the new test, the word-list guard test, this task file) taken unchanged from the first commit d07792fa2 (identical blobs) and one bump run from beta.604 to beta.605. Banner-only proof on the staged tree: against origin/dev the 60 changed files under src/OTGW-firmware differ in version lines only (61 lines beta.604 to 61 lines beta.605, version.hash 178e48e to d5445c0), except RemoteTelemetryDevice.h with the same 8 lines of the fix as in d07792fa2 (the patch lines compare equal). Binaries: the esp32-combo build 2.0.0-beta.605+d07792f was built before this rebase (src differs from the rebased tree by the TASK-3405 settings-flush commit e4a07dc75 only, which does not touch RemoteTelemetryDevice.h or networkStuff.ino); the full tests folder at -j 1 started on that tree before the rebase and is still running. Both are evidence for the fix, not for the final githash: the build for the alpha post will be a second build from the pushed commit.
<!-- SECTION:NOTES:END -->
