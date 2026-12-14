---
id: TASK-3445
title: >-
  GitHub #714: support Shelly BLU H&T ZB (BTHome object IDs 0x45, 0x2E, 0x3A) as
  a direct BLE room sensor
status: To Do
assignee: []
created_date: '2026-12-14T22:13:19Z'
updated_date: '2026-12-14T22:18:51Z'
labels:
  - github
milestone: 2.1.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/issues/714
ordinal: 1372000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
https://github.com/rvdbreemen/OTGW-firmware/issues/714 by jgorissen (2026-12-12). Feature request: use a Shelly BLU H&T ZB as a direct BLE room temperature sensor so SAT does not depend on Home Assistant, MQTT or the network. parseBLEBTHomeFormat() (SATble.ino) does not know the Shelly object IDs 0x45 temperature (s16, 0.1), 0x2E humidity (u8), 0x3A button event (u8), and it stops parsing the advertisement at the first unsupported object ID (Shelly sends humidity before temperature). A tester request: labelled needs-maintainer-ok until Robert releases it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Robert decides whether the Shelly BLU H&T ZB support is released for 2.0.0 or later (label removed or a go in the session).
- [ ] #2 If released: the BTHome parser accepts 0x45, 0x2E and 0x3A and continues past unknown object IDs instead of stopping, with a host test on a captured Shelly advertisement.
- [ ] #3 If released: verified on a bench unit with the sensor in range, and the issue gets a reply with the outcome.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, 2026-12-14 (session): "parkeer #714 in 2.1.0". Decision recorded: Shelly BLU H&T ZB support is not released for 2.0.0 and moves to milestone 2.1.0; the needs-maintainer-ok label is removed. No code changed.
<!-- SECTION:NOTES:END -->
