---
id: TASK-3746
title: >-
  Flash: leave out the unused PPP stack, SmartConfig and network provisioning
  with link-time stubs, about 24.8 KB
status: To Do
assignee: []
created_date: '2026-12-23T12:55:15Z'
labels:
  - flash-size
  - build
milestone: 2.1.0
dependencies: []
ordinal: 3705000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
PPP about 19.6 KB (8 symbols), SmartConfig and provisioning about 5.2 KB flash plus 217 B RAM (6 symbols). The prebuilt libraries refer to them, the firmware never uses them. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The linker map shows no PPP, SmartConfig or provisioning member any more
- [ ] #2 A gate ties the stubs to the IDF version, as ADR-225 does
- [ ] #3 Bench: WiFi connect, reconnect, the setup portal and Ethernet work as before
- [ ] #4 App image size (.ino.bin) before and after on the same commit base is recorded
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->
