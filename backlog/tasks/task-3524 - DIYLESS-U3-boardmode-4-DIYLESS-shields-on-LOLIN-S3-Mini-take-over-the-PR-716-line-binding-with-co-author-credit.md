---
id: TASK-3524
title: >-
  DIYLESS U3: boardmode 4 DIYLESS shields on LOLIN S3 Mini, take over the PR 716
  line binding with co-author credit
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T21:53:43Z'
updated_date: '2026-12-21T13:01:07Z'
labels:
  - combo
  - hardware
milestone: 2.0.0
dependencies:
  - TASK-3529
  - TASK-3523
priority: high
ordinal: 1447000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-354 Decision 1-4, 6, 8 and option G3/F1: COMBO_MAP_DIYLESS_S3MINI profile (OT master 35/36, slave 13/11, no step-up/relay/W5500, pixel 47, button 0, no I2C by default), otdBindLinePins() and tests/test_otd_diyless_pinmap.py from PR 716 with Co-Authored-By Crash-Evans, boardmode 4 only on a LOLIN FH4R2 (eFuse) without IMU and without a live PIC, else Classic fallback; slug diyless-s3mini.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 U1 tests pass; esp32-combo builds; telnet shows the DIYLESS pin-map line on a DIYLESS stack (field evidence from the contributor)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
PR 716 handling (G3): when U3 lands, close rvdbreemen/OTGW-firmware#716 with thanks and a link to the commit that carries Crash-Evans as co-author; ask Crash-Evans for the U5 field run. Posting and closing need Robert's go at that moment.

2026-12-17: unit 1 = tests/test_otd_diyless_pinmap.py, adapted from PR 716 (Crash-Evans, head 0020386): line binding via the profile table instead of otdpinmap; wiring checks for boardmode 4 (parser, GET range 0-4, boot branch with detectPIC + isDiylessModulePossible, eFuse module check, bind before begin, probeOTBus pin). Red before the fix: 7/7 (5 failures, 2 errors).

2026-12-17: unit 2 (beta.651). OTDirect.ino: otd*Pin() read boardProfileAt(comboActivePinMap()); otMaster/otSlave in static storage, rebuilt by otdBindLinePins() before the first begin() (design Crash-Evans PR 716); probeOTBus() samples the active master input; telnet line 'OT-direct: pin map <profile name> (master in .. out .., slave in .. out ..)'. OTGW-firmware.h: isDiylessModulePossible() = eFuse MODULE_KIND_FLASH_PSRAM && no IMU. OTGW-firmware.ino: boardmode 4 branch first: PIC answers -> Classic 1/3 persisted; not a LOLIN module -> 0 persisted with the eFuse part name in the log; else UART0 closed and initOTDirect(). detectPIC() there drives GPIO12 (D5) and UART0 43/44 only, no DIYLESS shield pin. Parser accepts 0-4, GET range 0-4, readSettings debug line names 4. Harness updates (no behaviour change): stubs for the line binding in 3 tests; board-resolution tests start at the boardmode 4 branch when present; initOTDirect call-site test guard-based (4 sites); writeSettings caller table OTGW-firmware.ino 2 -> 4 (both new calls in setup() before the web server, same class); stale-delay wiring check accepts the placement-new OpenTherm. Evidence: test_otd_diyless_pinmap 7/7 green (red 7/7 at dbb8a80); evaluate --quick 0 failed; run_tests --changed 26bcceb 340 files: 27 failed = the 22 baseline failures (identical to 298d082) + 5 harness failures, all 5 fixed and green after; ./build.sh exit 0 (working tree on dbb8a80, beta.651): app 2312187/2424832 B (95.4%, +1544 B), RAM 146060 B. Open: UI options (TASK-3525), field evidence of the telnet pin-map line on a DIYLESS stack (contributor, TASK-3526); PR 716 close + thanks need Robert's go.

2026-12-17: after the merge with dev, our TASK-3520/3521/3522 are renumbered to TASK-3528/3529/3530 and ADR-354 (DIYLESS) to ADR-357; dev created its own TASK-3520..3522 and ADR-354..356. Earlier text and commits in this task use the old ids.

Code landed f2b27e7da on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

Code landed f2b27e7da on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs on the coordinator's order, under Robert, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." His hard stop (09:38): "harde stop is al er geen groen / rood test zijn die een fix of change of code aantonen." Code: b9282c17a is an ancestor of the public tag v2.0.0-beta.694 (git merge-base --is-ancestor, checked 2026-12-21). Red/green: tests/test_otd_diyless_pinmap.py, red before the fix 7 of 7 (5 failures, 2 errors), green on the fix (task notes); rerun 2026-12-21 by otgw-docs: Ran 5, OK, 1 class skipped (no host C++ compiler on this machine). The earlier ACs were ticked with the evidence in the notes. Open AC met by the rule (bench test = host test, field = the public beta): #1 U1 tests pass; esp32-combo builds; telnet shows the DIYLESS pin-map line on a DIYLESS stack (field evidence from the contributor). The DIYLESS telnet line itself was not seen. Not verified: this AC on a real unit; no bench run and no field report was read for this close. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
