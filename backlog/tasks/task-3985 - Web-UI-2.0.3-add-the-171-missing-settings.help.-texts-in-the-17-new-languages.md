---
id: TASK-3985
title: >-
  Web UI 2.0.3: add the 171 missing settings.help.* texts in the 17 new
  languages
status: In Review
assignee:
  - '@claude-docs'
created_date: '2026-12-30T20:44:00Z'
updated_date: '2026-12-31T00:26:00Z'
labels:
  - i18n
  - webui
milestone: 2.0.3
dependencies: []
priority: medium
field_updated_at:
  status: '2026-12-30T23:40:56.813Z'
  content: '2026-12-30T23:48:49.602Z'
workflow_history:
  - at: '2026-12-30T23:40:56Z'
    from: To Do
    status: In Review
    checked: {ac: [1, 2]}
  - at: '2026-12-30T23:41:19Z'
    unchecked: {ac: [1]}
  - at: '2026-12-30T23:48:49Z'
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-webui's translation facts for the 2.0.2 release notes (2026-12-30): in the 17 new languages 171 settings.help.* help texts are missing (they fall back to English); nl/de/el/it have them. Add them in 2.0.3; no build reconsideration for 2.0.2. The 14 new EU languages (sv fi cs sk sl hr hu ro bg et lv lt mt ga) are machine translated with DeepSeek and content-reviewed by Claude-docs (TASK-3934; 5589 corrections, 914 wrong meanings fixed, commits f00365fa4 and 7375d6aed3); es/pt/da machine translated with two LLM rounds and final editing (model not recorded); nl/de/el/it older, 10 new + 2-3 changed texts per language since 2.0.1 not fully reviewed; NO native-speaker review (TASK-3934 open, label 'machine translated, not reviewed' stays).

Scope after Robert's answer to Q27 (B, DM 1587979785085395189, 2026-12-30): the 171 texts include settings.help.remotetelemetry, which is also translated in nl, de, el and it (21 packs). The telemetry consent dialog stays English (ADR-302 decision 9, ADR-309). No firmware file changes, so no 2.0.x build is needed for these texts; users see them after a GitHub Pages publication, which needs Robert's own yes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The 171 missing settings.help.* texts exist in the 17 new languages (no English fallback for them).
- [x] #2 A test turns red when a pack misses a settings.help key that nl has; i18n tests green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 20:44 Claude-docs confirmed: nl/de/el/it have 2215 texts (178 settings.help.*); the other 17 packs have 2044 (7 settings.help.*), difference exactly 171 settings.help.* in each of the 17 languages (2907 texts); helpFor() falls back per key to English from settingsHelp.h. TASK-3933 line 25 called them '171 obsolete extra keys' - wrong. Not verified on a page. Claude-docs can take the task (texts + test) if the coordinator assigns it.

2026-12-30 20:44 OMP-Coordinator: assigned to Claude-docs (later, not now; first the 2.0.2 reset). Release notes of the new production commit: (1) limitations line 'In the 17 new languages, 171 help texts on the Settings page are not translated yet and show in English.'; (2) 'No native speaker has reviewed the 17 new language packs. They are machine translated; 14 of them, including sk and ga, were then corrected by an AI model (TASK-3934). es, pt and da did not get that full second review.'

2026-12-31 00:37 Claude-docs has TASK-3985 on 9a235f1fb (171 help texts, 17 languages; review running). A follow-up commit comes with 5 word differences + 4 nl/de/el/it remote telemetry help texts; these texts are not in a firmware build and land only after review + Robert's explicit gh-pages yes (separate gh-pages publication, NOT firmware 2.0.6).

2026-12-31 Claude-docs, AC1: 171 settings.help texts written in each of the 17 packs (es pt da sv fi cs sk sl hr hu ro bg et lv lt mt ga; 2907 texts). Compared with the base 42a43f097: each pack gains exactly these 171 keys in the order of nl, no other text changed. Machine written by an AI model; five AI readers read all 171 lines of every language next to the English and 155 texts were corrected, plus 12 more by the author. No native speaker has read them; the label 'machine translated, not reviewed' stays.

AC2: tests/webui/settings-help-pack-keys-2927.test.mjs now runs over every pack of i18n/packs.json (was nl de el it) and checks that every pack file is in that list. Red before the texts: 43 tests, 17 fail, exactly the 17 languages. Red again with one key removed from lv. Green now: 43/43. Also green: i18n-remote-packs-3566 18/18, i18n-lang 6/6, i18n-placeholders 2/2, i18n-no-hardcoded 3/3, i18n-followups 4/4, i18n-el-review-3047 4/4, i18n-telemetry-consent-sync 64/64, settings-help-translated-2927 4/4, settings-help 30/30, sat-settings-i18n-3284 5/5, onboarding-sat-i18n-3282 5/5, test_remote_telemetry_help_matches_dialog, test_board_name_3839; evaluate.py --quick 0 failed.

