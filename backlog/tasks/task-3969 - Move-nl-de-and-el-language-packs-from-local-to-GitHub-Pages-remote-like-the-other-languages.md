---
id: TASK-3969
title: >-
  Move nl, de and el language packs from local to GitHub Pages (remote) like the
  other languages
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-30T15:15:00Z'
updated_date: '2026-12-30T18:42:00Z'
labels:
  - i18n
  - webui
  - release
milestone: m-4
dependencies: []
priority: medium
field_updated_at:
  status: '2026-12-30T16:08:48.297Z'
  assignee: '2026-12-30T16:08:48.297Z'
  content: '2026-12-30T16:08:48.297Z'
workflow_history:
  - at: '2026-12-30T16:08:48Z'
    from: To Do
    status: In Progress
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

2026-12-30 Claude-webui: written and lightly tested in lane/claude-3969 (worktree wt-claude-3969), not committed yet; it goes on top of TASK-3955.
- packs.json has no local pack; I18N_REMOTE and data-remote carry nl, de and el. The scripts for the Pages manifest needed no change: they read packs.json.
- Seven translated texts that the check on remote packs dropped are repaired in the packs (nl 2, de 1, el 2, es 1, it 1). A new test fails when a translated text is dropped. settings.help.remotetelemetry is still English in the packs, so nothing is lost there.
- The page test harness answers the GitHub Pages address itself. The manual (en, nl) is changed.
- Evidence: page tests without a browser 112/112; test_build_staging 23, test_release_manifest 42, test_release_stable_manifest 14, test_check_pages_release 13, test_board_name_3839 14, test_manual_generated 4, all OK; evaluate --quick 0 failed. The v2.js of dev gives 4 failures in i18n-remote-packs-3566, the packs of dev give 1.
- Not verified: every browser test (the changed harness has not run with Chrome), the build and the size of LittleFS, a real unit, the real Pages route.
- Next: TASK-3955 first, then stack, bump, full tests/webui in a slot, build, bench.

2026-12-30 18:26: gh-pages push nl/de/el must happen before the 2.0.2 release becomes public (ADR-436). The publication runs via scripts/beta_publish.py in the release flow (step 3c builds releases/<tag>/i18n/<lang>.json from i18n/packs.json remote; step 7b one push to gh-pages), after TASK-3969 lands (nl/de/el remote in packs.json) and with Robert's explicit yes per action. Not pushed yet; waits for the final build and TASK-3969.
=======
2026-12-30 19:25 Claude-webui: committed on lane/claude-3969 on top of TASK-3955, beta.14. The browser tests that were still to do have now run.
- All page tests (18:24 to 19:19): 1655 tests, 1642 pass, 1 fail, 12 skipped. The language tests with a browser: 36/36.
- The one failure is "375 px: the popover closes when its chip goes away" in header-chip-tap-3623. It is not from this change: the page of before TASK-3955 fails it too (1 of 1), the new page passes it 3 of 3 when run alone. The chip goes away 18 to 28 s after the change and the test waits 25 s.
- Skipped: 11 tests need the built files in build/, 1 asks the real GitHub Pages.
- After that run both commits were moved to a newer dev; the changed lines are the same, and only the light tests were repeated.
- Not verified: the build, the size of LittleFS, a real unit, the real Pages route. All ACs stay open for that.
- Order for the release: the packs of nl, de and el must be on GitHub Pages before the release is public (ADR-436). The push to gh-pages is for OMP.

2026-12-30 18:42 Claude-webui: after the 52f576367 landing, nl/de/el are no longer in the image. So ANY public beta from dev needs the nl/de/el packs on GitHub Pages before it comes out, not only the final release; otherwise those users see English.
<!-- SECTION:NOTES:END -->
