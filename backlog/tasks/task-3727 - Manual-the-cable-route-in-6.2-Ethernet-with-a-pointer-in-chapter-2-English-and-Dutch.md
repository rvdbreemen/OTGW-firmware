---
id: TASK-3727
title: >-
  Manual: the cable route in 6.2 Ethernet with a pointer in chapter 2, English
  and Dutch
status: To Do
assignee:
  - '@otgw-ux-designer'
created_date: '2026-12-23T07:50:23Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3690000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The manual does not describe how to run and update an OTGW32 on a network cable without WiFi. Drafts 2a, 2b and 2c; the Dutch text uses "u" as the other Dutch chapters do. otgw-docs does the editorial check. Goes into RC1 when finished and green at the RC1 build. Robert approved this task and its place (interactive, 2026-12-23 08:41, "1 ja, 2 ja."; scope rule interactive 08:42). Source: OTGW-field-data/_comms/ux/ux_walkthrough_otgw32_cable_2026-12-23.md and ux_drafts_otgw32_cable_2026-12-23.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/manuals/en/ch06-network.md 6.2 and docs/manuals/nl/h06-netwerk.md describe the cable route as in the drafts, checked against the code
- [ ] #2 Chapter 2 (en, nl) points to section 6.2 under the first-time WiFi setup heading
- [ ] #3 docs/MANUAL.md is regenerated and test_manual_generated passes
- [ ] #4 otgw-docs did the editorial check
<!-- AC:END -->
