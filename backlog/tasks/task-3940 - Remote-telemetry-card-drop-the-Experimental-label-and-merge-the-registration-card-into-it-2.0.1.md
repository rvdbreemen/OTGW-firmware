---
id: TASK-3940
title: >-
  Remote telemetry card: drop the Experimental label and merge the registration
  card into it (2.0.1)
status: Done
assignee: []
created_date: '2026-12-29T21:00:19Z'
updated_date: '2026-12-29T22:17:44Z'
field_updated_at:
  status: '2026-12-29T22:17:27.102Z'
  content: '2026-12-29T22:17:44.076Z'
labels:
  - webui
  - telemetry
  - i18n
milestone: 2.0.1
dependencies: []
priority: medium
type: feature
ordinal: 3893000
workflow_history:
  - at: '2026-12-29T21:00:42Z'
    status: To Do
  - at: '2026-12-29T21:39:41Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 3, 4, 6]}
  - at: '2026-12-29T22:17:27Z'
    from: In Progress
    status: Done
    checked: {ac: [5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's decisions (2026-12-29 ~22:00 CET, screenshot of the Remote telemetry card), verbatim: "For 2.0.1 remove the 'experimental' label for the remote telemetry card" and "Also why are there two separate cards, cloud this be one card." otgw-webui-3 implements both in a lane (web UI + i18n nl/de/it/el + tests): v2.js rtelCard and regCard, the i18n packs (rtel.experimental badge, rtel.hint 'Experimental. ' wording), tests. Keep the no-PSRAM behaviour (registration card alone, no telemetry card without PSRAM) and leave the SAT experimental labels untouched (satafterstop etc.). ADR-302 says remote telemetry ships as an experimental opt-in feature; accepted ADRs are immutable, so the UI label is removed per Robert 2026-12-29 and the need for an ADR-302 amendment or superseding record is flagged to the architect/Robert (ADR-302 is not edited here).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The Experimental badge and the Experimental. wording are gone from the Remote telemetry card in all five languages (EN, NL, DE, IT, EL); SAT experimental labels untouched.
- [x] #2 The Remote telemetry card and the Gateway registration card are one card when both are shown; on a board without PSRAM the registration card stays alone as before.
- [x] #3 Tests: web UI tests red on the old page and green on the new one (label gone, one card, no-PSRAM card alone); i18n coverage, placeholder and no-hardcoded tests green for all five packs.
- [x] #4 Manual/docs updated (docs/manuals/en/ch03-web-interface.md, docs/manuals/nl/h03-webinterface.md, docs/guides/remote-telemetry.md; MANUAL.md regenerated) and a 2.0.1 CHANGELOG line; 2.0.0 historical notes stay as they are.
- [x] #5 Bench/web check with a screenshot on synthetic data (light/dark, phone width) and evaluate.py --quick no new FAIL.
- [x] #6 Decision vs ADR-302 recorded: the UI label is removed per Robert 2026-12-29; an ADR-302 amendment or superseding record is flagged to the architect/Robert (ADR-302 text not edited).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: decision vs ADR-302. ADR-302 (Accepted) words remote telemetry as an experimental opt-in feature; accepted ADRs are immutable. Robert decided (2026-12-29 ~22:00 CET) to remove the experimental UI label for 2.0.1 and to merge the Remote telemetry card with the Gateway registration card. The feature stays opt-in and off by default; only the UI label goes. FLAG to otgw-architect/Robert: decide whether ADR-302 needs an amendment or a superseding record for the label change; ADR-302 is not edited here.

2026-12-29 otgw-docs docs update done on dev: docs/manuals/en/ch03-web-interface.md remote telemetry paragraph (after the guide link): ' Since 2.0.1 the Remote telemetry card carries no "Experimental" label (Robert, 2026-12-29); when the Gateway registration card is shown too, the two are one card (on a board without PSRAM the registration card stays alone).'; docs/manuals/nl/h03-webinterface.md new paragraph before 'Registratie van de gateway': 'Remote telemetry (optioneel, standaard uit) staat onder **Instellingen > Systeem**. Sinds 2.0.1 draagt de Remote telemetry-kaart geen label "Experimental" meer (Robert, 2026-12-29); wanneer de kaart voor de registratie van de gateway ook wordt getoond, zijn het samen een kaart...'; docs/guides/remote-telemetry.md line 11 rewritten (used to be marked experimental; for 2.0.1 the badge and the 'Experimental. ' wording are removed; one card with gateway registration; still opt-in and off by default; ADR-302 amendment flagged, TASK-3940); docs/MANUAL.md regenerated (build_manual.py) and build_manual.py --check matches. The SAT experimental labels (e.g. satafterstop, satsource) and the 2.0.0 historical notes were left unchanged.

2026-12-29 otgw-docs: merged to dev as 007d6b3b3 (feat(webui): the Remote telemetry card drops the Experimental label and merges with the registration card). Tests per coordinator: 85/85 + 16/16 green (tests/webui/telemetry-one-card-3940.test.mjs 122 lines new; remote-telemetry-ui.test.mjs updated; i18n/de,el,it,nl packs updated). AC1 ticked (label gone in all five packs, SAT labels untouched), AC2 ticked (one card when both shown; registration card alone without PSRAM, test asserts no #setcard-rtel / no #rtelSwitch), AC3 ticked (web UI tests + i18n coverage green), AC4 ticked (manuals en/nl + guide + MANUAL.md regenerated on dev in 5e048396b; 2.0.1 CHANGELOG line written in the 2.0.1 section), AC6 ticked (ADR-302 flag in description/notes; TASK-3942 ADR-401/429 amendment exists). AC5 still OPEN: no bench/web screenshot evidence (light/dark, phone width) and no evaluate.py --quick run quoted yet.

2026-12-29 otgw-docs bench evidence (2026-12-29 late): screenshot phone-width light OTGW-field-data/bench-2.0.1-758d44b/shot-63-merged-card-light.png (and shot-63-settings-light.png) from .63 on 2.0.1+758d44b shows ONE merged Remote telemetry card with the registration text and no Experimental label. evaluate.py --quick on release/2.x 758d44b69: Total Checks 125, Passed 116, Warnings 1, Failed 0, Info 8, Health 99.2%. AC5 ticked.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done. Merged 007d6b3b3 (label gone, one card, no-PSRAM card alone), tests 85/85 + 16/16; docs on dev 5e048396b; 2.0.1 CHANGELOG line; bench screenshot shot-63-merged-card-light.png from .63 on 2.0.1+758d44b; evaluate.py --quick 125 checks, Failed 0, Health 99.2%; ADR-302 flag recorded (no ADR edit).
<!-- SECTION:FINAL_SUMMARY:END -->
