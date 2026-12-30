---
id: TASK-3949
title: >-
  Web UI: explain the curve self-tune and offer a reset (Robert's addition to
  Q-SELFTUNESETBACK1)
status: To Do
assignee: []
created_date: '2026-12-30 12:15'
updated_date: '2026-12-30T12:36:00Z'
labels:
  - webui
  - i18n
milestone: m-4
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's addition to the Q-SELFTUNESETBACK1 question (register entry 714, option A chosen by Sergeant D on 2026-12-30): in the web UI show a short explanation of what the curve self-tune did and why (reason and progress), and offer a reset button. The tuner keeps its hour and day windows in /sat_tune.json and a reset clears them (satTuneReset); the UI should expose what the tuner is doing (last decision reason, counted hours, window progress) and let the user reset it. Release 2.0.2. i18n via the existing paths: new keys in the 22 language packs where needed, remote packs so the firmware image does not grow. Tests for the new UI behaviour; no firmware size growth.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Web UI shows a short explanation of the curve self-tune: last decision, reason and progress as the tuner exposes them.
- [ ] #2 A reset button resets the tuner state and is confirmed in the UI; it calls the existing SAT curve self-tune reset path.
- [ ] #3 New UI text is translated through the existing i18n packs (all 22 languages; remote packs, no image growth).
- [ ] #4 Web UI tests and evaluate.py --quick are green; image size unchanged.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
The web UI explanation and reset are Robert's addition to Q-SELFTUNESETBACK1 (register entry 714), separate from the rule in TASK-3948. The tuner reset is the existing SAT curve self-tune reset path (satTuneReset).
<!-- SECTION:NOTES:END -->
