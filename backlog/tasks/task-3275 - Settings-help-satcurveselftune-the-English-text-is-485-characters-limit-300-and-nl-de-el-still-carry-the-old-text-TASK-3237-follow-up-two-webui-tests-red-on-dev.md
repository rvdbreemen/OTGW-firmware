---
id: TASK-3275
title: >-
  Settings help satcurveselftune: the English text is 485 characters (limit 300)
  and nl/de/el still carry the old text (TASK-3237 follow-up, two webui tests
  red on dev)
status: Done
assignee:
  - '@claude'
created_date: 2026-12-05 03:30
updated_date: '2026-12-05T04:51:00Z'
labels:
  - i18n
dependencies: []
ordinal: 1255000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tests/webui/settings-help.test.mjs (help text 20..300 characters: satcurveselftune 485) and settings-help-pack-keys-2927.test.mjs (nl/de/el: the number 20 of the English is missing) are red on origin/dev b206828b7. Cause: TASK-3237 (ADR-320) rewrote the English help in settingsHelp.h (commits 6620332fc 12-04 06:56 and 95ad26e35 12-04 07:09) to 485 characters and did not touch the three packs. Fix: shorten the English to 296 characters keeping the facts of the old text that the page needs (12 counted hours, 2 parts of the day, offset above 1.0, step 0.05 to 0.20, logged, default on), and write nl/de/el to match, each at most 300 characters.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Both tests red on a clean origin/dev worktree, green after the fix
- [x] #2 i18n-lang, i18n-followups, i18n-no-hardcoded and i18n-el-review-3047 green, one file per call, evaluate.py --quick 0 failed
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 04:36 Introduced by TASK-3237 (ADR-320, otgw-dev lane): commits 6620332fc (12-04 06:56) and 95ad26e35 (12-04 07:09) rewrote the English satcurveselftune help in settingsHelp.h:101 to 485 characters, packs untouched (nl/de/el still said 0,05 / 12 hours with no day-part rule). Red on a clean worktree at origin/dev b206828b7: settings-help 28/29 (satcurveselftune (485) outside 20..300), settings-help-pack-keys-2927 3/6 (nl, de, el: the number 20 of the English is missing). Fix: English 296 characters, nl 289, de 297, el 293 (asserted <= 300 before writing, numbers 12,2,1,0,05,20 present, no dashes). Facts kept: last counted hours point the same way, counted hour definition, 12 counted hours from at least 2 parts of the day, average offset above 1.0 C, step 0.05 to 0.20, logged, default on. Facts dropped to fit 300 (they were in the old 485-character text): the no-clock step of 0.05, the count restarts after a step so two steps are at least 12 counted hours apart, and the step is sized to the offset. otgw-dev/Sergeant D to confirm the wording; the dropped sentences are SAT behaviour statements, not checked against the decision register here. Green after: settings-help 29/29, settings-help-pack-keys-2927 6/6, i18n-lang 6/6, i18n-followups 4/4, i18n-no-hardcoded 3/3, i18n-el-review-3047 4/4 (one file per call), evaluate.py --quick 103 passed 0 failed (docs/sat/decisions submodule not cloned in this fresh worktree, one check fewer than the 104 seen elsewhere). Not verified: Greek wording by a native reader; on-device popover width.

2026-12-05 04:45 HELD, fix commit 592f37f86 stays local on lane/ba-helpfix (not pushed). Open point 1 (coordinator 04:38): my shortened English drops three SAT behaviour statements of the ADR-320 help text (no-clock step 0.05; count restarts after a step; step sized to the offset); no SAT statement may change without the register check, so otgw-dev decides which facts stay and whether the 300 limit or the text gives way. 95ad26e35 message: 'Help text of satcurveselftune follows the architect's wording', so the 485 characters may be deliberate. Also found: 6620332fc says a step now SHIFTS the window and waits 2 new counted hours (not 'two steps at least 12 counted hours apart'), so the old pack sentence about the restart may be stale too. Open point 2: banner bump collides with the queue (build #6 combined tip beta.557, pushes of 3230+3179 first); re-bump on top after they land. NEW FINDING: tests/test_selftune_help_cadence.py (host test of otgw-dev) FAILS on my shortened text (test_help_states_the_window_and_the_restart: 'more than 1.0 C' not found; my text says 'above 1.0 C'); it passes on the old text. My earlier 'green' list did not include python host tests: so 592f37f86 is NOT ready until that test and the English wording are settled with otgw-dev. The two webui tests are red on dev regardless; the fix must satisfy webui (<=300 in EN and packs, same numbers) and test_selftune_help_cadence together.

2026-12-05 05:05 CHOICE C applied in the working tree (otgw-dev, TASK-3237 owner, 04:4x: keep numbers, add 'after a step the count starts again', drop the no-clock 0.05 and the step-sizing detail; reasons: numbers match SATcurveTune.h:68/:70/:26/:77-78, ADR-320 P2,P5,P8-P12). Texts: EN 296, nl 297, de 290, el 298 characters (asserted <=300, numbers present, no dashes). EN: 'SAT tunes the curve slope when the last counted hours point one way (counted: clean heating hour, low sun, no hot water). Needs 12 counted hours from at least 2 parts of the day and an average offset of more than 1.0 C. Step 0.05 to 0.20, logged. After a step the count starts again. Default on.' Also changed: tests/test_selftune_help_cadence.py (otgw-dev's guard) pinned 'at least 12 counted hours apart' and 'Without a clock the step is 0.05'; replaced by 'After a step the count starts again' per choice C. Also regenerated src/OTGW-firmware/settingsHelpGz.h (tracked, generated from settingsHelp.h via webui_pages.write_asset_headers; test_progmem_assets_deflated failed 2 as stale, now OK). Guards green, same state: settings-help 29/29, settings-help-pack-keys-2927 6/6, i18n-lang 6/6, i18n-followups 4/4, i18n-no-hardcoded 3/3, i18n-el-review-3047 4/4, test_selftune_help_cadence OK, test_progmem_assets_deflated OK, test_sat_curve_selftune 139 OK (1 skipped), evaluate.py --quick 103 passed 0 failed. Not yet committed: working-tree change on top of 592f37f86; at the slot I rebase onto dev after 3230+3179, restore banners, bump once, fold into one commit. Backup patch in the session scratchpad. Not verified: Greek and German wording by native readers, popover on a device.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on origin/dev as ae139b4ca (beta.558). EN help text 296 chars (limit 300); nl 297, de 290, el 298; numbers identical to EN, no dashes. One sentence kept (After a step the count starts again), 0.05 no-clock fallback and step-size explanation dropped (otgw-dev, choice C). test_selftune_help_cadence asserts changed accordingly; settingsHelpGz.h regenerated. Evidence (host, rebased state): settings-help 29/29, settings-help-pack-keys-2927 6/6, i18n-lang 6/6, i18n-followups 4/4, i18n-no-hardcoded 3/3, i18n-el-review-3047 4/4; pytest cadence + progmem_deflated + sat_curve_selftune 145 passed 1 skipped; evaluate --quick 104 passed 0 failed. Red before: settings-help and pack-keys-2927 failed on dev (TASK-3237 text 485 chars). Not verified: host-only evidence, text not benched (no hardware), de/el not read by native speakers, popover width not seen on a device. Build 558 is text-only versus the benched 557; the ledger is covered by the next bench build.
<!-- SECTION:FINAL_SUMMARY:END -->
