---
id: TASK-3241
title: >-
  One-click upgrade unit 2: /update gets a 'from GitHub' source that verifies
  SHA-256 and feeds the existing install flow; manual upload unchanged (ADR-321)
status: To Do
assignee: []
created_date: '2026-12-03T23:01:04Z'
updated_date: '2026-12-03T23:20:03Z'
labels: []
milestone: 2.0.0
dependencies:
  - TASK-3240
priority: high
ordinal: 1239000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-321. update.html fetches the manifest and images from Pages, checks size and SHA-256 (JS implementation; crypto.subtle is missing on http://), shows one confirm dialog (version, size, what is kept) and calls the same run() with c.app/c.fs. Refuses needs-USB and layout-mismatch releases with the USB text. Endpoint contract of /update, /safeboot and ota_flash.py unchanged.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Upgrading directly from GitHub works end to end on the bench (Robert 23:31): click, verify, install, version check
- [ ] #2 Manual binary upload stays exactly as it is (Robert 23:31): a regression test drives the manual zip and loose-bin paths and ota_flash.py's requests against the same endpoints and fields, red on a changed contract, green on the build
- [ ] #3 Web UI tests on the real update.html: wrong SHA-256 and wrong size stop before any request to the gateway; an older version is never offered; a needs-USB release shows no install button
- [ ] #4 Browser smoke test (Chrome and Firefox) of the Pages fetch from a gateway page
- [ ] #5 Manual-path tests M1-M4 from docs/design/oneclick-update-research-and-tests.md (otgw-ux-designer, 5f3542106) are written first and are green on the old code (they pin 'manual upload unchanged', Robert 23:31)
- [ ] #6 New-path tests N1-N12 from the same document, red before the change and green after
- [ ] #7 C1: real-browser CORS smoke test of fetch() from a gateway page (http LAN IP, not localhost) against the real Pages manifest
- [ ] #8 Settings backup: before the handover the UI offers the settings as a file download, kept in the browser only, with a line that it contains passwords
- [ ] #9 Fallback: with the manifest missing or unreadable the UI shows the release-page link and the manual chooser (option C)
- [ ] #10 /update stays English only (Robert 23:57: 'De update pagina blijft altijd alleen engels.'); no i18n for /update strings
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner per coordinator 00:19: otgw-ux-designer. ADR-321 Accepted.
<!-- SECTION:NOTES:END -->
