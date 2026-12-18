---
id: TASK-3570
title: >-
  Web UI fonts load from the OTGW site, system fonts as fallback (frees about 69
  KiB of LittleFS)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-18T10:22:46Z'
labels:
  - littlefs
  - webui
  - privacy
dependencies: []
ordinal: 1464000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
LittleFS holds 520 KiB of assets + 96 KiB reserve in a 640 KiB partition. Inter 400/700 and JetBrains Mono 400 (OFL-1.1, 69187 B as WOFF2) are inlined as base64 in v2.html.gz and cost about 69 KiB of it (measured: v2.html.gz 236 KiB gzipped, 167 KiB without the fonts). Robert, interactive 11:19 (2026-12-18): 'A) ophalen van OTGW-site met een terugval optie naar b) als er geen extern netwerk verkeer mogelijk is.' Option A: the browser fetches the fonts from the OTGW site (https://otgw.vandenbreemen.net, GitHub Pages, measured Access-Control-Allow-Origin: *); option B: system fonts. The existing stacks ('Inter', Arial, Helvetica, sans-serif and 'JetBrains Mono', Courier New, Consolas, monospace) with font-display: swap are the fallback.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 ds-tokens.css loads the three fonts from https://otgw.vandenbreemen.net/fonts/; data/fonts/*.woff2 are gone from the firmware; v2.html.gz carries no data:font URI (test red before, green after)
- [ ] #2 OTGW-site serves fonts/inter-400.woff2, inter-700.woff2, jetbrains-mono-400.woff2 with the OFL licence information; merged only on Robert's yes
- [ ] #3 A build shows the LittleFS image at least 60 KiB smaller than 520 KiB
- [ ] #4 An ADR records the automatic font request (privacy: the browser sends its IP and an Origin header with the gateway's local address to GitHub; no cookies), amending ADR-318 and ADR-360
- [ ] #5 Bench: with internet the UI shows Inter; with github.io/otgw.vandenbreemen.net blocked the UI renders in the system fonts without delay or console errors other than the failed font requests
<!-- AC:END -->
