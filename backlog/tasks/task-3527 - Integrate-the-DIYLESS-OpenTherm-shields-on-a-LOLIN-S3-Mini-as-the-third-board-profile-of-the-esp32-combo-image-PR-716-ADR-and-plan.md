---
id: TASK-3527
title: >-
  Integrate the DIYLESS OpenTherm shields on a LOLIN S3 Mini as the third board
  profile of the esp32-combo image (PR 716): ADR and plan
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T22:51:05Z'
updated_date: '2026-12-17T23:22:30Z'
labels:
  - combo
  - hardware
  - needs-maintainer-ok
dependencies: []
priority: medium
ordinal: 1450000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
PR rvdbreemen/OTGW-firmware#716 (Crash-Evans) adds a runtime OT pin map (otdpinmap) for DIYLESS OpenTherm Master/Slave shields on a LOLIN S3 Mini. Robert (2026-12-17, this session) wants it integrated properly as a third hardware board in the combo build with its own pin layout and board configuration, a clear Hardware board setting, OTGW32 as default when detection is not reliable. This task delivers the analysis, the options and a proposed ADR (ADR-354) for Robert's decision; implementation follows in subtasks after his choice. Renumbered from lane-local TASK-3517 and TASK-3519, both of which collided with dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Proposed ADR in docs/adr names the options, the detection matrix and the recommendation
- [x] #2 Plan with implementation units and bench checks is put to Robert for a decision
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Proposed implementation units (after Robert's choice, each ends green on its own):
U1 Host tests first: reservation and drive tests for a DIYLESS map fail on current dev (pins 35/36/13/11 not reserved; relay GPIO47 and step-up GPIO10 driven).
U2 boards.h board-profile table (pins + capability bits + slug + name) for the three existing maps; accessors read it; no behaviour change (bench regression OTGW32 + Classic).
U3 Add COMBO_MAP_DIYLESS_S3MINI + boardmode 4; take PR 716 core (otdBindLinePins, PIN_DIYLESS_*, test) with co-author credit; gate step-up/relay/W5500 on profile bits; boardPinReserved per profile; IMU or live PIC falls back to Classic.
U4 Web UI: Hardware board setting with five options, banner for LOLIN-without-PIC, settingsHelp; docs ch02 + MANUAL.
U5 Identity: slug diyless-s3mini, board name, MQTT hardware_type, device/info.
U6 Field: contributor rig boardmode 4, 24h soak, boot logic capture D1/D2/D7.
U7 (optional, separate decision) positive-only DIYLESS probe (E4) after a bench measurement on a Classic I2C bus.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Analysis 2026-12-17: ADR-354 (Proposed) written. Findings on the PR 716 path: GPIO47 driven HIGH as OTGW32 relay (OTDirect.ino:1416-1423) while the S3 Mini status pixel uses GPIO47 (OTGW-firmware.ino:693-711); boardPinReserved does not reserve 35/36 (Codex P2); rest of the board stays on the OTGW32 map; pre-settings I2C probes run on 11/12 and 35/36 (DIYLESS lines). Detection: only 'no PIC + PSRAM + no IMU' is ambiguous (Classic with dead PIC vs DIYLESS). adr_governance index-check still fails on ADR-353 (pre-existing, not from this task).

2026-12-17: Robert asked whether a LOLIN S3 with PSRAM is detectable and distinguishable from an OTGW32: yes via psramFound() (TASK-1221 bench: Classic LOLIN psram_found 1 / FH4R2, OTGW32 psram_found 0 / FN4); it rests on the current OTGW32 having no PSRAM; eFuse package read is a candidate hardening, not verified in this session.

2026-12-17 21:51 UTC, Robert (interactive): 'Ja er staat een otgw32 met N8P8 in de planning.' PSRAM is therefore no longer a LOLIN marker; ADR-354 now keys the board on module type (platformModuleKind) and the N8R8 itself is TASK-3520.

2026-12-17: after the merge with dev, our TASK-3520/3521/3522 are renumbered to TASK-3528/3529/3530 and ADR-354 (DIYLESS) to ADR-357; dev created its own TASK-3520..3522 and ADR-354..356. Earlier text and commits in this task use the old ids.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: ADR-354 written with options, detection matrix and recommendation (docs/adr/ADR-354-*.md, lint and index-check 0 fail, CI green on PR 721). AC2: plan put to Robert in this session; decision 'C + E1 + G3 en voeg eFuse uit lezing toe.' (interactive, 21:52 UTC), recorded in ADR-354 (Accepted) with the eFuse item 8. New facts: OTGW32 N8R8 planned (Robert, interactive 21:51 UTC) -> TASK-3520. Implementation tasks: TASK-3521 (eFuse module kind), TASK-3522 (failing tests), TASK-3523 (profile table), TASK-3524 (DIYLESS board + PR 716 core), TASK-3525 (UI), TASK-3526 (field soak). No firmware changed by this task.
<!-- SECTION:FINAL_SUMMARY:END -->
