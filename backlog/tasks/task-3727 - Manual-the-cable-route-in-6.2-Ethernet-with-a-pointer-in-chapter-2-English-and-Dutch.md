---
id: TASK-3727
title: >-
  Manual: the cable route in 6.2 Ethernet with a pointer in chapter 2, English
  and Dutch
status: In Progress
assignee:
  - '@otgw-ux-designer'
created_date: '2026-12-23T07:50:23Z'
updated_date: '2026-12-23T08:17:43Z'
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
- [x] #1 docs/manuals/en/ch06-network.md 6.2 and docs/manuals/nl/h06-netwerk.md describe the cable route as in the drafts, checked against the code
- [x] #2 Chapter 2 (en, nl) points to section 6.2 under the first-time WiFi setup heading
- [x] #3 docs/MANUAL.md is regenerated and test_manual_generated passes
- [x] #4 otgw-docs did the editorial check
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
ux-designer 2026-12-23: cable route added under 6.2 (en, nl) and pointer in chapter 2; checked against networkStuff.ino loopWifiPortal (portal closes on a wired link), OLED.ino drawPageNetwork (IP on the display), safeboot/src/main.cpp (stored WiFi else AP, old firmware on a power cycle without upload), webui/update.html planFor (second pass writes web files only). Changed against draft 2: the router list step no longer names OTGW2, because Ethernet.ino sets no hostname on the wired interface. docs/MANUAL.md regenerated; test_manual_generated 4 of 4, test_manual_sat_commands 6 of 6. Not verified: nothing tried on a unit; the two-pass order comes from the tester text draft for beta.800, no tester result seen.

ux-designer 2026-12-23: otgw-docs editorial check of aaad511b9 OK with three wording changes, all applied; AC4 counts by their message, no second read needed. Source for the power cycle sentence with nothing uploaded: safeboot/src/main.cpp:187-194 points the boot partition back at ota_0 when safeboot starts (also main.cpp:10-11); ota_0 is only written by an upload (main.cpp:162-167), so the next power on starts the old firmware.
<!-- SECTION:NOTES:END -->
