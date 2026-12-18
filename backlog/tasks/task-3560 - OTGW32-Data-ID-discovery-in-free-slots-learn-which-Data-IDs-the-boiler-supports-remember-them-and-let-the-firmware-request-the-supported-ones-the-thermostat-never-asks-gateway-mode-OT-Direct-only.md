---
id: TASK-3560
title: >-
  OTGW32 Data-ID discovery in free slots: learn which Data-IDs the boiler
  supports, remember them, and let the firmware request the supported ones the
  thermostat never asks (gateway mode, OT-Direct only)
status: To Do
assignee: []
created_date: '2026-12-18T07:30:43Z'
updated_date: '2026-12-18T07:50:27Z'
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
- [x] #1 Decision recorded: Robert's answers (interactive, 2026-12-18 08:35 and 08:46-08:47) are quoted in the notes
- [ ] #2 Gating: discovery and extra requests exist on OT-Direct (OTGW32) only; the OTGW Classic and PIC path is untouched (HAS_* flag, a test shows no code path on the PIC build)
- [ ] #3 ADR via adr-kit, status Proposed (never self-accepted, Robert's yes needed), covering setting name, ID list format, slot rule, probe rule, discovery rule, persisted result list and the REST, MQTT and UI surface
- [ ] #4 Persisted result list per Data-ID: supported, unsupported or unknown; written on change only; a reset exists
- [ ] #5 Host test of the slot, probe and discovery state machine, shown red first, then green
- [ ] #6 Bench capture on an OT-Direct unit with a boiler that answers the probed IDs, or the emulator, showing no thermostat frame disturbed (frame counts before and after)
- [ ] #7 Tester capture from berserker_4e4c (or any Nefit boiler) when available
- [ ] #8 Settings UI text in English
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

Scope extension, Robert, interactive 2026-12-18 08:46-08:47 (via the coordinator, CLI), verbatim: "Kijk eens goed naar de OTGW32 Master Mode. Ik zie in de feedback van de gebruiker dat alle message ID's opgevraagd worden in de Master Mode. En dat daarmee ook duidelijk geworden is welke hij ondersteunt. Kan je zo'n Discovery Mode in de OTGW32 inbouwen? Om erachter te komen welke berichten ondersteund worden. En dit dan automatisch in vrije slots runnen. En dat dan onthouden en een lijst opbouwen van alle ondersteunde berichten. Berichten die dan niet door de thermostaat opgevraagd worden, kunnen dan door de firmware opgevraagd worden."

Same session, verbatim: "Deze specifieke Discovery Mode zou dus echt iets zijn voor de OTGW 32 en niet in de OTGW Classic voorkomen."

Task retitled to the discovery scope. The four 08:35 picks stay as constraints: opt-in with own ID list, free slot only with fallback, one probe per ID then only if supported, release 2.0.0. Milestone stays 2.0.0, ADR Proposed first. ACs are a draft; otgw-architect refines the list later.

Coordinator's reading (not Robert's words): discovery is OFF by default (opt-in), because the 08:35 pick 'opt-in' demands it. Robert can overrule.
<!-- SECTION:NOTES:END -->
