---
id: TASK-3211
title: >-
  Complete nl/de/el translation of the Remote telemetry card (beta.521 gap) and
  sync stale rtel.dlg_* values
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-02T22:09:00Z'
updated_date: '2026-12-02T22:19:00Z'
labels:
  - webui
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1036000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Beta 521 shows the Remote telemetry card half Dutch. Card/UI rtel.* keys are still English in nl (39 of 51), de (36), el (36); the consent dialog stays English by ADR-302 decision 9 / ADR-309, but the English dlg_* copies in the nl/de/el packs are a stale draft that differs from consent text version 1 (must be byte-exact). Web UI only, no firmware logic. Ordered by Robert 2026-12-02.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 dlg_sync: the 5 stale rtel.dlg_* values in nl/de/el equal the current English text byte for byte, test red before and green after
- [ ] #2 card_translated: every rtel.* card/UI key is translated in every shipped pack (nl, de, el), consent dialog stays English
- [ ] #3 screenshots: card per language on synthetic data, 2 adversarial reviews and editor pass recorded
<!-- AC:END -->
