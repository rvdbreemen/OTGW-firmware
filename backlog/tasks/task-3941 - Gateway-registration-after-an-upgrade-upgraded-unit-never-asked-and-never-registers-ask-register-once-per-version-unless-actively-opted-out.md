---
id: TASK-3941
title: >-
  Gateway registration after an upgrade: upgraded unit never asked and never
  registers; ask/register once per version unless actively opted out
status: Done
assignee: []
created_date: '2026-12-29T21:05:19Z'
updated_date: '2026-12-29T22:17:50Z'
field_updated_at:
  status: '2026-12-29T21:39:43.543Z'
  content: '2026-12-29T22:17:50.415Z'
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
  - at: '2026-12-29T21:39:43Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3, 4, 5, 6, 7, 8, 9]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's report (2026-12-29 ~22:15 CET, screenshot): after the upgrade to 2.0.0 his unit shows the Gateway registration switch off, Status "Off. No new reports are sent.", Gateway ID x34bhawspi, and no question ever appeared. His words: "after every upgrade the question should come up, at least once per version to register. If its not enabled, and the questions was never asked put it to the user to register it... ALL units should register, and ONLY if the user activily opts out after an upgrade you should NOT register."

Rule CONFIRMED and corrected by Robert (DM 2026-12-29 ~22:35 CET), verbatim: "De opt-out dialoog voor registratie wordt maar 1x ooit aangeboden. Daarna ligt zijn keus vast, of hij gaat akkoord met registratie. En dan is dat ook een toekomstige toestemming. De manier om het uit te schakelen (opt-out) zit in de settings opgenomen. Bij elke upgrade wordt altijd een registratie gedaan van de nieuwe update voor die unit." Clarification (DM 2026-12-29 ~22:45 CET), verbatim: "Voor Units sonder PSRAM is het niet anders. Alleen daar volgt er geen mogelijkheid voor remote telemetry."
(1) The opt-out dialog is shown ONCE EVER per unit/browser, with the default on. (2) After that the choice is fixed; accepting the default or doing nothing = consent for the future: registration executes now and on EVERY later firmware upgrade the new release is automatically registered for that unit (statisticsreported per release). (3) An active opt-out in the dialog, and the standing switch in Settings (can be toggled back on), suppress registration; only an active opt-out in Settings stops later registration. (4) On every upgrade always register the new version unless opted out in Settings. (5) Boards WITHOUT PSRAM follow the SAME registration rule (default on, once-ever opt-out dialog, active opt-out suppresses, every upgrade registers the new version); the only difference is that remote telemetry is unavailable there (the remote telemetry card shows no switch/rows; the registration card/prompt and the registration record still work).

Root cause (from code): v2.js maybeRegAsk() skips the ask when (setData.ui_onboarded && !regKnown(setData)) at v2.js:12058 (old onboarded units with firmware share SHARE_NEVER have statistics=false and statisticsasked=false -> regKnown false -> no chip); statisticsasked (share != SHARE_NEVER, restAPI.ino:5042) is once-ever, so after one answer the prompt never returns after an upgrade; firmware default is SHARE_NEVER (StatisticsShare.h:26, :55-60). ADR-401 says sharing is on unless the user switches it off, which is not implemented for existing units; ADR-429 only ties telemetry-on to registering. An ADR-401/429 amendment (once-ever opt-out dialog, default on, future consent, per-upgrade registration, same rule without PSRAM) is flagged to otgw-architect in TASK-3942 (the architect writes the amendment; docs do not edit ADRs).

