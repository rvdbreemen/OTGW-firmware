---
id: TASK-3384
title: >-
  /update: the wait after the settle countdown shows what it waits for and the
  boot-timeout advice is Try again, not reload
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-10T20:21:23Z'
updated_date: '2026-12-11T08:07:21Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1318000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field report: tester will_85903, 10 Dec 2026 (#beta-testing, follow-up 21:14 local): the in-app update ran twice for the same tester and both times the page stayed on "The new firmware is running. Letting it settle: 1 s", then showed a message; he reloaded the page and the unit came back with firmware beta.584 and an older filesystem (banners with filesystem a16d813 and 46af8c8). Related to TASK-3383 (repair offer after the fact); this task is the prevention side.

Verified in update.html on origin/dev 0acf7eda4: (D1) doSettle() counts 35 s down and then calls waitMain(60000) without a new status text, so the last line ("... 1 s") stays for the whole wait of up to about 69 s, and the cause of a failing poll is never shown although causeOf() exists. (D2) when that wait times out, the message says "within two minutes" for a 60 s wait and its advice is "Wait a minute and reload this page"; the orchestrator state is only in memory, so a reload loses the web-files step for good, while the page's own Try again button resumes correctly from the stopped step with the files still in memory. waitMain also has no 401/403 handling (waitSafeboot has).

Why the wait failed on the tester's unit is NOT determined: the unit answered a fresh page load right after, but the poll in the old page got no 200 with the matching fwversion for 60 s. This task makes the page show the cause and stop giving advice that destroys the recovery; it does not claim to fix the cause.

Scope: web page only (src/OTGW-firmware/webui/update.html and its test). No change to what the device or the safeboot updater does. No SAT, no ADR.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After the settle countdown the step text changes to "Waiting for the unit to answer..." and names the last cause of a failing poll (busy, timeout, net or auth, from causeOf), updated on every poll, instead of staying on "Letting it settle: 1 s"
- [x] #2 The boot-timeout message and its recommendation name the real wait (60 s after the settle, 120 s for the boot wait) and say to press Try again and not to reload, because a reload loses the web files step; Try again resumes from the stopped step with the files already in memory
- [x] #3 waitMain treats HTTP 401 and 403 like waitSafeboot does: a message about the admin password at once, not a silent 60 s wait
- [x] #4 The orchestrator test fails on the old code (text stays at "1 s", the advice says reload, a 401 waits 60 s without a message) and passes on the fix; the existing update-orchestrator, update-github-source and update-manual-unchanged tests stay green; webui tests run one file per node --test call
- [x] #5 Real-path check by the bench-tester on a unit through /update (file chooser) and through the in-app button: the happy path is unchanged and ends with a hash-check match and fs_hash equal to the new githash; evidence in the build ledger
- [x] #6 No change to what the device or the safeboot updater does: the change is the web page update.html and its test only, stated in the final summary
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Priority is high (maintainer coordinator, 10 Dec 21:19): the in-app update is the default path of the public betas, so a flow that strands users on a firmware/filesystem mismatch produces real victims.

Facts (read-only on origin/dev 0acf7eda4): tSettle = 35000 (update.html:419); doSettle() :497-505; waitMain :437-451 (GET /api/v2/device/info with a 4 s timeout, fallback GET /info, every 1.5 s, success only on 200 + JSON + fwversion equal to c.E); boottimeout message and recBoot :422 and :461-463; Try again is shown for every stop except rollback, wrongver and nosb (:955-957) and resumes with go(stage). The settle step is silent by design (update-orchestrator.test.mjs:436 asserts no traffic while the unit settles); only the text after the countdown is missing.

Open: why the 60 s poll failed on the tester's unit. Candidates (inference): a second restart or a busy answer (503/429) of the new firmware, a 401, the network. The bench-tester polls GET /api/v2/device/info once per second from the app boot to +100 s on the next OTA cycle (coordinator relays) and records status and latency per second.

