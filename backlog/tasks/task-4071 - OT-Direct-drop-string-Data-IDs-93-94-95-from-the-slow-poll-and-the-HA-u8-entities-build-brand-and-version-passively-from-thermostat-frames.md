---
id: TASK-4071
title: >-
  OT-Direct: drop string Data-IDs 93/94/95 from the slow poll and the HA u8
  entities; build brand and version passively from thermostat frames
status: In Progress
assignee:
  - '@claude-dev'
created_date: '2027-01-02T15:04:53Z'
updated_date: '2027-01-02T15:13:00Z'
labels:
  - firmware
  - otgw32
  - privacy
milestone: 2.1.0
dependencies: []
priority: medium
type: bug
ordinal: 3917000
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
- [ ] #2 HA discovery has no entity for ID 95 and none of the six brand_*_hb_u8/lb_u8 entities for 93/94/95: entries and count table updated; retained discovery configs and retained value topics are cleared on the discovery pass like kRetiredSatEntities (MQTTHaDiscovery.cpp:3953 ff), so existing brokers lose them; host test asserts both the absent table entries and the retirement list (95 counts double)
- [ ] #3 Passive build: pair each boiler READ-ACK for 93/94 with the master request that carried the character index (request HB); answer HB = length, LB = character; handle the spec ambiguity by accepting the character at the position the READ-ACK carries (also position HB if it arrives, cap 49) and stopping on DATA-INVALID; a READ-ACK without its paired request is dropped and never builds a wrong name (host test with a missing request frame); changed HB restarts the string; UNKNOWN-DATAID/DATA-INVALID handled; brand name (93) and version (94) exposed as text (REST, MQTT, dashboard API) with zero own frames; ID 95 ignored
- [ ] #4 ID 95 is never exposed: no own request (not in the schedule, not in the one-shot, PM=95 is refused or a no-op) and no ID 95 characters in structured outputs (HA, MQTT decoded topics, REST, dashboard API, remote telemetry recorder); passive thermostat-to-boiler frames still pass untouched (ADR-378 gateway rule); host test with a 95 frame asserts nothing is published or recorded
- [ ] #5 PM=93 and PM=94 still work without a table entry through the command queue (otCmdEnqueue PM= path); tests/test_otd_pm_chain_tsp.py stays green and gains cases for 93/94 (chain stops at HB-1; note the PM chain has no cap of 50 yet, fix or document); PM=95 refused; host tests
- [ ] #6 Optional one-shot read (only 93 and 94, never 95), setting default off and only after Robert's go (open question in ADR-440): master mode and gateway free slots only (otdAltSlotTaken rule; with a thermostat that asks only known IDs it never gets a turn and the passive path is the only source, documented); once per boot and only when the thermostat did not ask them; index 0 then up to the length (cap 49), one frame per free turn below MsgID 0/25 and SAT priority, never in monitor; stops on UNKNOWN-DATAID, DATA-INVALID or timeout; no periodic repeat; host tests red on probing 95, repeating, monitor mode or missing thermostat-ask check
- [ ] #7 Evidence: host tests above; bench with playback /otgw_simulation.log for the passive build (loopback cannot do 93/94); field/tester with a boiler that supports 93 for bus load and refusing boilers; no change on Classic/PIC except passive decode (PIC 6.6/6.8 StringCharacter; 5.8 has no string support); update data/v2.js, scripts/tests/baseline_coverage.json, docs/c4/c4-code-otgw-core.md; ADR-440 moves from Proposed to Accepted only by Robert
<!-- AC:END -->
