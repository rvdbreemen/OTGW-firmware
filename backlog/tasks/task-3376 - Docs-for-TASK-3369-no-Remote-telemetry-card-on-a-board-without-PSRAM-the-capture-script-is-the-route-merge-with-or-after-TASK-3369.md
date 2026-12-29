---
id: TASK-3376
title: >-
  Docs for TASK-3369: no Remote telemetry card on a board without PSRAM, the
  capture script is the route (merge with or after TASK-3369)
status: To Do
assignee: []
created_date: '2026-12-10T17:37:53Z'
updated_date: '2026-12-29T19:43:46Z'
field_updated_at:
  content: '2026-12-29T19:43:46.927Z'
labels:
  - docs
  - remote-telemetry
milestone: m-4
dependencies: []
references:
  - TASK-3369
priority: medium
ordinal: 1314000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-10 (relayed by the coordinator 18:36): on a board without PSRAM the remote telemetry card is hidden in the web UI (no title, no notice) and the capture script is the route; every beta release asset includes the capture script. Docs follow TASK-3369 (UI change, lane/ux-rtcard-hide 8715cb987, not on origin/dev when written). Push only after that UI lands in a published build, on the coordinator's slot. Scope: docs/guides/remote-telemetry.md (card description lines for beta.522 and older, builds after beta.522, status badge, unverified list), the FAQ, manual chapter ch03 EN and h03 NL where the Settings card is described, regenerated docs/MANUAL.md. Docs only, no src/.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/guides/remote-telemetry.md, the FAQ and the manual chapters (EN ch03, NL h03) say: with PSRAM remote telemetry is the preferred route and a local capture stays possible; without PSRAM there is no remote telemetry option in the interface (no card, no title, no notice) and the capture script is the route. No sentence still says the card is shown on a board without PSRAM. Each claim carries a file:line checked against origin/dev code or marked as TASK-3369 behaviour
- [ ] #2 docs/MANUAL.md regenerated with scripts/build_manual.py; build_manual.py --check exits 0 and tests/test_manual_generated.py is green; no em dashes in the changed lines
- [ ] #3 Not pushed before TASK-3369 is in a published build; the commit says docs for TASK-3369, merge with or after it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22: this task file existed only in a local lane and is brought to dev unchanged by the agentic setup review (TASK-3684), so that it cannot get lost and its number stays taken. The code and evidence are still on the local branch docs/rtcard-hidden; the status above is the one of that lane and was not checked against dev.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
