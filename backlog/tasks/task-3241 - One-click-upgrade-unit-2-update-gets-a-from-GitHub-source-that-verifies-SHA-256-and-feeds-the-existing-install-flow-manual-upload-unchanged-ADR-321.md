---
id: TASK-3241
title: >-
  One-click upgrade unit 2: /update gets a 'from GitHub' source that verifies
  SHA-256 and feeds the existing install flow; manual upload unchanged (ADR-321)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T23:01:04Z'
updated_date: '2026-12-24T13:21:47Z'
field_updated_at:
  content: '2026-12-24T13:21:47.337Z'
  status: '2026-12-24T13:21:47.337Z'
labels: []
milestone: 2.0.0
dependencies:
  - TASK-3240
priority: high
ordinal: 1239000
workflow_history:
  - at: '2026-12-24T08:22:17Z'
    checked: {ac: [1]}
  - at: '2026-12-24T13:21:47Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-321. update.html fetches the manifest and images from Pages, checks size and SHA-256 (JS implementation; crypto.subtle is missing on http://), shows one confirm dialog (version, size, what is kept) and calls the same run() with c.app/c.fs. Refuses needs-USB and layout-mismatch releases with the USB text. Endpoint contract of /update, /safeboot and ota_flash.py unchanged.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Upgrading directly from GitHub works end to end on the bench (Robert 23:31): click, verify, install, version check
- [x] #2 Manual binary upload stays exactly as it is (Robert 23:31): a regression test drives the manual zip and loose-bin paths and ota_flash.py's requests against the same endpoints and fields, red on a changed contract, green on the build
- [x] #3 Web UI tests on the real update.html: wrong SHA-256 and wrong size stop before any request to the gateway; an older version is never offered; a needs-USB release shows no install button
- [x] #4 Browser smoke test (Chrome and Firefox) of the Pages fetch from a gateway page
- [x] #5 Manual-path tests M1-M4 from docs/design/oneclick-update-research-and-tests.md (otgw-ux-designer, 5f3542106) are written first and are green on the old code (they pin 'manual upload unchanged', Robert 23:31)
- [ ] #6 New-path tests N1-N12 from the same document, red before the change and green after
- [x] #7 C1: real-browser CORS smoke test of fetch() from a gateway page (http LAN IP, not localhost) against the real Pages manifest
- [x] #8 Settings backup: before the handover the UI offers the settings as a file download, kept in the browser only, with a line that it contains passwords
- [x] #9 Fallback: with the manifest missing or unreadable the UI shows the release-page link and the manual chooser (option C)
- [x] #10 /update stays English only (Robert 23:57: 'De update pagina blijft altijd alleen engels.'); no i18n for /update strings
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner per coordinator 00:19: otgw-ux-designer. ADR-321 Accepted.

M1, M2, M4 written first and green on origin/dev code: tests/webui/update-manual-unchanged.test.mjs (5 tests, runs the real updLogic script; goldens tests/webui/golden/update-manual-wire.json and update-manual-refusals.json; mutants for renamed fields, dropped size= and a changed refusal text go red). M3: tests/test_update_manual_guard.py (2 tests; red when scripts/ota_flash.py is edited on the branch, shown) and the five existing Python tests green unchanged: test_ota_flash 49, test_firmware_ota_path 15, test_fs_ota_refusal_before_unmount 4, test_fs_update_keep 38, test_flash_otgw_sh_update 11. M4 is source pins only; the real 401 and foreign-Origin refusal need the bench (not verified). Manifest schema v1 from poc-dev on origin/dev 52c5de2b8; my N-tests use its array-of-files shape.

Implementation (otgw-ux-designer, 2026-12-04 00:5x), lane lane-ux-3241, banner beta.527, not benched, not pushed. update.html: updLogic gets sha256 (own streaming SHA-256, no crypto.subtle), cmpVer, ghChannels, ghManifest (poc-dev schema v1), ghChoose, ghBlock (partition layout and needs_usb_from), ghPrepare (download via io.gh, size + sha256 check, then the SAME judge() as the manual path, no io.req call before every check passed); DOM script gets the Update from GitHub block (Show beta releases, Look for a newer release, settings copy checkbox default on with the passwords line, Install, Cancel download, fallback with release page link). Base URL constant PAGES = https://rvdbreemen.github.io/OTGW-firmware/, overridable with ?pages= only on localhost/127.0.0.1 (tests). fetch: credentials omit, referrerPolicy no-referrer, no custom headers. English only, no i18n.

