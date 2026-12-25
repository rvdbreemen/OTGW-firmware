---
id: TASK-3108
title: >-
  Tester request: keep the Monitor graph history across a firmware upgrade
  (indigo_light, #alpha-testing 1575559464507936870)
status: Done
assignee:
  - '@otgw-architect'
created_date: '2026-11-26T17:11:00Z'
updated_date: '2026-12-25T11:55:00Z'
field_updated_at:
  content: '2026-12-25T11:55:00.091Z'
  status: '2026-12-25T11:55:00.091Z'
labels:
  - tester-request
  - webui
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1032000
workflow_history:
  - at: '2026-12-25T11:55:00Z'
    from: To Do
    status: Done
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester request, input only (needs-maintainer-ok): indigo_light asks to retain graph data when loading new firmware. Facts from origin/dev: the Monitor graph history is RAM only (ADR-193; ADR-245: 7 days on PSRAM boards, 5046 slots of 120 s, a reboot empties it); ADR-245 line 150 lists 'a flash copy every 15 minutes' as Option B, not chosen, no reason recorded. A firmware or filesystem OTA therefore empties the graph today. ADR-233 shows a precedent for keeping small state across a filesystem OTA (RTC snapshot), but the ring is about 70 KB, too large for RTC slow memory; a flash copy before the OTA restart is a candidate, flash wear and the filesystem OTA overwriting LittleFS are open questions. Reply posted by the communication officer: noted, no promise.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Maintainer decision recorded: do we want it (yes or no) and for which boards (PSRAM only?)
- [ ] #2 If yes: options compared with measured sizes and flash writes per upgrade (RTC snapshot not possible at about 70 KB; flash copy at OTA time vs every 15 min), with an ADR amending ADR-245
- [ ] #3 Implementation with a host test and a bench check that the graph survives an app OTA and a filesystem OTA (or the documented limit)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Maintainer decision 2026-11-26 (Robert, interactive session): research for 2.1.0, not 2.0.0. The label needs-maintainer-ok is removed; milestone 2.1.0 and priority low stay.

Scope: compare the options with measured numbers (a flash copy of the ring before the OTA restart against a flash copy every 15 minutes; PSRAM boards only) including flash wear per upgrade and per day, then write an ADR that amends ADR-245.

Assignee later: architect.

2026-12-07 01:00 otgw-architect: options compared with numbers in OTGW-field-data/_comms/task3108_graph_history_across_upgrade_2026-12-07.md. Key facts (origin/dev a55a139e2): ring 5046 x 18 B = 90,828 B = 23 LittleFS blocks (92 KiB); LittleFS headroom is 8 KiB (beta.563 build log: 536 KiB assets + 96 KiB reserve <= 640 KiB; the reserve is already allocated to named files, build.py:1008-1021); the partition table fills the 4 MiB flash; a filesystem OTA rewrites the partition. So a flash copy (at OTA time or every 15 min) does not fit and does not survive a filesystem OTA; every 15 min would also cost about 2,208 block erases per day. Only a browser round trip (the update page saves /api/v2/graph/history and posts it back after the reboot) survives both OTA kinds with no flash writes. AC1 question for Robert on the morning list (recommendation: yes, the browser round trip, PSRAM boards only). AC2 waits for that answer; no ADR written yet.

2026-12-10 backlog audit (otgw-docs, read-only check at origin/dev 8c44a9278): back to To Do. No code exists and nobody is working on it. It waits on Robert's decision for AC1 (do we want the Monitor graph history kept across a firmware upgrade, and for which boards).

2026-12-25: TASK-3855 (2.0.0) keeps the graph history in the browser, so in that one browser the graph is still there after an update. It does not put the history back in the gateway. The decision of this task stays open.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed without firmware work. Robert, interactive, between 12:49 and 12:53, exact minute not recorded, 2026-12-25: "Sluiten (Recommended)". Reason: the store in the browser of TASK-3855 covers the wish in the same browser.

Criterion 1: met. The decision is no: the gateway itself does not keep the graph history over an update, on any board.
Criteria 2 and 3: not built, waived with the lines below. The comparison of the options of 2026-12-07 stays in the notes.

Waiver AC2 (Robert, interactive, between 12:49 and 12:53, exact minute not recorded): "Sluiten (Recommended)" for "If yes: options compared with measured sizes and flash writes per upgrade (RTC snapshot not possible at about 70 KB; flash copy at OTA time vs every 15 min), with an ADR amending ADR-245"

Waiver AC3 (Robert, interactive, between 12:49 and 12:53, exact minute not recorded): "Sluiten (Recommended)" for "Implementation with a host test and a bench check that the graph survives an app OTA and a filesystem OTA (or the documented limit)"

What stays: after an update or a restart the history in the gateway starts empty. Another browser, another device or another address of the same gateway then shows no earlier graph. TASK-3855 is not built yet, so until then nothing changes for the user.
Follow-up: TASK-3855 (2.0.0, before RC3).
<!-- SECTION:FINAL_SUMMARY:END -->
