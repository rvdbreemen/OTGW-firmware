---
id: TASK-3768
title: MQTT receive data is buffered twice, about 1.4 KB for the whole session
status: To Do
assignee: []
created_date: '2026-12-23T15:19:12Z'
updated_date: '2026-12-29T19:44:42Z'
field_updated_at:
  content: '2026-12-29T19:44:42.494Z'
labels:
  - heap
  - mqtt
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3727000
workflow_history:
  - at: '2026-12-23T15:22:30Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
espMqttClient has a static receive buffer of 1440 B and the Arduino NetworkClient keeps a second one of 1436 B on the heap for the whole session. Read from the socket without the second buffer. The change goes into our fork first, per ADR-264. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings mqtt-ha-1. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The fork has a new tag and its provenance record and test follow
- [ ] #2 A host test covers no data, a closed connection and a socket error
- [ ] #3 Bench on both boards: a large retained message, a broker restart and the Home Assistant discovery work as before
- [ ] #4 Free heap in an MQTT session before and after is measured
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
