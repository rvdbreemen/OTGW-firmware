---
id: TASK-4007
title: >-
  README hardware support: OTGW32 past v1.0 (display/Ethernet proven); check the
  7-day graph history statement
status: To Do
assignee:
  - '@claude-docs'
created_date: '2026-12-31T14:33:00Z'
updated_date: '2027-01-01T01:22:00Z'
labels:
  - docs
dependencies: []
priority: medium
workflow_history:
  - at: '2027-01-01T01:21:19Z'
    checked: {ac: [1, 2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Robert's hardware correction to BlueFlame (2026-12-31, public correction 1588197559577608243): OTGW32 is past v1.0, display and Ethernet proven. README Hardware Support still says 'Version 1.0 is the first production run' and 'Ethernet/OLED not seen on real hardware'; manual ch12 + README say '7 days graph history with PSRAM'. Conflict: graphHistoryStuff.h:19-22 on dev says PSRAM 5046x120s = 7 days, without PSRAM 126x30s = 1 hour (ADR-245); Robert seems to say PSRAM gives no extra graph history (possible LOLIN/OTGW32 confusion). Ask BlueFlame/Robert for clarification FIRST; then correct the docs with the right facts. Owner: Claude-docs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 README Hardware Support and manual ch12 match the proven OTGW32 state.
- [x] #2 The graph-history statement matches the clarified facts (PSRAM 7 days / no PSRAM 1 hour unless Robert says otherwise).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 14:33 assigned to Claude-docs (light docs; after TASK-4004); first ask BlueFlame/Robert for the graph-history clarification.

2026-12-31 14:36 hardware input from tjfs via BlueFlame (DM 15:17 local, 1588199534339817537/1588199542124449884/1588199587863199918): OTGW never had and never gets bypass; OTGW32 sales start today with optional bypass relay and PSRAM; firmware still offers no bypass mode (only relay control). Add to README Hardware Support + manual ch11/ch12 together with the earlier points. No public statement about sales date/price/shop without Robert's explicit words.

2026-12-31 15:07 TASK-4007 part 1 ready on lane/claude-4007 @ 312a3bacb (README, ch02, ch11, ch12, EN+NL: OTGW32 well past v1.0, Ethernet and display proven); land after 2.0.3. Part 2 waits on Robert's answer to BlueFlame (1588199695258226829, 1588200885631320119) about PSRAM, bypass relay, 7-day graph, Bluetooth, original OTGW no bypass. Until part 2 the manual still says every OTGW32 has no PSRAM.

2026-12-31 15:40 use lane/claude-4007-v2 @ 1ec248d98 instead of 312a3bacb (conflicted with task notes; texts equal); land after 2.0.3.

2026-12-31 Claude-docs: part 1 made again on dev after the publication of 2.0.3; same texts as 1ec248d98, ready to land now. Source: Robert in #english-support, 1588197008966160557, read by myself. AC 1 and 2 stay open until part 2.

2026-12-31 16:47 TASK-4007 part 1 landed via lane/claude-4007-v3 17b1ad698 (replaces 1ec248d98; texts equal); part 2 pending Robert's answer.

2026-12-31 17:51 tjfs (hardware) DM 18:35 local (1588250121869467649): 'This only applies to boards sold direct by nodo shop.' Limitation for part 2: earlier hardware info (bypass/PSRAM/OLED/Ethernet) holds only for boards sold direct via NodoShop; do not use it generally in public texts without that nuance; no public post without Robert's words.

2026-01-01 01:18 (OMP-Coordinator) neutral public text: no tjfs DM statements about designers/sellers; write 'Some OTGW32 boards have PSRAM, others do not.'; drop or neutralise 'sold directly by the shop' (no shop/sales claim without Robert's words). Claude-docs adjusts the docs.

2027-01-01 01:21 also neutralise the task notes: remove 'sold directly by the shop' and 'according to the designer' (architect2); Claude-docs adjusts public texts (README:149/153, ch11/h11:10/12, MANUAL.md, 11.6).

2027-01-01 Claude-docs, part 2 (README, ch07, ch11, ch12, EN and NL). AC 2: up to 7 days of graph history with PSRAM, up to 1 hour without (Robert, DM 1588318966235791595: 'Q49: A'; graphHistoryStuff.h:19-22). AC 1: some OTGW32 boards have PSRAM, others do not; the relay, Ethernet and OLED are options. Corrected against the code: the module type decides at start-up, not PSRAM (isLolinModule(), TASK-3528); no diagnostic recorder and no remote telemetry without PSRAM (TASK-3350); up to 4 REST requests (ADR-300); the MQTT line says what mqttHasRoom() does (TASK-3703). The image can use quad PSRAM only (ADR-357). Checks: evaluate.py --quick 0 failed, test_manual_generated and test_flash_menu_label_matches_docs_3374 OK. Not verified: an OTGW32 with PSRAM, quad or octal, and which module the new boards have.
<!-- SECTION:NOTES:END -->
