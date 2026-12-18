---
id: TASK-3444
title: >-
  GitHub #715: 1.7.11 PR= polling echo on port 25238 breaks pyotgw command
  matching
status: To Do
assignee: []
created_date: '2026-12-14T22:12:49Z'
updated_date: '2026-12-18T19:50:03Z'
labels:
  - github
  - 1.x
  - bug
milestone: 1.8.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/issues/715
ordinal: 1371000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
https://github.com/rvdbreemen/OTGW-firmware/issues/715 by SergeyDenwer (2026-12-13). 1.x line, ESP8266 NodoShop, firmware 1.7.11+e888d03, PIC 6.6. With legacyport25238enabled and Home Assistant SAT (pyotgw over socket), pyotgw constantly receives PR= responses it never asked for and treats them as failed answers to its own commands; no such warnings on 0.10.3. The firmware's own PR=M polling (every 60 s, PIC settings readout) is echoed to port 25238. Bug report, 1.x line only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Reproduce on otgw-1.x.x: with legacyport25238enabled and a pyotgw client, the firmware's own PR=M poll echo appears as an unsolicited PR= answer and pyotgw logs 'Unknown message in command queue'.
- [ ] #2 Fix on otgw-1.x.x so the gateway's own polling is not echoed to the port-25238 client stream, or is tagged so pyotgw ignores it; the fix is verified with pyotgw against a running 1.x build.
- [ ] #3 Reply to the issue with the outcome and link the fix commit.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-18 (Claude, 1.x triage): not a 1.7.11 regression (PR=M polling exists since 1.0). Sources of unsolicited answers: PR=M every 60 s (OTGW-firmware.ino:310), 15-step PR cycle after GW/GA/../LF (OTGW-Core.ino:3138-3146), PR=E every 180 s; handleOTGW() forwards every serial byte to OTGWstream (TASK-1109). Second cause for the glued lines: SimpleTelnet _writeToClient() (SimpleTelnet_impl.tpp:212-223) drops the tail of a short-written chunk mid-line. Proposal: A pause internal polling while a 25238 client is connected, C line-atomic drop in the passthrough; B (origin-tagged suppression) only if needed. See docs/reviews/2026-12-18-1x-github-issues-voorstellen.md.
<!-- SECTION:NOTES:END -->
