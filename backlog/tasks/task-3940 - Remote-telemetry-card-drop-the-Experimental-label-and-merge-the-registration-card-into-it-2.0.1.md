---
id: TASK-3940
title: >-
  Remote telemetry card: drop the Experimental label and merge the registration
  card into it (2.0.1)
status: To Do
assignee: []
created_date: '2026-12-29T21:00:19Z'
updated_date: '2026-12-29T21:01:04Z'
field_updated_at:
  content: '2026-12-29T21:01:04.529Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's decisions (2026-12-29 ~22:00 CET, screenshot of the Remote telemetry card), verbatim: "For 2.0.1 remove the 'experimental' label for the remote telemetry card" and "Also why are there two separate cards, cloud this be one card." otgw-webui-3 implements both in a lane (web UI + i18n nl/de/it/el + tests): v2.js rtelCard and regCard, the i18n packs (rtel.experimental badge, rtel.hint 'Experimental. ' wording), tests. Keep the no-PSRAM behaviour (registration card alone, no telemetry card without PSRAM) and leave the SAT experimental labels untouched (satafterstop etc.). ADR-302 says remote telemetry ships as an experimental opt-in feature; accepted ADRs are immutable, so the UI label is removed per Robert 2026-12-29 and the need for an ADR-302 amendment or superseding record is flagged to the architect/Robert (ADR-302 is not edited here).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The Experimental badge and the Experimental. wording are gone from the Remote telemetry card in all five languages (EN, NL, DE, IT, EL); SAT experimental labels untouched.
- [ ] #2 The Remote telemetry card and the Gateway registration card are one card when both are shown; on a board without PSRAM the registration card stays alone as before.
- [ ] #3 Tests: web UI tests red on the old page and green on the new one (label gone, one card, no-PSRAM card alone); i18n coverage, placeholder and no-hardcoded tests green for all five packs.
- [ ] #4 Manual/docs updated (docs/manuals/en/ch03-web-interface.md, docs/manuals/nl/h03-webinterface.md, docs/guides/remote-telemetry.md; MANUAL.md regenerated) and a 2.0.1 CHANGELOG line; 2.0.0 historical notes stay as they are.
- [ ] #5 Bench/web check with a screenshot on synthetic data (light/dark, phone width) and evaluate.py --quick no new FAIL.
- [ ] #6 Decision vs ADR-302 recorded: the UI label is removed per Robert 2026-12-29; an ADR-302 amendment or superseding record is flagged to the architect/Robert (ADR-302 text not edited).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: decision vs ADR-302. ADR-302 (Accepted) words remote telemetry as an experimental opt-in feature; accepted ADRs are immutable. Robert decided (2026-12-29 ~22:00 CET) to remove the experimental UI label for 2.0.1 and to merge the Remote telemetry card with the Gateway registration card. The feature stays opt-in and off by default; only the UI label goes. FLAG to otgw-architect/Robert: decide whether ADR-302 needs an amendment or a superseding record for the label change; ADR-302 is not edited here.

2026-12-29 otgw-docs docs update done on dev: docs/manuals/en/ch03-web-interface.md remote telemetry paragraph (after the guide link): ' Since 2.0.1 the Remote telemetry card carries no "Experimental" label (Robert, 2026-12-29); when the Gateway registration card is shown too, the two are one card (on a board without PSRAM the registration card stays alone).'; docs/manuals/nl/h03-webinterface.md new paragraph before 'Registratie van de gateway': 'Remote telemetry (optioneel, standaard uit) staat onder **Instellingen > Systeem**. Sinds 2.0.1 draagt de Remote telemetry-kaart geen label "Experimental" meer (Robert, 2026-12-29); wanneer de kaart voor de registratie van de gateway ook wordt getoond, zijn het samen een kaart...'; docs/guides/remote-telemetry.md line 11 rewritten (used to be marked experimental; for 2.0.1 the badge and the 'Experimental. ' wording are removed; one card with gateway registration; still opt-in and off by default; ADR-302 amendment flagged, TASK-3940); docs/MANUAL.md regenerated (build_manual.py) and build_manual.py --check matches. The SAT experimental labels (e.g. satafterstop, satsource) and the 2.0.0 historical notes were left unchanged.
<!-- SECTION:NOTES:END -->
