---
id: TASK-3335
title: >-
  Web UI header identity chips stay at three dots when device/info is busy at
  page load: any successful device/info fills them, a retry timer after a failed
  start, a readable fallback instead of endless dots
status: Done
assignee:
  - '@claude'
created_date: '2026-12-09T22:05:52Z'
updated_date: '2026-12-11T14:47:02Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1299000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (via the coordinator, 2026-12-09, screenshot, unit not yet named): both header chips (hostname and version, IP and Wi-Fi) show only dots. The chips start as three dots in v2.html and are filled once, 1200 ms after start, from device/info (v2.js setTimeout 1200 -> withDeviceInfo -> fillHeaderIdentity). fetchWithRetry gives up after 3 tries (0, 400, 800 ms); a busy unit (ADR-300 admission, 503) then leaves the chips empty until a page reload, and even a later device/info that succeeds (asked by another part of the page) does not fill them, because only that one startup callback does. Same symptom class as TASK-3333 (503 on page load); the cause of Robert's own screenshot is not established (both chips at dots also means no health poll had succeeded, or the tab was hidden at load).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red first: against the data dir of HEAD 359f580ac (no change), the new test file fails 5 of 5; a page whose device/info answers 503 on the first three tries and 200 afterwards keeps the three dots in the hostname chip (scenario A), and so does a page whose device/info never succeeds; commands and numbers in the task notes
- [x] #2 Scenario A: the hostname chip shows the name and the version and the IP chip shows the IP within 20 s of load, without a page reload, and the retry stops (no further device/info call) once they are filled
- [x] #3 Any successful device/info fills the header chips, also when another part of the page asked for it and the retry timer is paused
- [x] #4 Device/info never succeeds: after the first failed start the hostname chip shows location.hostname and 'v<U+2014>' (never a version number) and the IP chip shows the IPv4 address when location.hostname is one, else a dash; no endless three dots
- [x] #5 No request storm: waits of 4, 8, 16, 32 s then 60 s, one device/info in flight at a time, no retry call while the tab is hidden, the retry call goes through the page's REST queue (none reaches the device while the queue is full, in flight never above the limit), the timer stops once the chips are filled; the test counts the calls in a fixed window and asserts the bound
- [x] #6 Neighbour webui tests and python evaluate.py --quick stay green; screenshots before and after with synthetic data in OTGW-field-data/ux-3335-2026-12-09
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
RED (2026-12-09 23:3x, lane wt-ba-otd): git archive HEAD src/OTGW-firmware/data into a scratch dir, then OTGW_DATA_DIR=<dir> node --test tests/webui/header-chips-device-info-late.test.mjs: 5 tests, 0 pass, 5 fail. Test 1 (503 x3 then 200): 'the chips fill from the retry (got {host:…,net:<U+2014>}, answers 503,503,503)'. Test 2 (never OK): 'hostname chip is a fallback, not the dots: {host:…,net:<U+2014>}'. Tests 3-5 fail at their precondition 'the start failed and showed the fallback' (the old code has none). Scratch harness run on the old v2.js before the fix: after the failed start a LATER successful device/info (4th call, asked by another part of the page) also left the hostname chip at three dots for 46.5 s, because only the one startup callback filled the chips.

GREEN after the change (v2.js, one new block before fillHeaderIdentity, a hook in withDeviceInfo, the startup call): node --test tests/webui/header-chips-device-info-late.test.mjs gives tests 5, pass 5, fail 0 (23 s, 42 s, 6 s, 23 s, 39 s). Chrome root processes of this run: none left. Call numbers with the fix (harness, device/info never OK, maybePromptSimulation silenced via otgw-sim-prompted): start 3 tries at +0 s; retry rounds at +5.2 s, +14.5 s and +31.7 s (3 tries each, traced by caller name with a patched copy); next due about +65 s; at most 12 device/info calls in the 36 s test window; max 1 device/info in flight (fetch wrapper counter).

MUTANTS (copies of the fixed v2.js in scratch data dirs, one test each via --test-name-pattern): no withDeviceInfo hook -> test 3 red (chips stay '127.0.0.1 · v<U+2014>'); hdrRetryArm returns at once -> tests 1 and 4 red; no hidden-tab guard -> test 4 red ('no device/info call while the tab is hidden'); hdrFilled never set -> test 1 red ('no device/info call after the chips are filled'). A mutant without a 'REST queue is full' guard stayed GREEN, so that guard was removed: the page's REST queue already holds the retry call until a slot is free (ADR-184/ADR-300) and withDeviceInfo keeps it to one call. Test 5 is therefore an invariant test (no call reaches the device while the queue is full, in flight never above the limit), not a guard test.

