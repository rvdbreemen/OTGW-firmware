---
id: TASK-3419
title: >-
  Repair web files on a hostname page and on units without the safeboot updater:
  show the GitHub box in repair-only mode
status: To Do
assignee: []
created_date: '2026-12-11T14:07:55Z'
updated_date: '2026-12-11T14:35:23Z'
labels:
  - webui
  - needs-maintainer-ok
milestone: 2.1.0
dependencies:
  - TASK-3383
priority: low
ordinal: 1353000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3383, found by otgw-webui and put to the backlog by the coordinator on 2026-12-11; milestone 2.1.0 unless Robert says otherwise (label needs-maintainer-ok). Facts on origin/dev 9f3b9fe32, src/OTGW-firmware/webui/update.html opened this session: blockOne() (:853-856) hides the whole intake (show('oneIntake', false), the GitHub box and the file picker) and adds a warning note. preflight() calls it for four cases: a partition layout that does not fit (:901), a unit that takes a firmware image directly (:903), a unit that cannot update its firmware over WiFi (!s.sb, :904) and a page opened by a name that is not an IPv4 address (:909). The Repair web files offer of TASK-3383 lives in the GitHub box, so in the cases :904 and :909 no repair can be offered even when the unit meets every condition of ADR-341 Decision 1. The repair uses no safeboot handover and no firmware upload (ADR-341 Decision 2), so the reasons for blocking the full update may not apply to it; that is NOT verified, and it is the first thing the hardware check below shows. Whether ADR-321 or ADR-341 needs a short amendment for the repair-only mode is for the architect to say before code. Scope: web UI only. The cases :901 and :903 stay as they are.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red first: a host test in the update-github-source / update-orchestrator style fails on the current code and passes on the fix: for a unit with match=false that meets the four conditions of ADR-341 Decision 1, preflight() with a hostname that is not an IPv4 address (:909) and preflight() with s.sb false (:904) leave the GitHub box visible; today blockOne() hides it, so no repair offer can appear
- [ ] #2 In both cases the GitHub box works in repair-only mode: the only offer possible is 'Repair web files (<version>)'; a newer release is not offered and no firmware step runs (planFor from 'fs' only); the existing note about the hostname or about USB firmware updates stays on the page
- [ ] #3 The one-action firmware update stays off in both cases: a test asserts that the start button for a firmware update stays disabled and that the page offers no install of a newer release; the cases :901 and :903 are unchanged
- [ ] #4 One browser test asserts the repair offer text on a hostname page; webui tests run one file per node --test call; the new texts exist in EN and NL (de and el only if those packs are touched anyway)
- [ ] #5 Hardware check by otgw-bench-tester on a unit with a deliberately old filesystem: the update page opened by its .local name offers the repair, Install ends with match=true and fs_hash equal to the manifest githash; the same on a unit without the safeboot updater where one exists on the bench (if none exists, the Final Summary says so). If the web-files step cannot run by hostname, the finding is written in the task and the scope of AC2 is decided again before code
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Architect plan note (otgw-architect, 2026-12-11, answer to the question in the description; read on origin/dev 50a0cdb2a; code reading only, nothing run on hardware). Answer: no ADR amendment is needed for repair-only mode on a hostname page (:909): ADR-341 covers it by not excluding it. The !s.sb case (:904) cannot be reached by a unit that meets ADR-341 Decision 1, so the recommendation is to drop it from the scope. That scope cut is Robert's call (label needs-maintainer-ok); the coordinator carries the question to him. The AC text is not changed by the architect: docs rewords it after his decision.

Hostname (:909), why no amendment: ADR-321 holds no hostname or IP rule (its only http note, :98-99, is that crypto.subtle is missing on plain http, which is the same for a .local name and an IP); ADR-191 has none either (grep for hostname, mDNS, .local, IP address: no hit). The IPv4 gate is a rule of the page itself, and its stated reason is the safeboot updater: 'The updater can only be reached by IP address' (update.html:909), 'the updater has no network name' (:906); grep -rli mdns over safeboot/ finds nothing. The repair path never reaches the updater: ADR-341 Decision 2 allows only the web-files step, no handover and no firmware upload; doFs posts relative to the page's own address, '/update?cmd=100' (update.html:536), and OTGW-ModUpdateServer-esp32.h:118 says 'The filesystem image goes over WiFi in every case (POST /update?cmd=100 here)'; doVerify polls /api/v2/health (:562) and /api/v2/filesystem/hash-check (:566), also relative. The four conditions of ADR-341 Decision 1 say nothing about the page's address, so the hostname case lies inside ADR-341's text; ADR-341 does not name it. update.html is built into the firmware (scripts/webui_pages.py:208, served from flash at OTGW-ModUpdateServer-esp32.h:514), not loaded from LittleFS, so a unit with mismatched web files still serves the page that matches its firmware.

