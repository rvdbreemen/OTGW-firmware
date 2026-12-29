---
id: TASK-3766
title: >-
  Web: smaller header, route, send and webhook job buffers, about 1.7 KB static
  and 1.8 KB per small answer
status: To Do
assignee: []
created_date: '2026-12-23T15:13:24Z'
updated_date: '2026-12-29T19:44:40Z'
field_updated_at:
  content: '2026-12-29T19:44:40.916Z'
labels:
  - heap
  - web
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3725000
workflow_history:
  - at: '2026-12-23T15:15:21Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Header area (750 B), webhook job slot (647 B), route words (224 B), a second copy of the CORS origin (128 B); a small answer with a known length gets a 2872 B send buffer (1797 B too much). The REST snapshot in PSRAM (web-rest-11, 1816 B, boards with PSRAM) waits for TASK-3692 and needs an amendment of ADR-263 and ADR-053. Each part is its own commit. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings web-rest-6, web-rest-7, web-rest-11, web-rest-13, web-rest-14, gap-6. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A header that does not fit is dropped whole and logged, never cut; tested with an Origin of 159 characters
- [ ] #2 The webhook edge is sent again when the queue is full; a host test is red without that fix
- [ ] #3 Chunked answers keep their present send buffer
- [ ] #4 Bench: page load and device/info on both boards give no new 503
- [ ] #5 scripts/check_static_ram.py before and after shows the saving, and the baseline is lowered in the same change
- [ ] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
