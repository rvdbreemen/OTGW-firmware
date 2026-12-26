---
id: TASK-3411
title: >-
  Bench the early Ethernet probe of ADR-335 on an OTGW32 with a working W5500
  (TASK-3339 follow-up)
status: To Do
assignee: []
created_date: '2026-12-11T11:33:21Z'
updated_date: '2026-12-26T08:56:44Z'
field_updated_at:
  content: '2026-12-26T08:56:44.813Z'
labels:
  - needs-hardware
  - bench
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1345000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3339. Robert, interactive 12:26 on 2026-12-11, typed in the coordinator chat: 'OTGW32 ethernet bench gaan we parkeren voor 2.1.0'. Reading by the coordinator (not Robert's words): the hardware bench of the early Ethernet probe on a unit with a working W5500 moves to 2.1.0; the whole of TASK-3339 later moved to 2.1.0 (Robert's answer to question 14, 'B: naar 2.1.0', 2026-12-11). Why a follow-up: no OTGW32 with a working W5500 is on the bench; marvin-otgw32 reported ethernetpresent false (the bench-tester's read, relayed by the coordinator, not re-read by otgw-docs). Risk that stays: the early path has not run against a real W5500 and cable, so a fault in the link wait, the DHCP wait or the Ethernet-only start of MQTT, mDNS and the WebSocket stays invisible until such a unit runs it. Needs: an OTGW32 with a working W5500 and a cable (owner and unit named by its 4-character name in the task notes). Milestone 2.1.0 and label needs-hardware, the same pattern as TASK-3393: not part of the 2.0.0 stable gate unless Robert says so.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An OTGW32 with a working W5500 and a cable is available for the bench; owner and unit are named in the task notes by the 4-character unit name
- [ ] #2 Bench by otgw-bench-tester on an OTGW32 with W5500 and cable, WiFi credentials cleared: online over Ethernet without the portal, OT-Direct running, the githash reported; the same unit without cable opens the portal; a triple reset opens the portal; ledger lines in OTGW-field-data/_builds/<build>.md
- [ ] #3 Link-up and DHCP time are measured on that unit and the wait value of the early path is set from it; a link without DHCP opens the portal after the wait; ledger lines (the W5500 half of TASK-3339 AC6)
- [ ] #4 On the W5500 unit that came online over Ethernet without stored WiFi, pull the cable at runtime. The unit reaches the AP fallback after its WiFi attempts. Record the time from the pull until the AP is visible. Ledger line
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-12 otgw-docs, on the coordinator's order, text from otgw-architect, checked by otgw-docs. New AC added at the end: ADR-335 (lines 246 to 248, read by otgw-docs) says that when the cable is pulled the unit falls back to the AP fallback after its WiFi attempts, that this is reader evidence and that it is checked again in the implementation task; no AC had it yet (TASK-3339 AC5 and this task's AC2 both boot without a cable). Description made current: old wording, verbatim: "everything that needs no Ethernet hardware stays in 2.0.0 (host tests, build, RAM and nm diff, boots on marvin-otgw32 without Ethernet)". Why: the whole of TASK-3339 moved to 2.1.0 after Robert's answer to question 14 (2026-12-11). No AC ticked, no other AC changed.

2026-12-12 otgw-docs, correction of line numbers. The ADR-335 lines named in the note of 2026-12-12 (cable pulled, falls back to the AP fallback, 'checked again in the implementation task') were read at origin/dev 4a0112457 as lines 246 to 248. At origin/dev 8d3093d56 (+3 lines after line 105) the same bullet is lines 249 to 251. The wording is unchanged; ADR-335 is Proposed and its lines move, so read the text, not the number.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.1.0, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".
<!-- SECTION:NOTES:END -->
