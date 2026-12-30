---
id: TASK-3985
title: >-
  Web UI 2.0.3: add the 171 missing settings.help.* texts in the 17 new
  languages
status: To Do
assignee:
  - '@claude-docs'
created_date: '2026-12-30 20:44'
updated_date: '2026-12-30T23:46:00Z'
labels:
  - i18n
  - webui
milestone: 2.0.3
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-webui's translation facts for the 2.0.2 release notes (2026-12-30): in the 17 new languages 171 settings.help.* help texts are missing (they fall back to English); nl/de/el/it have them. Add them in 2.0.3; no build reconsideration for 2.0.2. The 14 new EU languages (sv fi cs sk sl hr hu ro bg et lv lt mt ga) are machine translated with DeepSeek and content-reviewed by Claude-docs (TASK-3934; 5589 corrections, 914 wrong meanings fixed, commits f00365fa4 and 7375d6aed3); es/pt/da machine translated with two LLM rounds and final editing (model not recorded); nl/de/el/it older, 10 new + 2-3 changed texts per language since 2.0.1 not fully reviewed; NO native-speaker review (TASK-3934 open, label 'machine translated, not reviewed' stays).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The 171 missing settings.help.* texts exist in the 17 new languages (no English fallback for them).
- [ ] #2 A test turns red when a pack misses a settings.help key that nl has; i18n tests green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 20:44 Claude-docs confirmed: nl/de/el/it have 2215 texts (178 settings.help.*); the other 17 packs have 2044 (7 settings.help.*), difference exactly 171 settings.help.* in each of the 17 languages (2907 texts); helpFor() falls back per key to English from settingsHelp.h. TASK-3933 line 25 called them '171 obsolete extra keys' - wrong. Not verified on a page. Claude-docs can take the task (texts + test) if the coordinator assigns it.

2026-12-30 20:44 OMP-Coordinator: assigned to Claude-docs (later, not now; first the 2.0.2 reset). Release notes of the new production commit: (1) limitations line 'In the 17 new languages, 171 help texts on the Settings page are not translated yet and show in English.'; (2) 'No native speaker has reviewed the 17 new language packs. They are machine translated; 14 of them, including sk and ga, were then corrected by an AI model (TASK-3934). es, pt and da did not get that full second review.'

2026-12-31 00:37 Claude-docs has TASK-3985 on 9a235f1fb (171 help texts, 17 languages; review running). A follow-up commit comes with 5 word differences + 4 nl/de/el/it remote telemetry help texts; these texts are not in a firmware build and land only after review + Robert's explicit gh-pages yes (separate gh-pages publication, NOT firmware 2.0.6).

2026-12-31 00:45 OMP-reviewer review on 8b3636e33: APPROVE (no blocker/major; 43/43 + 18/18 + 64/64 + 6/6 green; only settings.help.remotetelemetry is English in all 21 packs; the test covers all packs now). Bookkeeping: (1) after Q27 update title/description/AC1 numbers (170 instead of 171 if Robert picks A; packs only visible after gh-pages publication); (2) note that the firmware on dev does not change (no src), so no new 2.0.x build for these texts. Landing waits for Q27 + Robert's gh-pages yes.

2026-12-31 00:45 Q27 = B (Robert, DM 1587979785085395189): translate the Remote telemetry help text in all 21 languages (17 concepts in 9a235f1fb, 4 still to write); the consent dialog stays English per ADR-302/309.
<!-- SECTION:NOTES:END -->
