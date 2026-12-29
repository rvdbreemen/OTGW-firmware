---
id: TASK-3800
title: >-
  Flash: hidden pages of the setup portal out, one SHA-1 instead of two, smaller
  update page, about 19 KB
status: To Do
assignee: []
created_date: '2026-12-24T01:23:13Z'
updated_date: '2026-12-29T19:44:49Z'
field_updated_at:
  content: '2026-12-29T19:44:49.147Z'
labels:
  - flash-size
  - wifi
  - webui
milestone: 2.1.0
dependencies:
  - TASK-3797
  - TASK-3749
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
  - ADR-387
priority: medium
ordinal: 3756000
workflow_history:
  - at: '2026-12-24T01:23:14Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Items A2, A6 and A20: three parts that a browser test proves. (a) WiFiManager.cpp:648-651, 654, 658 and 659 register /info, /param, /paramsave, /restart, /erase, /update and /u. Our menu only has wifi and exit, so nobody sees them. A hash-checked patch in scripts/patch_pio_libs.py leaves those lines out. This also closes a firmware upload on the open setup network. (b) ESPAsyncWebServer uses the Arduino SHA1Builder for the WebSocket handshake; the mbedTLS version is already in the image and the library has the branch for it (AsyncWebSocket.cpp:1476). Extend the existing patch. (c) minify_inline() in scripts/webui_pages.py also strips comments and indentation from the two update pages. /restart was added later; Robert, interactive, 2026-12-24 02:16 (2026-12-24T01:16:30Z): "Ja, ook weg (Recommended)". ADR-370 names it as a page that can leave a DIYLESS board hanging. Three commits, one build. Source: OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md. The sizes are calculated from the 777 image, nothing was built. Not before RC2 is out. Robert, interactive in the coordinator session, read back in the transcript (2026-12-24 02:05, 2026-12-24T01:05:36Z): "Ja, na RC2 in 2.0.0 (Recommended)" on the group of 20 safe items. The question named the loss: the upload page on the WiFi setup network that is in no menu.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Size: the .ino.bin of the base commit and of this change on that same commit are built and recorded in the ledger with githash, sha256 and bytes. The difference stands next to the calculated 13,000 + 5,400 + 660 B. When less than half of that is found, the linker map explains why before anything lands.
- [ ] #2 getInfoData, handleUpdating and SHA1Builder are gone from the map.
- [ ] #3 A patch that no longer fits the library version stops the build, with a test that shows it.
- [ ] #4 The removed addresses, /restart included, give the not-found answer on the setup network, and an upload to /u is refused.
- [ ] #5 Setup portal on the bench: page opens, scan, save, join, and Exit.
- [ ] #6 WebSocket: the example key of RFC 6455 gives the known answer in a host test, and a browser connects.
- [ ] #7 Update page: the page tests run on the built page, and one firmware update through the browser succeeds.
- [ ] #8 ADR-387 (Accepted 2026-12-24) is followed: the patch is tied to the exact library version, and saving the WiFi data and Exit still work without /restart.
- [ ] #9 The baseline of TASK-3797 is lowered in the same change, and the removed parts are on its list of forbidden symbols.
- [ ] #10 The ledger has a soak line for the binary that lands; one soak may cover all tasks of the same train.
- [ ] #11 python evaluate.py --quick shows no new FAIL and every test that names a changed file or symbol passes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
