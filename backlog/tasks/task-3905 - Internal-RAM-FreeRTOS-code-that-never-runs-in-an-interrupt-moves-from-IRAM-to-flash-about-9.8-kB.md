---
id: TASK-3905
title: >-
  Internal RAM: FreeRTOS code that never runs in an interrupt moves from IRAM to
  flash, about 9.8 kB
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-27T08:21:36Z'
updated_date: '2026-12-27T09:23:35Z'
field_updated_at:
  status: '2026-12-27T08:29:42.829Z'
  assignee: '2026-12-27T08:28:24.957Z'
  content: '2026-12-27T09:23:35.047Z'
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
- [ ] #1 An ADR for this change is accepted by Robert before it goes to dev
- [ ] #2 The list of moved functions is that of the ESP-IDF version in our framework, and a check on the linker map fails the build when a listed function is in the wrong place; shown red once
- [ ] #3 It is shown, from the map or the code, that nothing that runs while the flash cache is off calls a moved function
- [ ] #4 check_static_ram.py before and after on the same commit base is in the notes, and the limit is lowered in the same change
- [ ] #5 Bench on an Original OTGW with an ESP32-S3 module (with PSRAM) and on an OTGW32 (without PSRAM): OTA of firmware and web files, and file writes under load, without a restart or crash log; OpenTherm timing and response times next to those of the build before it
- [ ] #6 python evaluate.py --quick shows no new FAIL
- [ ] #7 The gain in internal memory is measured for each commit apart, before and after on the same base, not only computed. A commit without a measured gain is not merged
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
From otgw-heap, 2026-12-27, 09:58: ADR-424 (Proposed, not accepted) belongs to this task. Robert has not read it.

Criterion 3, from the code: the callers in internal memory were read in the source of ESP-IDF 5.5.1, and the WiFi and Bluetooth interrupts were followed in the image of beta.1017 and the ROM. They use the FromISR functions, which stay in internal memory. Evidence: OTGW-field-data/_evidence/ram-20261227/. Nothing has been built or run on a unit.

Robert, typed in the coordinator session, 2026-12-27, 10:21: "Voer alleen memoryverbeteringen uit door heap die echt aangetoond zijn dat ze winst opleveren." The last criterion holds this.
<!-- SECTION:NOTES:END -->
