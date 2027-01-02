---
id: TASK-4071
title: >-
  OT-Direct: drop string Data-IDs 93/94/95 from the slow poll and the HA u8
  entities; build brand and version passively from thermostat frames
status: In Progress
assignee:
  - '@claude-dev'
created_date: '2027-01-02T15:04:53Z'
updated_date: '2027-01-02T18:39:00Z'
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
  content: '2027-01-02T16:46:05.289Z'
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
- [ ] #1 The OT-Direct schedule table has no entry for 93, 94 or 95 (host test asserts none of the three is in otSchedule and the table size constant matches; ADR-378 table-size rule amended by ADR-440); a request log in master and gateway mode shows no periodic own frame for 93/94/95, and the only own 93/94 frames are the mandatory boot read (AC6), never 95
- [ ] #2 HA discovery has no entity for ID 95 and none of the six brand_*_hb_u8/lb_u8 entities for 93/94/95: entries and count table updated; retained discovery configs and retained value topics are cleared on the discovery pass like kRetiredSatEntities (MQTTHaDiscovery.cpp:3953 ff), so existing brokers lose them; in their place HA discovery gets two diagnostic text sensors, Boiler Brand (ID 93) and Boiler Brand Version (ID 94), announced only when the complete text has arrived and updated when it completes; retained text keeps the last complete value until a new text completes (documented); host test asserts the absent table entries, the retirement list (95 counts double) and the two text sensors
- [ ] #3 Passive build: pair each boiler READ-ACK for 93/94 with the master request that carried the character index, a thermostat read or the gateway's own request (R-frame, e.g. PM=93/94 or the boot read), so PM=93 builds the name too; one T slot and one R slot, an A frame ends the T slot, an answer counts within 1 s, conflicting positions drop the character; request HB = index, answer HB = length, LB = character; handle the spec ambiguity by accepting the character at the position the READ-ACK carries (also position HB if it arrives, cap 49); a refused position is emptied (a refusal at position HB leaves the text intact, an earlier refusal makes it incomplete); a READ-ACK without its paired request is dropped and never builds a wrong name (host test with a missing request frame); changed HB restarts the string; brand name (93) and version (94) exposed as text (REST, MQTT, dashboard API, the two HA diagnostic text sensors); the passive path sends no own frames; ID 95 ignored
- [ ] #4 ID 95 is never exposed in automatic outputs: no own automatic request (not in the schedule, not in the boot read; a manual PM=95 by the local user keeps working with its answer only in the local OT log); no ID 95 character in structured outputs (HA, MQTT decoded topics and raw otmessage, REST, dashboard API, remote telemetry recorder); the recorder keeps its frame sequence numbering: a 95 frame is masked (data word cleared) or skipped before a sequence number is assigned, never dropped after numbering (RemoteTelemetryDevice.h:915 ff: a gap counts as a lost frame on the laptop), and debug lines that go through the tee into the recorder are filtered the same way; the boiler cache skips 93, 94 and 95 (a master-mode cache read gets Data-Invalid, or Unknown-DataID when the boiler's last answer was Unknown-DataID); raw pass-through exceptions are the local OT log and the legacy port 25238 bridge (ADR-440); passive thermostat-to-boiler frames still pass untouched (ADR-378); host test with a 95 frame asserts nothing is published or recorded and the sequence stays contiguous
- [ ] #5 PM=93 and PM=94 work through the command queue without a table entry and build the brand text (own request counts as the paired master request); tests/test_otd_pm_chain_tsp.py stays green and gains cases for 93/94 (cap of 50 fixed; chain stops at positions 0..HB-1 like the PIC, documented in MQTT.md and the task; the boot read of AC6 asks up to position HB inclusive); manual PM=95 works and logs only locally; host tests
- [ ] #6 Boot read (Robert, entry 743, DM 1588960385300561994): after every boot, when the complete brand (93) and version (94) texts are not already present from passive frames, the firmware reads them actively at least once and within 30 minutes after boot: the read starts in the first free scheduler turn after boot in master mode or in gateway free slots only (never pre-empts a thermostat frame; otdAltSlotTaken rule), one frame per free turn below MsgID 0, 25 and SAT priority, never in monitor mode; it asks index 0 then 1 up to position HB inclusive (cap 49), stops at a data-invalid position, UNKNOWN-DATAID or timeout, retries until both texts are complete or the boiler refused, never asks 95 and does not repeat periodically afterwards; passive completion before or during the read stops it; when 30 minutes pass without a free turn the status shows not read yet and the read continues at the first free turn; host tests red on reading after 30 minutes or never starting, probing 95, repeating after complete, pre-empting a thermostat slot or running in monitor mode, green on completion within 30 minutes, passive suppression, stop at refusal or timeout, retry after timeout and the not-read-yet status
- [ ] #7 Evidence: host tests above (including the boot read); bench with playback /otgw_simulation.log for the passive build (loopback cannot do 93/94: otLoopbackData returns 0xFFFF and the PM chain is not run in loopback); bench request log shows the own boot read of 93 and 94 within 30 minutes after boot and never 95 (master mode and a gateway with a quiet slot); field/tester with a boiler that supports 93 for bus load, refusals and the 30-minute deadline; no change on Classic/PIC except passive decode (PIC 6.6/6.8 StringCharacter; 5.8 has no string support); update data/v2.js, scripts/tests/baseline_coverage.json, docs/c4/c4-code-otgw-core.md; ADR-440 moves from Proposed to Accepted only by Robert. TASK-4072 is folded into this task after Robert's decision (entry 743)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 (coordinator + Claude-dev review): AC6 (optional one-shot) split to TASK-4072, waits for Robert's answer; assignee @claude-dev, Claude-dev-22 reviews. Passive pairing counts the gateway's own R-frame request (PM=93/94) as paired request. ID 95 stays out of structured outputs, HA, MQTT decoded, REST, dashboard API and remote telemetry; the recorder keeps its frame sequence: mask the data word or skip before a sequence number is assigned, never drop after numbering (RemoteTelemetryDevice.h:915 ff; debug lines via the tee filtered the same way). Manual PM=95 keeps working for the local user with the answer only in the local log (not refused).

