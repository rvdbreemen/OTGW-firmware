---
id: TASK-3969
title: >-
  Move nl, de and el language packs from local to GitHub Pages (remote) like the
  other languages
status: To Do
assignee: []
created_date: '2026-12-30 15:15'
updated_date: '2026-12-30T15:48:00Z'
labels:
  - i18n
  - webui
  - release
milestone: m-4
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asks (2026-12-30) to put nl, de and el on GitHub Pages too (now local in i18n/packs.json). Move nl/de/el from local to remote in i18n/packs.json, add them to I18N_REMOTE in data/v2.js and data-remote="1" in data/v2.html (next to the 18 existing remote languages); the build no longer stages them in LittleFS (saves about 43+44+53 = 140 KB LittleFS; app image unchanged). Pages manifest/release publication must deliver the three packs under releases/<tag>/i18n/ (check_pages_release / i18n-remote-packs tests); tests i18n-lang/placeholders/remote-packs-3566; build + bench web UI (language choice nl/de/el from Pages); bump needed (v2.js/html). Hard stop: gh-pages push only with Robert's explicit yes per action (his request is the order; confirm at the Pages push). Owner Claude-webui, Claude-docs for the Pages check.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 nl, de and el are remote in i18n/packs.json, in I18N_REMOTE in v2.js and data-remote in v2.html; the build stages only what is left local.
- [ ] #2 Pages manifest and release publication deliver nl/de/el under releases/<tag>/i18n/; check_pages_release and i18n-remote-packs tests green; i18n-lang/placeholders tests green.
- [ ] #3 Build and bench the web UI language choice for nl/de/el from Pages; bump included; gh-pages push only after Robert's explicit yes per action.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 16:19 Robert approved interactively ('ja, akkoord met gevolgen en met de adr-362'): nl/de/el move to GitHub Pages (~140 KB less LittleFS); consequences accepted (without internet in the browser only English, also on the emergency access point; GitHub sees the internet address of users of these languages); the existing language choice stays valid (ADR-428). Architect drafts the ADR-362 change (local: empty; remote: all languages; nl/de/el to Pages). Claude-webui implements; gh-pages push is a later action with separate approval at execution.

2026-12-30 Claude-webui pre-study: saving ~140 KB gzip (43.1 + 44.5 + 52.7); the external packet filter drops nl 3, de 2, el 3 of 2213 texts (Settings help texts, e.g. remote telemetry) - translate them in this task so it becomes 0; test builds between the change and the first Pages publication are English for nl/de/el (bench the real route only after publication; until then simulate the Pages address); browser tests that load nl/el from the device must be converted; record the existing choice/browser language with a test. Do this task after TASK-3955 in its own worktree; ADR-362 change waits for architect/Robert.

2026-12-30 16:35 Robert answered interactively: '1. ADR-436 c33d8067e Accepted, en de links in ADR-219, ADR-248, ADR-362 en ADR-428 mogen.' ADR-436 accepted (c33d8067e) with the links in ADR-219/248/362/428. gh-pages push for nl/de/el is approved: execution at release time, publish the nl/de/el packs too.

2026-12-30 16:47: ADR-436 Accepted landed on dev 2307c791b (all language packs come from GitHub Pages, links in ADR-219/362/428). The three packs (nl, de, el) must be on Pages before the first public release that carries this change.
<!-- SECTION:NOTES:END -->
