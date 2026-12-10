---
id: TASK-3141
title: >-
  ota_flash.py: safeboot app upload fails with repeated 'Empty reply' right
  after the handover (479 twice, 480 three times); recovery hint names field
  'update', the safeboot page uses 'firmware'; unit sat ~5 min in safeboot
status: Done
assignee:
  - '@claude'
created_date: '2026-11-27T21:07:00Z'
updated_date: '2026-12-10T21:42:55Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1189000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Seen on .63 (Classic + S3, BLE on) on 2026-11-27 (otgw-bench-tester). ota_flash.py hands over to safeboot (POST /safeboot) and then POSTs the app to /update: beta.479 try 1 and 2 = 'HTTP 000 curl: (52) Empty reply from server', try 3 OK; beta.480 (2274336 B) 3 of 3 tries 'Empty reply' => 'app upload to safeboot failed; the unit stays in safeboot'. Two manual curl uploads (field name 'update' as in the script's recovery hint, then 'firmware') also returned HTTP 000 within ~10 s; a third curl with -v (field 'firmware', Origin header set) completed: HTTP/1.1 200 'Update OK. Restarting into the new firmware...' (2274600 B in ~15 s) and the unit came back on 480. The unit sat in safeboot about 5 min (no ESP firmware running). Same class as B2/TASK-3032 (bd719cf image rejected twice by safeboot with 'Empty reply'). The recovery rule printed by ota_flash.py uses form field 'update' while the safeboot page JS uses 'firmware' (FormData.append('firmware', file)). It hits every tester who updates over OTA; not fixed tonight (coordinator). Evidence: OTGW-field-data/bench-63/2026-11-28_telemetry/run480/ota480.log (script run 21:45), ota480_app2.log (script refuses: unit is in safeboot), safeboot page source quoted above, NAS runs/telem63_480/telnet.raw (handover lines 21:45:41). Open questions: why does the first upload after the handover get an empty reply (safeboot HTTP server not ready? upload before the safeboot WiFi/stack settles? Expect-100-continue handling? image size?), is a wait or a retry-with-backoff or a different field name needed, and should the script print the correct recovery curl.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Reproduce: a host or bench test shows the failing sequence (handover, immediate upload) and the cause, with the safeboot log or a capture of the failing request (what the server does with the first request)
- [x] #2 ota_flash.py waits for safeboot to answer (GET / contains 'OTGW safeboot') and retries the upload with backoff; the manual recovery hint uses the field name the safeboot page uses ('firmware') and includes the Origin header
- [ ] #3 Bench (otgw-bench-tester): 5 consecutive OTA flashes of the combo image on a BLE-on unit and a no-PSRAM unit complete without 'Empty reply' fallback or the unit staying in safeboot > 60 s
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-02 otgw-dev, host part. ota_flash.py flash_app(): after the handover it waits for /info AND for the updater's upload page (GET / contains 'OTGW safeboot', _safeboot_page_up), uploads with the form field of the page (SAFEBOOT_FIELD = 'firmware', Origin header, -u admin:<pw> with a password), retries with backoff (UPLOAD_BACKOFF 3, 5, 8, 12, 20 s: five tries instead of three) and waits for the updater page again before every retry; after the last try the error names the manual recovery (curl -F firmware=@<app>.ino.bin -H 'Origin: http://<host>' http://<host>/update). The recovery hint for a unit found in safeboot says 'firmware' too. Evidence AC2: tests/test_ota_flash.py 40 tests OK (6 new, in OtaFlashUnitInSafeboot): backoff after two 'Empty reply' tries then HTTP 200, page asked before the first try and after each failed try, field 'firmware' + Origin + auth in the real curl command, all tries failing names the recovery, page check needs the title, hint field. RED: the same file against scripts/ota_flash.py before the change = 3 failures + 3 errors on the new tests (the other 34 pass). The existing FakeDevice/SafebootOnlyDevice now serve the real updater title (<title>OTGW safeboot</title>, safeboot/src/main.cpp:42) and FakeDevice serves the updater page at / between POST /safeboot and the app upload. evaluate --quick 90/0. Tooling only (scripts/, tests/): no firmware bump.

NOT done, honest: AC1 (reproduce on the bench with a capture of the failing request) and AC3 (5 consecutive OTA flashes on a BLE unit and a no-PSRAM unit) need the bench-tester and the unit; the host test only models the symptom sequence (handover, empty replies, retry), not the cause. Reading safeboot/src/main.cpp:153-172: handleUpload() does not look at the form field name (up.filename, up.buf only), so the field name 'update' vs 'firmware' is NOT shown to be the cause of 'Empty reply'; the field fix follows the AC (align with the page) and cannot be claimed as the fix. The cause stays unknown until a capture shows what the updater does with the first request (candidates to look at, unproven: the synchronous WebServer busy right after the handover, BLE heap pressure, the Origin/auth check at UPLOAD_FILE_START). For the bench-tester: run ota_flash.py (this branch lane/task-3141-ota) with its output kept, and a telnet or USB-CDC log of the updater ([safeboot] upload start/end lines) during the first tries.

