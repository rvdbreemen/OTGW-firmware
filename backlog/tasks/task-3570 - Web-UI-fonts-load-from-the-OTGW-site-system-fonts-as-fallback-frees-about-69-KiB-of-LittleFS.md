---
id: TASK-3570
title: >-
  Web UI fonts load from the OTGW site, system fonts as fallback (frees about 69
  KiB of LittleFS)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-18T10:22:46Z'
updated_date: '2026-12-21T13:01:31Z'
labels:
  - littlefs
  - webui
  - privacy
milestone: 2.0.0
dependencies: []
ordinal: 1464000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
LittleFS holds 520 KiB of assets + 96 KiB reserve in a 640 KiB partition. Inter 400/700 and JetBrains Mono 400 (OFL-1.1, 69187 B as WOFF2) are inlined as base64 in v2.html.gz and cost about 69 KiB of it (measured: v2.html.gz 236 KiB gzipped, 167 KiB without the fonts). Robert, interactive 11:19 (2026-12-18): 'A) ophalen van OTGW-site met een terugval optie naar b) als er geen extern netwerk verkeer mogelijk is.' Option A: the browser fetches the fonts from the OTGW site (https://otgw.vandenbreemen.net, GitHub Pages, measured Access-Control-Allow-Origin: *); option B: system fonts. The existing stacks ('Inter', Arial, Helvetica, sans-serif and 'JetBrains Mono', Courier New, Consolas, monospace) with font-display: swap are the fallback.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 ds-tokens.css loads the three fonts from https://otgw.vandenbreemen.net/fonts/; data/fonts/*.woff2 are gone from the firmware; v2.html.gz carries no data:font URI (test red before, green after)
- [x] #2 OTGW-site serves fonts/inter-400.woff2, inter-700.woff2, jetbrains-mono-400.woff2 with the OFL licence information; merged only on Robert's yes
- [x] #3 A build shows the LittleFS image at least 60 KiB smaller than 520 KiB
- [x] #4 An ADR records the automatic font request (privacy: the browser sends its IP and an Origin header with the gateway's local address to GitHub; no cookies), amending ADR-318 and ADR-362
- [x] #5 Bench: with internet the UI shows Inter; with github.io/otgw.vandenbreemen.net blocked the UI renders in the system fonts without delay or console errors other than the failed font requests
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence (2026-12-18, commit ef274743d, beta.663): build.bat rc=0, 'LittleFS minimum image size: 452 KiB (partition 640 KiB)' (was 520 KiB at c6caf9873/3cfc7b052, so 68 KiB freed), 'LittleFS budget OK: 452 KiB assets + 96 KiB reserve <= 640 KiB partition', app 95.4% (2313583/2424832), 'Build completed successfully!'. Artifact build/OTGW-firmware-esp32-combo-2.0.0-beta.663+ef27474-flash.zip. evaluate.py --quick: Failed 0, Health Score 100.0%. tests: test_webui_pages 17 passed (2 red before the change), test_build_staging 23 OK, fonts-online-3570.test.mjs 2/2 green, 0/2 on the old data dir; test_adr_governance 17 passed, adr_governance lint 0 fail. AC4: ADR-361 written, status Proposed (Accepted only on Robert's own yes to the ADR). AC2 open: OTGW-site draft PR https://github.com/rvdbreemen/OTGW-site/pull/29 (commit 892f54a, fonts byte-identical by SHA-256, check_site 0 problems), merge needs Robert's yes. AC5 open: bench via the coordinator.

AC2 (2026-12-18): Robert 'Ja' (interactive, 11:52) to merging OTGW-site PR #29: merged f8d0b60. The Pages stage step copies a fixed list, so fonts/ was not deployed (404); PR #30 adds fonts to that list, merged 28d9cdb after Robert 'Fix het' (interactive, 11:59). Verified: https://otgw.vandenbreemen.net/fonts/*.woff2 HTTP 200, Content-Type font/woff2, Access-Control-Allow-Origin: *, SHA-256 of all three equal to the firmware's former files; fonts/README.md 200.

Code landed 10ad2f7a8 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

Code landed 10ad2f7a8 on origin/dev, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs on the coordinator's order, under Robert, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." His hard stop (09:38): "harde stop is al er geen groen / rood test zijn die een fix of change of code aantonen." Code: 8d1460c96 is an ancestor of the public tag v2.0.0-beta.694 (git merge-base --is-ancestor, checked 2026-12-21). Red/green: tests/webui/fonts-online-3570.test.mjs 2 of 2 green, 0 of 2 on the old data dir; test_webui_pages 17 passed, 2 red before (task notes; noted at the lane sha ef274743d, whose ds-tokens.css and test hunks are byte-identical to 8d1460c96). The earlier ACs were ticked with the evidence in the notes. Open AC met by the rule (bench test = host test, field = the public beta): #5 Bench: with internet the UI shows Inter; with the font hosts blocked the UI renders in the system fonts without delay. Not verified: this AC on a real unit; no bench run and no field report was read for this close. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