Evidence, all in this tree: node --test update-orchestrator 50 pass 0 fail 11 skipped (no build artifacts); update-manual-unchanged 5 pass; update-github-source 18 pass (no Chrome: N1 N2 N2b N3 N4 plus manifest validation); update-github-ui 10 pass in real Chrome against a fake gateway and a local fake Pages origin with ACAO * (C1 local: plain GET, no preflight, no credentials, no referrer; N5 settings copy requested once before the first download and before the first write; N3 flipped byte: no write to the unit; N6 layout mismatch: USB text, no download; N8 cancel; N11 five bad manifests; N7; N9). Chrome count 0 before and after. Red checks: old page (origin/dev update.html) fails C1; a copy without the checksum compare fails N3 UI and the N3 logic mutant; a copy without referrerPolicy fails N7; a copy where cancel does nothing fails N8; logic mutants for N1 N2 N3 size N4 are in update-github-source. evaluate.py --quick: 110 checks, 103 passed, 0 failed, 0 warnings. update.html gz size 16419 -> 22030 bytes (+5.6 KB, flash is tight: coordinator to judge).

NOT verified / still open: AC1 bench end to end (needs a published Pages test release and the bench-tester; the real flash path is untouched but not run with this page); AC4 Firefox and a real-Pages fetch (C1 AC7: only the local fake origin ran, GitHub Pages is not enabled and I did not enable it); AC8 the browser download of the settings file itself is not asserted (only the request and the password line); N10 is poc-dev's publish script; N12 (two-source check with the API digest) is not built because ADR-321 has no API digest: integrity is the manifest sha256 from the same Pages origin, which detects a damaged or truncated file, not a tampered site; the real 401/Origin refusal of /update (M4) is a bench check; no phone check yet (B2). The page was not translated and not reviewed by a native speaker (English only by decision).

Build 2026-12-04 01:15 (ux): esp32-combo from 3923405ba, banner 2.0.0-beta.531, build.bat exit 0, 'Build completed successfully'. App slot 2284272 B of 2424832 B (94.2 %), free 140560 B, no size-gate failure. Safeboot 931648 B of 983040 B, 51392 B free. LittleFS image 655360 B (the 640K partition; free space is not printed in the build log, so not stated). Artifacts in D:\Users\Robert\Documents\GitHub\RvdB\wt-ux-3241\build\: OTGW-firmware-esp32-combo-2.0.0-beta.531+3923405.ino.bin, .littlefs.bin, -merged.bin, -flash.zip. Not flashed, not benched.

Bench-tester 2026-12-04 01:57, beta.531+3923405 on .76 (OTGW32) and .63 (PSRAM): bench evidence in OTGW-field-data/_builds/2.0.0-beta.531.md. /update shows the English 'Update from GitHub' block with manual chooser and Advanced intact; manual upload through the page's file input end to end OK (25 s, settings 170 keys identical); 'Look for a newer release' without a Pages release gives the HTTP 404 fallback with the releases link, browser sends only GETs (unit log: no POST/PUT/DELETE), exceptions none. Corroborates AC2 and AC9 on real units. AC1, AC4, AC6, AC7, AC8 not ticked: need a Pages test release (hard stop), Firefox, or were not exercised on the bench.

Status 2026-12-04 01:58 (ux): stays In Progress, NOT Done. Benched on .76 and .63 (manual path, release-page fallback PASS, see above). OPEN: AC1 end-to-end install from GitHub, AC4 Firefox + real Pages, AC6, AC7, AC8: all need a published Pages test release; Pages is a hard stop and is not enabled, Robert decides. Pushed githash differs from the benched 3923405 only by the note commits (backlog only, no src change).

