---
id: TASK-3745
title: >-
  Move the ESP ring buffer code out of IRAM and drop drivers for flash chips our
  boards do not have, about 8.5 KB internal RAM
status: To Do
assignee: []
created_date: '2026-12-23T12:54:33Z'
updated_date: '2026-12-26T16:08:27Z'
field_updated_at:
  content: '2026-12-26T16:08:27.143Z'
labels:
  - heap
  - build
milestone: 2.0.0
dependencies: []
ordinal: 3704000
workflow_history:
  - at: '2026-12-24T08:22:10Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 5. All boards. (a) ringbuf.c: 4202 B of IRAM to flash. (b) Octal flash and external SPI flash drivers: about 4.3 KB (4208 to 4550 B). Project copies of IDF files on the pattern of ADR-225. (b) means that modules with octal flash are not supported: check TASK-3528 first. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 ADR-392 is accepted by Robert before the push
- [ ] #2 A gate goes red when the IDF version changes or when a ring buffer user runs with the flash cache off
- [ ] #3 Bench: boot, OTA and LittleFS writes on every supported board type
- [ ] #4 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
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
<!-- SECTION:NOTES:END -->
