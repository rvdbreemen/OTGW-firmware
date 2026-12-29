---
id: TASK-3941
title: >-
  Gateway registration after an upgrade: upgraded unit never asked and never
  registers; ask/register once per version unless actively opted out
status: To Do
assignee: []
created_date: '2026-12-29T21:05:19Z'
updated_date: '2026-12-29T21:06:03Z'
field_updated_at:
  content: '2026-12-29T21:06:03.184Z'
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
Robert's report (2026-12-29 ~22:15 CET, screenshot): after the upgrade to 2.0.0 his unit shows the Gateway registration switch off, Status 'Off. No new reports are sent.', Gateway ID x34bhawspi, and no question ever appeared. His words: "after every upgrade the question should come up, at least once per version to register. If its not enabled, and the questions was never asked put it to the user to register it... ALL units should register, and ONLY if the user activily opts out after an upgrade you should NOT register."
Root cause (recorded from code): v2.js maybeRegAsk() skips the ask when (setData.ui_onboarded && !regKnown(setData)) at v2.js:12058 (old onboarded units with firmware share SHARE_NEVER have statistics=false and statisticsasked=false -> regKnown false -> no chip); statisticsasked (share != SHARE_NEVER, restAPI.ino:5042) is once-ever, so after one answer the prompt never returns after an upgrade; firmware default is SHARE_NEVER (StatisticsShare.h:26, :55-60). ADR-401 says sharing is on unless the user switches it off, which is not implemented for existing units; ADR-429 only ties telemetry-on to registering.
Proposed rule (pending Robert's confirmation of the exact variant): after every upgrade (running release != statisticsreported) and not registered for this version: if not actively opted out -> register and show the ask/card once per version with the switch on; active opt-out (switch off confirmed) -> do not register. Flag an ADR-401/429 amendment to the architect/Robert.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An upgraded pre-registration unit gets the ask and registers after the upgrade (ask/card shown once for the new version, switch on).
- [ ] #2 A telemetry-off, never-asked unit registers after the upgrade unless it actively opted out.
- [ ] #3 An active opt-out (switch off confirmed by the user) suppresses registering and the ask.
- [ ] #4 The ask comes once per version after later upgrades (per-version ask), not once-ever.
- [ ] #5 Tests: web UI/host tests red on the old code and green on the fix; i18n tests green; no regression in the no-PSRAM and telemetry consent flows.
- [ ] #6 ADR note: ADR-401/429 amendment needed (sharing on unless opted out, per-version registration) flagged to otgw-architect/Robert; ADRs not edited here.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: root cause recorded. v2.js maybeRegAsk() skips asking when (setData.ui_onboarded && !regKnown(setData)) at v2.js:12058: old onboarded units with firmware share SHARE_NEVER have statistics=false and statisticsasked=false -> regKnown false -> no chip. statisticsasked (share != SHARE_NEVER, restAPI.ino:5042) is once-ever, so after one answer the prompt never returns after an upgrade. Firmware default SHARE_NEVER (StatisticsShare.h:26, :55-60). ADR-401 says sharing is on unless the user switches it off, not implemented for existing units; ADR-429 only ties telemetry-on to registering. Proposed rule pending Robert's confirmation of the variant: after every upgrade (running release != statisticsreported) and not registered for this version, if not actively opted out -> register and show the ask/card once per version with switch on; active opt-out (switch off confirmed) -> do not register. FLAG to otgw-architect/Robert: ADR-401/429 amendment needed; ADRs not edited here.
<!-- SECTION:NOTES:END -->
