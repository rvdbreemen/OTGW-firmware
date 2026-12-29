---
id: TASK-3935
title: >-
  Web UI + OTGW-site: font fallback and Inter script subsets for EU languages (C
  + A), firmware image must not grow
status: To Do
assignee: []
created_date: '2026-12-29T11:03:25Z'
updated_date: '2026-12-29T19:45:21Z'
field_updated_at:
  content: '2026-12-29T19:45:21.275Z'
labels:
  - webui
  - i18n
  - docs
milestone: 2.1.0
dependencies: []
priority: medium
type: feature
ordinal: 3889000
workflow_history:
  - at: '2026-12-29T11:03:46Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided (DM 1587425558617260098, 2026-12-29 ~12:55), verbatim: "Neem lettertype werk mee als aparte taak in 2.0.1 met C+A. Met als eis dat de firmware niet mag groeien hierdoor."

Facts: the web UI loads Inter 400/700 from https://otgw.vandenbreemen.net/fonts/ (src/OTGW-firmware/data/ds-tokens.css @font-face, plus JetBrains Mono 400 from the same host). The OTGW-site serves the same fonts from OTGW-site/fonts/: inter-400.woff2 (23664 B), inter-700.woff2 (24356 B) and jetbrains-mono-400.woff2 (21168 B), with a README. The shipped Inter files have 230 glyphs (basic Latin + a few accents) and lack Polish ł/ą, č, ș, ħ, ġ, Greek and Cyrillic: browsers silently fall back to a system font, so the new EU language packs render with mixed fonts or missing-looking glyphs.

Plan C+A: (C) explicit system fallback in the font stack (Inter, "Segoe UI", Roboto, "Noto Sans", system-ui, sans-serif) in the web UI and the site; (A) Inter v4 script subsets (Latin Extended, Greek, Cyrillic) as extra @font-face with unicode-range, hosted on the site host (OTGW-site/fonts, OFL licence files + README), loaded only when needed. B (Noto Sans subset) only if Inter v4 misses glyphs (check Maltese ħ/ġ and Irish).

HARD REQUIREMENT (Robert): the firmware must not grow. No new bundled files in the firmware image or LittleFS; the subsets live on the site host only and are fetched by URL (as Inter already is). Quote the image/LittleFS size before and after (build size check / evaluate gate) in the task.

Related tasks (separate): OTGW-site translation and review TASK-3931/TASK-3932; web UI packs TASK-3929 (pl), TASK-3930 (fr), TASK-3933 (remaining EU), TASK-3934 (native review).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 C: explicit system fallback stack (Inter, "Segoe UI", Roboto, "Noto Sans", system-ui, sans-serif) applied in the web UI and the OTGW-site.
- [ ] #2 A: Inter v4 script subsets (Latin Extended, Greek, Cyrillic) hosted on the site host (OTGW-site/fonts, OFL licence files + README) and referenced from both UI and site with @font-face unicode-range, with an exact glyph check per script/language (pl, cs, sk, sl, hr, ro, hu, et, lv, lt, el, bg, mt, ga).
- [ ] #3 Firmware size unchanged: before/after sizes quoted (app/littlefs/zip), evaluate size gate green, and no new files under src/OTGW-firmware/data.
- [ ] #4 Per-language character coverage test in the tests tree (red on missing glyphs, green after the change).
- [ ] #5 Screenshots of one or two languages (e.g. pl, el/bg) with the loaded fonts.
- [ ] #6 Docs, skill glossary, web UI help and site README updated (font origins, OFL licence, how to regenerate the subsets).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
