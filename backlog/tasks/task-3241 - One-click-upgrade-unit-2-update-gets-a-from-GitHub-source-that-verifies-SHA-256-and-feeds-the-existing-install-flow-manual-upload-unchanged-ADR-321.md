---
id: TASK-3241
title: >-
  One-click upgrade unit 2: /update gets a 'from GitHub' source that verifies
  SHA-256 and feeds the existing install flow; manual upload unchanged (ADR-321)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-03T23:01:04Z'
updated_date: '2026-12-10T19:34:26Z'
labels: []
milestone: 2.0.0
dependencies:
  - TASK-3240
priority: high
ordinal: 1239000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-321. update.html fetches the manifest and images from Pages, checks size and SHA-256 (JS implementation; crypto.subtle is missing on http://), shows one confirm dialog (version, size, what is kept) and calls the same run() with c.app/c.fs. Refuses needs-USB and layout-mismatch releases with the USB text. Endpoint contract of /update, /safeboot and ota_flash.py unchanged.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Upgrading directly from GitHub works end to end on the bench (Robert 23:31): click, verify, install, version check
- [x] #2 Manual binary upload stays exactly as it is (Robert 23:31): a regression test drives the manual zip and loose-bin paths and ota_flash.py's requests against the same endpoints and fields, red on a changed contract, green on the build
- [x] #3 Web UI tests on the real update.html: wrong SHA-256 and wrong size stop before any request to the gateway; an older version is never offered; a needs-USB release shows no install button
- [ ] #4 Browser smoke test (Chrome and Firefox) of the Pages fetch from a gateway page
- [x] #5 Manual-path tests M1-M4 from docs/design/oneclick-update-research-and-tests.md (otgw-ux-designer, 5f3542106) are written first and are green on the old code (they pin 'manual upload unchanged', Robert 23:31)
- [ ] #6 New-path tests N1-N12 from the same document, red before the change and green after
- [ ] #7 C1: real-browser CORS smoke test of fetch() from a gateway page (http LAN IP, not localhost) against the real Pages manifest
- [ ] #8 Settings backup: before the handover the UI offers the settings as a file download, kept in the browser only, with a line that it contains passwords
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
<!-- SECTION:NOTES:END -->
