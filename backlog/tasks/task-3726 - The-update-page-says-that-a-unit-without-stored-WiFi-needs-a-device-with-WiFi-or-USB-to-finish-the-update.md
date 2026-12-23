---
id: TASK-3726
title: >-
  The update page says that a unit without stored WiFi needs a device with WiFi
  or USB to finish the update
status: In Progress
assignee:
  - '@otgw-ux-designer'
created_date: '2026-12-23T07:49:14Z'
updated_date: '2026-12-23T08:22:08Z'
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
<!-- SECTION:NOTES:END -->
