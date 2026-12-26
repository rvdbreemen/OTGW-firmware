---
id: TASK-3791
title: >-
  Device info and the web page show whether a WiFi network is stored, without
  its name or password
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-23T23:50:47Z'
updated_date: '2026-12-26T16:32:31Z'
field_updated_at:
  status: '2026-12-26T13:56:50.875Z'
  content: '2026-12-26T16:32:31.560Z'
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
  - at: '2026-12-26T02:29:01Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 3, 6, 7]}
  - at: '2026-12-26T13:56:50Z'
    from: In Progress
    status: In Review
    checked: {ac: [4, 5]}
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
- [x] #1 GET /api/v2/device/info has one field that says whether a WiFi network is stored, on a cable and on WiFi.
- [x] #2 The value is right without a restart after a network was stored through the setup portal and after the stored network was cleared, and after a restart. Host test on the real code for each case.
- [x] #3 The field uses the same source as the decision of the cable check, so both always say the same.
- [x] #4 The web page shows one line, stored or not stored, in every language the web page ships. With older firmware that lacks the field, the line is not shown. Page test, and screenshots of both cases with synthetic data.
- [x] #5 Neither the field nor the line contains the network name, the password or their length.
- [x] #6 scripts/check_static_ram.py passes: static internal RAM is at most 241843 B and not above the baseline in force at that moment.
- [x] #7 python evaluate.py --quick shows no new FAIL and the affected host tests pass.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, otgw-dev, beta.931. Device info has the field wifi_stored, true or false, on a cable and on WiFi, from the same flag as the cable check. It is right without a restart after a network was stored through the setup page and after it was cleared. Host test: test_wifi_stored_3791.py 12 green; on the code before it 8 of the 12 are red, by assertion and without an error. Criterion 4, the line on the web page, is for otgw-webui. One change in behaviour, on purpose: a network that was typed but not joined now counts as stored at once, so with the cable back and a silent router the gateway tries WiFi. Size, from one measuring build of these seven changes together, directly on beta.895+ede7828, on 2026-12-25 (never flashed): image 2364160 B against 2361392 B (+2768 B), static RAM 224292 B against 224280 B (+12 B). This task: no static RAM and about 120 B of the image. The figure per task is an estimate from function sizes and texts, not a measurement. No tick in this note.

2026-12-26 otgw-docs, evidence opened and read. On dev in 46aafad54 (beta.931). tests/test_wifi_stored_3791.py: 12 green (OTGW-field-data/_comms/rc3-net-20261225/results/r1); on the code before it 8 of the 12 red (OTGW-field-data/_comms/rc3-net-20261225/x3, old3791). #1: test_on_the_cable, test_the_document_has_the_field_once_and_reads_it_once; on an OTGW32 on WiFi with beta.934 the field said true (OTGW-field-data/bench-76/2026-12-26/934/run.out). On a cable only in the host test. #2: test_joined_on_the_setup_page_without_a_restart, test_cleared_on_the_cable_and_on_wifi, test_after_a_start. #3: test_the_field_and_the_check_of_the_cable_read_the_same_flag.

#6 and #7: evaluate.py --quick on dev: 0 failed. Sizes of 2.0.0-beta.934+888ed60 against 2.0.0-beta.923+6454054, for TASK-2038, TASK-3790, TASK-3791, TASK-3838, TASK-3846, TASK-3851, TASK-3858, TASK-3860 and TASK-3862 together: image 2365728 B against 2362960 B, limit 2376335 B; static RAM 221788 B against 221768 B, baseline 224248 B. scripts/check_static_ram.py passes. Evidence: OTGW-field-data/_builds/2.0.0-beta.934+888ed60.md, lines of 01:46.

#4 and #5 stay open: both are also about the line on the web page, which otgw-webui still has to make.

The line on the web page (#4, #5) is part of RC3. Robert, interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator: "WiFi opgeslagen-regel (Aanbevolen)". For otgw-webui, version beta.956.

2026-12-26 otgw-webui, criterion 4 (version in the commit of this note): Advanced > Debug, group Network, has the line 'Wi-Fi network stored: Yes/No' in the five languages. No line with firmware that lacks the field, and no network name in it. Page test wifi-stored-3791: 6 of 6 green, 0 of 6 on the page before it. Pictures of both cases with synthetic data. Evaluate 114 passed, 0 failed. Not tested: a real gateway.

Repeated on the RC3 stack, 2026-12-26 13:41: wifi-stored-3791 6 of 6 green. An independent review found no blocker; the designer approved the pictures.

2026-12-26 otgw-docs, #4 and #5, log opened and read, on dev in 9fee2ffbf (beta.990; the number beta.956 in an older note lapsed). wifi-stored-3791: 6 of 6 green, five languages and one case with older firmware; 0 of 6 on the page before it (OTGW-field-data/_builds/artifacts-b2b/tests-3791/old.log). Pictures of both cases with synthetic data are in OTGW-field-data/_builds/artifacts-b2b/tests-3791/shots, approved by otgw-ux-designer. The field is only true or false, and the line is only yes or no. Not tested: the line on a real gateway.

2026-12-26 otgw-docs: the sizes of the builds with this work are in the note on #13 of TASK-3835.
<!-- SECTION:NOTES:END -->