Implementation: otgw-dev-4 works on a lane from dev 76742f6df; when it is merged the docs session ticks the ACs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The opt-out dialog is shown once ever per unit/browser, with the default on.
- [x] #2 A never-asked or upgraded unit registers automatically without any click (default on).
- [x] #3 Accepting the default or doing nothing counts as consent for the future: registration runs now and, on every later firmware upgrade, the new release is automatically registered for that unit (statisticsreported per release).
- [x] #4 An active opt-out in the dialog suppresses registration; the choice is fixed after that.
- [x] #5 The standing opt-out is the switch in Settings and can be toggled back on; an active opt-out in Settings stops later registration, and only that stops it.
- [x] #6 On every upgrade the new version is always registered unless opted out in Settings.
- [x] #7 A board without PSRAM follows the same registration rule: it registers and shows the once-ever opt-out dialog identically, and every upgrade registers the new version unless opted out; only the remote telemetry controls are absent (the telemetry consent flow itself is unchanged).
- [x] #8 Tests: web UI/host tests red on the old code and green on the fix; i18n tests green.
- [x] #9 ADR-401/429 amendment (once-ever opt-out dialog, default on, future consent, per-upgrade registration, same rule without PSRAM) flagged to otgw-architect in TASK-3942, who writes the amendment; docs do not edit ADRs.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: root cause recorded. v2.js maybeRegAsk() skips asking when (setData.ui_onboarded && !regKnown(setData)) at v2.js:12058: old onboarded units with firmware share SHARE_NEVER have statistics=false and statisticsasked=false -> regKnown false -> no chip. statisticsasked (share != SHARE_NEVER, restAPI.ino:5042) is once-ever, so after one answer the prompt never returns after an upgrade. Firmware default SHARE_NEVER (StatisticsShare.h:26, :55-60). ADR-401 says sharing is on unless the user switches it off, not implemented for existing units; ADR-429 only ties telemetry-on to registering.

2026-12-29 otgw-docs: rule, corrected by Robert (DM 2026-12-29 ~22:35 CET), verbatim: "De opt-out dialoog voor registratie wordt maar 1x ooit aangeboden. Daarna ligt zijn keus vast, of hij gaat akkoord met registratie. En dan is dat ook een toekomstige toestemming. De manier om het uit te schakelen (opt-out) zit in de settings opgenomen. Bij elke upgrade wordt altijd een registratie gedaan van de nieuwe update voor die unit." (His earlier answer of ~22:25 CET, "Als je niets doet, dan moet je wel registeren... default on voor registratie, met een opt-out dialoog", is superseded where it said once per version.) Rule: (1) the opt-out dialog is shown ONCE EVER per unit/browser, default ON; (2) after that the choice is fixed; accepting the default or doing nothing = consent for the future: registration executes now and on EVERY later firmware upgrade the new release is automatically registered for that unit (statisticsreported per release); (3) an active opt-out in the dialog, and the standing switch in Settings (can be toggled back on), suppress registration; only an active opt-out in Settings stops later registration; (4) on every upgrade always register the new version unless opted out in Settings. Description and ACs rewritten to this rule; the per-version dialog ACs are removed.

2026-12-29 otgw-docs: FLAG to otgw-architect/Robert: ADR-401/429 amendment (once-ever opt-out dialog, default on, future consent, per-upgrade registration); the architect writes the amendment, docs do not edit ADRs. Implementation: otgw-dev-4 on a lane from dev 76742f6df; when merged the docs session ticks the ACs.

2026-12-29 otgw-docs: clarification from Robert (DM 2026-12-29 ~22:45 CET), verbatim: "Voor Units sonder PSRAM is het niet anders. Alleen daar volgt er geen mogelijkheid voor remote telemetry." Boards WITHOUT PSRAM follow the SAME registration rule: default on, once-ever opt-out dialog (default on), active opt-out in the dialog or Settings suppresses, every upgrade registers the new version automatically unless opted out. The only difference is that remote telemetry is unavailable there (the remote telemetry card shows no switch/rows; the registration card/prompt and the registration record still work). AC7 rewritten to say this explicitly; no AC suggests a different registration/opt-out path without PSRAM. Also recorded in the ADR amendment task TASK-3942.

2026-12-29 otgw-docs: versioning rule from Robert (DM 2026-12-29 ~22:35 CET), verbatim: "De build nummering moet gebaseerd zijn op 2.0.1 (semver) en voor de nieuwe semver, moet je altijd ook de beta nummering herstarten. In dit geval gaan we voor een snelle upgrade naar 2.0.1 dan mag je ook overwegen om geen build of rc te doen." Build numbering follows semver (2.0.1+hash); every new semver resets the prerelease numbering (2.0.1-beta.1, ...); a fast minor may skip a public beta/RC build. After TASK-3941 merges the coordinator does a version commit on dev: version.h PATCH 1, prerelease beta.1, autoinc-semver.py --update-all (all banners); the release/2.x freeze drops the prerelease to 2.0.1 (stable, no beta/RC build for 2.0.1). Recorded in the release-2x skill (Versioning and build numbering) and docs/process/release-workflow.md; docs/releases/RELEASE_NOTES_2.0.1.md created naming v2.0.1 stable.