Process: this task file lands through one docs-only commit with TASK-3383; code starts only after the task file is on origin/dev and the coordinator says go. The plan (files, approach, how the red test fails on the old code) is quoted to the coordinator before any code, because update.html is the update path.

Implementation (update.html, logic script updLogic, plus one line in the page script): waitMain(ms, onPoll) reports the cause of every failed device/info poll through causeOf(); doSettle passes onPoll and says 'Waiting for the unit to answer...' the moment the countdown ends, then 'Waiting for the unit to answer: <cause>.' per poll; a 401/403 says 'Waiting for the admin password in your browser...' and gives the next device/info poll a 60 s timeout, as waitSafeboot does. mainUp(r, ms) names the real wait ('within 60 seconds' after the settle, 'within 120 seconds' for the boot wait) and the last answer, and the advice for the boot and settle stops is the new recWait: press Try again, do not reload this page, look for the unit in your router. The cause wording moved into one causeText() that the first read of the unit (page script) and the waits share, strings byte-identical.

Evidence, host tests (node --test, one file per call, worktree wt-ba-3384 at origin/dev 937bef880 plus this change). update-orchestrator.test.mjs on the OLD page (OTGW_UPDATE_HTML=origin/dev copy): 71 tests, 50 pass, 10 fail: engine scenarios settleSilence (last status text stays 'The new firmware is running. Letting it settle: 1 s'), settleBusy and settleAuth (no cause named), bootSilence (message says 'within two minutes'), settleQuietOnHappyPath (no 'Waiting for the unit to answer' line), plus the 5 new mutants (on the old page they fail because their anchor text does not exist yet, so the mutant proof is the next line). On the FIX: 71 tests, 60 pass, 0 fail, 11 skipped (the artifact tests need build/ output, same skip as before this change); the 5 new mutants each turn their scenario red there. happyPath is unchanged and still pins request order, the 35 s settle, zero traffic during the countdown and one request in flight.

Evidence, the other update-* files on the fix, one per call, chrome.exe count 8 before and after each: update-snapshot-retry-3320 8/8 pass, update-preflight-page-3320 3/3, update-github-source 18/18, update-manual-unchanged 5/5, update-github-ui 10/10, update-auto-return 4/4, update-check-github 18/18, update-ask-chip-phone 1/1, update-chip-install-phone 2/2. python evaluate.py --quick: 111 checks, 104 passed, 0 warnings, 0 failed. Diff is ASCII only.

