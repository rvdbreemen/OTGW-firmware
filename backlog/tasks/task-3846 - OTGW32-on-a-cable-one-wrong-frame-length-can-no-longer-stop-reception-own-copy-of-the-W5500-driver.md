---
id: TASK-3846
title: >-
  OTGW32 on a cable: one wrong frame length can no longer stop reception (own
  copy of the W5500 driver)
status: In Progress
assignee:
  - '@otgw-dev'
created_date: '2026-12-25T06:42:37Z'
updated_date: '2026-12-26T02:29:02Z'
field_updated_at:
  status: '2026-12-25T07:23:20.944Z'
  assignee: '2026-12-25T06:45:13.213Z'
  content: '2026-12-26T02:29:02.927Z'
labels:
  - network
  - otgw32
milestone: 2.0.0
dependencies: []
references:
  - ADR-402
priority: high
ordinal: 3802000
workflow_history:
  - at: '2026-12-25T06:42:39Z'
    status: To Do
  - at: '2026-12-25T07:23:20Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T01:52:55Z'
    checked: {ac: [6]}
  - at: '2026-12-26T02:29:02Z'
    checked: {ac: [1, 2, 3, 4, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The W5500 is the chip for the network cable on the OTGW32. Its driver in our core has a known fault: after one frame with an impossible length it can keep reading and receive nothing any more. ESP-IDF v5.5.6 repairs that, but our core has an older version, and a loop after a chip reset remains (issue 200 of espressif/esp-eth-drivers). ADR-402: the firmware gets its own copy of the driver file of v5.5.6 with one extra line. Shown on a simulated chip only. It is not known whether this fault causes a hang in the field.

Robert, interactive, 2026-12-25, about 07:34: "In 2.0.0 vóór RC3 (Recommended)". To a network cable for an OTGW32 on the test bench: "Nee".

There is no cable on the test bench, so criterion 8 stays open and the task ends In Review.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red then green on the simulated chip (tests/test_w5500_rx_loop.py): the driver of our core loops or stands still after a wrong length, the copy goes on in all 28 cases and also after a chip reset between two frames
- [x] #2 The copy and w5500.h stand once in the repository, in src/OTGW-firmware/, and are equal to v5.5.6 outside the marked lines; the test compares them. Both keep their Apache-2.0 header
- [x] #3 The linker map of the build shows that esp_eth_mac_w5500 comes from our file and not from libesp_eth.a. Shown with scripts/check_w5500_override.py, which fails on beta.883
- [x] #4 The build stops with a clear text when the core brings another version of ESP-IDF. Shown red once. The test compiles the copy against another version and expects the stop
- [x] #5 Image size and static RAM are measured against the build before it, and both stay under their limits
- [x] #6 An OTGW32 without a cable starts, and WiFi, the web page and MQTT work as before (test bench, .76)
- [ ] #7 Release notes and manual do not say that this repairs a hang that users reported
- [ ] #8 Field proof: a named public beta carries the code, and an OTGW32 that uses a cable reports through telemetry or a tester that all of this works over the cable: the web page and MQTT for a day, one firmware update, one large download from the gateway, the cable out for 10 seconds and back, the cable out for 1 minute and back
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
A good field report shows that the new driver works on a real chip. It does not show that the old fault ever happened to anybody. The large download is in criterion 8 because the newer driver file also changes a check before sending; during an update the gateway mostly receives (otgw-dev, 2026-12-25).

2026-12-25, otgw-dev, beta.925. The firmware now carries its own copy of the W5500 driver of ESP-IDF v5.5.6 (esp_eth_mac_w5500.c and w5500.h, in src/OTGW-firmware/) with one extra line in the receive loop, between marks (ADR-402). Host test on the simulated chip: test_w5500_rx_loop.py 14 green. The same test shows that the driver of our core loops or stands still after a wrong length. scripts/check_w5500_override.py fails on beta.883, as it must, and passes on a build with this driver. Size, from one measuring build of these seven changes together, directly on beta.895+ede7828, on 2026-12-25 (never flashed): image 2364160 B against 2361392 B (+2768 B), static RAM 224292 B against 224280 B (+12 B). This task: 4 B of static RAM (interrupt code, in a place that was filling before, so the heap loses nothing) and by estimate no growth of the image (about -50 B). The figure per task is an estimate from function sizes and texts, not a measurement. Not shown: anything on a real network chip. The sending path of the new driver is not tested by hand or on a bench. No tick in this note.

2026-12-26 otgw-docs, evidence opened and read. #6: an OTGW32 without a cable, updated over WiFi from beta.923 to 2.0.0-beta.934+888ed60, watched for 15 minutes: no restart, no crash log, no missed answer, MQTT connected, 178 settings equal, and Home, Settings, Monitor, SAT and Advanced open on the web page without an error. A cable was not tested. Evidence: OTGW-field-data/_builds/2.0.0-beta.934+888ed60.md, line of 02:35, and OTGW-field-data/bench-76/2026-12-26/934/run.out.

2026-12-26 otgw-docs, evidence opened and read. On dev in f4fed83cc (beta.925). tests/test_w5500_rx_loop.py: 14 green (OTGW-field-data/_comms/rc3-net-20261225/results/rep26b). #1: test_prebuilt_driver_goes_wrong, test_copy_goes_on_after_every_wrong_length, test_copy_goes_on_after_a_chip_reset, and test_all_cases_ran, which counts the 28 cases. #2: test_one_copy_in_the_repository, test_copy_differs_only_in_the_marked_lines, test_the_licence_stays. #4: test_another_idf_version_does_not_compile, test_copy_stops_the_build_on_another_core.

#3: scripts/check_w5500_override.py run by otgw-docs on the ELF and the map of two builds. beta.934: "PASS: the W5500 driver comes from src/OTGW-firmware/esp_eth_mac_w5500.c". beta.923, without this change: 3 FAIL lines. otgw-dev saw the same 3 on beta.883.

#5: Sizes of 2.0.0-beta.934+888ed60 against 2.0.0-beta.923+6454054, for TASK-2038, TASK-3790, TASK-3791, TASK-3838, TASK-3846, TASK-3851, TASK-3858, TASK-3860 and TASK-3862 together: image 2365728 B against 2362960 B, limit 2376335 B; static RAM 221788 B against 221768 B, baseline 224248 B. scripts/check_static_ram.py passes. Evidence: OTGW-field-data/_builds/2.0.0-beta.934+888ed60.md, lines of 01:46. This change: 4 B of static RAM, interrupt code.

#7 stays open: the release notes of RC3 do not exist yet. #8 is field proof.
<!-- SECTION:NOTES:END -->