2027-01-02 (coordinator 16:20): HA discovery gets two diagnostic text sensors Boiler Brand and Boiler Brand Version, announced only when the complete text arrived; AC2/AC3 updated.

2027-01-02 16:43 Robert DM 1588960385300561994 (17:41 local): 'Taak 4071: goed dat je het omgebouwd hebt naar passief. Echter: het moet tenminste 1x en na de reboot binnen 30minuten uitgelezen worden.' Addition to TASK-4071 (ADR-440, passive 93/94): read brand and version at least once, and within 30 minutes after a reboot.

2027-01-02 (Robert DM 1588960385300561994, 17:41 local, entry 743): 'Taak 4071: goed dat je het omgebouwd hebt naar passief. Echter: het moet tenminste 1x en na de reboot binnen 30minuten uitgelezen worden.' Requirement: 93 and 94 are read actively at least once per boot and within 30 minutes after every reboot when the complete texts are not already present from passive frames; never 95; free scheduler turns only (master mode and gateway free slots; never pre-empts a thermostat frame); asks index 0..position HB inclusive (cap 49); stops on data-invalid/UNKNOWN-DATAID/timeout; retries until complete or refused; no periodic repeat; status shows not read yet beyond 30 minutes and continues at the first free turn. TASK-4072 (optional one-shot, default off) is folded into this task and can be closed as superseded. Open question in ADR-440: whether pre-empting a thermostat frame is allowed when no free turn appears within 30 minutes (advice: no).

2027-01-02 16:46 Robert DM 1588961258282029240 (17:46 local): 'Lees de specificatie van OpenTherm en kijk hoe je de 95 moet uitlezen. Doe me een voorstel voordat je ook maar iets doet.' Read the OpenTherm specification and propose how to read ID 95 before doing anything (ID 95 changes on hold).

2027-01-02 18:03 Robert DM 1588980988887830570 (19:03 local): 'Akkoord met deze verdeelregel. Je mag er ook langer dan 30min over doen. Het proces moet na 30min van de reboot starten.' Agreed with the distribution rule; the read may take longer than 30 minutes; the process must START within 30 minutes after the reboot.

2027-01-02 19:04 Robert DMs (BlueFlame): (1) 1588981284300922914: 'De uitkomsten van 93 + 94 MOET wel degelijk in remote telemetry, home assitant, etc. komen.' (93/94 do go into remote telemetry, HA, etc.; 95 never); (2) 1588981319067639866 'Ja, dat klopt.' (process starts within 30 min after reboot; reading may take longer); (3) 1588981418057400351 'Ja, mee eens.' (cache answer route for the 2 of 7 without a free turn, only for this read after start).

2027-01-02 19:05-19:07 Robert DMs (BlueFlame): (1) 1588981634592538737: design for reading 93/94/95 as a whole conform the OpenTherm spec requested; (2) 1588981804784816212: 'Je mag niets coden rond msgid 93/94/95 zonder mijn go. Ik wil eerst een duidelijk plan.' Nothing may be coded around 93/94/95 without his go; plan first; (3) 1588981855338893444: 'Ja, ik wil 95, ook in remote telemetry, home assistant en MQTT.' 95 IS wanted everywhere; '95 never' is withdrawn; (4) 1588982126886391871: OTGW32 first; taking over the bus as Master to speed up is allowed.

2027-01-02 19:25-19:26 Robert DMs: (1) 1588986607891910768: full intent for 93/94/95 + 2/126 + 3/127 (safe passive phase -> active read; everything in MQTT/HA, REST, Remote Telemetry; after reboot 'Unknown, not seen.'; recognition in WebUI + backend dashboard; complete proposal first 2/126+3/127 then 93/94+95; PIC and OTGW32; temporary Master mode allowed); (2) 1588986768068448538: carry out the dashboard rollout now.

2027-01-02 19:27 Robert DM 1588987125553168659: serial number 95 plus the expansion of brand/version/serial in the statistics belong in the dashboard plan, as part of the read of 93/94/95, 2/126, 3/127.

2027-01-02 19:38 Robert DM 1588989828299624550: points 1-5 approved (complete proposal; 15 min passive; cost of brand table in firmware or LittleFS known first; thermostat passive, boiler ID active, heuristic default ON; bus takeover quietly); points 6-8 missing in the DM and must be resent.
<!-- SECTION:NOTES:END -->