Facts behind the new advice text, checked in code. safeboot opens its own WiFi network '<host>-safeboot' only when it cannot join WiFi within 30 s (safeboot/src/main.cpp:197-209); the page reached the updater over WiFi earlier in this run, and at the settle timeout the main application has already answered once, so that network is not up in these stages. The new text therefore does not mention it. The old recBoot text (join '<host>-safeboot', open http://192.168.4.1/) is unchanged and still used for the fstimeout stop (after the web files are sent); that wording is not verified for that stage and is a follow-up candidate, not part of this task. 192.168.4.1 is the Arduino-ESP32 default soft AP address (documented in docs/guides/WIFI_FIRMWARE_UPDATE.md:47; safeboot/src has no softAPConfig).

Behaviour on the wire: no change for the happy path (asserted by happyPath). Only difference: after a 401 or 403 from device/info the next poll of waitMain waits up to 60 s for the login dialog, the same as waitSafeboot after a 401. Try again resumes from the stopped stage with the files in memory (go(res.stage), pinned by settleSilence: after the unit is back, run(res.stage) ends ok with fs_hash = new githash and exactly one web files upload). Not verified here: a real browser Basic-auth dialog, real device timing, the artifact-based tests (skipped without build/), and AC5 (real path through /update and the in-app button by the bench-tester). Commit uses _VERSION_PRERELEASE beta.590 (origin/dev was beta.589); a restack onto a newer origin/dev needs a rebump.

Bench run 1 on .76 (bench-tester; ledger OTGW-field-data/_builds/2.0.0-beta.594+013fe77.md, evidence OTGW-field-data/bench-76/2026-12-11_594_013fe77/): both 013fe77 images installed and booted through the /update file chooser (version.hash 013fe77, 'Its web files match the firmware', settings deep-equal, no crashlog, bootcount 3 to 5). FINDING: update.html is compiled into the firmware (updateServerHtml.h) and the unit ran 593+6915071, so that run was driven by the OLD page. It proves the images, not the new texts. AC5 stays open and is not ticked. The in-app GitHub flow was not run (594 is not on GitHub Pages).

Evidence, real-page test, no hardware: tests/webui/update-wait-text-3384.test.mjs. Real update.html in headless Chrome, a stub unit that walks the real protocol (safeboot hand-over, firmware upload, device/info, web files, health, hash-check), a local fake Pages origin, page time 10x faster, a MutationObserver records every text of #oneStatus. Fix: 4 of 4 pass (HTTP 503, HTTP 401, dropped connection after the first boot answer, and the happy path). Old page (parent of 013fe7740, via OTGW_UPDATE_HTML): 4 of 4 fail, no waiting text, the line stays on 'Letting it settle: 1 s'. Screenshots of the waiting line and the stop message (synthetic stub): OTGW-field-data/webui-3384-update-wait/fix-wait-*.png and fix-stop-*.png. Not proven: a real unit, the browser's own login dialog, real timing.

Reading of the 1 Hz device/info trace (n=1): 10 x HTTP 503 answered in 59 to 160 ms after the new app was up, never more than 2 in a row; 3 timeouts and 8 connection errors, all while the unit was the updater or rebooting. Consistent with the REST admission rule (ADR-300 item 2, ADR-325), not a page retry problem: waitMain polls again after 1.5 s inside a 60 s budget. It does not explain the field failure of will_85903. The cause split (GET /api/v2/debug/restgate counters) is part of the next bench run.

AC5 plan: 5a (file chooser on a unit that already serves the new page, status line sampled from the driver side every 500 ms, after the rebase and rebuild) stays a pre-push bench AC. 5b (in-app GitHub flow on the first release pair N to N+1 carrying this change) is proposed as a post-publish check in its own follow-up task; waiving it for the push needs Robert's own words, put to him by the coordinator. The Final Summary must say: the functional diff of the commit is webui/update.html and its tests; the other files are the _VERSION_PRERELEASE banner bump.

Waiver AC5 (Robert, DM 1580814347352154134): "A" for "the in-app GitHub button half of AC5 (5b): the same check through the in-app button, first provable on the release pair N to N+1 where N contains this change; option A of DM 1580734532427190394: 5b laten vervallen voor de push, met een vervolgtaak voor de post-publish check (TASK-3399); the file chooser half 5a is not waived and is met by the bench evidence below"

Waiver detail for AC5b, recorded by otgw-docs on the coordinator's order (2026-12-11). Robert's answer 'A' is the text exactly, a reply in his DM channel to the coordinator's DM 1580734532427190394, which named the action: AC5b dropped for the push only, never AC5a, plus a follow-up task for a post-publish check. Text of the waived AC 5b: the same check through the in-app GitHub button, provable only on the first release pair N to N+1 where N contains this change. (On origin/dev the task file still carries one line, AC5, 'Real-path check by the bench-tester on a unit through /update (file chooser) and through the in-app button ...'; the split into 5a and 5b is the one in the plan of otgw-webui, whose note is in his lane and not yet on origin/dev.) Risk that stays: a fault in the GitHub download plus wait combination appears only at the first release pair; it fails visibly with Try again, not silently; AC5a exercises the same waitMain/doSettle code on hardware; stub proofs 18/18 and 10/10 and the page test. Follow-up task: TASK-3399 (post-publish check on the first release pair N to N+1 carrying TASK-3384), created by otgw-webui in his lane (commit 5ac5a97d6, not yet on origin/dev at the time of this note). AC5a is NOT waived and stays open for the bench-tester. No AC ticked by this note.

Bench result for AC5 (bench-tester, ledger OTGW-field-data/_builds/2.0.0-beta.597+22cf77e.md, the two bench lines of 2026-12-11 08:17 and 08:26, evidence OTGW-field-data/bench-76/2026-12-11_597_22cf77e/ and 2026-12-11_597_22cf77e_observer_NoverN/): unit .76 (OT-Direct), driver the unit's own /update page that already carried this fix, both images chosen through the file chooser. Run 1, 594+5ac5a97 to 597+22cf77e: the page walked its steps and ended with 'Done. The unit runs 2.0.0-beta.597+22cf77e with matching web files', /version.hash 5ac5a97 to 22cf77e, settings 169 keys differing 0, no crashlog, no reset in the 60 s after. Run 2, 22cf77e over 22cf77e, with a MutationObserver on #oneStatus: 'Letting it settle: 1 s' stayed 1002.2 ms, then 'Waiting for the unit to answer...' for 78.0 ms, then 'Preparing the web files...' for 34.8 ms, then 'Sending the web files...'; 35 settle values, none twice; ended on 'Done'. The 514 ms sampler of run 1 missed both short texts, which is why criterion 4 needed the observer.

Not covered by a test and seen only through the observer: the step 'Preparing the web files...' (update.html line 526 at 22cf77e1a), so the page has 11 step texts, not 10. Also not run on hardware: the wait text with the unit really down, and the 'Press Try again' path (stub tests only). Run 2 does not discriminate on /version.hash (N over N), so the hash match is shown by run 1 only.

Test follow-up (bundle 2, test only, no firmware change; status and waiver text are otgw-docs' and stay as they are): the happy path of tests/webui/update-wait-text-3384.test.mjs now pins the two texts between the settle countdown and the upload, 'Waiting for the unit to answer...' then 'Preparing the web files...', so the step list of 11 texts is covered. Green 4 of 4 on the real update.html; on a copy of update.html with that say() removed it is 3 pass, 1 fail (the happy path fails on the missing step).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Functional diff of this change: src/OTGW-firmware/webui/update.html and its tests (tests/webui/update-orchestrator.test.mjs, new tests/webui/update-wait-text-3384.test.mjs). Every other file in the commit is the _VERSION_PRERELEASE banner bump. Nothing in what the device or the safeboot updater does changed (AC6).

AC1, AC2, AC3, AC4: unchanged from the earlier ticks. update-wait-text-3384 fails 4 of 4 on the old page (the line stays on 'Letting it settle: 1 s') and passes 4 of 4 on the fix; update-orchestrator 71 of 71, update-github-source, update-manual-unchanged and the other update page tests stay green (145 pass, 0 fail over 11 files on this content, evaluate --quick 105 passed, 0 failed).

AC5 was met in one half and waived in the other. Met: the file chooser path through /update on a unit, by the bench-tester on .76 with a build that carries the fix; run 1 (594+5ac5a97 to 597+22cf77e) ended with matching web files and a version.hash change to the new githash, run 2 (N over N, MutationObserver) showed the wait text 'Waiting for the unit to answer...' on hardware after the '1 s' settle text and before 'Sending the web files...'. Evidence: the two bench lines of 2026-12-11 08:17 and 08:26 in OTGW-field-data/_builds/2.0.0-beta.597+22cf77e.md. Waived: the same check through the in-app GitHub button, which can be proven only on the first release pair N to N+1 where N contains this change. Robert's own words: "A" (DM 1580814347352154134, a reply to the coordinator's DM 1580734532427190394 that named the action: the in-app half dropped for the push only, never the file chooser half, plus a follow-up task). Risk that stays: a fault in the GitHub download plus wait combination would appear only at the first release pair; it fails visibly with Try again, not silently; the file chooser run exercises the same waitMain and doSettle code on hardware. Follow-up: TASK-3399, post-publish check on the first release pair.

Not verified: the wait text on hardware with the unit really down, the 'Press Try again' path on hardware, the browser's own Basic-auth dialog, and a test for the step 'Preparing the web files...'. The waiver line of this task is still in the older 5b wording; otgw-docs rewrites it to the AC 5 form.
<!-- SECTION:FINAL_SUMMARY:END -->
