---
id: TASK-3280
title: >-
  Remote telemetry: whitelist for the debug text stream and the EV_RESPONSE text
  event (ADR-312 follow-up, ADR-326)
status: To Do
assignee: []
created_date: '2026-12-05T05:40:00Z'
updated_date: '2026-12-05T06:58:00Z'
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
<!-- SECTION:NOTES:END -->
