---
id: TASK-3941
title: >-
  Gateway registration after an upgrade: upgraded unit never asked and never
  registers; ask/register once per version unless actively opted out
status: To Do
assignee: []
created_date: '2026-12-29T21:05:19Z'
updated_date: '2026-12-29T21:10:49Z'
field_updated_at:
  content: '2026-12-29T21:10:49.822Z'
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

Rule CONFIRMED and corrected by Robert (DM 2026-12-29 ~22:35 CET), verbatim: "De opt-out dialoog voor registratie wordt maar 1x ooit aangeboden. Daarna ligt zijn keus vast, of hij gaat akkoord met registratie. En dan is dat ook een toekomstige toestemming. De manier om het uit te schakelen (opt-out) zit in de settings opgenomen. Bij elke upgrade wordt altijd een registratie gedaan van de nieuwe update voor die unit."
(1) The opt-out dialog is shown ONCE EVER per unit/browser, with the default on. (2) After that the choice is fixed; accepting the default or doing nothing = consent for the future: registration executes now and on EVERY later firmware upgrade the new release is automatically registered for that unit (statisticsreported per release). (3) An active opt-out in the dialog, and the standing switch in Settings (can be toggled back on), suppress registration; only an active opt-out in Settings stops later registration. (4) On every upgrade always register the new version unless opted out in Settings.

Root cause (from code): v2.js maybeRegAsk() skips the ask when (setData.ui_onboarded && !regKnown(setData)) at v2.js:12058 (old onboarded units with firmware share SHARE_NEVER have statistics=false and statisticsasked=false -> regKnown false -> no chip); statisticsasked (share != SHARE_NEVER, restAPI.ino:5042) is once-ever, so after one answer the prompt never returns after an upgrade; firmware default is SHARE_NEVER (StatisticsShare.h:26, :55-60). ADR-401 says sharing is on unless the user switches it off, which is not implemented for existing units; ADR-429 only ties telemetry-on to registering. An ADR-401/429 amendment (once-ever opt-out dialog, default on, future consent, per-upgrade registration) is flagged to otgw-architect (the architect writes the amendment; docs do not edit ADRs).

Implementation: otgw-dev-4 works on a lane from dev 76742f6df; when it is merged the docs session ticks the ACs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The opt-out dialog is shown once ever per unit/browser, with the default on.
- [ ] #2 A never-asked or upgraded unit registers automatically without any click (default on).
- [ ] #3 Accepting the default or doing nothing counts as consent for the future: registration runs now and, on every later firmware upgrade, the new release is automatically registered for that unit (statisticsreported per release).
- [ ] #4 An active opt-out in the dialog suppresses registration; the choice is fixed after that.
- [ ] #5 The standing opt-out is the switch in Settings and can be toggled back on; an active opt-out in Settings stops later registration, and only that stops it.
- [ ] #6 On every upgrade the new version is always registered unless opted out in Settings.
- [ ] #7 No-PSRAM behaviour and the telemetry consent flows are unchanged (no regression).
- [ ] #8 Tests: web UI/host tests red on the old code and green on the fix; i18n tests green.
- [ ] #9 ADR-401/429 amendment (once-ever opt-out dialog, default on, future consent, per-upgrade registration) flagged to otgw-architect, who writes the amendment; docs do not edit ADRs.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: root cause recorded. v2.js maybeRegAsk() skips asking when (setData.ui_onboarded && !regKnown(setData)) at v2.js:12058: old onboarded units with firmware share SHARE_NEVER have statistics=false and statisticsasked=false -> regKnown false -> no chip. statisticsasked (share != SHARE_NEVER, restAPI.ino:5042) is once-ever, so after one answer the prompt never returns after an upgrade. Firmware default SHARE_NEVER (StatisticsShare.h:26, :55-60). ADR-401 says sharing is on unless the user switches it off, not implemented for existing units; ADR-429 only ties telemetry-on to registering.

2026-12-29 otgw-docs: rule, corrected by Robert (DM 2026-12-29 ~22:35 CET), verbatim: "De opt-out dialoog voor registratie wordt maar 1x ooit aangeboden. Daarna ligt zijn keus vast, of hij gaat akkoord met registratie. En dan is dat ook een toekomstige toestemming. De manier om het uit te schakelen (opt-out) zit in de settings opgenomen. Bij elke upgrade wordt altijd een registratie gedaan van de nieuwe update voor die unit." (His earlier answer of ~22:25 CET, "Als je niets doet, dan moet je wel registeren... default on voor registratie, met een opt-out dialoog", is superseded where it said once per version.) Rule: (1) the opt-out dialog is shown ONCE EVER per unit/browser, default ON; (2) after that the choice is fixed; accepting the default or doing nothing = consent for the future: registration executes now and on EVERY later firmware upgrade the new release is automatically registered for that unit (statisticsreported per release); (3) an active opt-out in the dialog, and the standing switch in Settings (can be toggled back on), suppress registration; only an active opt-out in Settings stops later registration; (4) on every upgrade always register the new version unless opted out in Settings. Description and ACs rewritten to this rule; the per-version dialog ACs are removed.

2026-12-29 otgw-docs: FLAG to otgw-architect/Robert: ADR-401/429 amendment (once-ever opt-out dialog, default on, future consent, per-upgrade registration); the architect writes the amendment, docs do not edit ADRs. Implementation: otgw-dev-4 on a lane from dev 76742f6df; when merged the docs session ticks the ACs.
<!-- SECTION:NOTES:END -->
