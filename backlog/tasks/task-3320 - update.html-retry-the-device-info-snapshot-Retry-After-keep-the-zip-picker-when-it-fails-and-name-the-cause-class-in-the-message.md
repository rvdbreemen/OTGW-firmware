---
id: TASK-3320
title: >-
  update.html: retry the device/info snapshot (Retry-After), keep the zip picker
  when it fails, and name the cause class in the message
status: In Progress
assignee:
  - '@otgw-webui'
created_date: '2026-12-07T13:18:30Z'
updated_date: '2026-12-09T05:19:06Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1287000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
gruijter (#alpha-testing msgs 1579486050127188009 and 1579486107090034709, 2026-12-07, unit on beta.566, update to 577): 'update to 577 fails, I cannot select a new firmware file'. Screenshot: OTGW-field-data/_comms/gruijter_2026-12-07/update577_image.png (Flash utility: 'The unit did not answer. Reload this page. The manual forms below still work.' and 'Could not read the unit, so the one-action update is off.'; only the two manual .ino.bin / .littlefs.bin pickers left, their buttons grey until a file is chosen). Investigation by otgw-webui, code of beta.566 = commit 723d35498. FACT (code read): webui/update.html:815-825 preflight() calls U.snapshot(io) (:356), which does ONE GET /api/v2/device/info with an 8 s timeout and no retry (jget :350, io.req XHR); snapshot is not ok unless the answer is HTTP 200 with a JSON object holding device.fwversion (string); then blockOne() (:802-805) does show('oneIntake', false), and #oneIntake (:110) holds the whole 'Update from GitHub' box and the release-zip picker (#oneFiles), so the zip picker is gone, not grey. A timeout, a network error, a 503, a 401 and a non-JSON body all give the same two messages (jget :351-353 maps everything except 200 to null). The manual forms (:151-165) want loose <name>.ino.bin and <name>.littlefs.bin, not the zip; their buttons are disabled until a file is chosen (initUploadForm :1112-1121). The device side has three 503 paths: webConnCapExceeded (restAPI.ino:3059), the ADR-300 admission rule (restAPI.ino:3064-3075) and 'low heap' in sendDeviceInfoV2 (restAPI.ino:3484-3487); the page is served by the main app (FSexplorer.ino:307), so device/info is expected to exist. The GitHub/Pages check (ADR-321) is not involved: it only runs after a click. INFER (no log of the tester): the failing read was most likely a 503 or timeout while the web UI was open in a second tab, or a tight heap. Not reproduced on a unit. FIX (scope): (1) snapshot retries device/info a few times with a pause and honours Retry-After / the body retry_after; (2) when it still fails, the zip picker and GitHub box stay usable with a visible warning, so the user can still try; (3) the message names the cause class found (busy / timeout / 401 / not JSON) instead of one text. No change to the flash path itself (planFor, run, the manual forms).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host or headless test reproduces the failure with a mocked 503 and a mocked timeout on /api/v2/device/info: red on the current update.html (zip picker hidden, one fixed message), green on the fix
- [x] #2 The snapshot tries device/info up to 3 times with a pause, honouring Retry-After (header or body retry_after); the test shows a 503 followed by a 200 ends with the one-action update available
- [x] #3 When every try fails the release-zip picker and the GitHub box stay visible with a warning, and the message names the cause class (busy, timeout, 401, not JSON) instead of always the same text
- [x] #4 The flash path is unchanged: git diff shows no change to planFor, run, or the manual forms
- [x] #5 Synthetic screenshots before and after (320 px and desktop)
- [x] #6 Bench run by the bench-tester on a unit: /update loads, one-action update still available on a healthy unit; evaluate --quick green; prerelease bump
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 14:31 otgw-webui, field evidence (coordinator relay): gruijter, #alpha-testing msg 1579489836463689810, quoted: 'after power cycle I opened the browser. It showed 566. After a while I could see "normal" update screen. Updating to 577 seems to work from zip. gui shows 577.'

FACT (his words): after a power cycle the /update page first did not show the normal one-action screen, it did so 'after a while', and the update from the release zip then worked and the web UI reports 577. INFER, not proven: the unit was short of memory or busy right after the earlier state (503 low heap on sat/status was seen on the same unit), and waiting, which is what a retry would do, made the device/info read succeed. No log of that moment exists, so the cause class (503 busy, low heap, timeout) is still unknown. No acceptance criterion changes; this supports AC2 and AC3 (retry, and a message that names the cause class).

2026-12-07 20:5x otgw-webui, implementation (lane lane/ba-3320 from origin/dev d77d69792, beta.579, nothing pushed, nothing built, no unit touched). Change in src/OTGW-firmware/webui/update.html only: req keeps the Retry-After header; jget keeps body text, Retry-After and failure kind; snapshot reads device/info up to 3 times (readInfo), pause = Retry-After header seconds, else retry_after in the JSON body, else 2 s, at most 10 s; a 401/403 is not retried; failure carries cause (busy 503/429, auth 401/403, timeout, net, notjson, http) and status; preflight no longer calls blockOne (which hid the intake): it writes 'Could not read the unit: <cause>. Tried 3 times.' and a warning note, the GitHub box and the file picker stay visible, Update stays off.

AC1/AC2 evidence: tests/webui/update-snapshot-retry-3320.test.mjs (real updLogic script, scripted unit, virtual clock): RED 6 of 8 on origin/dev update.html (commit 562b4b49f), GREEN 8 of 8 on the fix; covers 503 then 200 ends ok with 2 reads, Retry-After 5 gives a 5000 ms pause, body retry_after 3 gives 3000 ms, three timeouts give 3 reads and cause timeout, cause classes busy/auth/notjson/http/net, 401 read once, healthy unit read once without a pause. AC3 evidence: tests/webui/update-preflight-page-3320.test.mjs in real Chrome against a fake gateway (503 always: intake, GitHub box and file picker visible, message names busy HTTP 503, Update off, 3 reads, 0 page exceptions, at 320 and 1280 px; 503 then 200: normal 'runs 2.0.0-beta.566' line, no warning): RED 3 of 3 on the old page (OTGW_UPDATE_HTML), GREEN 3 of 3 on the fix. Not covered: a real XHR with a real Retry-After header (the page test sends the delay in the body because the harness answers /api/ itself), the real unit.

AC4: git diff -U0 origin/dev -- update.html hunks only at req (733), jget (352), snapshot/readInfo (356-377), the export list (691) and preflight (824); planFor, run and the manual forms are untouched. Existing tests, one file per run, green: update-orchestrator 50, update-manual-unchanged 5, update-github-ui 10, update-github-source 18, update-check-github 18, update-auto-return 4; python: test_update_page_back_link, test_webui_pages 16, test_firmware_ota_path 15, test_partition_mirrors 8, test_fs_update_keep (unittest 38 OK; pytest shows a capture error on it, a harness quirk). AC5: synthetic screenshots before (picker gone, 'The unit did not answer. Reload this page.') and after (cause named, GitHub box and picker visible) at 320 and 1280 px, plus the recovered case: OTGW-field-data/ux-3320-2026-12-07/{before,after}-update-busy-{320,1280}.png and after-update-recovered-1280.png (viewed 320 before and after). AC6 still open: evaluate --quick green (Passed 104, Warnings 0, Failed 0) and the bump (beta.578 to beta.579) are done; the bench run of the bench-tester (one unit: /update loads, one-action update still available) needs a build slot and a bench slot from the coordinator.

2026-12-07 22:4x STAND (slowdown, no push, no build). Lane wt-ba-3320, branch lane/ba-3320, local commits 562b4b49f (red test) + cccc48e4e (fix + own bump beta.579, rebased on origin/dev b33b8f5a4), NOT pushed. Build done 20:49: esp32-combo SUCCESS 00:11:02, 2.0.0-beta.579+cccc48e, artefacts in wt-ba-3320/build/ (zip 6962562 B). AC1-AC5 ticked with evidence (see earlier notes); AC6 OPEN: bench-tester run on one unit (A1 /update loads, no 'Could not read the unit', GitHub box and picker visible; A2 same-build zip chosen: 'only web files' line, Update active, not pressed; A3 optional 503/retry after a reboot) combined with the TASK-3284 GPS/409 checks, requested from otgw-bench-tester 20:5x. Resume: coordinator sends 'start' on Wednesday. Before resuming: git fetch, check origin/dev for a higher _VERSION_PRERELEASE (a rebase that changes the githash needs a new build or an explicit coordinator OK); push only with the coordinator's slot AFTER the bench OK; then scripts/discord-post-build.sh with -m naming beta.578 and beta.579; then finish the lane.

AC6 bench (bench-tester, 2026-12-09 06:17, .76 healthy, build 2.0.0-beta.579+cccc48e, identity md5 d3d8cb42b3bcd04b571690ca31b84c5e = file md5, ledger OTGW-field-data/_builds/2.0.0-beta.579+cccc48e.md): A1 /update shows 'Unit marvin-otgw32 (192.168.88.76) runs 2.0.0-beta.579+cccc48e. Its web files match the firmware.', no 'Could not read the unit', GitHub box and picker visible, 320 px and desktop. A2 same-build zip: 'This unit already runs ... with matching web files. Press Update to send the web files again anyway.' Update enabled, not pressed (wording differs from the brief 'Only the web files will be installed'). A3 after /ReBoot: refused ~11 s, normal line 16 s, no 503-busy text (only .63 has the starved heap). Evidence: OTGW-field-data/bench-76/2026-12-09_579_webui/ (A1_*, A2_*, A3_*). evaluate --quick and bump rest on webui's note, not re-run by me.

2026-12-09 AC6 bench (otgw-bench-tester, .76, 2.0.0-beta.579+cccc48e, md5 verified, evidence OTGW-field-data/bench-76/2026-12-09_579_webui/ and _builds/2.0.0-beta.579+cccc48e.md): A1 ok at 320 px and desktop; A2 the same-build line reads 'This unit already runs 2.0.0-beta.579+cccc48e with matching web files. Press Update to send the web files again anyway.' (existing planFor text, untouched by this task; my request wording was imprecise), Update active, not pressed; A3 after a reboot the unit refused for 11 s, the page was normal after 16 s, no 503 text (healthy unit; the 503 path is covered by the page tests only, not on a device).
<!-- SECTION:NOTES:END -->
