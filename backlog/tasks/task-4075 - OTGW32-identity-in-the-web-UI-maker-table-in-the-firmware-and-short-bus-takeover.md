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
updated_date: '2027-01-02T19:40:57Z'
field_updated_at:
  assignee: '2027-01-02T19:07:09.622Z'
  content: '2027-01-02T19:40:57.686Z'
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
- [ ] #1 The maker table is a readable text file on LittleFS, one entry per line: <id>,<member ID>,<product code>,<name>, with the name last, an empty product code for a line that names only the brand, # for comments, UTF-8. The free space on LittleFS is measured in a build first and recorded; when the file does not fit, the table goes to firmware flash or gets smaller
- [ ] #2 The web UI names the boiler (maker, brand, product, and the texts of 93, 94 and 95) and the thermostat (maker, brand, product); after a reboot both start at "Unknown, not seen"
- [ ] #3 No name comes from an estimate: a thermostat that sends neither ID 2 nor 126 shows "Unknown, not seen"
- [ ] #4 Member ID 0 and an unknown code give no name
- [ ] #5 In gateway mode the takeover starts only when the read does not start or does not progress, on an idle bus, with at most 10 questions or 1 second per burst and then at least 500 ms listening
- [ ] #6 A thermostat frame during a takeover stops it at once, and the interrupted question is asked again later
- [ ] #7 No takeover in monitor mode, loopback or SAT simulation, nor while a command is being sent; the gateway setting itself does not change; each takeover is logged and recorded as a telemetry event
- [ ] #8 The takeover is recorded in an ADR that Robert accepted before the code lands
- [ ] #9 Host tests are red on the old code and green on the change; a bench run on an OTGW32 with a thermostat shows the limits in the log
- [ ] #10 One generator makes this file and the table of the dashboard (TASK-4077) from the same source, and a test fails when the two differ
- [ ] #11 When a member ID and product code belong to more than one model, the web UI shows all those names or only the brand, never one of them as if it is certain
- [ ] #12 The licence of every source of the table allows us to publish it, checked and recorded before the file is in a release
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone 2.2.0 and owner set by OMP-Coordinator, 2027-01-02 19:58. Claude-webui does the web UI part. Criterion 8 stays: the bus takeover does not land before Robert has accepted its ADR.

Robert, Discord DM 1588999759085965457, 2027-01-02 20:17: "A." His answer to the question whether a thermostat without ID 2 gets an estimate (DM 1588996864227807374): A is not to build it now, and to keep it as a separate task for later. Criterion 3 is changed for that; the estimate is TASK-4080.

Robert, Discord DM 1589001040534175949, 2027-01-02 20:22, a proposal with a question, not a decision yet: "Voor Schelte Bron matrix van ketel en thermostaten herkenning, kunnen we dat niet het beste in een eenvoudig leesbaar formaat in littlefs opnemen. Denk aan een simpelformat: <id>,<waarde>,<string van fabrikant / model> 1 entry per regel. Wat vind je van dat voorstel?" So his preference for criterion 1 is a text file on LittleFS, one entry per line; the sizes still have to be measured.

The shape of the table, 2027-01-02. Robert proposed a simple text file on LittleFS (DM 1589001040534175949). BlueFlame answered that we agree (DM 1589001725505966235, 20:25) with a slightly different line: kind, member ID, product code, name. OMP-Coordinator gave the line of criterion 1 at 20:26. In it <id> is the message ID that the code comes from: that is how Claude-docs reads it, to be confirmed by Claude-dev. Size: about 12 KB of text is an estimate, not measured.

Counted in makers.py of dashboard v0.18.0: 34 of the 115 pairs of member ID and product code belong to more than one product. The generator that exists is scripts/make_makers.py in OTGW-dashboard; it reads the member list of the OpenTherm Association (a PDF) and the equipment matrix of Schelte Bron. The licence of the matrix is with Claude-architect; the member list needs the same check, because our own reference file says that access to it asks for a membership.

From Claude-dev, 2027-01-02 20:34. Confirmed: <id> in the table is the message ID that the code comes from; 2 and 126 are the thermostat, 3 and 127 the boiler. LittleFS, measured by Claude-dev in the build 2.1.0-beta.14+213c2bf: partition 640 KiB, smallest image with all web files 348 KiB, 96 KiB kept free by the build for files of the user, so 196 KiB is left. A table of about 12 KB (estimate) fits, on every board. Not measured: how full a unit in the field is; Claude-dev does that in this task. Criterion 1 stays open until the file exists and is measured in a build.

Sources of the table. Robert, Discord DM 1589004115403342026, 2027-01-02 20:35: "Schelte heeft mij al toestemming gegeven, bij het delen van de gegevens. Het is open data, daarom heb ik het ook gedeeld in mijn github repo. We hebben zijn toestemming. Vraag 1: Dus: A ja.  Schelt heeft mij tostemming gegeven Vraag 2: Ja, die heb ik van de opentherm website gehaald, was publieke informatie." Question 1 was about boilers.txt and thermo.txt, question 2 about the PDF with the member IDs. So the table may be built from both. Still to do for criterion 12: name both sources in the file or the manual, and correct the line in opentherm_brand_ids.json that says the member list is only for members.

Criterion 12: OMP-Coordinator confirmed on 2027-01-02 at 20:38, on the words of Robert above, that the table may go into the firmware and the dashboard, with Schelte Bron and the OpenTherm Association named as sources. The tick follows when the names stand in the file.
<!-- SECTION:NOTES:END -->
