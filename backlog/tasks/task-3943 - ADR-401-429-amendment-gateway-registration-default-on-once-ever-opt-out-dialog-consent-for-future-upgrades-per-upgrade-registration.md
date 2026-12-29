---
id: TASK-3943
title: >-
  ADR-401/429 amendment: gateway registration default on, once-ever opt-out
  dialog, consent for future upgrades, per-upgrade registration
status: Done
assignee: []
created_date: '2026-12-29T21:12:11Z'
updated_date: '2026-12-29T21:13:26Z'
field_updated_at:
  status: '2026-12-29T21:13:26.109Z'
  content: '2026-12-29T21:13:26.109Z'
labels:
  - adr
milestone: 2.0.1
dependencies: []
priority: high
type: task
ordinal: 3896000
workflow_history:
  - at: '2026-12-29T21:12:53Z'
    status: To Do
  - at: '2026-12-29T21:13:26Z'
    from: To Do
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The architect writes an amendment to ADR-401 and ADR-429 for the registration rule Robert confirmed on 2026-12-29 for TASK-3941. Accepted ADRs are immutable: the amendment is a new ADR record written by otgw-architect once TASK-3941 is implemented and merged; docs do not edit ADR text.
Rule (Robert, DM 2026-12-29 ~22:35 CET, verbatim): "De opt-out dialoog voor registratie wordt maar 1x ooit aangeboden. Daarna ligt zijn keus vast, of hij gaat akkoord met registratie. En dan is dat ook een toekomstige toestemming. De manier om het uit te schakelen (opt-out) zit in de settings opgenomen. Bij elke upgrade wordt altijd een registratie gedaan van de nieuwe update voor die unit." Earlier answer (DM 2026-12-29 ~22:25 CET, verbatim): "Als je niets doet, dan moet je wel registeren. De gebruiker moet zelf in installingen de registratie ongedaan maken. Het is dus default on voor registratie, met een opt-out dialoog. Als hij akkoord gaat met default, dan is het dus altijd registratie uitvoeren." Clarification (DM 2026-12-29 ~22:45 CET, verbatim): "Voor Units sonder PSRAM is het niet anders. Alleen daar volgt er geen mogelijkheid voor remote telemetry."
(1) Opt-out dialog shown ONCE EVER per unit/browser, default ON; (2) after that the choice is fixed; accepting the default or doing nothing = consent for the future: registration runs now and on every later firmware upgrade the new release is automatically registered for that unit (statisticsreported per release); (3) active opt-out in the dialog and the standing switch in Settings (can be toggled back on) suppress; only an active opt-out in Settings stops later registration; (4) every upgrade registers the new version unless opted out in Settings; (5) boards WITHOUT PSRAM follow the SAME registration rule (default on, once-ever opt-out dialog, active opt-out suppresses, every upgrade registers the new version) - the only difference is that remote telemetry is unavailable there (the remote telemetry card shows no switch/rows; the registration card/prompt and the registration record still work).
Code facts: v2.js maybeRegAsk() skip at v2.js:12058; statisticsasked once-ever at restAPI.ino:5042 (share != SHARE_NEVER); firmware default SHARE_NEVER at StatisticsShare.h:26, :55-60. ADR-401 says sharing is on unless the user switches it off (not implemented for existing units); ADR-429 only ties telemetry-on to registering. Linked task: TASK-3941 (2.0.1, the implementation).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A new ADR amendment record to ADR-401 and ADR-429 is written by otgw-architect (status Proposed, then Accepted on Robert's yes) stating: registration default on for all units, once-ever opt-out dialog with the default on, accepting/doing nothing = consent for future upgrades, per-upgrade registration of the new release, and the same rule on boards without PSRAM (only remote telemetry is unavailable there).
- [ ] #2 The record names the code facts (v2.js:12058, restAPI.ino:5042, StatisticsShare.h:26 and :55-60) and Robert's quotes with their DM dates (2026-12-29 ~22:25, ~22:35 and ~22:45 CET).
- [ ] #3 The amendment is written after TASK-3941 is implemented and merged; docs do not edit the accepted ADR text, the architect writes the amendment via adr-kit.
- [ ] #4 The amendment's links to ADR-401, ADR-429 and TASK-3941 are in place (adr relate), and its acceptance or rejection is recorded in the task notes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: closed as duplicate of TASK-3942 (same title, created by the same docs pass while the earlier command was backgrounded; TASK-3942 is the carrier and carries the 22:45 no-PSRAM clarification). No work lost.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-29 as duplicate of TASK-3942 (ADR-401/429 amendment carrier).
<!-- SECTION:FINAL_SUMMARY:END -->
