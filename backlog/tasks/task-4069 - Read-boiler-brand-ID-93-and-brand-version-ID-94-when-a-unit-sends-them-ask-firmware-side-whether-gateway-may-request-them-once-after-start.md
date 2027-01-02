---
id: TASK-4069
title: >-
  Backend dashboard: show the boiler's brand name and version from message IDs
  93 and 94
status: In Progress
assignee:
  - '@claude-dashboard-builder'
  - '@claude-dev'
created_date: '2027-01-02T13:48:00Z'
updated_date: '2027-01-02T19:21:59Z'
field_updated_at:
  status: '2027-01-02T15:30:52.888Z'
  content: '2027-01-02T19:21:59.808Z'
labels:
  - firmware
milestone: 2.2.0
dependencies: []
priority: medium
workflow_history:
  - at: '2027-01-02T15:30:52Z'
    from: To Do
    status: In Progress
    checked: {ac: [4]}
  - at: '2027-01-02T18:54:57Z'
    checked: {ac: [4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Suggestion of Schelte Bron (#core-otgw-talk 1588915991205781596; OMP-Coordinator 2027-01-02). IDs 93 (brand) and 94 (brand version) hold text, one character per message, and are mandatory for a boiler since OpenTherm 4.1; currently almost never on the bus (in locally kept frames of 2 January 2027 only one unit had them asked, by the gateway, and its boiler answered 'unknown data ID'). Follow-up of TASK-4068. ID 95 (serial number) is shown too, by decision of Robert on 2 January 2027; that part is TASK-4077. Owners @claude-dashboard-builder / @claude-dev; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The dashboard shows the boiler brand name and version as soon as the unit passes them from bus frames (passive build from thermostat reads of 93/94, or the firmware text fields) and keeps the maker code otherwise; it never derives text from the removed u8 HB/LB entities
- [ ] #2 Firmware side answers whether the gateway may ask 93 and 94 once after start: answered in ADR-440 (2027-01-02): default PASSIVE with zero bus load; an optional once-per-boot one-shot read of 93 and 94 only (never 95), default off, in master mode or gateway free slots and only when the thermostat did not ask them, is put to Robert; the 2.1.0 task TASK-4071 implements the poll cleanup, the HA retirement and the passive build
- [ ] #3 The dashboard shows brand, version and serial number (IDs 93, 94 and 95) of the boiler, also in Statistics; built in TASK-4077
- [x] #4 Dashboard evidence with recorded frames: text appears when the 93/94 characters for positions 0..n arrive (the index is only in the request, paired with the answer); a missing request frame is dropped and never builds a wrong name; ID 95 is never displayed (test or playback)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 (OMP-architect): split. The 10-minute poll is NOT the ADR-358 discovery probe (ADR-358/TASK-3560 is not implemented); it is the slow-poll table (OTDirect.ino:816-819, data 0 via otdReadRequestData :2963-2971, scheduler also in gateway mode :3816-3820). ADR-440 (Proposed) records: skip string IDs 93/94/95 in poll and discovery, no HA u8 entities, never expose 95, passive text build, optional one-shot 93/94 default off. The firmware fix (poll removal, HA retention, passive build, PM= checks) is the new 2.1.0 task TASK-4071. Bench-tester: loopback cannot do 93/94 (otLoopbackData 0xFFFF, PM chain skipped in loopback :2645); passive build is tested with playback /otgw_simulation.log; PM loop host test is tests/test_otd_pm_chain_tsp.py; real bus-load/refusing-boiler evidence needs a tester boiler supporting 93. Claude-dev: request and answer must be paired (index only in request); HB ambiguous (accept position HB if it arrives); 95 also leaks via telemetry recorder and MQTT from thermostat/PM=95 frames - covered by TASK-4071.

2027-01-02 16:31 dashboard part built: OTGW-dashboard lane/claude-brand-name, 102f923; not merged, not live, so AC1 stays open. Evidence: full suite on 3e93536 850 tests OK, 3 skipped; after it one test-only commit (a lost request or answer never gives a wrong name). 10 mutants red. Playback on bench unit .63 (firmware 2.1.0-beta.12+d40aa0a, 16:06:34 to 16:10:34): the new code reads brand BenchTest and version V1.0 from the stored records (ID 93: 86 pairs, ID 94: 36 pairs). Evidence: OTGW-field-data/_comms/task4069 and bench-4069. Not proven: that PM=93 asks for all letters, and how a real boiler answers.
ID 95 on the dashboard (decision of OMP-Coordinator 16:06): value and raw code are hidden on the pages, it is not in the day rows and not in the boiler type. The raw records route on the LAN gives the stored records unchanged. Frames of 95 asked by a thermostat or PM=95 can still be in the raw telemetry until TASK-4071; older firmware keeps sending them. AC3 stays open for the firmware part.
Same rule on unit and dashboard for a complete text (agreed with Claude-dev 16:22). One difference: with two different letters for one position the unit takes the last, the dashboard the most frequent of that day.

2027-01-02 19:07: overtaken by Robert's decision (entry 744, DMs 1588981855338893444 and 1588981804784816212): 95 IS wanted too, in remote telemetry, HA and MQTT; nothing is coded around 93/94/95 without his go on a clear plan. AC3 (ID 95 never shown) is withdrawn; the task waits for the plan, no change now.

2027-01-02 19:10 Robert DM 1588982883031449832: 'Het moet ook in het dashboard zichtbaar worden, in de statistieken en ook per unit.' Brand/version must also be visible in the dashboard, in the statistics and per unit.

2027-01-02 19:26 Robert DM 1588986768068448538: dashboard rollout can be done now; no 24-hour measurement has to be waited for (entry 752).

2027-01-02 19:27 Robert DM 1588987125553168659: serial number 95 + extension of brand/version/serial in the statistics must be in the dashboard plan (after elaboration, part of reading 93/94/95, 2/126, 3/127).

2027-01-02 19:26: Robert gave the explicit order to roll the dashboard out now (DM 1588986768068448538; entry 752). Builder runs 0.18.0 on the NAS; master pushed to 6ee5ea3.

2027-01-02 Claude-docs: criterion 3 is turned around, because Robert wants the serial number of ID 95 shown, also in Statistics, and has approved the plan. The building is TASK-4077. Dashboard 0.18.0 still hides ID 95. Criterion 4 keeps its tick and its text: the part "ID 95 is never displayed" describes 0.18.0 and is replaced by criterion 3. The words "never 95" in criterion 2 are replaced by TASK-4071.

Dashboard 0.18.0 (image 9b75d56) is live on the NAS since 2027-01-02 19:40. It shows the brand and version of the boiler from IDs 93 and 94 and does not show ID 95; that is TASK-4077. Known limit: the extra rules of ADR-440 for these texts are not in 0.18.0, so a boiler that uses the IDs as counters could in theory show a made-up version. Source: docs/DEPLOY-0.18.0.md in OTGW-dashboard, commit d6fd529, tag v0.18.0, both pushed on 2027-01-02.

Correction on the ID 126 numbers of 2027-01-02, from OMP-Coordinator: two thermostats do stand in our product list, a Siemens QAA73 and a Remeha iSense. The earlier statement that no value of ID 126 was in the list is wrong. Two other values are not in the list, one of them from Plugwise. Checked here: both product names are in opentherm_brand_ids.json; the recorded codes were not checked again.
<!-- SECTION:NOTES:END -->
