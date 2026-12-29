---
id: TASK-3944
title: >-
  Publication completeness gate: script check_release_publication.py + skill
  step (2.0.0 publication retro)
status: To Do
assignee: []
created_date: '2026-12-29T21:20:19Z'
labels:
  - release
  - tooling
milestone: 2.0.1
dependencies: []
priority: high
type: task
ordinal: 3897000
workflow_history:
  - at: '2026-12-29T21:20:43Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asked to evaluate the v2.0.0 publication, analyse what was forgotten and make sure it cannot happen again ("Evalueer de 2.0.0 publicatie, analyseer wat je nog vergeten was, en zorg ervoor dat dat niet meer kan gebeuren."). Evaluation: OTGW-field-data/_retro/2026-12-29-2.0.0-publication.md. What it found: Pages stable manifest missed and /update not acceptance-tested; README and branch pointers stale (main, stale v1.7.11 and /releases/latest); announcement drafts wrong (RC comparison, TASK numbers, missing frost protection and credits, sort wording, leading claim); an ad-hoc runbook beside the skill; DM outage; thanks/SAT note outstanding; branch rename sweep done after; Pages beta channel stale. Owner: otgw-dev-4 after TASK-3941 (the registration work).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 check_release_publication.py checks (a) the GitHub release is latest == tag, the assets count/names and the flash-zip sha256 equal the recorded values.
- [ ] #2 check_release_publication.py checks (b) GitHub Pages channels.json stable == tag and releases/<tag>/manifest.json sha256/size equal the release .ino.bin and .littlefs.bin.
- [ ] #3 check_release_publication.py checks (c) the README version and branch references on origin/dev, origin/release/2.x and origin/release/1.x: current stable mentions, 1.x links point at the v1.x tag not /releases/latest, no stale version like v1.7.11.
- [ ] #4 check_release_publication.py checks (d) the /update GitHub source condition (channels stable) and prints PASS/FAIL lines plus an exit code; tests cover each FAIL path (red on the old state), run without network in tests (fixtures) and live.
- [ ] #5 The release-2x skill and the 2.0.0/2.0.1 checklists call check_release_publication.py as the final publication gate (requires PASS, else 'not complete').
- [ ] #6 check_release_publication.py is run for v2.0.0 and reports PASS now (result quoted in the notes).
<!-- AC:END -->