!s.sb (:904), why unreachable for a repair candidate: without safeboot partitionLayoutFor() returns 'legacy' (OTGW-ModUpdateServer-esp32.h:133-134); hasSafeboot() also reads the app descriptor (:104-108), so an erased factory partition counts as no safeboot. partition_layout_expected is always 'safeboot3' (:147, :150). Both fields are reported since ba0857b62 (ADR-298), an ancestor of v2.0.0-beta.584. preflight() tests the layout first (update.html:900-901), before appOta (:903) and !s.sb (:904), so :904 fires only when layoutWant is empty, that is on firmware older than ba0857b62. ADR-341 Decision 1 requires the unit to run the newest Pages release, which reports both fields, and its condition 4 requires the release to fit the unit under the item 4 layout rule: 'legacy' does not fit 'safeboot3'. So the AC1 premise 'match=false, meets the four conditions, s.sb false' is an empty set, and so is AC5's 'unit without the safeboot updater'. Making :904 reachable would mean dropping condition 4 for the repair, which needs a new superseding ADR, and condition 4 guards a real risk: the legacy table has another LittleFS partition size than safeboot3 (640K). Not proposed.

Implementation pointers: the IPv4 and safeboot gate sits in three places: the blockOne call at update.html:909; start in planFor() at :416 ('ok && s.sb && !s.appOta && isIPv4(host)'); and refreshStart() at :920-922, which calls hostReachable() at :771. Removing only the blockOne call leaves Install disabled, so the fix splits the gate on plan.from === 'fs': a plan with from 'fs' may start on a hostname page, every other plan keeps the gate. beforeFs and afterFs save and restore the Dallas labels in browser storage (:967); both run on the same page, so the storage origin is the same by hostname or by IP. The settings download of ADR-341 Decision 4 (ADR-321 item 8) was not found in update.html on 50a0cdb2a (grep for v2/settings), so its address was not checked; a relative URL keeps it on the page's origin like the other calls.

AC wording conflict, for docs after Robert's decision (not changed here): AC3 says the start button for a firmware update stays disabled; if the repair reuses #oneStart, that same button must be enabled for the repair, so AC3 contradicts AC2. Suggested AC3: 'On a hostname page no plan whose from is other than fs can start, and no newer release is offered for install; the cases :901, :903 and :904 are unchanged.' With the scope cut, AC1, AC2 and AC5 lose their :904 parts.

Not verified: anything on hardware. The restart after the web-files write by .local name (mDNS comes back, the browser resolves the name again, doVerify waits up to 120 s) is shown first by the AC5 bench run opened by the .local name; if it fails there, AC5 already says the scope of AC2 is decided again before code.

Correction to the architect plan note above (otgw-architect, 2026-12-11, read on origin/dev 55160b269). (1) The ADR-341 Decision 4 settings download does exist, as settings.ini, not /api/v2/settings (reported by otgw-webui, lines verified): ghSaveSettings() (update.html:1083) fetches PAGE_BASE + 'settings.ini' (:1084), PAGE_BASE is the page's own path (:766), and ghInstall() (:1095) calls it at :1101 behind the checkbox ghBackup (:125, on by default, ADR-321 item 8). It is relative to the page's origin, so it works the same by hostname or by IP. That the repair goes through ghInstall() is otgw-webui's statement: update.html on 55160b269 has no repair code yet (grep for repair: no hit). (2) The implementation pointer 'removing only the blockOne call leaves Install disabled' is right for the file path only: #oneStart (:996) is gated by refreshStart(). The GitHub path is not: ghInstall() checks only p.block (:1117) and then calls go(plan.from) (:1120) without p.start or hostReachable(). On that path the hidden #oneIntake (it holds #ghBox, :117-118) is the only IPv4 gate today. So removing the blockOne call at :909 alone would let a newer release start the full update, safeboot handover included, on a hostname page. The fix must check in ghInstall() that a plan with from other than fs does not start on a hostname page; that is the intent of AC3.
<!-- SECTION:NOTES:END -->