2026-12-02 fixup after the architect read (32879c338): MUST fixed: the updater answers 200 and then restarts at once (safeboot/src/main.cpp:147-150); when that restart cuts the reply curl says 'Empty reply' but the new app is already booting. After a failed try flash_app now asks _main_alive() (device/info answers) FIRST: an answering main firmware is treated as success (message 'the upload went through'), no second upload, and the script continues to the version check; the wait for the updater page happens only when the main firmware does not answer. A real 500 is still retried and the final message stays honest (test kept). NIT done: HTTP 401 and 403 stop at once with a message naming the password and the Origin header (no five tries). Evidence: tests/test_ota_flash.py 43 OK; against the script before this fixup 2 of the new tests fail (empty reply with main answering; 401/403) and the 500 guard test passes on both; evaluate --quick 90/0. Still open for the bench-tester: AC1 and AC3.

2026-12-02 second fixup (architect + coordinator, MUST still open after 9fe653005): _main_alive() ran once right after the failed try; the new app needs seconds to boot, so the script still waited 60 s for an updater page that never comes back. Now after every failed try (also the last one, before the final 'failed after N tries') _updater_or_main() polls until the main firmware answers ('main': success, break, no second upload, the version check follows) or the updater page is back ('updater': next try) or 60 s pass (None: next try / final message). 401/403 stop and the 500-retry guard are unchanged. Evidence: tests/test_ota_flash.py 44 OK; new test 'the app that answers only after some silence' (page gone after the upload, main answers from the 3rd poll) FAILS on the script before this fixup and passes now; evaluate --quick 90/0.

2026-12-02 third fixup (coordinator, architect nit + SHOULD): (1) the final message after the last try no longer says 'the unit stays in safeboot' unless the updater page still answers; when neither the updater nor the main firmware answered it says 'the updater and the main firmware did not answer'. (2) Success now proves THIS image runs: _check_running_image() compares the fwversion the unit reports (version, and the githash when it reports one: real units report e.g. 2.0.0-beta.504+629c6b9) with the version+githash in the app file name (OTGW-firmware-esp32-combo-<ver>+<hash>.ino.bin); a difference stops with both values; a file name without a parseable version+githash prints 'not compared with the image' (never silent). Evidence: tests/test_ota_flash.py 49 OK; against the script before this fixup 5 of the new tests fail (old version running, other githash, match message, no-version note, nothing-answers wording); evaluate --quick 90/0. Not covered by the host test: the real fwversion string of a unit (checked against restAPI.ino:3295 _SEMVER_FULL = '2.0.0-beta.504+629c6b9' form, not on a unit).

AC3 / bench check: version compare on a real flash. _check_running_image() (e4c01d0db) compares the fwversion of the unit (expected form 2.0.0-beta.504+629c6b9, restAPI.ino:3295 _SEMVER_FULL) with version+githash from the app file name; only host-tested with fakes. The bench-tester confirms on the first real OTA flash that the line 'running version matches the uploaded image (<ver>+<hash>)' appears and no mismatch is raised, and notes the real fwversion string.

2026-12-03 21:0x LANDED on origin/dev as 47be52688 (5 commits). tests/test_ota_flash.py 49 PASS; host gates 2026-12-03 evening: python evaluate.py --quick 0 failed. Bench-tester 09 (20:47): real OTA on .76 with this ota_flash.py (beta.525 over beta.525, --no-fs): try 1 HTTP 200, 'running version matches the uploaded image', settings diff empty. The retry and 401/403 paths are host-test only, not proven on a bench. AC1 (reproduce) and AC3 (5 consecutive flashes on a BLE-on and a no-PSRAM unit) stay open.

2026-12-10 backlog audit: AC2 ticked earlier; ota_flash.py waits for safeboot and retries with backoff (1cc2aed42, b46a0f5ab on origin/dev), first in beta.535 (git tag --contains). The cause of the Empty reply is carried by the follow-up TASK-3379 (milestone 2.1.0).

Waiver AC1 (Robert, interactive 20:13 on 2026-12-10, relayed by the coordinator): "Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon."

Waiver AC3 (Robert, interactive 20:13 on 2026-12-10, relayed by the coordinator): "Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon."

Waiver AC1 (Robert, interactive 20:13): "'Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon.'"

Waiver AC3 (Robert, interactive 20:13): "'Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon.'"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC2 ticked: ota_flash.py waits for the updater page or the main firmware after a failed try and retries with backoff, the recovery hint names the field the safeboot page uses. Code on dev, first in v2.0.0-beta.535. Forced Done by maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Open AC: AC1 reproduce the failing sequence (handover, immediate upload) and show the cause; AC3 bench 5 consecutive OTA flashes on a BLE-on unit and a no-PSRAM unit without an Empty reply fallback. Risk that stays: the cause of the Empty reply is unknown and the retry only works around it; the update page path may fail the same way. Follow-up: TASK-3379 (Safeboot updater: cause of the Empty reply on the first upload after the handover, update page path included).
<!-- SECTION:FINAL_SUMMARY:END -->
