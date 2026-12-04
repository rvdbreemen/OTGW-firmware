---
id: TASK-3242
title: >-
  One-click upgrade unit 3: update chip gets an Install button and the beta
  setting is labelled 'Show beta releases' (ADR-321)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T23:08:51Z'
updated_date: '2026-12-04 01:38'
labels: []
milestone: 2.0.0
dependencies:
  - TASK-3241
priority: medium
ordinal: 1240000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-321 and ADR-262. v2.js chip (v2.js:9275-9296) gets an Install action that opens /update with the chosen release; updatecheckbeta label becomes 'Show beta releases'; language per Robert's i18n answer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Web UI test: with a newer stable the chip shows Install; with beta off no beta is offered; with a beta running betas are offered
- [x] #2 The 'Show beta releases' label reuses updatecheckbeta and stays translatable in the settings UI (ADR-219); /update itself stays English
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner per coordinator 00:19: otgw-ux-designer. ADR-321 Accepted.

Implementation (otgw-ux-designer, 2026-12-04 02:1x), lane-ux-3242, banner beta.534 (re-bumped from 532 on the coordinator's order), not benched, not pushed. v2.js: the update notice (updShowNotice) gets an Install link (#hdrUpdInstall, href BASE+'update#github', key conn.upd_install; no extra request, no tag); the setting label updatecheckbeta is now 'Show beta releases' in the built-in English (two places) and in nl (Bètaversies tonen), de (Betaversionen anzeigen), el (Εμφάνιση εκδόσεων beta); conn.upd_install added in en, nl (Installeren), de (Installieren), el (Εγκατάσταση). docs/MANUAL.md label updated. /update stays English. otgw-webui confirmed (01:59) he does not touch this block or the row.

Evidence: tests/webui/update-check-github.test.mjs 18 pass (4 new: Install link and no extra request, no notice no Install, beta rules stable/beta/off/on, label + i18n keys); against the OLD v2.js (origin/dev) 2 of the new ones fail (red). tests/webui/update-chip-install-phone.test.mjs (new, real Chrome, mobile emulation) 2 pass at 390 and 320 px, no horizontal scroll, Install on screen; against the OLD data dir both fail (red). i18n-lang 6, i18n-no-hardcoded 3, lang-menu 7, update-ask-chip-phone 1 all pass, run one file at a time. evaluate.py --quick 110 checks, 0 failed. Screenshot (synthetic, 320 px) C:\Users\rvdbr\AppData\Local\Temp\claude\d9c572fbc7f8e9ee\4a09efa0-cc57-45d4-88df-7d894f720356\scratchpad\ghshots\t3242-chip-320.png. NOT verified: real unit, native speakers for nl/de/el, Install end to end (depends on 3241 and a Pages release).

Bench 2026-12-04 02:37 (bench-tester, ledger OTGW-field-data/_builds/2.0.0-beta.534.md, evidence bench-76/2026-12-04_task3242_beta534/): beta.534+1d2858d on .76 only: chip + Install + /update#github + 404 fallback + labels + no console errors + no 320 px overflow, settings unchanged. NOT verified: nl/de/el only spot-checked, no native review; real GitHub not hit (API stubbed in the page); .63 not flashed (stays on 532 for the NAS heap watch); Install end to end waits for a Pages release (TASK-3241 open ACs).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: tests/webui/update-check-github.test.mjs 18 pass (new: Install link with no extra request, no notice no Install, stable build with beta off gets no beta / on gets one / a beta build always does), the two new behaviour tests fail on the old v2.js; real-Chrome tests/webui/update-chip-install-phone.test.mjs 2 pass at 390 and 320 px, red on the old data dir; bench .76 beta.534+1d2858d: chip + Install + /update#github + no console errors + no 320 px overflow. AC2: label 'Show beta releases' reuses updatecheckbeta (en built-in in two places; nl, de, el packs), i18n-lang 6, i18n-no-hardcoded 3, lang-menu 7 pass; bench saw the labels; /update stays English. Pushed: origin/dev 22c59860d (code commit 1d2858d19 benched as githash 1d2858d, banner beta.534, plus a docs-only note commit). NOT verified: nl/de/el spot check only, no native review; real GitHub never hit (stubbed); .63 not flashed; Install end to end waits for a Pages release (TASK-3241 open ACs).
<!-- SECTION:FINAL_SUMMARY:END -->