NOT VERIFIED: any real unit; the cause of the screenshot Robert sent is not established (both chips at three dots also means /health had not answered either, because a successful health poll turns the IP chip into a dash with bars, or that the tab was hidden at load); a real background tab; the IP chip when the page is opened by a .local name shows a dash, as before; initPicTabGate and the other device/info consumers still read null after a failed start (unchanged, not part of this task); the 60 s step repeats for as long as the chips are unfilled and the tab is visible. Same symptom class as TASK-3333 (503 on page load), different function.

NEIGHBOURS (one file per node --test call, 2026-12-09 23:4x-23:55): graph-panels 7/7, pic-flash-status 14/14, remote-telemetry-optin 16/16, update-check-github 18/18, otd-status-503-retry-3333 2/2, otd-remote-override-panel 5/5, sim-modal-states 5/5, location-dialog-3227 20/20, health-chain-one-in-flight 2/2, otd-board-hints-3121 4/4, otd-hidden-in-pic-mode 2/2. python evaluate.py --quick: passed 104, warnings 0, failed 0 (run twice, before and after the prerelease bump to beta.584). SCREENSHOTS (synthetic data, harness, 1100 px, dark): OTGW-field-data/ux-3335-2026-12-09/before-503x3-then-200.png and before-never-ok.png (hostname chip three dots), after-503x3-then-200.png (otgw-bench.local, v2.0.0-beta.580, 192.168.88.63) and after-never-ok-fallback.png (127.0.0.1 · v<U+2014>, 127.0.0.1). The lane keeps TASK-3333, TASK-3334 and TASK-3335 as three commits for one build.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Shipped on origin/dev as c1a20db91 (stack 178e48ea2, beta.599 to 603), benched as part of build 2.0.0-beta.602+1a955d8 on unit .76 (ledger OTGW-field-data/_builds/2.0.0-beta.602+1a955d8.md, bench-tester line of 2026-12-11).
AC1 (red first): against the data dir of HEAD 359f580ac the new tests/webui/header-chips-device-info-late.test.mjs fails 5 of 5 (device/info answering 503 three times then 200 keeps the three dots in the hostname chip; so does a device/info that never succeeds). Screenshots before-503x3-then-200 and before-never-ok in OTGW-field-data/ux-3335-2026-12-09/.
AC2: 5 of 5 pass on the fix; scenario A fills the hostname chip with name and version and the IP chip with the IP within 20 s without a reload, and the retry stops once filled. Hardware (.76 real page): chips filled 3.07 s after navigation after a reboot, device/info HTTP 200 at 2.82 s, no dots after the fill.
AC3: any successful device/info fills the chips, also when another part of the page asked for it (mutant without the withDeviceInfo hook goes red on test 3).
AC4: device/info never succeeds: hostname chip shows location.hostname and 'v' with a dash, the IP chip the IPv4 address, no endless dots. Hardware: every device/info answered 503 inside the page for 26.4 s, chips showed '<ip> - v-' and the address, 0 samples with dots after 3 s; when one call was let through at 26.4 s the chips filled 5.6 s later without a reload.
AC5: waits 4, 8, 16, 32, then 60 s, one device/info in flight, no call while the tab is hidden, the retry goes through the REST queue, the timer stops when the chips are filled: host test counts calls (at most 12 device/info calls in the 36 s window, max 1 in flight); mutants without the hidden-tab guard or without hdrFilled go red. A mutant without a 'queue is full' guard stayed green, so that guard was removed: the page's REST queue already holds the call (ADR-184, ADR-300) and test 5 is an invariant test. Hardware saw the 4 s and 8 s steps (retry bursts of 3 calls, 9 blocked calls, max in flight 1).
AC6: neighbours one file per call: graph-panels 7/7, pic-flash-status 14/14, remote-telemetry-optin 16/16, update-check-github 18/18, otd-status-503-retry-3333 2/2, otd-remote-override-panel 5/5, sim-modal-states 5/5, location-dialog-3227 20/20, health-chain-one-in-flight 2/2, otd-board-hints-3121 4/4, otd-hidden-in-pic-mode 2/2; python evaluate.py --quick 104 passed, 0 failed (before and after the bump), 105 passed, 0 failed on the pushed stack; pushed stack 32 page files, 0 fail, 0 skipped. Screenshots after-503x3-then-200 and after-never-ok-fallback in OTGW-field-data/ux-3335-2026-12-09/.
NOT verified: the 16, 32 and 60 s timer steps, the hidden-tab pause, the full REST queue wait and never-two-in-flight on hardware (the synthetic 503 answers instantly): those stay with the host tests. The cause of the screenshot Robert sent is not established (both chips at three dots can also mean /health had not answered, or a hidden tab). The IP chip on a .local name shows a dash as before; initPicTabGate and the other device/info consumers still read null after a failed start (unchanged, not part of this task). The 60 s step repeats for as long as the chips are unfilled and the tab is visible.
<!-- SECTION:FINAL_SUMMARY:END -->
