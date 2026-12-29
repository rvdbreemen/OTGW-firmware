---
id: TASK-3734
title: '"OT bus offline" is reported after one missed answer to MsgID 0'
status: To Do
assignee: []
created_date: '2026-12-23T10:48:56Z'
updated_date: '2026-12-29T23:26:28Z'
field_updated_at:
  content: '2026-12-29T23:26:28.239Z'
labels: []
milestone: 2.1.0
dependencies: []
ordinal: 3701000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On OT-Direct one unanswered status request (MsgID 0) marks the bus offline: OTDirect.ino:2736-2744. It is seen in the field; the details are kept in the local evidence folder and are not quoted here. A 24 hour run had 2.4 percent of the requests unanswered.
First count how many answers are really missing and list every reader of state.otBus.bOnline; then a proposal to Robert before any code.
Start after RC1. Robert, interactive 2026-12-23 11:38: "Ja, na RC1 (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A measurement says how many answers to MsgID 0 are really missing (count, run time, mode), separated from late or rejected answers
- [ ] #2 Every reader of state.otBus.bOnline is listed with file:line and what it does on a false "offline"
- [ ] #3 Robert has seen a proposal with the numbers and the readers before any code
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23 otgw-docs, numbers from one tester log (OTGW-field-data/_comms/reading_crashevans_soak698_2026-12-23.md, beta.698, 4.61 h of telnet): 922 "bus offline" lines; next boiler reply 0.49 s median (max 1.91 s in the extract); 927 of 18211 MsgID 0 requests unanswered (5.1 percent), other message ids about 1 percent. A rule "two misses in a row" would leave 29 of 898 runs, about 6 per hour, and needs its own counter because processOT sets bOnline back. The web page gets "OTDirect: disconnected" each time and, by code reading, no "connected" (OTDirect.ino:2741 against :2677). Cause of the missed answers not known.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
