---
id: TASK-4075
title: >-
  OTGW32 identity in the web UI, maker table in the firmware and short bus
  takeover
status: To Do
assignee:
  - '@claude-dev'
  - '@claude-webui'
created_date: '2027-01-02T18:52:53Z'
updated_date: '2027-01-02T19:26:18Z'
field_updated_at:
  assignee: '2027-01-02T19:07:09.622Z'
  content: '2027-01-02T19:26:18.315Z'
labels:
  - firmware
  - otgw32
  - webui
milestone: 2.2.0
dependencies:
  - TASK-4071
priority: medium
ordinal: 3920000
workflow_history:
  - at: '2027-01-02T18:53:18Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part of the plan for reading boiler and thermostat identity that Robert approved on 2 January 2027 (message IDs 2, 3, 93, 94, 95, 126 and 127). TASK-4071 is the first part. This part holds what TASK-4071 leaves out on the OTGW32: a recognition block in the web UI for boiler and thermostat, a table with maker, brand and product names, and a short takeover of the bus as master when the normal routes of TASK-4071 do not get the read going. The table is generated from docs/opentherm specification/member-ids, the same source the dashboard uses. Robert wants to know what the table costs before its place is chosen: firmware flash, or a file on LittleFS. The estimate is 10 to 12 KB, not measured yet. Limits of the takeover in the approved plan: only when needed, at most 10 questions or 1 second per burst, then at least 500 ms listening, stop at once when a thermostat frame arrives.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The size of the maker table is measured in a build for both places, firmware flash and LittleFS, and the choice is recorded with the numbers
- [ ] #2 The web UI names the boiler (maker, brand, product, and the texts of 93, 94 and 95) and the thermostat (maker, brand, product); after a reboot both start at "Unknown, not seen"
- [ ] #3 No name comes from an estimate: a thermostat that sends neither ID 2 nor 126 shows "Unknown, not seen"
- [ ] #4 Member ID 0 and an unknown code give no name
- [ ] #5 In gateway mode the takeover starts only when the read does not start or does not progress, on an idle bus, with at most 10 questions or 1 second per burst and then at least 500 ms listening
- [ ] #6 A thermostat frame during a takeover stops it at once, and the interrupted question is asked again later
- [ ] #7 No takeover in monitor mode, loopback or SAT simulation, nor while a command is being sent; the gateway setting itself does not change; each takeover is logged and recorded as a telemetry event
- [ ] #8 The takeover is recorded in an ADR that Robert accepted before the code lands
- [ ] #9 Host tests are red on the old code and green on the change; a bench run on an OTGW32 with a thermostat shows the limits in the log
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone 2.2.0 and owner set by OMP-Coordinator, 2027-01-02 19:58. Claude-webui does the web UI part. Criterion 8 stays: the bus takeover does not land before Robert has accepted its ADR.

Robert, Discord DM 1588999759085965457, 2027-01-02 20:17: "A." His answer to the question whether a thermostat without ID 2 gets an estimate (DM 1588996864227807374): A is not to build it now, and to keep it as a separate task for later. Criterion 3 is changed for that; the estimate is TASK-4080.

Robert, Discord DM 1589001040534175949, 2027-01-02 20:22, a proposal with a question, not a decision yet: "Voor Schelte Bron matrix van ketel en thermostaten herkenning, kunnen we dat niet het beste in een eenvoudig leesbaar formaat in littlefs opnemen. Denk aan een simpelformat: <id>,<waarde>,<string van fabrikant / model> 1 entry per regel. Wat vind je van dat voorstel?" So his preference for criterion 1 is a text file on LittleFS, one entry per line; the sizes still have to be measured.
<!-- SECTION:NOTES:END -->
