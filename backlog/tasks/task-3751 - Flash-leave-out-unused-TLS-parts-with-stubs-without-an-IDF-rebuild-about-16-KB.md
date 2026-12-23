---
id: TASK-3751
title: >-
  Flash: leave out unused TLS parts with stubs, without an IDF rebuild, about 16
  KB
status: To Do
assignee: []
created_date: '2026-12-23T12:58:51Z'
labels:
  - flash-size
  - build
milestone: 2.1.0
dependencies: []
ordinal: 3710000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TLS server handshake 6.7 KB, Camellia 4.1, ARIA 3.5, PKCS12 and PKCS5 2.4. Same group as the trim parked in TASK-2980; the new point is the stub method, which needs no hybrid IDF build. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An ADR (new, or an extension of ADR-225) is accepted by Robert before the push
- [ ] #2 Bench: remote telemetry upload and a refused certificate on a PSRAM board, WiFi with WPA2 and WPA3
- [ ] #3 App image size (.ino.bin) before and after on the same commit base is recorded
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->
