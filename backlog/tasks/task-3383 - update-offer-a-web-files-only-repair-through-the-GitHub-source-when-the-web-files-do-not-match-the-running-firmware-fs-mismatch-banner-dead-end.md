---
id: TASK-3383
title: >-
  /update: offer a web-files-only repair through the GitHub source when the web
  files do not match the running firmware (fs-mismatch banner dead end)
status: In Progress
assignee:
  - '@otgw-webui'
created_date: '2026-12-10T20:10:23Z'
updated_date: '2026-12-11T14:17:22Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1317000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field report: tester will_85903, 10 Dec 2026 (#beta-testing, 20:53 local). After an update the web UI showed the yellow banner "firmware and filesystem do not belong together (firmware d4c9b7a, filesystem a16d813)". The tester finished with a USB flash and a full erase, then restored the old settings.ini.

What the two hashes are (code, read on origin/dev): d4c9b7a is the build hash of public beta.584 (app), a16d813 is the build hash of public beta.581 (filesystem; release asset names ...beta.581+a16d813-..., published 2026-12-10 07:41Z). The banner is decided in v2.js checkFsMismatch() from GET /api/v2/filesystem/hash-check (restAPI.ino sendFilesystemHashCheck: compiled-in _VERSION_GITHASH against the first line of LittleFS /version.hash).

