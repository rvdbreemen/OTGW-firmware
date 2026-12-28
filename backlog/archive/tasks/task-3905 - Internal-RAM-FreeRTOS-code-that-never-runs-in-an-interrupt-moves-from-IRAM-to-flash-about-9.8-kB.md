---
id: TASK-3905
title: >-
  Internal RAM: FreeRTOS code that never runs in an interrupt moves from IRAM to
  flash, about 9.8 kB
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-27T08:21:36Z'
updated_date: '2026-12-28T05:58:32Z'
field_updated_at:
  status: '2026-12-27T08:29:42.829Z'
  assignee: '2026-12-27T08:28:24.957Z'
  content: '2026-12-28T05:58:32.775Z'
labels:
  - heap
  - build
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3861000
workflow_history:
  - at: '2026-12-27T08:21:44Z'
    status: To Do
  - at: '2026-12-27T08:29:42Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T10:18:33Z'
    checked: {ac: [2]}
  - at: '2026-12-27T10:18:36Z'
    checked: {ac: [3]}
  - at: '2026-12-27T10:18:38Z'
    checked: {ac: [4]}
  - at: '2026-12-27T10:18:40Z'
    checked: {ac: [6]}
  - at: '2026-12-27T12:51:58Z'
    unchecked: {ac: [4]}
  - at: '2026-12-27T15:18:03Z'
    checked: {ac: [1, 7]}
  - at: '2026-12-27T15:28:50Z'
    checked: {ac: [4]}
  - at: '2026-12-27T17:06:34Z'
    unchecked: {ac: [4]}
  - at: '2026-12-27T17:18:00Z'
    checked: {ac: [4]}
  - at: '2026-12-28T05:58:28Z'
    unchecked: {ac: [4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposal 2 of the memory report of 2026-12-27. The FreeRTOS library uses 16587 B of IRAM. ESP-IDF has the option FREERTOS_PLACE_FUNCTIONS_INTO_FLASH: functions that are never called from an interrupt go to flash. The list of components/freertos/linker.lf (tag v5.5) next to our map gives 9779 B. The framework is 5.5.1, so the list of exactly that version must be compared before the build. The figures are computed from the ELF of beta.1017 and a linker map that may be of another commit; nothing was built or measured.

Way: extend our own linker script step (scripts/ble_iram_ld.py, ADR-373) with a check on the map as in ADR-392. The framework itself stays unchanged.

Risk: it touches every task.

Robert, typed in the otgw-heap session, 2026-12-27, 09:15: "Voer voorstel 1, 2 en 3 uit. En taak 3755. Allemaal een RC5. Dus ja, ga je voorstellen uitwerken." Confirmed interactively in the coordinator session, 09:17: "Ja, 1+2+3 in RC5". The option said: RC5 comes about 1 to 2 days later (an estimate), the three stable days start after that, about 19 kB gained.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 An ADR for this change is accepted by Robert before it goes to dev
- [x] #2 The list of moved functions is that of the ESP-IDF version in our framework, and a check on the linker map fails the build when a listed function is in the wrong place; shown red once
- [x] #3 It is shown, from the map or the code, that nothing that runs while the flash cache is off calls a moved function
- [ ] #4 check_static_ram.py before and after on the same commit base is in the notes, and the limit is lowered in the same change
- [ ] #5 Bench on an Original OTGW with an ESP32-S3 module (with PSRAM) and on an OTGW32 (without PSRAM): OTA of firmware and web files, and file writes under load, without a restart or crash log; OpenTherm timing and response times next to those of the build before it
- [x] #6 python evaluate.py --quick shows no new FAIL
- [x] #7 The gain in internal memory is measured for each commit apart, before and after on the same base, not only computed. A commit without a measured gain is not merged
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
From otgw-heap, 2026-12-27, 09:58: ADR-424 (Proposed, not accepted) belongs to this task. Robert has not read it.

Criterion 3, from the code: the callers in internal memory were read in the source of ESP-IDF 5.5.1, and the WiFi and Bluetooth interrupts were followed in the image of beta.1017 and the ROM. They use the FromISR functions, which stay in internal memory. Evidence: OTGW-field-data/_evidence/ram-20261227/. Nothing has been built or run on a unit.

Robert, typed in the coordinator session, 2026-12-27, 10:21: "Voer alleen memoryverbeteringen uit door heap die echt aangetoond zijn dat ze winst opleveren." The last criterion holds this.

otgw-heap, 2026-12-27: AC2: list compared with ESP-IDF commit 9bb7aa84fe, the one in our framework (idf_version_check.txt). scripts/check_freertos_flash.py stopped a real build on a caller that was not on the list, lock_acquire_generic (build1022-red-unknown-caller.log), and gives 126 errors on the image of beta.1020, where the functions are still in internal memory.

otgw-heap, 2026-12-27: AC3: isr_heap_proof.txt, isr_roles.txt, isr_locks.txt and the table in ADR-424. For Bluetooth it is shown for scanning, the only role the firmware uses. Shown from code and calls, not on a unit.

otgw-heap, 2026-12-27: AC4: beta.1021 against beta.1022: static internal RAM 199544 -> 189368 B (-10176 B), the free memory starts 9984 B lower, .ino.bin 2370352 -> 2371088 B (+736 B).

otgw-heap, 2026-12-27: AC6: evaluate.py --quick 115 passed, 0 failed; 66 affected tests passed (tests1022.txt).

Read back by otgw-docs, 2026-12-27: the list of 164 equals linker.lf of our ESP-IDF; check_freertos_flash.py, run on the images of beta.1020, 1021 and 1022, gives 126, 126 and 0 errors; the free memory starts at 0x3fcb4fb8 in 1021 and at 0x3fcb28b8 in 1022, 9984 B lower. #3 was judged on the walk through the calls and on the source, not on a unit. evaluate.py was not run again. Evidence: OTGW-field-data/_evidence/ram-20261227.

2026-12-27, for #3: ADR-424 was extended after the tick (809463296, not on dev yet) with seven FreeRTOS functions that stay in internal memory and use a moved one, and with signal 14 of the WiFi driver. That signal takes a path through flash that was there before this change too; whether it ever comes is not known. WiFi has now been followed by two agent sessions, each with its own scripts (otgw-heap and otgw-dev-2); Bluetooth in full by otgw-heap and in part by otgw-dev-2. The second analysis tried to refute the conclusion and did not. Evidence: OTGW-field-data/_evidence/review-rc5-1023. The tick stays. Not shown on a unit. Read back by otgw-docs: the text, the output of the second analysis, and queue.c of our ESP-IDF at the cited lines; the machine code was not read again.

2026-12-27, bench of beta.1039+2b300d1 (TASK-3905 and TASK-3906 together) on an Original OTGW with an ESP32-S3 module (PSRAM): 541 uploads of 90000 B, each read back with the right sha256, while Bluetooth was scanning (sensors heard again 45, 23 and 19 times); 38 settings saved; firmware and web files updated; 141 PIC commands sent and 141 right answers; soak 15.8 min, 96 of 96 samples. No unasked restart, crash log empty, no broken file. Not tested: real OpenTherm traffic, because nothing is connected to this board; the lines came from the built-in replay. Criterion 5 stays open: the OTGW32 half, and the OpenTherm timing and response times next to those of the build before it. Ledger of beta.1039+2b300d1, 13:49.

Tick of criterion 4 taken away on 2026-12-27, on a question of otgw-heap. The measurement before and after on the same base is in the notes, but the limit is not lowered yet: commit 8fecdfedd says that scripts/static_ram_baseline.json stays at 199544 B until the build of RC5. otgw-dev records the limit once, after the last merge into lane/rc5. The criterion can be ticked when that lower limit stands in the same set of commits that goes to dev.

ADR-424 accepted by Robert together with ADR-426, interactive in the coordinator session, answer read back from the session log of 2026-12-27 15:15 UTC: "Beide nu accepteren". The question said: gain proven on an OTGW32; load trial passed on an Original OTGW; not measured yet are the speed and the load trial on an OTGW32, where the safety rests on the analysis of the code for now. This is no waiver: the open criteria stay open.

Criterion 7. 2026-12-27, free internal memory at rest on an OTGW32 without PSRAM, nothing connected, beta.1022 against beta.1021, three starts per build in turns, median of 5 minutes per start: 129864 to 139884 B, so 10020 B more (9984 B computed from the builds). Largest spread between starts of one build in the series 28 B. No unasked restart, crash log empty. Measured on the measuring builds, not on the commits as they stand on the new base. Evidence: OTGW-field-data/bench-unit2/ram/rest (results.json, run.out) and the ledger, 16:07.

Criterion 4 ticked again on 2026-12-27. The limit in scripts/static_ram_baseline.json went from 199544 to 181776 B in 4e8192a7e, measured on beta.1042+754da91 with everything of RC5 in it. TASK-3905 and TASK-3906 together are 16800 B of that (beta.1033, 198576 B, to beta.1042). This task is beta.1041, d52f7b4bd, in the same set of commits on lane/rc5, which goes to dev as a whole; on this date it is still local. When one of the two is taken out before that, this tick has to go again.

2026-12-27, 18:06: criterion 4 is open again. The limit of 181776 B in 4e8192a7e was measured with TASK-3906 in the build, and that change does not go into RC5 because it is too slow. This task stays in. The criterion can be ticked again when the limit is recorded on the next candidate.

2026-12-27, 18:16: criterion 4 is ticked again. TASK-3906 stays in RC5 on the word of Robert, so the limit of 181776 B in 4e8192a7e, measured on beta.1042+754da91, holds. For this task alone the saving is 10176 B: beta.1033 (198576 B) against beta.1043+4feebba (188400 B), a build without TASK-3906 that was dropped. The lane is still local.

Criterion 5, measured on 2.0.0-beta.1043+4feebba against RC4 (beta.1017), order 1017, 1043, 1017, 1043. OTGW32 without PSRAM: device/info median and p95 +21 %, sat/status median +12 %, loading the page +13 %, no late OpenTherm message. Original OTGW with PSRAM: medians at most +8 %. Updates and file writes under load went well on both, without a restart or crash log. The share of this task was not measured apart: beta.1043 holds more changes since RC4. Evidence: OTGW-field-data/bench-unit2/ram/speed/run.out, bench-63/speed/chain.out and the ledger of beta.1043.

Closed on 2026-12-28. The limit of Robert for RC5 was 20 % slower than RC4. Robert, interactive in the coordinator session: "Flash-stap terugdraaien" (2026-12-28T05:54:07Z) and, on ADR-424 and this task, "Intrekken, taak sluiten" (2026-12-28T05:55:10Z). ADR-424 is now Deprecated. Criterion 4 is open again, because the lower memory limit goes out together with the change.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Dropped, not Done: the change was built and measured, and taken out again before any public release, on the word of Robert (2026-12-28): "Flash-stap terugdraaien" and "Intrekken, taak sluiten". It gained about 10 kB of internal memory. The build with it (beta.1043) answered device/info 21 % slower than RC4 on an OTGW32, against a limit of 20 %; sat/status was 12 % and loading the page 13 % slower. How much of that comes from this change was not measured apart. Criteria 4 and 5 are open and lapse with the task.
<!-- SECTION:FINAL_SUMMARY:END -->
