---
id: TASK-3411
title: >-
  Bench the early Ethernet probe of ADR-335 on an OTGW32 with a working W5500
  (TASK-3339 follow-up)
status: To Do
assignee: []
created_date: '2026-12-11T11:33:21Z'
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
Follow-up of TASK-3339. Robert, interactive 12:26 on 2026-12-11, typed in the coordinator chat: 'OTGW32 ethernet bench gaan we parkeren voor 2.1.0'. Reading by the coordinator (not Robert's words): the hardware bench of the early Ethernet probe on a unit with a working W5500 moves to 2.1.0; everything that needs no Ethernet hardware stays in 2.0.0 (host tests, build, RAM and nm diff, boots on marvin-otgw32 without Ethernet). Why a follow-up: no OTGW32 with a working W5500 is on the bench; marvin-otgw32 reported ethernetpresent false (the bench-tester's read, relayed by the coordinator, not re-read by otgw-docs). Risk that stays: the early path has not run against a real W5500 and cable, so a fault in the link wait, the DHCP wait or the Ethernet-only start of MQTT, mDNS and the WebSocket stays invisible until such a unit runs it. Needs: an OTGW32 with a working W5500 and a cable (owner and unit named by its 4-character name in the task notes). Milestone 2.1.0 and label needs-hardware, the same pattern as TASK-3393: not part of the 2.0.0 stable gate unless Robert says so.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An OTGW32 with a working W5500 and a cable is available for the bench; owner and unit are named in the task notes by the 4-character unit name
- [ ] #2 Bench by otgw-bench-tester on an OTGW32 with W5500 and cable, WiFi credentials cleared: online over Ethernet without the portal, OT-Direct running, the githash reported; the same unit without cable opens the portal; a triple reset opens the portal; ledger lines in OTGW-field-data/_builds/<build>.md
- [ ] #3 Link-up and DHCP time are measured on that unit and the wait value of the early path is set from it; a link without DHCP opens the portal after the wait; ledger lines (the W5500 half of TASK-3339 AC6)
<!-- AC:END -->
