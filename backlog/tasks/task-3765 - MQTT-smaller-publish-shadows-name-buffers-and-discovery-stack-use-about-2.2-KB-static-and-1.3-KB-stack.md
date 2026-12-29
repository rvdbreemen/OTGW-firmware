---
id: TASK-3765
title: >-
  MQTT: smaller publish shadows, name buffers and discovery stack use, about 2.2
  KB static and 1.3 KB stack
status: To Do
assignee: []
created_date: '2026-12-23T15:12:14Z'
updated_date: '2026-12-29T19:44:39Z'
field_updated_at:
  content: '2026-12-29T19:44:39.368Z'
labels:
  - heap
  - mqtt
milestone: 2.1.0
dependencies: []
references:
  - TASK-3792
priority: medium
ordinal: 3724000
workflow_history:
  - at: '2026-12-23T15:13:23Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Publish shadows of SAT topics (1296 B, sat-9 is part of it), last-sent slots that no message uses (376 B), identity and topic buffers larger than their longest content (375 B), a second static topic buffer (200 B). Zone discovery keeps two buffer sets on the loop stack at once (1305 B). What is published stays the same. ADR-111 and ADR-006 apply. Each part is its own commit. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings mqtt-ha-2, mqtt-ha-3, mqtt-ha-4, mqtt-ha-5, mqtt-ha-7, sat-9. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host tests compare old and new publish decisions, also for a topic that is silent for longer than the new timer can count, and across the wrap of millis()
- [ ] #2 Each smaller buffer has a static_assert against the longest possible content
- [ ] #3 ADR text that a part needs is accepted by Robert before that part is pushed
- [ ] #4 scripts/check_static_ram.py before and after shows the saving, and the baseline is lowered in the same change
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
