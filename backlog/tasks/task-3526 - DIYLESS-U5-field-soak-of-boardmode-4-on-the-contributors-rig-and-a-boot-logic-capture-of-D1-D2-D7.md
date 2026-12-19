---
id: TASK-3526
title: >-
  DIYLESS U5: field soak of boardmode 4 on the contributor's rig and a boot
  logic capture of D1/D2/D7
status: In Progress
assignee:
  - otgw-bench-tester
created_date: '2026-12-17T21:53:49Z'
updated_date: '2026-12-19T14:40:36Z'
labels:
  - combo
  - hardware
milestone: 2.0.0
dependencies:
  - TASK-3524
priority: medium
ordinal: 1449000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-354 Verification: 24 h soak without OT bus loss, pixel works, logic capture of the first 2 s of boot on D1/D2/D7 to judge Decision 7 (NVS needed or not). Evidence from Crash-Evans; build ledger line.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 24 h soak and boot capture recorded in the build ledger
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17: after the merge with dev, our TASK-3520/3521/3522 are renumbered to TASK-3528/3529/3530 and ADR-354 (DIYLESS) to ADR-357; dev created its own TASK-3520..3522 and ADR-354..356. Earlier text and commits in this task use the old ids.

2026-12-17: field protocol written: docs/hardware/diyless-field-test-protocol.md (preconditions incl. module_kind check, boot capture with channel map D1/D2/D7/D6 + EN trigger at >=1 MS/s, cases A power-on / B software reboot / C AP off 60 s, Decision 7 judgement, 24 h soak on /api/v2/health with pass criteria, where the evidence goes).

Finding from the code (beta.653): before readSettings the IMU probe clocks SCL on GPIO11 = D7 slave out (OTGW-firmware.ino:227/:304) and the 0x26 disarm + status read clock SCL on GPIO36 = D1 master out (OTGW-firmware.ino:316-318, OTGW-Core.ino:1708/:1717); after readSettings I2C goes to GPIO8/9 (Wire.begin(-1,-1), esp32s3 variant). initOTDirect for boardmode 4 runs only after startWiFi (OTGW-firmware.ino:403, :421-443), so D1/D7 stay undriven for the whole WiFi connect (up to 240 s with the portal); DIYLESS has no bypass relay. OT spec v4.2 section 3.5: Vlow with no valid frame for >=5 s may be read as a heat demand. ADR-357 Verification asks for the first 2 s only; the protocol records until the first OT frame. Moving boardmode to NVS (Decision 7) would not shorten that window; needs its own decision if the capture shows a reaction.

2026-12-17: Robert approved (interactive, 'Yes you may') a comment on PR 716 with the field test request; posted: https://github.com/rvdbreemen/OTGW-firmware/pull/716#issuecomment-7824659866. Waiting for Crash-Evans' capture, health log and telnet log.

Robert, interactive 15:3x: 3116 naar otgw-dev, 3526 naar bench-tester (relayed by the coordinator 2026-12-19).
<!-- SECTION:NOTES:END -->
