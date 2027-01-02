---
id: TASK-4071
title: >-
  OT-Direct: drop string Data-IDs 93/94/95 from the slow poll and the HA u8
  entities; build brand and version passively from thermostat frames
status: In Progress
assignee:
  - '@claude-dev'
created_date: '2027-01-02T15:04:53Z'
updated_date: '2027-01-02T16:46:00Z'
labels:
  - firmware
  - otgw32
  - privacy
milestone: 2.1.0
dependencies: []
priority: medium
type: bug
ordinal: 3917000
field_updated_at:
  content: '2027-01-02T15:21:25.773Z'
workflow_history:
  - at: '2027-01-02T15:05:37Z'
    status: To Do
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Privacy and bus-waste fix for the OpenTherm string Data-IDs 93 (brand name), 94 (brand version) and 95 (serial number), split from TASK-4069. Today OTDirect.ino:816-819 has R_ENTRY(93/94/95, OT_SLOW_INTERVAL_MS) with OT_SLOW_INTERVAL_MS = 600000 ms (:612); every read carries data = otdReadRequestData(msgId), which is 0 for all IDs except 70 (:2963-2971), so only character index 0 is asked. A READ-ACK carries the length (HB, 6 for boiler in the spec example) and the character at the requested index (LB, spec v4.2 5.3.2 :1737-1790). scheduleMasterRequest() runs in gateway mode too, only monitor is excluded (:3816-3820; ADR-179). HA discovery publishes 93/94/95 as six brand_*_hb_u8/lb_u8 entities (MQTTHaDiscovery.cpp:1144-1152, counts :1702-1704), including the ID 95 serial number. ADR-440 (Proposed) decides: no periodic poll, no discovery probe, no HA u8 entities and never ID 95 in any output; brand name and version are built passively from thermostat-requested frames (request HB = index, answer HB = length, LB = character; request and answer must be paired, a character without its request is dropped); an optional once-per-boot one-shot read of 93 and 94 only, default off, after Robert's decision. Other places that name these IDs: data/v2.js, scripts/tests/baseline_coverage.json, docs/c4/c4-code-otgw-core.md. Bench facts: loopback cannot do 93/94 (otLoopbackData returns 0xFFFF; the PM chain is skipped in loopback around :2645); passive build is testable with a playback file /otgw_simulation.log (request 93 index 0,1,2 plus answers with length/character); the PM loop has host test tests/test_otd_pm_chain_tsp.py (OT-Direct; on a PIC the PIC firmware does the loop); real bus-load and refusing-boiler evidence needs a tester boiler that supports 93.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The OT-Direct schedule table has no entry for 93, 94 or 95 (host test asserts none of the three is in otSchedule and the table size constant matches; a request log in master and gateway mode with the default configuration shows no own frame for 93/94/95; ADR-378 table-size rule amended by ADR-440)
- [ ] #2 HA discovery has no entity for ID 95 and none of the six brand_*_hb_u8/lb_u8 entities for 93/94/95: entries and count table updated; retained discovery configs and retained value topics are cleared on the discovery pass like kRetiredSatEntities (MQTTHaDiscovery.cpp:3953 ff), so existing brokers lose them; in their place HA discovery gets two diagnostic text sensors, Boiler Brand (ID 93) and Boiler Brand Version (ID 94), announced only when the complete text has arrived and updated when it completes; host test asserts the absent table entries, the retirement list (95 counts double) and the two text sensors
- [ ] #3 Passive build: pair each boiler READ-ACK for 93/94 with the master request that carried the character index, a thermostat read or the gateway's own request (R-frame, e.g. PM=93/94), so PM=93 builds the name too; request HB = index, answer HB = length, LB = character; handle the spec ambiguity by accepting the character at the position the READ-ACK carries (also position HB if it arrives, cap 49) and stopping on DATA-INVALID; a READ-ACK without its paired request is dropped and never builds a wrong name (host test with a missing request frame); changed HB restarts the string; UNKNOWN-DATAID/DATA-INVALID handled; brand name (93) and version (94) exposed as text (REST, MQTT, dashboard API, the two HA diagnostic text sensors) with zero own frames; ID 95 ignored
- [ ] #4 ID 95 is never exposed in automatic outputs: no own automatic request (not in the schedule, not in any one-shot; a manual PM=95 by the local user keeps working with its answer only in the local log); no ID 95 character in structured outputs (HA, MQTT decoded topics, REST, dashboard API, remote telemetry recorder); the recorder keeps its frame sequence numbering: a 95 frame is masked (data word cleared) or skipped before a sequence number is assigned, never dropped after numbering (RemoteTelemetryDevice.h:915 ff: a gap counts as a lost frame on the laptop), and debug lines that go through the tee into the recorder are filtered the same way; passive thermostat-to-boiler frames still pass untouched (ADR-378); host test with a 95 frame asserts nothing is published or recorded and the sequence stays contiguous
- [ ] #5 PM=93 and PM=94 work through the command queue without a table entry and build the brand text (own request counts as the paired master request); tests/test_otd_pm_chain_tsp.py stays green and gains cases for 93/94 (chain stops at HB-1; the missing cap of 50 is fixed or documented); manual PM=95 works and logs only locally; host tests
- [ ] #6 Evidence: host tests above; bench with playback /otgw_simulation.log for the passive build (loopback cannot do 93/94: otLoopbackData returns 0xFFFF and the PM chain is not run in loopback); field/tester with a boiler that supports 93 for bus load and refusing boilers; no change on Classic/PIC except passive decode (PIC 6.6/6.8 StringCharacter; 5.8 has no string support); update data/v2.js, scripts/tests/baseline_coverage.json, docs/c4/c4-code-otgw-core.md; ADR-440 moves from Proposed to Accepted only by Robert. The optional one-shot read is split to TASK-4072 and is not part of this task
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 (coordinator + Claude-dev review): AC6 (optional one-shot) split to TASK-4072, waits for Robert's answer; assignee @claude-dev, Claude-dev-22 reviews. Passive pairing counts the gateway's own R-frame request (PM=93/94) as paired request. ID 95 stays out of structured outputs, HA, MQTT decoded, REST, dashboard API and remote telemetry; the recorder keeps its frame sequence: mask the data word or skip before a sequence number is assigned, never drop after numbering (RemoteTelemetryDevice.h:915 ff; debug lines via the tee filtered the same way). Manual PM=95 keeps working for the local user with the answer only in the local log (not refused).

2027-01-02 (coordinator 16:20): HA discovery gets two diagnostic text sensors Boiler Brand and Boiler Brand Version, announced only when the complete text arrived; AC2/AC3 updated.

2027-01-02 16:43 Robert DM 1588960385300561994 (17:41 local): 'Taak 4071: goed dat je het omgebouwd hebt naar passief. Echter: het moet tenminste 1x en na de reboot binnen 30minuten uitgelezen worden.' Addition to TASK-4071 (ADR-440, passive 93/94): read brand and version at least once, and within 30 minutes after a reboot.

2027-01-02 16:46 Robert DM 1588961258282029240 (17:46 local): 'Lees de specificatie van OpenTherm en kijk hoe je de 95 moet uitlezen. Doe me een voorstel voordat je ook maar iets doet.' Read the OpenTherm specification and propose how to read ID 95 before doing anything.
<!-- SECTION:NOTES:END -->
