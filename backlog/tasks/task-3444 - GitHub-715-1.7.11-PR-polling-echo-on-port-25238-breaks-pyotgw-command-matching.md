---
id: TASK-3444
title: >-
  GitHub #715: 1.7.11 PR= polling echo on port 25238 breaks pyotgw command
  matching
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-14T22:12:49Z'
updated_date: '2026-12-24T08:22:35Z'
field_updated_at:
  content: '2026-12-24T08:22:35.329Z'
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
- [x] #3 Reply to the issue with the outcome and link the fix commit.
- [x] #4 Own PR= polling (PR=M 60 s, PIC settings cycle, PR=E) is paused while a port-25238 client is connected and resumes when it leaves
- [x] #5 The port-25238 passthrough never cuts a line: a slow client loses whole lines only
- [x] #6 Host tests red on v1.7.11 code, green on the fix
- [x] #7 1.x firmware build green and evaluate.py --quick shows no new failure
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-18 (Claude, 1.x triage): not a 1.7.11 regression (PR=M polling exists since 1.0). Sources of unsolicited answers: PR=M every 60 s (OTGW-firmware.ino:310), 15-step PR cycle after GW/GA/../LF (OTGW-Core.ino:3138-3146), PR=E every 180 s; handleOTGW() forwards every serial byte to OTGWstream (TASK-1109). Second cause for the glued lines: SimpleTelnet _writeToClient() (SimpleTelnet_impl.tpp:212-223) drops the tail of a short-written chunk mid-line. Proposal: A pause internal polling while a 25238 client is connected, C line-atomic drop in the passthrough; B (origin-tagged suppression) only if needed. See docs/reviews/2026-12-18-1x-github-issues-voorstellen.md.

Robert, interactive, 20:17 UTC 2026-12-18, answer to the five decision points of docs/reviews/2026-12-18-1x-github-issues-voorstellen.md: "3. Alleen pauzeren en hele regels laten vallen in 1.7.12". Plan: (A) skip PR=M 60 s poll, the 15-step PR settings cycle and PR=E while a port-25238 client is connected; (C) line-atomic drop in the OTGWstream passthrough so a short TCP write never cuts a line. Origin-tagged suppression (B) not done.

