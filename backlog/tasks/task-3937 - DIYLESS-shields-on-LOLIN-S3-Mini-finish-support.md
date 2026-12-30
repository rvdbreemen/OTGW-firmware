---
id: TASK-3937
title: 'DIYLESS shields on LOLIN S3 Mini: finish support'
status: To Do
assignee: []
created_date: '2026-12-29T17:01:54Z'
updated_date: '2026-12-29T23:26:18Z'
field_updated_at:
  content: '2026-12-29T23:26:18.178Z'
labels:
  - combo
  - hardware
milestone: 2.1.0
dependencies: []
priority: medium
type: feature
ordinal: 3890000
workflow_history:
  - at: '2026-12-29T17:02:16Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided (DM 1587440239268597801, 2026-12-29 12:00Z), verbatim: "RMT heeft voorkeur op GPTimer als dat beschikbaar is." and "Ja zet DIYLESS ook om." So DIYLESS shields on a LOLIN S3 Mini (boardmode 4, slug diyless-s3mini, ADR-357) also move from the GPTimer OT TX path to RMT where available.

Context: the DIYLESS line in 2.0.0 (TASK-3523 profile table, TASK-3524 boardmode 4 + boot detection, TASK-3525 Hardware board setting, TASK-3526 field soak, TASK-3530/3531 tests and review fixes) is Done. Today src/OTGW-firmware/OTDirect.ino:478-485 picks the RMT backend only for a profile with BOARD_CAP_OT_TX_RMT (the OTGW32; cap defined in src/libraries/Platform/src/boards.h:26, in BOARD_FIXED_CAPS :127 and the OTGW32 row :366). The DIYLESS profile does not set the cap, so it stays on the GPTimer path, even though the combo image compiles OPENTHERM_TX_RMT in. ADR-355 keeps a RMT-channel-allocation fallback to GPTimer, visible (log line and counter on the debug endpoint of TASK-3522).

Scope of this task (2.0.1): finish DIYLESS support with (1) selectable in the web UI/settings (check the Hardware board setting DIYLESS option and the LOLIN-without-PIC banner still correct after the change), (2) boot detection boardmode 4 as is, (3) the RMT OT TX path instead of GPTimer on the S3 where available, (4) bench on the DIYLESS shields, (5) docs.

Caveat (quad-PSRAM): on a module with octal PSRAM GPIO 35 and 36 are the upper data lines and DQS. The DIYLESS profile binds the OT master to GPIO 35/36 (D2 = GPIO 35, D1 = GPIO 36); ADR-357 limits boardmode 4 to a LOLIN FH4R2 module without IMU and without a live PIC (isDiylessModulePossible() reads eFuse). Nothing may touch 35/36 on an octal-PSRAM module. Follow the ADR-357 pins (OT master 35/36, slave 13/11, no step-up/relay/W5500, pixel 47, button 0, no I2C by default).

RMT preference rule (Robert 2026-12-29): RMT wins over GPTimer whenever the board and the image have it available; the fallback on a failed RMT channel allocation stays and is reported. No accepted ADR text is edited here: the rule goes into this task and into the board-profile documentation/an ADR-355 amendment through the architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The DIYLESS S3 Mini profile (boardmode 4, diyless-s3mini) uses the RMT OT TX backend where available: BOARD_CAP_OT_TX_RMT set for the profile, OPENTHERM_TX_RMT compiled for the combo image, and the ADR-355 channel-allocation fallback to GPTimer kept and visible (log line + debug counter).
- [ ] #2 Host test red on the old code and green on the fix that the DIYLESS profile takes the RMT path and the PIC profiles do not, with the fallback path for a failed RMT channel covered.
- [ ] #3 Selectable in the web UI/settings and boot detection unchanged: Hardware board setting DIYLESS option and LOLIN-without-PIC banner still correct, boardmode 4 still persists as before; settings help/manual updated if anything is user-visible.
- [ ] #4 Bench on the DIYLESS shields (contributor rig or bench) shows OpenTherm frames over the RMT TX path and no regression on the OTGW32 RMT path or on the PIC boards' GPTimer path.
- [ ] #5 Quad-PSRAM GPIO 35/36 caveat holds: nothing touches GPIO 35/36 on an octal-PSRAM module; the existing DIYLESS/pinmap tests stay green.
- [ ] #6 Docs updated (board-profile documentation or an ADR-355 amendment through the architect, manual/settings help where user-visible, named debug counters).
- [ ] #7 The RMT-preference decision (Robert 2026-12-29, DM 1587440239268597801) is recorded in the task notes and in the board-profile doc/ADR amendment.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs, decision recorded from Robert (DM 1587440239268597801, 2026-12-29 12:00Z), verbatim: "RMT heeft voorkeur op GPTimer als dat beschikbaar is." and "Ja zet DIYLESS ook om." Rule for the repo: RMT wins over GPTimer whenever the board profile and the image (OPENTHERM_TX_RMT) have it available; a failed RMT channel allocation still falls back to the GPTimer path (ADR-355) and is visible in the log and the debug counter. ADR-355 is Accepted and its text is not edited here; the rule is recorded in this task and belongs in the board-profile documentation or an ADR-355 amendment through the architect (AC6/AC7).

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): DIYLESS finish includes bench and the RMT TX path; target 2.0.2.
<!-- SECTION:NOTES:END -->
