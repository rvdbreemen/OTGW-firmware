---
id: TASK-3764
title: Switch off WiFi channel state information, about 2.4 KB
status: To Do
assignee: []
created_date: '2026-12-23T15:11:02Z'
updated_date: '2026-12-29T19:44:38Z'
field_updated_at:
  content: '2026-12-29T19:44:38.015Z'
labels:
  - heap
  - network
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3723000
workflow_history:
  - at: '2026-12-23T15:12:13Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Channel state information (CSI) is on in the prebuilt default and the firmware never uses it. The saving is calculated from the library configuration and must first be measured. A wrapper route needs an amendment of ADR-185. The receive and transmit buffer counts stay out of this change. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings libs-config-4. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The build proves that the CSI flag is off
- [ ] #2 Bench on both boards: free internal heap directly before and after esp_wifi_init differs by about 2.4 KB between the two builds; otherwise the change is dropped
- [ ] #3 Bench on both boards: WiFi throughput and reconnect are not worse
- [ ] #4 The ADR text the chosen route needs is accepted by Robert before the push
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