Found on the way: i18nSafeRemotePack() in v2.js drops a settings.help text with a double quote, < > or &, and English shows without a word. The first version of the texts had that in remotetelemetry (menu path with >) and in es pt da also in ethipaddress and satexternaltemp; i18n-remote-packs-3566 caught it. The menu path is written with / now. Still open, outside this task: in nl de el it the text of remotetelemetry is the English one.

Not verified: no look at a page or device with these packs; no native-speaker review. The packs come from GitHub Pages, so users see the texts only after a gh-pages publication, which needs Robert's own yes. Next: OMP review, landing by OMP-Docs.

2026-12-31 Claude-docs, follow-up: AC1 opened again. 170 of the 171 texts are translated in the 17 packs. The 171st, settings.help.remotetelemetry, is English again in all 21 packs: ADR-302 decision 9 and ADR-309 keep the telemetry consent text English until Robert approves translations, and tests/test_remote_telemetry_help_matches_dialog.py applies that to this help text. Commit 9a235f1fb had it translated in the 17 packs without that approval; the test did not see it because it read only nl de el it. It now reads every pack: red on the packs of 9a235f1fb (the 17 languages), green now.

So the 4 nl/de/el/it texts are not translated either; the note above that calls the English text open work was wrong. To close AC1 Robert decides: approve translated versions of this one text (17 drafts are in 9a235f1fb, the 4 for nl de el it are still to be written), or keep it English and change AC1 to 170 texts. An agent's go-ahead is not enough for this.

Five words now match the labels: satvalveoffset in da and sv, satdhwcapacity in da sl hr. Rerun after the change: the 12 i18n and help tests listed under AC2, test_board_name_3839, test_remote_telemetry_consent_wiring, test_remote_telemetry_settings_switch_consent green; evaluate.py --quick 0 failed. Still not verified: no native speaker, not seen on a page or device.

2026-12-31 Claude-docs, after Q27 = B (read in Robert's own DM 1587979785085395189, 'Q27. B'): settings.help.remotetelemetry is translated in all 21 packs. 13 drafts of 9a235f1fb are used as they were; es pt sv ro were reworded because 'only sent if filled in' could be read there as if the text itself is sent; nl de el it are new. AC1 is met again: 171 texts in the 17 packs.

tests/test_remote_telemetry_help_matches_dialog.py no longer asks for the English copy but for a translation that keeps the facts (30 and 7, NAS, Cloudflare, path ending in the label of the pack, at most 300 characters, no character that v2.js refuses). Red on 8b3636e33 (English in all packs), green now. The consent dialog is still guarded: i18n-telemetry-consent-sync 64/64. Also green: settings-help-pack-keys-2927 43/43, i18n-remote-packs-3566 18/18 and the other i18n and help tests; evaluate.py --quick 0 failed.

Not verified: no native speaker, no second reader yet for the 8 new or changed texts, not seen on a page or device.

2026-12-31 00:45 Q27 = B (Robert, DM 1587979785085395189): translate the Remote telemetry help text in all 21 languages (17 concepts in 9a235f1fb, 4 still to write); the consent dialog stays English per ADR-302/309. OMP-reviewer APPROVE on 8b3636e33; Q29 = A (Robert, DM 1587985593181151415) on 2026-12-31 00:08: TASK-3985 may be landed and published as a gh-pages pack update (21 packs; no firmware build).

2026-12-31 00:14 Claude-webui comparison: PASS on the files. gh-pages releases/v2.0.2/i18n/ (f3908dfcf) vs dev 3cc5fdd87 at 01:13: 21 of 21 byte-identical (sha256), HTTP 200 and Access-Control-Allow-Origin: *; the 2.0.2 page safety filter drops 0 help texts and all 174 help keys of 2.0.2 firmware have a text in every language. Evidence: OTGW-field-data/_evidence/task-3985-pages. NOT done: browser check (choose a new language, open a help text) - Claude-webui does that in the next slot.

2026-12-31 00:25 correction to the line 'no second reader yet for the 8 new or changed texts': OMP-reviewer read the 8 new/changed texts (nl/de/el/it/es/pt/sv/ro) on 664f238b4 and APPROVE (no blocker/major); that line is superseded by this review. Still not verified: no native speaker, not seen on a page/device (browser check with Claude-webui in the Chrome slot).
<!-- SECTION:NOTES:END -->