2026-12-18 implementation (Claude, 1.x worktree): A = otgwStreamClientHoldsPIC() guard (OTGWstream.connectedCount() > 0) in queryOTGWgatewaymode (only once the mode is known), queryNextPICsetting (before the index advances, so the cycle stays pending) and pollPicTempSensor (before DUE). C = new SimpleTelnet::writeWholeLines() (per-client drop-to-EOL state, availableForWrite() gate; room==0 still takes the blocking write so dead peers are still detected) and the passthrough chunk is cut at every newline. Evidence: tests/test_simpletelnet_whole_lines.py compiles the real SimpleTelnet against stub WiFiClient: old write() path yields 'MM:CH: 1' (the #715 glue), writeWholeLines path only whole lines, 2 tests OK; tests/test_pr_polling_stream_guard.py 5 tests OK on fix, 1 error + 4 fail on v1.7.11 OTGW-Core.ino. Build exit 0, evaluate --quick 0 failed. Open: AC #1/#2 (pyotgw repro and verify against a unit) need the bench-tester; SimpleTelnet is a submodule (rvdbreemen/SimpleTelnet), its commit must reach that repo before the superproject pointer can be pushed.

Robert, interactive, 20:26 UTC 2026-12-18: "Ik wil alles in 1.8.0". Decision: no 1.7.12/1.7.13 hotfix; this work ships in 1.8.0 (otgw-1.x.x is already 1.8.0-beta.1).

2026-12-18 status comment on GitHub #715 at Robert's request ("Update je ook de issues op GitHub."): fix in draft PR #729 for 1.8.0, bench pending; https://github.com/rvdbreemen/OTGW-firmware/issues/715#issuecomment-7852826323. The reply-after-beta AC stays open.

2026-12-19: shipped in v1.8.0-beta.1 (prerelease, https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.8.0-beta.1), tag at release commit 93a1c561 on otgw-1.x.x, published by workflow run 50464208711 (workflow_dispatch, Robert approved the call; the git tag push was refused by the session proxy). Release verified via the API: prerelease true, draft false, 10 assets. otgw-1.x.x moved to beta.2 (742f5b19). Not bench-tested before release; the bench AC stays open. Beta comment on GitHub: https://github.com/rvdbreemen/OTGW-firmware/issues/715#issuecomment-7863754610

AC3: issue 715 has the fix explanation with PR #729 (comment 7852826323) and the beta link (comment 7863754610). AC4: implemented in f1a47cd8 (merged via #729); evidence tests/test_pr_polling_stream_guard.py, 4 tests OK on the fix and failing on v1.7.11 (this session, before the merge). AC1 (pyotgw reproduction) and AC2 (verified with pyotgw on a running build) stay open for the bench.

2026-12-19: Robert decided (relayed by the coordinator) that TASK-3444 stays open and goes to In Review: the remaining AC is a bench AC, no waiver. Code on otgw-1.x.x: fd18b4929 and f1a47cd88; shipped in v1.8.0-beta.1.

Review 2026-12-22: GH #715 reopened, only partly solved in v1.8.0-beta.1. Reproduced on the real SimpleTelnet library in a host test: a line that arrives in pieces while the send buffer is nearly full still gives glued lines (MM:R00390000). A line that arrives in one piece is dropped whole, as intended. A fix is being written in the library, not compiled or tested yet; it needs its own push to the SimpleTelnet repo, with Robert's yes.

2026-12-22: remaining gap of GH #715 fixed in ca2fa5a6e with SimpleTelnet 289220d (both local, not pushed): a serial line that arrives in pieces goes out as one write. test_simpletelnet_whole_lines: red on 742f5b19a (1880 writes for 200 lines, cut lines glued), 11/11 on the fix. AC6 and AC7 were ticked for the beta.1 code; the full 1.x suite, evaluate and the esp8266 build with this change have not run yet. Limit: a line over 128 bytes can still be cut for a slow client. AC1 and AC2 (pyotgw) stay open.

2026-12-22 bench .16, ca2fa5a: 10 min with one normal and one stopped client, 1237 lines, 0 malformed, stopped client closed, no restart. beta.1 gave the same (1238 lines, 0 malformed), so no regression but no proof of the fix; that is the host test. pyotgw: 0 times 'Unknown message in command queue' on 1.7.11, beta.1 and ca2fa5a, so AC1 is not reproduced and AC2 has no failing side. Full suite, evaluate and build green on ca2fa5a6e.

2026-12-24: new report on GitHub #715 (https://github.com/rvdbreemen/OTGW-firmware/issues/715#issuecomment-8006733510, gxjansen, 23 Dec 19:55 UTC): Home Assistant opentherm_gw integration on port 25238, OTGW-firmware 1.7.9, PIC 6.8, gateway mode. Over 11 days: 484 times "Command PR failed", 59 timeouts, 18 times "not responding". Glued line "BC00500FM=G" and "Unknown message in command queue: PR: M=G". Ping during 4 drops: 0 of 421 lost. So the fault exists in 1.7.9. The reporter waits for 1.8.0 stable and offers to test it. This may help AC1 (the reproduction): PR=M polling every 60 s on 1.7.9.

2026-12-24: the answer is posted at 08:17:55 UTC (https://github.com/rvdbreemen/OTGW-firmware/issues/715#issuecomment-8026292275): what 1.8.0 changes, that we could not reproduce the error ourselves, that the fix is proven in tests on a computer only, and that we do not know yet if 1.8.0 solves all timeouts of the reporter. It asks for the same counts on 1.8.0 stable and names no date.
<!-- SECTION:NOTES:END -->
