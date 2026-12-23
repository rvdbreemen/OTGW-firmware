---
id: TASK-3747
title: >-
  Flash: replace the second printf engine and shorten the ESP error-name table,
  about 20 KB
status: To Do
assignee: []
created_date: '2026-12-23T12:56:00Z'
labels:
  - flash-size
  - build
milestone: 2.1.0
dependencies: []
ordinal: 3706000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
(a) _vfprintf_r is a second copy of the printf engine, used only by prebuilt code: about 13.1 KB. The wrapper must not allocate memory, because the heap code itself prints. (b) esp_err_to_name table: about 7 KB. Cost: framework log lines then more often show a number, and lines that print only the name (Bluetooth, LEDC) need their names kept. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The map shows no libc_a-vfprintf.o and no esp_err_to_name.c.obj
- [ ] #2 The wrapper truncates or writes in chunks and never allocates (test)
- [ ] #3 Boot log and one core dump on the bench are still readable
- [ ] #4 App image size (.ino.bin) before and after on the same commit base is recorded
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->
