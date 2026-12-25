---
id: TASK-3791
title: >-
  Device info and the web page show whether a WiFi network is stored, without
  its name or password
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-23T23:50:47Z'
updated_date: '2026-12-25T20:52:22Z'
field_updated_at:
  content: '2026-12-25T20:52:22.834Z'
labels:
  - network
  - web-ui
milestone: 2.0.0
dependencies:
  - TASK-3740
references:
  - TASK-3759
priority: medium
ordinal: 3747000
workflow_history:
  - at: '2026-12-23T23:50:50Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a cable nobody can see whether an old WiFi network is still stored in the gateway; the web page does not show it. With a dead cable the gateway tries that network first, so the answer explains what it does.

Robert, interactive 2026-12-23, answered 23:37 (coordinator session): "Ja, in 2.0.0 (Recommended)". One field and one line on the web page: stored or not, without name or password. After the cable repair of TASK-3740; it does not hold RC2.

Split: otgw-dev makes the field in device info, otgw-webui the line on the web page.

The firmware knows this already: networkStuff.ino reads getWiFiIsSaved() at start (line 462 at 42fbf684a) and passes wifiCredsStored to ethDeadNextStep() (line 1205). Use that, no second source.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 GET /api/v2/device/info has one field that says whether a WiFi network is stored, on a cable and on WiFi.
- [ ] #2 The value is right without a restart after a network was stored through the setup portal and after the stored network was cleared, and after a restart. Host test on the real code for each case.
- [ ] #3 The field uses the same source as the decision of the cable check, so both always say the same.
- [ ] #4 The web page shows one line, stored or not stored, in every language the web page ships. With older firmware that lacks the field, the line is not shown. Page test, and screenshots of both cases with synthetic data.
- [ ] #5 Neither the field nor the line contains the network name, the password or their length.
- [ ] #6 scripts/check_static_ram.py passes: static internal RAM is at most 241843 B and not above the baseline in force at that moment.
- [ ] #7 python evaluate.py --quick shows no new FAIL and the affected host tests pass.
<!-- AC:END -->
