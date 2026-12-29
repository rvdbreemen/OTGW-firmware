---
id: TASK-3941
title: >-
  Gateway registration after an upgrade: upgraded unit never asked and never
  registers; ask/register once per version unless actively opted out
status: To Do
assignee: []
created_date: '2026-12-29T21:05:19Z'
updated_date: '2026-12-29T21:09:07Z'
field_updated_at:
  content: '2026-12-29T21:09:07.906Z'
labels:
  - webui
  - telemetry
milestone: 2.0.1
dependencies: []
priority: high
type: bug
ordinal: 3894000
workflow_history:
  - at: '2026-12-29T21:05:57Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's report (2026-12-29 ~22:15 CET, screenshot): after the upgrade to 2.0.0 his unit shows the Gateway registration switch off, Status "Off. No new reports are sent.", Gateway ID x34bhawspi, and no question ever appeared. His words: "after every upgrade the question should come up, at least once per version to register. If its not enabled, and the questions was never asked put it to the user to register it... ALL units should register, and ONLY if the user activily opts out after an upgrade you should NOT register."

Rule CONFIRMED by Robert (DM 2026-12-29 ~22:25 CET), verbatim: "Als je niets doet, dan moet je wel registeren. De gebruiker moet zelf in installingen de registratie ongedaan maken. Het is dus default on voor registratie, met een opt-out dialoog. Als hij akkoord gaat met default, dan is het dus altijd registratie uitvoeren." So registration is DEFAULT ON for all units (including existing units never asked or answered before, and again after every firmware upgrade while not yet registered for the running release); at least once per version an opt-out dialog is shown with the default on; if the user does nothing or accepts the default, registration is ALWAYS executed (automatic, no click required); ONLY an active opt-out (switch off in the dialog or in Settings) means the unit is not registered; the user can undo registration in Settings at any time and that is the only way to stop it.

Root cause (from code): v2.js maybeRegAsk() skips the ask when (setData.ui_onboarded && !regKnown(setData)) at v2.js:12058 (old onboarded units with firmware share SHARE_NEVER have statistics=false and statisticsasked=false -> regKnown false -> no chip); statisticsasked (share != SHARE_NEVER, restAPI.ino:5042) is once-ever, so after one answer the prompt never returns after an upgrade; firmware default is SHARE_NEVER (StatisticsShare.h:26, :55-60). ADR-401 says sharing is on unless the user switches it off, which is not implemented for existing units; ADR-429 only ties telemetry-on to registering. An ADR-401/429 amendment (registration default on, per version) is flagged to otgw-architect (the architect writes the amendment; docs do not edit ADRs).

Implementation: otgw-dev-4 works on a lane from dev 76742f6df; when it is merged the docs session ticks the ACs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Registration default on for all units: a never-asked or upgraded unit (running release != statisticsreported, not registered for this version) registers automatically without any click.
- [ ] #2 An opt-out dialog is shown at least once per version with the default on; if the user does nothing or accepts the default, registration is always executed.
- [ ] #3 Only an active opt-out (switch off in the dialog or in Settings) means the unit is not registered.
- [ ] #4 After every firmware upgrade a unit that is not yet registered for the running release registers again and gets the per-version opt-out dialog (once per version).
- [ ] #5 Settings switch off = opt-out and stays off; the user can undo registration there at any time (the only way to stop it).
- [ ] #6 No-PSRAM behaviour and the telemetry consent flows are unchanged (no regression).
- [ ] #7 Tests: web UI/host tests red on the old code and green on the fix; i18n tests green.
- [ ] #8 ADR-401/429 amendment (registration default on, per version) flagged to otgw-architect, who writes the amendment; ADRs are not edited by docs.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: root cause recorded. v2.js maybeRegAsk() skips asking when (setData.ui_onboarded && !regKnown(setData)) at v2.js:12058: old onboarded units with firmware share SHARE_NEVER have statistics=false and statisticsasked=false -> regKnown false -> no chip. statisticsasked (share != SHARE_NEVER, restAPI.ino:5042) is once-ever, so after one answer the prompt never returns after an upgrade. Firmware default SHARE_NEVER (StatisticsShare.h:26, :55-60). ADR-401 says sharing is on unless the user switches it off, not implemented for existing units; ADR-429 only ties telemetry-on to registering. Confirmed rule (Robert, DM 2026-12-29 ~22:25, see below): after every upgrade (running release != statisticsreported) and not registered for this version, if not actively opted out -> register and show the ask/card once per version with switch on; active opt-out (switch off confirmed) -> do not register. FLAG to otgw-architect/Robert: ADR-401/429 amendment needed; ADRs not edited here.

2026-12-29 otgw-docs: Robert confirmed the rule (DM 2026-12-29 ~22:25 CET), verbatim: "Als je niets doet, dan moet je wel registeren. De gebruiker moet zelf in installingen de registratie ongedaan maken. Het is dus default on voor registratie, met een opt-out dialoog. Als hij akkoord gaat met default, dan is het dus altijd registratie uitvoeren." Registration is DEFAULT ON for all units (including existing units never asked/answered before, and again after every firmware upgrade while not yet registered for the running release); at least once per version an opt-out dialog is shown (default on); if the user does nothing or accepts the default, registration is ALWAYS executed (no click required, automatic); ONLY an active opt-out (switch off in dialog or Settings) means NOT registered; the user can undo registration in Settings at any time and that is the only way to stop it. The earlier provisional variant wording is removed; description and ACs now carry the confirmed rule. FLAG to otgw-architect/Robert: ADR-401/429 amendment (registration default on, per version); the architect writes it, ADRs are not edited by docs. Implementation: otgw-dev-4 on a lane from dev 76742f6df; when merged the docs session ticks the ACs.
<!-- SECTION:NOTES:END -->
