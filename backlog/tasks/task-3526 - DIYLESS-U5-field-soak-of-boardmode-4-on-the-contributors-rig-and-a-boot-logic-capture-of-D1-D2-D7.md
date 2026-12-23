---
id: TASK-3526
title: >-
  DIYLESS U5: field soak of boardmode 4 on the contributor's rig and a boot
  logic capture of D1/D2/D7
status: Done
assignee:
  - otgw-bench-tester
created_date: '2026-12-17T21:53:49Z'
updated_date: '2026-12-23T11:02:21Z'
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
- [x] #1 24 h soak and boot capture recorded in the build ledger
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17: after the merge with dev, our TASK-3520/3521/3522 are renumbered to TASK-3528/3529/3530 and ADR-354 (DIYLESS) to ADR-357; dev created its own TASK-3520..3522 and ADR-354..356. Earlier text and commits in this task use the old ids.

2026-12-17: field protocol written: docs/hardware/diyless-field-test-protocol.md (preconditions incl. module_kind check, boot capture with channel map D1/D2/D7/D6 + EN trigger at >=1 MS/s, cases A power-on / B software reboot / C AP off 60 s, Decision 7 judgement, 24 h soak on /api/v2/health with pass criteria, where the evidence goes).

Finding from the code (beta.653): before readSettings the IMU probe clocks SCL on GPIO11 = D7 slave out (OTGW-firmware.ino:227/:304) and the 0x26 disarm + status read clock SCL on GPIO36 = D1 master out (OTGW-firmware.ino:316-318, OTGW-Core.ino:1708/:1717); after readSettings I2C goes to GPIO8/9 (Wire.begin(-1,-1), esp32s3 variant). initOTDirect for boardmode 4 runs only after startWiFi (OTGW-firmware.ino:403, :421-443), so D1/D7 stay undriven for the whole WiFi connect (up to 240 s with the portal); DIYLESS has no bypass relay. OT spec v4.2 section 3.5: Vlow with no valid frame for >=5 s may be read as a heat demand. ADR-357 Verification asks for the first 2 s only; the protocol records until the first OT frame. Moving boardmode to NVS (Decision 7) would not shorten that window; needs its own decision if the capture shows a reaction.

2026-12-17: Robert approved (interactive, 'Yes you may') a comment on PR 716 with the field test request; posted: https://github.com/rvdbreemen/OTGW-firmware/pull/716#issuecomment-7824659866. Waiting for Crash-Evans' capture, health log and telnet log.

Robert, interactive 15:3x: 3116 naar otgw-dev, 3526 naar bench-tester (relayed by the coordinator 2026-12-19).

2026-12-22 otgw-docs: ledger line added to 2.0.0-beta.686+c8cd133 with the tester's soak figures from GitHub #738 (24.0 h, interrupted by the reporter's own update, clean window 20.7 h, software restart failure is TASK-3650). To In Review. Open: AC1, a clean 24 h rerun (reporter plans it on beta.698) and the D1/D2/D7 capture, which the reporter cannot make without a logic analyser. Evidence zip of the issue not opened by me.

Waiver AC1, boot capture half only (Robert, interactive 19:20, 2026-12-22, session "Openstaande taken in progress doorlopen"): "1A 2A 3B". Option 2A as put to him, verbatim: "A: capture vervalt (waiver); taak naar Done zodra de soakregel in het ledger staat. Risico: niemand heeft gemeten wat de I2C-pulsen bij stroom-erop op de ketellijn doen." AC text: "24 h soak and boot capture recorded in the build ledger". Risk that stays: what the power-on pulses do on the boiler line is not measured (the coordinator adds: two starts on one boiler were observed). Follow-up: none.

Soak half still open (otgw-docs, read 2026-12-22): the only ledger line is the "field" line of 2026-12-22 02:55 in _builds/2.0.0-beta.686+c8cd133.md (tester, GitHub #738): 24.0 h, interrupted by the reporter's own update, clean window 20.7 h. No clean 24 h soak line from field data stands in a ledger yet, so the task is not Done.

2026-12-23 otgw-docs: AC1 ticked: soak half from the field line of the 698 ledger (2026-12-23 11:56), boot-capture half from the waiver of 2026-12-22 above. Done.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1, soak half: field line of 2026-12-23 11:56 in OTGW-field-data/_builds/2.0.0-beta.698+ac97020.md: tester 24 h soak on the DIYLESS S3 board, no thermostat connected, 24.02 h, 816 of 821 polls answered, 0 restarts.
The run was NOT clean on the bus: in the 4.61 h of telnet log we have, 5.1 percent of the MsgID 0 requests had no answer (927 of 18211, 922 "bus offline" lines). No LED photo, no crash log content, 19.4 h of telnet not in the zip.
AC1, boot capture half: waived, not measured.
Waiver AC1, boot capture half only (Robert, interactive 19:20, 2026-12-22): "1A 2A 3B". Option 2A as put to him, verbatim: "A: capture vervalt (waiver); taak naar Done zodra de soakregel in het ledger staat. Risico: niemand heeft gemeten wat de I2C-pulsen bij stroom-erop op de ketellijn doen." AC text: "24 h soak and boot capture recorded in the build ledger".
Risk that stays: what the power-on pulses do on the boiler line is not measured (two starts on one boiler were observed).
Follow-up: TASK-3734 (the missed answers).
<!-- SECTION:FINAL_SUMMARY:END -->