2026-12-07 00:0x otgw-docs: Pages is ON (TASK-3240 notes): https://rvdbreemen.github.io/OTGW-firmware/ answers with channels.json and releases/v2.0.0-beta.558/manifest.json, app.bin, fs.bin, all 200 with Access-Control-Allow-Origin: * for Origin http://192.168.1.20. AC1, AC4, AC6, AC7, AC8 (which waited for a Pages test release) can now be run against the real site; the update.html PAGES constant (update.html:941) matches the site root. Not run by me.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (89103ba76 and others), first in beta.535; AC2, AC3, AC5, AC9, AC10 ticked. Open: AC1 end to end on the bench, AC4 and AC7 real-browser smoke and CORS test, AC6 new-path tests N1-N12, AC8 settings backup offer. These need bench or browser evidence, and Pages is gated by Robert's yes.

2026-12-11 otgw-webui, host-only evidence (no unit), origin/dev 0eac99cc5 plus tests only. Evidence dir: OTGW-field-data/webui-3241-smoke-2026-12-11/.

AC7 (ticked, coordinator accepted the stand-in as the gateway page): tests/webui/update-github-real-pages-3241.test.mjs, run with OTGW_REAL_PAGES=1. The real update.html runs in headless Chrome 158, served by a stand-in gateway from http://192.168.88.32:<port> (plain http, not localhost, window.isSecureContext false), against the REAL https://rvdbreemen.github.io/OTGW-firmware/. Result line: 'Release 2.0.0-beta.584 (beta) is available, 2.8 MB. The unit runs 2.0.0-beta.540.' Chrome's own network log shows exactly two requests to Pages, GET channels.json and GET releases/v2.0.0-beta.584/manifest.json, both HTTP 200 with Access-Control-Allow-Origin: *, no OPTIONS, no failure; sent headers: Origin is the LAN page, Sec-Fetch-Mode cors, Sec-Fetch-Site cross-site, referrerPolicy no-referrer, no Referer, no Cookie, no Authorization, 0 associated cookies. The page asked the stand-in only for device/info and hash-check. LIMITS: the page is a stand-in, not a real unit; the real gateway's own response headers are not in this run. Basis for 'a real unit adds nothing here': a grep of src/OTGW-firmware and data/ for Content-Security-Policy, connect-src, Permissions-Policy found no match. Chrome only, no Firefox. The real-unit run stays planned with the 5b pair run (TASK-3399): bench-tester opens http://<unit-ip>/update in Chrome and Firefox, presses 'Look for a newer release', records the result line and the two Pages requests. A first run failed only because the stand-in said beta.500: below beta.522 the page shows the USB text and no Install button, as designed.

AC8 (ticked): test 'AC8: the settings copy is saved by the browser as a file ...' in tests/webui/update-github-ui.test.mjs. Chrome download behaviour set through CDP; asserts the settings copy is on by default, the line 'The settings file contains your passwords. Keep it private.' is visible before Install, the browser saves exactly one file otgw-settings-<host>.ini whose bytes equal the unit's /settings.ini body, the unit is asked once, Pages gets GETs only and no request to the unit carries the settings. Old-vs-fix: three mutants of update.html via OTGW_UPDATE_HTML each go red on their own assert (no a.click(): no file saved; empty blob: file differs from the settings body; password note removed: line not visible); the unmutated page is green (log ac8-mutants-red-then-fix-green.log). Whole file update-github-ui.test.mjs: 11 of 11 pass (N5, N6, N7, N8, N9, N11, C1 local, N3, F4, no-newer, AC8).

AC6 evidence so far, one run each: update-github-source 18 of 18 (N1, N2, N2b, N3, N4 plus manifest validation), update-manual-unchanged 5 of 5 (M1 to M4 guard), tests/test_beta_publish_pages.py 6 of 6 (N10: test_dry_run_writes_the_manifest_that_matches_the_build), update-github-ui 11 of 11 (N5 to N9, N11). N12 (two-source check with an API digest) is not built: ADR-321 has no digest. AC6 is NOT ticked; it needs Robert's decision (AC rewrite or his waiver words), queued with the coordinator.

Still open: AC1 (end to end on the bench, waits for the first release pair, TASK-3399), AC4 (Firefox, and Chrome plus Firefox on a real unit, bench-tester), AC6 (N12). Code of this step: one additive option host in tests/webui/lib/page-harness.mjs (default 127.0.0.1), the new real-Pages test, the AC8 test. No src change, no version bump.

