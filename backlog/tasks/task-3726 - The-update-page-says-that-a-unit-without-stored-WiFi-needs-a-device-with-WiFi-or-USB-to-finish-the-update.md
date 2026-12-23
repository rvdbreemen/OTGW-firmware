---
id: TASK-3726
title: >-
  The update page says that a unit without stored WiFi needs a device with WiFi
  or USB to finish the update
status: To Do
assignee:
  - '@otgw-ux-designer'
created_date: '2026-12-23T07:49:14Z'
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
- [ ] #1 webui/update.html shows the sentence of draft 1 only on a unit on Ethernet, in the page warning and in the confirm dialog
- [ ] #2 A page test is red on the old page and green on the new one; a unit on WiFi does not show the sentence
- [ ] #3 Screenshots of both cases with synthetic data
<!-- AC:END -->
