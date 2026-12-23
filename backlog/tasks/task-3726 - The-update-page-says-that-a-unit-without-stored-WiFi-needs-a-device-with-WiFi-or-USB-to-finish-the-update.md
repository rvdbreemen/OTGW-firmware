---
id: TASK-3726
title: >-
  The update page says that a unit without stored WiFi needs a device with WiFi
  or USB to finish the update
status: Done
assignee:
  - '@otgw-ux-designer'
created_date: '2026-12-23T07:49:14Z'
updated_date: '2026-12-23T13:26:37Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3689000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a unit on a network cable without stored WiFi, an update from the web page needs a phone or laptop with WiFi, or USB, to finish. The update page does not say so. English only: webui/update.html has no translation system. Goes into RC1 when finished and green at the RC1 build. Robert approved this task and its place (interactive, 2026-12-23 08:41, "1 ja, 2 ja."; scope rule interactive 08:42). Source: OTGW-field-data/_comms/ux/ux_walkthrough_otgw32_cable_2026-12-23.md and ux_drafts_otgw32_cable_2026-12-23.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 webui/update.html shows the sentence of draft 1 only on a unit on Ethernet, in the page warning and in the confirm dialog
- [x] #2 A page test is red on the old page and green on the new one; a unit on WiFi does not show the sentence
- [x] #3 Screenshots of both cases with synthetic data
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
ux-designer 2026-12-23, beta.764: sentence of draft 1 added to safebootNetNote in webui/update.html, so it shows in the page warning, the manual box and the confirm dialog, only for net=Ethernet. tests/webui/update-safeboot-ethernet-3631.test.mjs: old page 2 of 9 fail (logic test, Chrome page test on Ethernet), new page 9 of 9 pass, run through rc1_test.py; no test Chrome left afterwards. Screenshots, synthetic unit 'bench' on 127.0.0.1: OTGW-field-data/_comms/ux/shots-3726/ (Ethernet and WiFi, top and manual box). Not verified: not seen on a real unit; page is English only; the other tests that read update.html are still to run before the push.

ux-designer 2026-12-23, on the merged commit 6b7404298 (image beta.767+6b74042, bcde23e83 carries the change): the 17 test files that read update.html are green, 8 rerun on 6b7404298 (127/127) and 9 run on 16dc17c5e with the same page and tests (88 pass, 1 skipped by itself: real Pages needs internet). Counts per file in the beta.767 ledger.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The update page now says, on a unit on Ethernet, that without stored WiFi a laptop or phone with WiFi is needed to finish the update, or USB with flash_otgw (webui/update.html safebootNetNote, English only). AC1: sentence in the page warning, the manual box and the confirm dialog, only for Ethernet (test and screenshots). AC2: update-safeboot-ethernet-3631.test.mjs, old page 2 of 9 fail, new page 9 of 9 pass; the WiFi case asserts the sentence is absent. AC3: OTGW-field-data/_comms/ux/shots-3726/, synthetic unit. Not verified: not seen on a real unit.

Landed: the change is on origin/dev (bcde23e83, read back 2026-12-23 at 710c63f40); update.html and the 3631 test on dev are identical to the tested commit 16dc17c5e.
<!-- SECTION:FINAL_SUMMARY:END -->