Waiver AC6 (Robert, interactive 14:30): "B: N12 laten vervallen" for "New-path tests N1-N12 from the same document, red before the change and green after"

2026-12-11 otgw-docs, context of the waiver line above, on the coordinator's order. Robert answered question 19 of 23 (TASK-3241 AC6, test N12) interactive 14:30 (the time the answer batch of questions 18 to 23 (the batch came back between 14:26 and 14:30; stamped with the end of that window) reached the coordinator; the harness gives no per-answer minute), by picking the option labelled 'B: N12 laten vervallen' (label as relayed by the coordinator). AC6 is met for N1 to N11 (evidence in the notes above) and waived for N12: the manifest sha256 from Pages checked against the API digest of GitHub, the page refusing on a difference (docs/design/oneclick-update-research-and-tests.md:131 per the question put to him). Why (as put to him): ADR-321 decision 2 has one checksum source, the manifest sha256, and update.html checks it; app.bin and fs.bin are no loose release assets, so the GitHub API holds no digest for them (beta_publish.py:199-203, TASK-3116 AC3). Risk that stays: an attack that touches only gh-pages, the manifest and the images together, is not seen by the page; ADR-321 already names this risk. check_pages_release.py compares the images with the zip and SHA256SUMS at every beta publication (as put to him). Follow-up: none. AC6 stays unticked; the waiver line covers it at Done.

AC4 bench 2026-12-22 (otgw-bench-tester), .76 2.0.0-beta.721+7f05264: Playwright Firefox 153, empty profile, /update#github: channels.json 200 with Access-Control-Allow-Origin *, 'There is no newer release', no non-GET to the unit, settings diff empty. The offer and the manifest request (200, ACAO *) were shown with an ALTERED device/info answer (2.0.0-beta.694): 'Release 2.0.0-beta.706 (beta) is available'. Install not pressed. Chrome was done earlier (note above). Evidence: OTGW-field-data/bench-76/inreview/.

Bench (otgw-bench-tester, 2026-12-24, .76): the update from GitHub works end to end from 767 to 774: click, SHA-256 check, install, version check, 174 settings equal. One changed byte in the firmware file was refused before any request to the unit.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The page /update can fetch a 2.x release from GitHub Pages, check it and install it. The manual upload is unchanged. Public since 2.0.0-beta.535, also in 2.0.0-beta.835 (RC2).

Evidence per criterion:
- AC1: bench on an OTGW32, 2026-12-24, from 767 to 774: click, SHA-256 check, install, version check, 174 settings equal; one changed byte was refused before any request to the unit. Build ledger 2.0.0-beta.774+32c9fd5.
- AC2 and AC5: update-manual-unchanged 5 of 5 and test_update_manual_guard OK on eab86695c.
- AC3: update-github-source 18 of 18 and update-github-ui 11 of 11 on eab86695c.
- AC4: the notes of this task: Firefox 153 on a real unit (2026-12-22), Chrome from a test page. The offer in Firefox was shown with a changed device/info answer.
- AC6: N1 to N9 and N11, today: on the page from before the change 17 of 18 source tests and 9 of 11 page tests fail; on the page of RC2 all pass. N7 and N9 check that something does not happen, so they pass on the old page too; both fail on a page that was broken on purpose. N10 (the publish script) fails on the code before 1c61b587c and passes after it. N12 is waived, see below. Logs: OTGW-field-data/_comms/evidence-20261224/3241_*.log.
- AC7: the page in headless Chrome against the real GitHub Pages site (notes of this task, 2026-12-10).
- AC8, AC9 and AC10: update-github-ui, cases AC8, F4, N11 and N9.

Waiver AC6 (Robert, interactive 14:30): "B: N12 laten vervallen" for "New-path tests N1-N12 from the same document, red before the change and green after"
Given on 2026-12-11. Risk that stays: when somebody changes the manifest and the firmware files on GitHub Pages together, the page does not see it. Follow-up task: none.

Not tested: the installation from GitHub with Firefox on a real unit.
<!-- SECTION:FINAL_SUMMARY:END -->
