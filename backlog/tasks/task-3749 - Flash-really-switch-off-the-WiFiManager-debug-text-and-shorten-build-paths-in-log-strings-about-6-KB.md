---
id: TASK-3749
title: >-
  Flash: really switch off the WiFiManager debug text and shorten build paths in
  log strings, about 6 KB
status: To Do
assignee: []
created_date: '2026-12-23T12:57:24Z'
labels:
  - flash-size
  - build
milestone: 2.1.0
dependencies: []
ordinal: 3708000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
(a) WM_NODEBUG is defined in networkStuff.h:41 and does not reach the library; as a build flag it removes at least 3441 B. (b) -fmacro-prefix-map removes about 2617 B of build paths from log strings. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Setup portal and one reconnect work as before on the bench
- [ ] #2 The image holds no absolute build path
- [ ] #3 App image size (.ino.bin) before and after on the same commit base is recorded
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->
