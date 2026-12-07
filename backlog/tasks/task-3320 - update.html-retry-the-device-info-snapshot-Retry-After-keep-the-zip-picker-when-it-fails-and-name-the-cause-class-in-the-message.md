---
id: TASK-3320
title: >-
  update.html: retry the device/info snapshot (Retry-After), keep the zip picker
  when it fails, and name the cause class in the message
status: To Do
assignee: []
created_date: '2026-12-07T13:18:30Z'
updated_date: '2026-12-07T13:31:40Z'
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
- [ ] #1 A host or headless test reproduces the failure with a mocked 503 and a mocked timeout on /api/v2/device/info: red on the current update.html (zip picker hidden, one fixed message), green on the fix
- [ ] #2 The snapshot tries device/info up to 3 times with a pause, honouring Retry-After (header or body retry_after); the test shows a 503 followed by a 200 ends with the one-action update available
- [ ] #3 When every try fails the release-zip picker and the GitHub box stay visible with a warning, and the message names the cause class (busy, timeout, 401, not JSON) instead of always the same text
- [ ] #4 The flash path is unchanged: git diff shows no change to planFor, run, or the manual forms
- [ ] #5 Synthetic screenshots before and after (320 px and desktop)
- [ ] #6 Bench run by the bench-tester on a unit: /update loads, one-action update still available on a healthy unit; evaluate --quick green; prerelease bump
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 14:31 otgw-webui, field evidence (coordinator relay): gruijter, #alpha-testing msg 1579489836463689810, quoted: 'after power cycle I opened the browser. It showed 566. After a while I could see "normal" update screen. Updating to 577 seems to work from zip. gui shows 577.'

FACT (his words): after a power cycle the /update page first did not show the normal one-action screen, it did so 'after a while', and the update from the release zip then worked and the web UI reports 577. INFER, not proven: the unit was short of memory or busy right after the earlier state (503 low heap on sat/status was seen on the same unit), and waiting, which is what a retry would do, made the device/info read succeed. No log of that moment exists, so the cause class (503 busy, low heap, timeout) is still unknown. No acceptance criterion changes; this supports AC2 and AC3 (retry, and a message that names the cause class).
<!-- SECTION:NOTES:END -->