2026-12-29 otgw-docs: addendum to the versioning rule from Robert (DM 2026-12-29 ~22:40 CET), verbatim: "Dus als je builds doet, dan moet het wel met een reset naar beta.1 en verder." Once 2.0.1 starts, dev is 2.0.1-beta.1 and every subsequent dev build counts up from there (beta.1, beta.2, ..., never beta.1057 from the old series); the fast stable release build from release/2.x is 2.0.1+<githash> without prerelease; the next new semver (2.0.2/2.1.0) restarts at beta.1 again. Recorded in the release-2x skill (Versioning and build numbering), docs/process/release-workflow.md and docs/releases/RELEASE_NOTES_2.0.1.md.

2026-12-29 otgw-docs: post-publication rule from Robert (DM 2026-12-29 ~22:50 CET), verbatim: "Bij publicatie van een release moet je dus in de post-publicatie ook altijd de publicatie terug naar dev brengen, en dan gelijk semver toepassen. Dus altijd minimaal een patch level omhoog en beta nummering resetten." After publishing a release, Phase 7 ALWAYS brings the publication back to dev (cherry-pick the release branch changes: docs and release code) and immediately applies semver: at least one patch level up and beta numbering reset to beta.1 (2.0.1 -> dev = 2.0.2-beta.1), all banners via scripts/autoinc-semver.py --update-all, committed and pushed before any next dev build or firmware commit; then dev counts up 2.0.2-beta.1, beta.2, ... and the next release repeats it (2.0.2 -> 2.0.3-beta.1). A release is not complete until dev is at <next patch>-beta.1 with the release content merged back. Recorded in release-2x skill (Phase 7 + versioning section + Important rules), 2.0.0 checklist Phase 7 gate bullet, docs/process/release-workflow.md and docs/releases/RELEASE_NOTES_2.0.1.md.

2026-12-29 otgw-docs: merged to dev as bfb44275a (fix(registration): default on and once-ever opt-out; register every upgrade unless opted out (TASK-3941) [2.0.1-beta.2], rebased on 6a6576605). Tests per coordinator: tests/webui/registration-default-3941.test.mjs 8/8 (U1-U7 incl. no-PSRAM), telemetry 12/12, registration host 15/15, i18n 13/13; red on the old data. Mapping: AC1/U1-U2 (ask shown once, once ever, not after reload), AC2/U1 (upgraded never-asked unit registers without a click), AC3/U2 (doing nothing = consent; next version registers automatically with no second ask; reported stored per release), AC4/U3-U4 (active opt-out in dialog suppresses; stored opt-out suppresses), AC5/U5 (Settings on resumes for the running release), AC6/U2+U6 (next firmware version registers by itself), AC7/U6-U7 (no-PSRAM same rule, no remote telemetry card/switch), AC8 (tests red on old data and green; i18n green), AC9 (ADR-401/429 amendment flagged and TASK-3942 created, high, label adr). Changed files: src/OTGW-firmware/data/v2.js, restAPI.ino, tests/webui/registration-*.test.mjs, version banners (2.0.1-beta.2).

2026-12-29 otgw-docs bench evidence: bench recheck PASS on .63 (already consenting unit, one card shown) and .76 (no PSRAM: Gateway registration card only, optin 0, ask false; the once-ever dialog is not re-triggered without a fresh unit). No AC changed (all 9 already ticked); TASK-3941 stays Done.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29, merged bfb44275a (2.0.1-beta.2). Registration default on; once-ever opt-out dialog (default on); doing nothing/accepting = consent for future upgrades; registration executes now and every upgrade unless opted out; Settings switch opt-out can be toggled back on; same rule without PSRAM (no telemetry card/switch). Evidence: registration-default-3941.test.mjs 8/8 (U1-U7), telemetry 12/12, registration host 15/15, i18n 13/13; red on old data. ADR-401/429 amendment in TASK-3942.
<!-- SECTION:FINAL_SUMMARY:END -->
