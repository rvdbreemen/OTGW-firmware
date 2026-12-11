---
id: TASK-3419
title: >-
  Repair web files on a hostname page and on units without the safeboot updater:
  show the GitHub box in repair-only mode
status: To Do
assignee: []
created_date: '2026-12-11T14:07:55Z'
updated_date: '2026-12-11T14:08:22Z'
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