The gap this task closes: the /update orchestrator installs the app first (safeboot handover, upload, boot, 35 s settle) and the web files second (update.html run()). When the second step does not reach the unit, the unit stays at firmware new / filesystem old. The one-click GitHub path then offers no repair: ghChoose() offers only a strictly newer version, so ghCheck prints "There is no newer release" although the manifest holds exactly the missing web files. planFor() already has the web-files-only branch (from='fs') but the GitHub source never reaches it. Repair today needs the manual file chooser and a hand download. The banner link also goes to plain /update (no #github), and its text does not say what to do.

Scope: web UI only (update.html, v2.js, nl/en packs). No firmware change. No code before AC5 is decided.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On a unit whose hash-check reports match=false and whose running version and githash equal the version and githash of the newest release of its channel in the Pages manifest (githash compared as a prefix, 7 against 7 to 40 characters, ADR-341 Decision 1), the GitHub check on the update page offers "Repair web files (<version>)" instead of "There is no newer release"; a build with the same version and another githash gets no offer; with match=true and an equal version the text stays "no newer release" (ADR-321 item 4 intact for that case)
- [ ] #2 Install on that offer runs only the web-files step (planFor from='fs': no safeboot handover, no app upload) and ends only when hash-check reports match=true and fs_hash equals the manifest githash; a failure in that step names the cause and offers Try again
- [ ] #3 The main-UI mismatch banner link points to /update#github, so the release check starts on arrival at the update page
- [ ] #4 A host test in the update-github-source / update-orchestrator style fails on the current code (no repair offer) and passes on the fix, plus one browser test that asserts the offer text on the page; webui tests run one file per node --test call
- [ ] #5 ADR-321 item 4 ("only a newer version") is amended for exactly this one case through a Proposed ADR via adr-kit, put to Robert by DM through the coordinator and accepted by him BEFORE any code is written
- [ ] #6 The banner text itself says what to do, in EN and NL (core.fs_mismatch and core.fs_flash_link): the web files of this unit do not match its firmware, open the update page and repair; de and el only if those packs are touched anyway
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
ADR-341 is Accepted (Robert, question 20: 'A: ja, onder voorwaarden'), AC1 reads version and githash, so AC5 is met. Lane wt-ba-3383 on origin/dev 178e48ea2. Web UI only, no firmware change. Facts read in the lane: update.html planFor() already has the web-files-only branch (from fs), run() with from fs never touches c.app, the GitHub box already has the confirm block (ghAsk: settings copy checkbox + Install button) and ghSaveSettings (GET settings.ini as a download) before ghPrepare.
Unit 1 (host, no Chrome): new tests/webui/update-repair-3383.test.mjs against the real updLogic script, red first on the current page (no repair functions): ghRepairPick (newest allowed channel entry with the running version, else null; never a newer, never an older one), ghRepairFits (fsMatch strictly false, same version, githash prefix compare 7 against 7 to 40, ghBlock empty), ghPrepare(..., 'fs') downloads only fs.bin, checks size, SHA-256, classify kind fs and the build hash inside the image, returns r with E=version+hash and no app; planFor gives from fs; run(from fs) on the fake unit does no safeboot handover and no app upload, and ends ok only when hash-check says match true with fs_hash equal to the manifest hash (mutants: skip the hash compare, offer on equal githash prefix of 6, offer with match true). Then the functions in updLogic.
Unit 2 (browser, one file per call): tests/webui/update-repair-ui-3383.test.mjs in the update-github-ui style (fake Pages origin + fake gateway): match false + same version + same githash shows 'Repair web files (<version>)' in the result and on the button; another githash, match true, newer release, older release: no repair (text 'no newer release' or the normal update); Install: settings.ini copy first, only fs.bin downloaded, first change to the unit is POST /update (filesystem), no POST /safeboot, no app.bin request; the confirm/backup block shows before any write. Then ghCheck/ghInstall/go() changes in update.html (r.app may be null) and the preflight note.
Unit 3 (banner): v2.js banner link to update#github, core.fs_mismatch and core.fs_flash_link say what to do in EN (v2.js I18N_EN) and NL (i18n/nl.json); de and el left alone (AC6 allows it), keys stay in every pack. Browser test: banner shown on match false, link ends with update#github, text names the update page, NL pack too.
Gates: bump per functional commit (update.html and v2.js are under src/OTGW-firmware), neighbour page files one per call under the chrome lock (update-* files, a11y-structure, i18n-lang, i18n-no-hardcoded, contrast-tokens), evaluate --quick, screenshots with synthetic data (repair offer, banner). Not evidenced by me: a real unit; the bench (deliberately old filesystem, one click repair, match true, settings survive) is the bench-tester's via the coordinator. Build slot and bench request after the gates.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Facts (read on origin/dev 173cd206e and origin/gh-pages, no unit access, nothing downloaded): the committed data/version.hash and version.h are the stamp of the previous build, never read a hash out of a tag blob. build.py takes the githash from git rev-parse --short=7 HEAD at build time and writes it to /version.hash and the app, so one build always carries one hash. The Pages images of beta.584 are consistent (fs.bin and app.bin both contain d4c9b7a, no other hash). Pages never held beta.581 (558 from 7 Dec, 584 from 10 Dec 12:42), so the tester's 581 step was manual (flash.zip) or USB.

Inference, not proof: the banner shows a clean a16d813, not "unknown". A filesystem write that starts and fails ends in LittleFS.format() (OTGW-ModUpdateServer-esp32.h _remountAfterFsWrite), which removes /version.hash. So the old image was intact: the filesystem POST was refused before the first write or never reached the unit (tab closed, WiFi drop, 503 busy, error not seen).

NOT DETERMINED, open questions: (1) which path the tester used (GitHub Install button, file chooser, manual forms, ota_flash.py); (2) whether the progress page showed an error at "Sending the web files"; (3) whether the tab was closed before the end; (4) the unit's [OTA] telnet lines and reboot_log (gone after the USB full erase); (5) the bytes inside the 581 flash.zip were not checked. Why "had to reboot first": no code path found that requires a manual reboot; candidates are POST /safeboot itself (a restart) or a 503 from the REST gate or the web TX cap (restAPI.ino), not distinguishable without the unit log. BlueFlame already asked the tester which version he came from, how he updated and whether the device showed a message; the coordinator relays two more questions after his first answer (was the progress page still open at the end, is an admin password set).

Bench (pending): the bench-tester measures on .76 whether the main-UI banner shows in the 35 s gap of ota_flash.py between the app step and the web-files step; the coordinator appends the result.

Process: docs-only commit of this task file through a coordinator slot, then no code until AC5 is accepted by Robert (coordinator, 10 Dec 21:04).

Tester follow-up (will_85903, 10 Dec 20:14 UTC = 21:14 local, verbatim): "1 - From 574 to 581. 2 - first used the update page with .ino and .littlefs that gave an error. after that i used the in app update button that did updated but left the system 'hanging' at step 3 where it says: The new firmware is running. Letting it settle: stops at 1 sec. After that I reloaded the page when i received a message for that. it restarted and came with the above message. I just updated to 581 again (being at 581) with the in app update button. resulted in the same problem." His second banner: firmware d4c9b7a (beta.584 app), filesystem 46af8c8 (public beta.574 build; release assets are named ...beta.574+46af8c8-..., published 7 Dec 10:11Z). The first banner had filesystem a16d813 (public beta.581 build).

Settle and in-app facts (read-only on origin/dev 0acf7eda4, update.html): the settle step is a fixed 35 s countdown without traffic (:497-505); after the countdown waitMain(60000) polls GET /api/v2/device/info then GET /info every 1.5 s and needs fwversion equal to the expected build (:437-451). The text stays on "... 1 s" during that wait (no status text after the countdown). On a timeout the message says "within two minutes" and advises "Wait a minute and reload this page" (:422, :461-463). The orchestrator state is only in memory: a reload loses the web files step, while the Try again button (shown for this stop, :955-957) would resume it with the files in memory. After the reload the GitHub path offers nothing (ghChoose needs a strictly newer version). Prevention side is TASK-3384 (priority high); this task is the repair side.

In-app label (facts): Pages held only beta.584 at that time (gh-pages: 558 from 7 Dec, 584 from 10 Dec 12:42; never 574 or 581); the page names the release it installs ("Release 2.0.0-beta.584 (beta) is available", button "Install 2.0.0-beta.584"). The in-app flow writes only the manifest's own fs.bin (584: d4c9b7a) and never an older one, so 46af8c8 was already on the unit. Inference: the second in-app run needs an app older than 584 on the unit (ghChoose offers only a strictly newer version), which fits his USB flash with full erase from an image of beta.574 in between: unit = app 574 + fs 574, then the in-app update took the app to 584 and the settle wait ran into the timeout. The same chain explains the first banner (a16d813 = a beta.581 filesystem that was on the unit from his manual attempt, which "gave an error" at an unknown step). Twice the same failure on the same unit and browser means it is reproducible for him.

Still NOT determined: why the poll in the settle wait got no matching answer for 60 s while a fresh page load right after worked (candidates, all inference: a second restart or a busy 503/429 answer of the new firmware, an auth 401, the network); at which step the manual attempt with the .ino and .littlefs files gave its error; which USB image he used. The bench-tester polls GET /api/v2/device/info once per second from the app boot to +100 s on the next OTA cycle (coordinator relays) and records status and latency per second; the ota_flash 35 s gap measurement on .76 stays as noted above.

AC5 (architect, 2026-12-11): ADR-341 written via adr-kit from otgw-webui's draft, status Proposed, amends ADR-321 item 4 for the repair case only. Two points added to the draft: the githash match is a prefix compare (firmware hash 7 chars, manifest hash 7 to 40, scripts/release_manifest.py:74), and the item 8 settings download runs before the web-files write (item 8 says 'before the handover', a repair has none). Evidence: the Pages manifest of beta.584 has githash d4c9b7a, the reporter's firmware hash, so the reporter's unit met every condition. Robert's DM goes through the coordinator (packet 09); AC1 is sharpened to 'version and githash' by otgw-docs only after his yes. No code before his yes.

AC5 (architect, 2026-12-11): ADR-341 Verification now also pins the item 8 order: on the repair path the confirm dialog and the settings download come before the fs phase (red when the repair goes straight to from 'fs'). The layout fit of the reporter's unit is labelled as inferred.

2026-12-11 otgw-docs, on the coordinator's order. Robert answered question 20 of 23 (ADR-341, 'Repair web files' on /update) interactive 14:30 (the time the answer batch of questions 18 to 23 (the batch came back between 14:26 and 14:30; stamped with the end of that window) reached the coordinator; the harness gives no per-answer minute), by picking the option labelled 'A: ja, onder voorwaarden' (label as relayed by the coordinator). His yes covers exactly the case in the question: the hash check says match false and the unit runs exactly the build (version and githash) that Pages names as newest of its channel; Install then writes only the web files, with the same confirmation and settings download. The condition: the architect sharpens AC1 to version and githash before any code. This note records his yes; whether it also counts as the acceptance of ADR-341 required by AC5 is for the architect and the adr-kit gates, not decided here. Nothing ticked.

2026-12-11 otgw-docs, on the coordinator's order: two follow-up tasks from otgw-webui's findings. TASK-3418: hardware one-click proof of Repair web files on the first published Pages release that contains the code (post-publish check like TASK-3399, milestone 2.0.0, medium, needs otgw-bench-tester). TASK-3419: Repair web files on a hostname page and on units without the safeboot updater, GitHub box in repair-only mode (update.html blockOne() at :853-856 hides the whole intake for those cases; milestone 2.1.0 unless Robert says otherwise, low, label needs-maintainer-ok). Neither changes an AC of this task.

2026-12-11 progress (otgw-webui). Open-source check: nothing to adopt, the logic is a few lines on top of the page's own ghChoose/ghBlock/planFor/run (no library fits an ADR-specific offer rule). Host unit: tests/webui/update-repair-3383.test.mjs, 17 tests, red 13 of 13 on origin/dev's update.html (OTGW_UPDATE_HTML copy), green 17 of 17 on the fix; 4 mutants (match=false check, githash prefix compare, firmware download, build-hash check, fs_hash compare) each go red alone. New in updLogic: ghRepairPick, ghRepairFits, ghPrepare(..., 'fs'). Normalised as the advisor asked: G is 7 characters, E is exactly what the unit reports (a 40 character manifest githash still ends ok). DOM: ghCheck offers 'Repair web files (<version>)' with the web-files size only, ghInstall downloads only fs.bin, go() tolerates a missing app. Banner: v2.js link to update#github, EN and NL text say what to do; de and el untouched (same keys). Decisions with the coordinator: the hostname page keeps the open-by-IP link and now keeps #github (TASK-3419 holds the repair-only mode), bench route (a) local proxy plus fake Pages origin, written as _bench_tools/tb3383_repair/repair_bench_proxy.mjs and self-tested against a fake upstream (modes match, other-hash, pad40, down; fixed upstream; /pic and absolute-URI refused); (b) is TASK-3418.
<!-- SECTION:NOTES:END -->
