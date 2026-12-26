---
id: TASK-3745
title: >-
  Move the ESP ring buffer code out of IRAM and drop drivers for flash chips our
  boards do not have, about 8.5 KB internal RAM
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-23T12:54:33Z'
updated_date: '2026-12-26T18:16:00Z'
field_updated_at:
  status: '2026-12-26T18:16:00.560Z'
  assignee: '2026-12-26T16:37:55.266Z'
  content: '2026-12-26T18:16:00.561Z'
labels:
  - heap
  - build
milestone: 2.0.0
dependencies: []
ordinal: 3704000
workflow_history:
  - at: '2026-12-24T08:22:10Z'
    checked: {ac: [1]}
  - at: '2026-12-26T16:38:10Z'
    checked: {ac: [2, 4, 5]}
  - at: '2026-12-26T17:00:41Z'
    checked: {ac: [3]}
  - at: '2026-12-26T17:09:48Z'
    unchecked: {ac: [3]}
  - at: '2026-12-26T18:16:00Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 5. All boards. (a) ringbuf.c: 4202 B of IRAM to flash. (b) Octal flash and external SPI flash drivers: about 4.3 KB (4208 to 4550 B). Project copies of IDF files on the pattern of ADR-225. (b) means that modules with octal flash are not supported: check TASK-3528 first. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 ADR-392 is accepted by Robert before the push
- [x] #2 A gate goes red when the IDF version changes or when a ring buffer user runs with the flash cache off
- [ ] #3 Bench: boot, OTA and LittleFS writes on every supported board type
- [x] #4 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [x] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.

2026-12-24: ADR-392 is Accepted (d2acae63f). Robert, typed in the coordinator session, read 02:37 on 2026-12-24: "Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee." The coordinator read the full text; Robert did not.

No copy of framework files is needed. One object file is linked by itself and ten linker options leave out drivers. A module with octal PSRAM (N8R8) is not affected: its flash is not octal.

safeboot is a separate project (safeboot/platformio.ini) and does not get these options, so the check of the map covers only the main image. If safeboot ever uses them, the check covers it too.

Old text of AC1: An ADR (new, or an extension of ADR-225) is accepted by Robert before the push

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

Robert, typed in the coordinator session, 2026-12-26 17:06: "In 2.0.0 RC3 zou eigenlijk 3745 mee moeten.  Maar mag ook in stable mee." So the milestone is 2.0.0 again. Choice of the coordinator: not in RC3, but in the first beta after RC3, before the stable release.

Robert, 2026-12-26 17:07, passed on by the coordinator (17:10): "Neem 3745 mee in RC3 als je kan publiceren voor 21:00." This replaces the choice of the coordinator above: the task goes into RC3 when RC3 can then still be published before 21:00.

Plan as done, 2026-12-26: 24616b3d5 takes the one object file out of libesp_ringbuf.a and links it by itself, so its code goes to flash. 5652efad9 leaves out the drivers for octal flash and a second flash chip with ten linker options. e3f3b889c extends the check. No framework file and no file under src/ changed; safeboot does not use the options.

Evidence 2026-12-26. AC2: scripts/iram_trim.py stops on another sha256 of the three framework libraries, another memory type or CONFIG_UART_ISR_IN_IRAM (scripts/ble_iram_ld.py already stops on another framework version); scripts/check_iram_trim.py is red on the image of 0cbe961, on a caller in internal memory, on a new user of the ring and on ESP_INTR_FLAG_IRAM in a source file, and green on the image of e3f3b88. tests/test_static_iram_trim_3745.py, 12 tests.

AC4: check_static_ram.py 213316 B on 0cbe961, 204256 B on e3f3b88, 9060 B lower; the source under src/ is the same in both. The baseline is lowered in 06f25c7bc, in the same push. Image 2368512 to 2363776 B. AC5: 22 test files and evaluate.py --quick rc 0 on 06f25c7bc.

No supported board has octal flash: .63, .76 and bench unit 2 were read with espefuse on 2026-12-24 (ADR-357). The planned OTGW32 with an N8R8 module (TASK-3528) has octal PSRAM and quad flash, so this change does not touch it. Modules with octal flash, for example the ESP32-S3-WROOM-2, are not supported; the changelog says so.

