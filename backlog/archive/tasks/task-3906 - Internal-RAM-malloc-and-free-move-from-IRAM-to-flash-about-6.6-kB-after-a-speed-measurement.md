---
id: TASK-3906
title: >-
  Internal RAM: malloc and free move from IRAM to flash, about 6.6 kB, after a
  speed measurement
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-27T08:21:47Z'
updated_date: '2026-12-27T20:33:59Z'
field_updated_at:
  status: '2026-12-27T10:19:02.471Z'
  assignee: '2026-12-27T08:28:31.960Z'
  content: '2026-12-27T20:33:59.490Z'
labels:
  - heap
  - build
milestone: 2.0.0
dependencies:
  - TASK-3905
priority: high
ordinal: 3862000
workflow_history:
  - at: '2026-12-27T08:22:06Z'
    status: To Do
  - at: '2026-12-27T10:18:54Z'
    checked: {ac: [4]}
  - at: '2026-12-27T10:18:56Z'
    checked: {ac: [5]}
  - at: '2026-12-27T10:18:59Z'
    checked: {ac: [7]}
  - at: '2026-12-27T10:19:02Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T10:21:49Z'
    checked: {ac: [2]}
  - at: '2026-12-27T12:51:59Z'
    unchecked: {ac: [5]}
  - at: '2026-12-27T15:18:06Z'
    checked: {ac: [1, 8]}
  - at: '2026-12-27T15:28:51Z'
    checked: {ac: [5]}
  - at: '2026-12-27T17:06:30Z'
    unchecked: {ac: [5]}
  - at: '2026-12-27T17:17:57Z'
    checked: {ac: [5]}
  - at: '2026-12-27T20:31:31Z'
    unchecked: {ac: [5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposal 3 of the memory report of 2026-12-27, to be done after TASK-3905. libheap.a: tlsf 4049, heap_caps_base 818, heap_caps 773, multi_heap_poisoning 533 and multi_heap 476 B, together 6649 B. ESP-IDF has the option HEAP_PLACE_FUNCTION_INTO_FLASH. The figures are computed from the ELF of beta.1017 and a linker map that may be of another commit; nothing was built or measured.

Condition of Espressif: no interrupt asks for memory while the flash cache is off. An audit of 2026-12-23 points at the WiFi interrupt, which is installed outside the normal allocation; whether it calls the heap code is not known.

Each malloc gets slower when its code is not in the cache. That is why that audit called it not worth it.

Robert, typed in the otgw-heap session, 2026-12-27, 09:15: "Voer voorstel 1, 2 en 3 uit. En taak 3755. Allemaal een RC5. Dus ja, ga je voorstellen uitwerken." Confirmed interactively in the coordinator session, 09:17: "Ja, 1+2+3 in RC5". The option said: RC5 comes about 1 to 2 days later (an estimate), the three stable days start after that, about 19 kB gained.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 An ADR for this change is accepted by Robert before it goes to dev
- [x] #2 It is shown that no interrupt that can run while the flash cache is off asks for or frees memory, the WiFi interrupt included. When that cannot be shown, the change is not made
- [ ] #3 The speed before and after is measured on a unit: malloc and free, the response times of the web page and REST, and the OpenTherm timing. The result that would stop the change is written down before the measurement
- [x] #4 A check on the linker map fails the build when the heap code is in the wrong place; shown red once
- [ ] #5 check_static_ram.py before and after on the same commit base is in the notes, and the limit is lowered in the same change
- [ ] #6 Bench on an Original OTGW with an ESP32-S3 module (with PSRAM) and on an OTGW32 (without PSRAM): OTA and file writes under load, without a restart or crash log
- [x] #7 python evaluate.py --quick shows no new FAIL
- [x] #8 The gain in internal memory is measured for each commit apart, before and after on the same base, not only computed. A commit without a measured gain is not merged
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
From otgw-heap, 2026-12-27, 09:58: ADR-426 (Proposed, not written into the repository yet) belongs to this task. The number was given out by The Boss at 09:57.

Criterion 2, static analysis of the image of beta.1017 and the ROM, not a measurement: the WiFi interrupt and the Bluetooth interrupts of a passive scan do not reach malloc or free. The Bluetooth interrupt for advertising does: r_lld_adv_frm_isr, r_lld_adv_adv_data_set, r_ble_util_buf_adv_tx_free, r_emi_free_em_mapping_by_offset, free. Our firmware only scans. The build check refuses an image that can advertise. Evidence: OTGW-field-data/_evidence/ram-20261227/isr_heap_proof.py and isr_heap_proof.txt.

Criterion 3, the limits that stop the change are written down before any measurement: OTGW-field-data/_comms/bench-plan-rc5-ram.md, part 2.

Robert, typed in the coordinator session, 2026-12-27, 10:21: "Voer alleen memoryverbeteringen uit door heap die echt aangetoond zijn dat ze winst opleveren." The last criterion holds this.

otgw-heap, 2026-12-27: AC4: scripts/check_heap_flash.py gives 65 errors on the image of beta.1020, where the heap code is still in internal memory, and is green in the build of beta.1023.

otgw-heap, 2026-12-27: AC5: beta.1022 against beta.1023: static internal RAM 189368 -> 182744 B (-6624 B), the free memory starts 6656 B lower, .ino.bin 2371088 -> 2370992 B (-96 B).

otgw-heap, 2026-12-27: AC7: evaluate.py --quick 115 passed, 0 failed; 76 affected tests passed (tests1023.txt).

otgw-heap, 2026-12-27: The speed is not measured yet; when it passes a stop limit in ADR-426, the commit goes out.

Read back by otgw-docs, 2026-12-27: check_heap_flash.py, run on the images of beta.1020, 1021, 1022 and 1023, gives 65, 65, 65 and 0 errors; the free memory starts at 0x3fcb28b8 in 1022 and at 0x3fcb0eb8 in 1023, 6656 B lower. evaluate.py was not run again. Evidence: OTGW-field-data/_evidence/ram-20261227.

otgw-heap, 2026-12-27, for #2: evidence isr_heap_proof.txt and isr_roles.txt in OTGW-field-data/_evidence/ram-20261227/, reviewed by otgw-docs on 2026-12-27: shown for firmware that only scans over Bluetooth; scripts/check_heap_flash.py refuses an image that can advertise, connect or synchronise. Limit: this is an analysis of code, not a trial on a unit.

2026-12-27, for #2: ADR-426 was extended after the tick (a32c42526, not on dev yet) with esp_event_isr_post_to, a function for interrupts that calls free itself. That call never runs, because an event posted from an interrupt has no allocated data. WiFi has now been followed by two agent sessions, each with its own scripts (otgw-heap and otgw-dev-2); Bluetooth in full by otgw-heap and in part by otgw-dev-2. The second analysis tried to refute the conclusion and did not. Evidence: OTGW-field-data/_evidence/review-rc5-1023. The tick stays. Not shown on a unit. Read back by otgw-docs: the text, the output of the second analysis, and esp_event.c of our ESP-IDF at the cited lines; the machine code was not read again. The bench now also reports max_late_us for each run.

2026-12-27, bench of beta.1039+2b300d1 (TASK-3905 and TASK-3906 together) on an Original OTGW with an ESP32-S3 module (PSRAM): 541 uploads of 90000 B, each read back with the right sha256, while Bluetooth was scanning (sensors heard again 45, 23 and 19 times); 38 settings saved; firmware and web files updated; 141 PIC commands sent and 141 right answers; soak 15.8 min, 96 of 96 samples. No unasked restart, crash log empty, no broken file. Not tested: real OpenTherm traffic, because nothing is connected to this board; the lines came from the built-in replay. Criterion 6 stays open: the OTGW32 half. Ledger of beta.1039+2b300d1, 13:49.

Tick of criterion 5 taken away on 2026-12-27, on a question of otgw-heap. The measurement before and after on the same base is in the notes, but the limit is not lowered yet: commit 2b300d1a6 says that scripts/static_ram_baseline.json stays at 199544 B until the build of RC5. otgw-dev records the limit once, after the last merge into lane/rc5. The criterion can be ticked when that lower limit stands in the same set of commits that goes to dev.

ADR-426 accepted by Robert together with ADR-424, interactive in the coordinator session, answer read back from the session log of 2026-12-27 15:15 UTC: "Beide nu accepteren". The question said: gain proven on an OTGW32; load trial passed on an Original OTGW; not measured yet are the speed and the load trial on an OTGW32, where the safety rests on the analysis of the code for now. This is no waiver: the open criteria stay open.

Criterion 8. 2026-12-27, free internal memory at rest on an OTGW32 without PSRAM, nothing connected, beta.1023 against beta.1022, three starts per build in turns, median of 5 minutes per start: 139884 to 146472 B, so 6588 B more (6656 B computed from the builds). Largest spread between starts of one build in the series 28 B. No unasked restart, crash log empty. Measured on the measuring builds, not on the commits as they stand on the new base. Evidence: OTGW-field-data/bench-unit2/ram/rest (results.json, run.out) and the ledger, 16:07.

Criterion 5 ticked again on 2026-12-27. The limit in scripts/static_ram_baseline.json went from 199544 to 181776 B in 4e8192a7e, measured on beta.1042+754da91 with everything of RC5 in it. TASK-3905 and TASK-3906 together are 16800 B of that (beta.1033, 198576 B, to beta.1042). This task is beta.1042, 0c01be07a, in the same set of commits on lane/rc5, which goes to dev as a whole; on this date it is still local. When one of the two is taken out before that, this tick has to go again.

2026-12-27, 18:06: this change does not go into RC5. Limit 3 of ADR-426 (the extra time of malloc and free may take at most 1 % of one core) is passed. Measured on an OTGW32 without PSRAM in the order before, after, before, after: 1.242 and 1.199 % at rest, 5.918 and 6.006 % under load. One malloc plus free at p99 stayed under its limit of 1 ms: at most 0.887 ms. The mean malloc at rest went from about 2250 to 26000 and 25000 cycles, the mean free from about 1000 to 32500. Measured with probe images 2.0.0-beta.9822+bee3cd7 (before) and 2.0.0-beta.9823+cc0afbd (after), which hold the same change, not with beta.1039 or beta.1042 themselves.

The coordinator took beta.1042 back as candidate for RC5 for this reason; the next one comes without this change. ADR-426 stays Accepted: its text says that this result stops the change. Criterion 5 is open again, because the limit of 181776 B in 4e8192a7e no longer holds. Criterion 3 stays open: the cost of malloc and free is measured, but no result for the web page, REST and the OpenTherm timing is in these notes. The gain (criterion 8) was measured and stays true. What happens with this task is not decided. Evidence: OTGW-field-data/bench-unit2/ram/cost/run.out and the ledger of beta.1039+2b300d1, 18:05.

2026-12-27, 18:16: the two notes of 18:06 are overtaken. This change stays in RC5, beta.1042+754da91 is the candidate again, and the limit of 181776 B in 4e8192a7e holds again, so criterion 5 is ticked. The lane is still local.

Waiver AC3, only for the load limit (Robert, interactive 18:14, 2026-12-27T17:14:52Z): "Accepteren en de resultaten accepteer ik. Dus dit blijft erin." for "the extra time of malloc and free, times the measured calls per second, is more than 1 % of one core" (limit 3 of ADR-426). He saw: 1.2 % at rest, 5.9 to 6.0 % under load, limit 1 %. Risk that stays: a malloc or free takes about 8 to 35 times as long on average, the longest single free took 40.7 ms (once, under load; 3.7 and 5.5 ms before the change), and it is not known what that does to the web page, REST and the OpenTherm timing. Follow-up task: none; that measurement is the rest of criterion 3, which stays open.

2026-12-27, 21:28: this change is taken out again and does not go out with RC5. Robert, typed in the coordinator session (2026-12-27T20:28:36Z): "Kunnen we 3906 terugdraaien want het lijkt erop dat dit slecht werkt." RC5 becomes beta.1043+4feebba, the same program without this change. The waiver of 18:14 for limit 3 of ADR-426 no longer holds. Criterion 5 is open again, because the limit of 181776 B holds only with this change; without it the limit is 188400 B. The status of ADR-426 stays Accepted until Robert decides; what happens with this task is not decided.

Measured before that decision, on an OTGW32 without PSRAM, 10 minutes of uploads of 60 kB per run: 436 and 435 uploads with this change (beta.1042) against 502 and 485 without it (beta.1043), about 12 % fewer, while the computer was busy with other tests; 96 and 102 OpenTherm gaps over 1.15 s with it, 98 and 96 without it. By the rule written down beforehand an effect on the gaps is not shown; a small effect is not ruled out. The page and REST were not measured apart. Evidence: OTGW-field-data/bench-unit2/ram/rc5/ctrl.json.

Closed on 2026-12-27. Robert, interactive in the coordinator session (2026-12-27T20:31:15Z): "Intrekken, taak sluiten (Recommended)", on the question what to do with ADR-426 and this task. The option said: the ADR is withdrawn with the figures, this task lapses, and nobody tries this again without seeing the figures. ADR-426 is now Deprecated. This replaces the line above that the status stays Accepted.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Dropped, not Done: the change was built and measured, and taken out again before any public release. Reason, in the words of Robert (2026-12-27): "Kunnen we 3906 terugdraaien want het lijkt erop dat dit slecht werkt." and "Intrekken, taak sluiten (Recommended)". It gained about 6.6 kB of internal memory. The price on an OTGW32: malloc and free took 1.2 % of one core at rest and 6.0 % under load (limit 1 %), and 8 to 35 times as long on average. In 10 minutes of uploads there were about 12 % fewer uploads with it; the cause of that was not measured. Criteria 3, 5 and 6 are open and lapse with the task. RC5 (beta.1043) goes out without this change; TASK-3905 stays in.
<!-- SECTION:FINAL_SUMMARY:END -->
