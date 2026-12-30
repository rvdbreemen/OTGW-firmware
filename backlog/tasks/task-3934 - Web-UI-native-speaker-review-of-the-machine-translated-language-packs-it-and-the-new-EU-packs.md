---
id: TASK-3934
title: >-
  Web UI: native-speaker review of the machine-translated language packs (it and
  the new EU packs)
status: In Progress
assignee:
  - '@claude-docs'
created_date: '2026-12-29T10:57:06Z'
updated_date: '2026-12-30T13:52:00Z'
labels:
  - i18n
  - webui
milestone: m-4
dependencies: []
priority: low
type: task
ordinal: 3888000
field_updated_at:
  content: '2026-12-29T19:45:19.800Z'
workflow_history:
  - at: '2026-12-29T10:57:23Z'
    status: To Do
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asked for the firmware web UI in all EU official languages (DM 1587423941482512419, 2026-12-29 ~12:25: "Do hetzelfde voor de webUI van de firmware. Voor 2.0.1") after the OTGW-site translation request (DM 1587423637412118540). The web UI packs are machine translated first and need a native-speaker review before they can be labelled reviewed.

Context: existing packs en built-in, nl/de/el local, it remote (machine translated, not yet native-reviewed). TASK-3929 (pl) and TASK-3930 (fr) exist; the remaining EU languages task (17) and the review task cover the rest. The translate_webui_otgw-firmware skill already uses a named native reviewer per language (TASK-1724 #1).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A named native reviewer per language is recorded, or an explicit "machine translated, not yet reviewed" marker is kept in the language menu and docs.
- [ ] #2 Reviewed status is recorded in the skill and in the web UI help.
- [ ] #3 Reviews run in batches per language group; the first batch covers the existing it pack.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).

2026-12-30 Claude-docs control of the 14 language packs done: map OTGW-field-data/_comms/task-3934 (README.md, apply.mjs, one JSON per language). 5589 changes in total (sv 255, fi 268, cs 269, sk 393, sl 431, hr 301, hu 531, ro 426, bg 314, et 384, lv 408, lt 420, mt 565, ga 624); over 900 change a wrong meaning. Nothing changed on a delivery branch. Apply with node apply.mjs <repo> <codes> --write. Tested with all 14 applied: i18n-lang 6/6, i18n-placeholders 2/2, i18n-remote-packs-3566 13/13, settings-help-pack-keys-2927 8/8, i18n-telemetry-consent-sync 64/64, i18n-followups 4/4, values-names-follow-language 2/2, i18n-no-hardcoded 3/3. Plurals and 4 {{count}} texts kept apart (--plurals); i18n-lang.test.mjs rejects them now. Two ambiguous English source texts (h_set.diag_ph also wrong in es and pt; tools.sat_tune_r_diag_event). lang-menu.test.mjs times out (100 s), also with unchanged dev packs. Not verified: no native speaker read it; longer labels not viewed; AC1-AC3 stay open.

2026-12-30: the 5589 checked corrections (14 packs, 914 wrong meanings) landed on dev in f00365fa4 + 7375d6ed3, before the 2.0.2 release; milestone moved to 2.0.2 because the 14 language packs debut in 2.0.2. Two English source texts remain open (h_set.diag_ph, tools.sat_tune_r_diag_event); no native speaker read the packs.
<!-- SECTION:NOTES:END -->
