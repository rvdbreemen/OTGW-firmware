---
id: TASK-3280
title: >-
  Remote telemetry: whitelist for the debug text stream and the EV_RESPONSE text
  event (ADR-312 follow-up, ADR-326)
status: To Do
assignee: []
created_date: '2026-12-05T05:40:00Z'
updated_date: '2026-12-11T08:30:58Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1257000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up demanded by ADR-312 (Accepted: blacklist-scrub residual risk accepted for the first remote telemetry beta, whitelist as follow-up). The recorder still holds free text: the debug text stream and the EV_RESPONSE text event, which includes the answer to a bridge command on port 25238. TASK-3210 removed the echo line and the ring-full line of a bridge command from the recording; the answer stays in as a named residual risk. Robert, verbatim: 'a' (DM 1578644143171833867, 2026-12-05 05:28:13Z, reply to DM 1578643849155448973): accept the answer to a bridge command in the recording until the whitelist. ADR-326 (Accepted, origin/dev eb5889bac, signer Robert van den Breemen, DM 1578648391938871357, verbatim 'A' to DM 1578647078811205784) amends ADR-302 decision 8 and ADR-312; its whitelist covers both the debug text and the EV_RESPONSE text event. This task is that whitelist: what the recorder admits as text is a list of known format strings, everything else is dropped. Source today: debug text path RemoteTelemetryTee in RemoteTelemetryDevice.h, EV_RESPONSE in OTGW-Core.ino.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Design written in the task notes: what the whitelist admits (known format strings, with the list), how unknown text is dropped (counted, never stored), where it sits (debug text tee and the EV_RESPONSE event), and its cost in flash and per-line time. Second reader checks it.
- [ ] #2 Host test red on the old code and green on the fix, on the real code (not a re-implementation), including the answer to a bridge command (for example PR=A) and an unknown debug line; mutants caught.
- [ ] #3 docs field-list.md (the remote telemetry field list) and the consent text are updated to what the recorder holds after the whitelist; the dashboard decoder still reads a recording (debug-text decoding checked on a real recording).
- [ ] #4 ADR-312 and ADR-326 end condition ticked through adr-kit by otgw-architect, with the evidence of the first three ACs.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 06:4x otgw-poc-dev: after creation one phrase in the description (ADR-312 status 'Accepted/Proposed' -> 'Accepted') was fixed with sed on the file instead of the CLI; content otherwise CLI-written. ADR-326 is cited as Proposed and is not on dev at filing.

2026-12-05 06:5x otgw-poc-dev: ADR-326 is Accepted (otgw-architect, eb5889bac); the description no longer says Proposed. Edited through the CLI.

2026-12-05 otgw-architect (coordinator 08:00): the description's 'TASK-3210 removed the echo line and the ring-full line' is not true at origin/dev 91531a831: OTDirect.ino:1024 Debug(ot_log_buffer) in otDirectBridgeEvent() is called at :1118 after the mute ends at :1115, and OTGW-Core.ino:4572 (ring-full OTDebugTf printing the command) is reached from the bridge at OTDirect.ino:1123 without a mute; TASK-3210 is To Do. It becomes true with the push of the TASK-3210 commits. ADR-326 decision 2 already says both lines remain TASK-3210 points 1 and 2 under ADR-312, so the ADR needs no change.

2026-12-11 otgw-poc-dev, U1 result for unit 1 of 4 (build 2.0.0-beta.574+46af8c8, build id prefix c604be13): one run over all 30,830 stored records, 0 parse errors, exact counts over the stored records, not a sample. Regression check against the first report of the same unit: all 41 non-blank old report lines identical. Items: 1,352,660 non-heap (printf 1,275,296; raw tee 62,712; line_raw 14,652). Raw items are 5.72 percent of the items and 3.63 percent of the section bytes (1,905,472 of 52,483,942). The %s arguments: 3,367,528 in 737,360 printf items, 24,369,369 bytes = 46.43 percent of the non-heap section bytes. Classes against the app string table of the build (args, bytes): empty 651, 0; whole DROM string 2,420,106 (71.9 percent), 18,175,352; end of a longer DROM string 673,968 (20.0 percent), 4,013,196; inside a DROM string, not at its end 105,535 (3.1 percent), 844,280; not in the DROM 167,268 (5.0 percent), 1,336,541. The bytes per class sum to 24,369,369 (assert OK). Matched arguments shorter than 4 characters: 1,988. Figure A = 141,083 of 1,275,296 printf items have at least one certainly-RAM %s = 11.06 percent (band 5 to under 25). Figure B = the top 10 functions carry 2,180,796 of 2,180,821 unmatched bytes = 99.999 percent (band 80 or more). Two functions, publishMasterStatusState and publishSlaveStatusState, carry 96.6 percent of the unmatched bytes (1,053,808 and 1,053,712 B) and 131,720 of the 141,083 affected items; every unmatched argument of both is exactly 8 bytes (from the counters). That these are the char[9] status bit texts printed at OTGW-Core.ino:2615 is a reading of the code, a hypothesis to be confirmed on units 2 to 4; no code change is proposed before the pooled result. line_raw text length: 14,274 (97.4 percent) are under 128 bytes, 378 (2.6 percent) are 128 to 255 bytes, none longer, all 378 from loopNTP; so at most 2.6 percent of the line_raw items can come from the encoder limit of 127 bytes per %s (RemoteTelemetryCodec.h:356-361). Raw side: four functions carry 95.6 percent of the line_raw items (satPublishMQTT 47.3, satPm28PollStep 19.7, handleMQTTcallback 15.4, handleMQTT 13.2 percent). Limits: a match means 'may be flash' (a RAM copy of a literal matches too); only the app DROM of the build is the string table; one build, one unit, no decision before four units. Disclosure: a smoke print of the first 300 records of this unit (A = 11.32 percent) was seen after the decision lines were written; it changed neither the lines nor the thresholds.
<!-- SECTION:NOTES:END -->
