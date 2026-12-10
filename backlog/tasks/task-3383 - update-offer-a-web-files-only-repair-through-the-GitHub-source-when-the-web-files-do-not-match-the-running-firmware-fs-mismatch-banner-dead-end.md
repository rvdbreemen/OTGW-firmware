---
id: TASK-3383
title: >-
  /update: offer a web-files-only repair through the GitHub source when the web
  files do not match the running firmware (fs-mismatch banner dead end)
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-10T20:10:23Z'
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
- [ ] #1 On a unit whose hash-check reports match=false and whose running version equals the version in the Pages manifest, the GitHub check on the update page offers "Repair web files (<version>)" instead of "There is no newer release"; with match=true and an equal version the text stays "no newer release" (ADR-321 item 4 intact for that case)
- [ ] #2 Install on that offer runs only the web-files step (planFor from='fs': no safeboot handover, no app upload) and ends only when hash-check reports match=true and fs_hash equals the manifest githash; a failure in that step names the cause and offers Try again
- [ ] #3 The main-UI mismatch banner link points to /update#github, so the release check starts on arrival at the update page
- [ ] #4 A host test in the update-github-source / update-orchestrator style fails on the current code (no repair offer) and passes on the fix, plus one browser test that asserts the offer text on the page; webui tests run one file per node --test call
- [ ] #5 ADR-321 item 4 ("only a newer version") is amended for exactly this one case through a Proposed ADR via adr-kit, put to Robert by DM through the coordinator and accepted by him BEFORE any code is written
- [ ] #6 The banner text itself says what to do, in EN and NL (core.fs_mismatch and core.fs_flash_link): the web files of this unit do not match its firmware, open the update page and repair; de and el only if those packs are touched anyway
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Facts (read on origin/dev 173cd206e and origin/gh-pages, no unit access, nothing downloaded): the committed data/version.hash and version.h are the stamp of the previous build, never read a hash out of a tag blob. build.py takes the githash from git rev-parse --short=7 HEAD at build time and writes it to /version.hash and the app, so one build always carries one hash. The Pages images of beta.584 are consistent (fs.bin and app.bin both contain d4c9b7a, no other hash). Pages never held beta.581 (558 from 7 Dec, 584 from 10 Dec 12:42), so the tester's 581 step was manual (flash.zip) or USB.

Inference, not proof: the banner shows a clean a16d813, not "unknown". A filesystem write that starts and fails ends in LittleFS.format() (OTGW-ModUpdateServer-esp32.h _remountAfterFsWrite), which removes /version.hash. So the old image was intact: the filesystem POST was refused before the first write or never reached the unit (tab closed, WiFi drop, 503 busy, error not seen).

NOT DETERMINED, open questions: (1) which path the tester used (GitHub Install button, file chooser, manual forms, ota_flash.py); (2) whether the progress page showed an error at "Sending the web files"; (3) whether the tab was closed before the end; (4) the unit's [OTA] telnet lines and reboot_log (gone after the USB full erase); (5) the bytes inside the 581 flash.zip were not checked. Why "had to reboot first": no code path found that requires a manual reboot; candidates are POST /safeboot itself (a restart) or a 503 from the REST gate or the web TX cap (restAPI.ino), not distinguishable without the unit log. BlueFlame already asked the tester which version he came from, how he updated and whether the device showed a message; the coordinator relays two more questions after his first answer (was the progress page still open at the end, is an admin password set).

Bench (pending): the bench-tester measures on .76 whether the main-UI banner shows in the 35 s gap of ota_flash.py between the app step and the web-files step; the coordinator appends the result.

Process: docs-only commit of this task file through a coordinator slot, then no code until AC5 is accepted by Robert (coordinator, 10 Dec 21:04).
<!-- SECTION:NOTES:END -->
