---
id: TASK-3560
title: >-
  Gateway mode: optionally request selected extra Data-IDs (18 CH pressure, 26
  DHW temperature) when the thermostat never asks
status: To Do
assignee: []
created_date: '2026-12-18T07:30:43Z'
updated_date: '2026-12-18T07:38:56Z'
labels:
  - needs-maintainer-ok
  - tester-request
  - github-not
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1459000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tester with a Nefit boiler on OT-Direct (OTGW32) reports Data-ID 18 and Data-ID 26 empty in gateway mode and visible in master mode. His screenshot shows OT Support cell 18, value 2.10 bar, Boiler Read ack, thermostat row empty. His hypothesis: the thermostat never asks, so the gateway could ask itself. Known in code: OT-Direct implements PM= for any Data-ID 0-255 (OTDirect.ino:2090-2095); the answers of ID 18 and ID 26 are parsed (OTGW-Core.ino:5333 and :5344); ADR-224 reads ID 28 in a thermostat slot as a precedent. Not verified: that his boiler answers 18 and 26 in gateway mode, his firmware version, and how often the gateway may ask without disturbing the thermostat slot timing.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Decision recorded: Robert's four answers (interactive, 2026-12-18 08:35) are quoted in the notes
- [ ] #2 ADR via adr-kit, status Proposed (never self-accepted, Robert's yes needed), covering setting name, ID list format, slot rule, probe rule and the REST, MQTT and UI surface
- [ ] #3 Host test of the slot and probe state machine, shown red first, then green
- [ ] #4 Bench on an OT-Direct unit with a boiler that answers ID 18 and 26, or the emulator, with a capture showing no thermostat frame disturbed (frame counts before and after)
- [ ] #5 Tester capture from berserker_4e4c (or any Nefit boiler) when available
- [ ] #6 Settings UI text in English
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Origin: this is a request from a tester, not a decision and not released. Labelled needs-maintainer-ok until Robert decides.

Milestone 2.1.0 (not 2.0.0). Created by otgw-poc-dev at the coordinator's request, 2026-12-18 08:30. No code, build, bench or push done.

Decision, Robert, interactive 2026-12-18 08:35 (via the coordinator, AskUserQuestion), question 1 principle. His pick: "Ja, opt-in met eigen ID-lijst". Reading: a new setting, default off, the user chooses the Data-IDs, in OT-Direct gateway mode only (no change for anyone else).

Question 2 timing. His pick: "Alleen in vrij slot, met terugval". Reading: only after a completed thermostat exchange, at most 1 extra request per round, stop when the thermostat or the boiler falters (precedent ADR-224).

Question 3 evidence per ID. His pick: "Eerst één proefvraag, daarna alleen als ondersteund". Reading: one probe per ID; Unknown-DataID or Data-Invalid stops it for that ID and the result is remembered.

Question 4 release. His pick: "2.0.0" (milestone changed from 2.1.0 to 2.0.0). The recommendation put to him was 2.1.0. Risk that stays: OT-Direct slot timing is under investigation, so the design and an ADR (Proposed) come first, before any code.

Owner left unassigned; the coordinator assigns otgw-dev after TASK-3537 is pushed. Still a tester request, not released.
<!-- SECTION:NOTES:END -->
