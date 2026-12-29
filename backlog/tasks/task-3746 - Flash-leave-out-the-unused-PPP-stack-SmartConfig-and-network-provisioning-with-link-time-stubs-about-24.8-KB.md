---
id: TASK-3746
title: >-
  Flash: leave out the unused PPP stack, SmartConfig and network provisioning
  with link-time stubs, about 24.8 KB
status: To Do
assignee: []
created_date: '2026-12-23T12:55:15Z'
updated_date: '2026-12-29T19:44:22Z'
field_updated_at:
  content: '2026-12-29T19:44:22.312Z'
labels:
  - flash-size
  - build
milestone: 2.1.0
dependencies:
  - TASK-3797
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
ordinal: 3705000
workflow_history:
  - at: '2026-12-24T01:31:14Z'
    checked: {ac: [7]}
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
- [ ] #6 NAPT, the sharing of an internet connection through the access point, is stubbed in the same file: ip_napt_forward returns ERR_OK, ip_napt_recv does nothing, ip_napt_enable_netif reports failure. ip4_napt is gone from the map; about 3,450 B extra, calculated.
- [x] #7 ADR-387 is accepted by Robert before the push.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24: milestone from 2.1.0 to 2.0.0, after RC2. Robert, interactive in the coordinator session, read back 02:05: "Ja, na RC2 in 2.0.0 (Recommended)".

AC7: ADR-387 is accepted. Robert, interactive in the coordinator session, 2026-12-24 02:16: "ADR-387 (Recommended),ADR-388 (Recommended),ADR-389 (Recommended),ADR-390 (Recommended)". Accepted on dev since 52bbcdcb4.

Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
