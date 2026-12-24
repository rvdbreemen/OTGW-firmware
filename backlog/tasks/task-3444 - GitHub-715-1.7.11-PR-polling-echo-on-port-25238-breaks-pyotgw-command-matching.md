---
id: TASK-3444
title: >-
  GitHub #715: 1.7.11 PR= polling echo on port 25238 breaks pyotgw command
  matching
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-14T22:12:49Z'
updated_date: '2026-12-24T01:12:19Z'
field_updated_at:
  content: '2026-12-24T01:12:19.940Z'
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
- [ ] #4 Own PR= polling (PR=M 60 s, PIC settings cycle, PR=E) is paused while a port-25238 client is connected and resumes when it leaves
- [x] #5 The port-25238 passthrough never cuts a line: a slow client loses whole lines only
- [x] #6 Host tests red on v1.7.11 code, green on the fix
- [x] #7 1.x firmware build green and evaluate.py --quick shows no new failure
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-18 (Claude, 1.x triage): not a 1.7.11 regression (PR=M polling exists since 1.0). Sources of unsolicited answers: PR=M every 60 s (OTGW-firmware.ino:310), 15-step PR cycle after GW/GA/../LF (OTGW-Core.ino:3138-3146), PR=E every 180 s; handleOTGW() forwards every serial byte to OTGWstream (TASK-1109). Second cause for the glued lines: SimpleTelnet _writeToClient() (SimpleTelnet_impl.tpp:212-223) drops the tail of a short-written chunk mid-line. Proposal: A pause internal polling while a 25238 client is connected, C line-atomic drop in the passthrough; B (origin-tagged suppression) only if needed. See docs/reviews/2026-12-18-1x-github-issues-voorstellen.md.

Robert, interactive, 20:17 UTC 2026-12-18, answer to the five decision points of docs/reviews/2026-12-18-1x-github-issues-voorstellen.md: "3. Alleen pauzeren en hele regels laten vallen in 1.7.12". Plan: (A) skip PR=M 60 s poll, the 15-step PR settings cycle and PR=E while a port-25238 client is connected; (C) line-atomic drop in the OTGWstream passthrough so a short TCP write never cuts a line. Origin-tagged suppression (B) not done.

2026-12-18 implementation (Claude, 1.x worktree): A = otgwStreamClientHoldsPIC() guard (OTGWstream.connectedCount() > 0) in queryOTGWgatewaymode (only once the mode is known), queryNextPICsetting (before the index advances, so the cycle stays pending) and pollPicTempSensor (before DUE). C = new SimpleTelnet::writeWholeLines() (per-client drop-to-EOL state, availableForWrite() gate; room==0 still takes the blocking write so dead peers are still detected) and the passthrough chunk is cut at every newline. Evidence: tests/test_simpletelnet_whole_lines.py compiles the real SimpleTelnet against stub WiFiClient: old write() path yields 'MM:CH: 1' (the #715 glue), writeWholeLines path only whole lines, 2 tests OK; tests/test_pr_polling_stream_guard.py 5 tests OK on fix, 1 error + 4 fail on v1.7.11 OTGW-Core.ino. Build exit 0, evaluate --quick 0 failed. Open: AC #1/#2 (pyotgw repro and verify against a unit) need the bench-tester; SimpleTelnet is a submodule (rvdbreemen/SimpleTelnet), its commit must reach that repo before the superproject pointer can be pushed.

2026-12-24 (Claude, lane-1x): requested PIC settings readout. Robert, interactive in session lane-1x, 2026-12-23 (after 19:50, no exact minute): "Reparatie nu, rest later (Recommended)": in 1.8.0 a readout that somebody asks for (PIC page, GET /api/v2/pic/settings) runs also with a port 25238 client connected; automatic queries stay paused; hiding the answers from the client is TASK-3794. Code: requestPICsettingsReadout() in OTGW-Core.ino, called by sendPICsettings() in restAPI.ino; at most once per 5 minutes with a client connected, because the open PIC page repeats the GET every 3 s. Evidence, host run 2026-12-24 02:11: tests/test_pic_settings_on_request.py red on the old sources (request with a client connected sends 0 queries), green on the new (15 queries; automatic stays 0; first request after a connect at once; reconnect within 5 minutes waits; correct across the restart of millis() at 0); test_pr_polling_stream_guard.py 4 of 4; test_orphan_discovery_cleanup.py 9 of 9 with a new PS=1 case (TASK-3577: known limit recorded, text only, Robert "Alleen vermelden (Recommended)"); evaluate.py --quick 0 failed. Not verified here: a real PIC with pyotgw (AC1, AC2).
<!-- SECTION:NOTES:END -->