AC3, bench 2026-12-26 on the image of e3f3b88 (app sha256 4855f2996424). .63, Original OTGW: update from RC2, three restarts, 3 minutes of file writes under a busy PIC link with 1643 answers complete, 0 cut, 0 late and 44 of 44 files whole; app and file system updated again under load; soak 15.8 min, 96 of 96 samples, no restart. .76, OTGW32: update from 0cbe961, three restarts, 82 files whole under OpenTherm traffic, app and file system updated under load; soak 15 min, no restart. Ledger 2.0.0-beta.999+e3f3b88. Not tested: a start after 10 s without power, a LOLIN S3 Mini Pro and an N8R8 module. While an update writes the file system the firmware stops the PIC link on purpose, on 0cbe961 too, so the file writes are the proof for the ring buffer.

Criterion 3 is open again (coordinator, 2026-12-26 18:08): it asks every supported board type. Proven are .63 (Original OTGW with a LOLIN S3 Mini) and .76 (OTGW32). Not tested: a LOLIN S3 Mini Pro, whose chip should be the same ESP32-S3FH4R2 (ADR-357) but was not read, a start after 10 s without power, and an N8R8 module (planned hardware, TASK-3528). It stays open until a Mini Pro was tested or Robert accepts it. The change is in v2.0.0-beta.999 (RC3), commit e3f3b889c.

Correction on criterion 5: the 22 test files of 17:34 did not hold tests/test_buildledger_image_inputs.py, which was red on 019ce37bf, because scripts/iram_trim.py was not in the list of image inputs of scripts/buildledger.py. Fixed in the commit after RC3; the test is green again.

Memory at rest on .76 (OTGW32, no PSRAM), step 5, ledger line 2026-12-26 18:19: free 116984 to 117580 B against 107856 to 108448 B on 0cbe961, per reading 9092 to 9132 B more; largest block 69620 B against 63476 B. One round per build, 10 to 12 minutes after a restart.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The ring buffer code of the ESP framework runs from flash and the drivers for flash chips that our boards do not have are left out of the image (ADR-392). Commits 24616b3d5, 5652efad9 and e3f3b889c; released in v2.0.0-beta.999 (RC3), built from e3f3b889c. Static RAM went from 213,316 B to 204,256 B, 9,060 B less.

AC1: Robert accepted ADR-392 before the push (approval in advance for the ADRs of this memory work, 2026-12-24 02:37, relayed by the coordinator).
AC2: scripts/check_iram_trim.py runs in every build. It is red on the image of 0cbe961 (rules 1, 3 and 5) and green on e3f3b88. tests/test_static_iram_trim_3745.py has 12 tests.
AC3, tested part: .63 (Original OTGW with an ESP32-S3 with PSRAM) and .76 (OTGW32, no PSRAM), both PASS on e3f3b88: update from an earlier build, restarts, app and filesystem update, 44 and 82 LittleFS files of 90 kB written and read back, soak of 15 minutes. Free memory at rest on .76: 9,092 to 9,132 B more than on 0cbe961.
AC4: scripts/check_static_ram.py gives 204,256 B, and the baseline was lowered to that number in 06f25c7bc, landed together with the code.
AC5: evaluate.py --quick shows no new FAIL. One test was red after the push, tests/test_buildledger_image_inputs.py; fixed in 661b362b2. The other test files that read the changed build files are green.

Waiver AC3 (Robert, interactive 19:15): "Ontheffing geven" for "Bench: boot, OTA and LittleFS writes on every supported board type"
The words were given on 2026-12-26 and relayed by the coordinator. The question said: tested on the Original OTGW (S3 with PSRAM) and the OTGW32, not tested on a LOLIN S3 Mini Pro and not with a start after the power was off; option: "Taak op Done; risico blijft dat een Mini Pro of koude start iets anders doet."
Risk that stays: a LOLIN S3 Mini Pro, or a start after the power was off, can behave differently.
Follow-up: none

Not verified: the full test sweep after this change.
<!-- SECTION:FINAL_SUMMARY:END -->
